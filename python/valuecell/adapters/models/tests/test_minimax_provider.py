import json
from pathlib import Path

import httpx
import pytest
import yaml
from agno.models.message import Message
from agno.tools.function import Function

from valuecell.adapters.models.factory import (
    MiniMaxProvider,
    ModelFactory,
)
from valuecell.config.manager import ProviderConfig
from valuecell.server.api.routers.models import _resolve_minimax_probe_endpoint


def _provider_yaml() -> dict:
    config_path = Path(__file__).parents[4] / "configs" / "providers" / "minimax.yaml"
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def _provider_config(
    base_url: str,
    default_model: str = "MiniMax-M3.1-Flash",
) -> ProviderConfig:
    config = _provider_yaml()
    return ProviderConfig(
        name="minimax",
        enabled=True,
        api_key="test-api-key",
        base_url=base_url,
        default_model=default_model,
        models=config["models"],
        parameters={},
    )


@pytest.mark.parametrize("model_id", ["MiniMax-M4", "MiniMax-M3.1-Flash"])
def test_openai_tool_continuation_keeps_reasoning(model_id: str) -> None:
    model = MiniMaxProvider(
        _provider_config("https://api.minimax.io/v1", model_id)
    ).create_model()
    reasoning = "Read the latest value before answering."
    tool_call = {
        "id": "call_value",
        "type": "function",
        "function": {"name": "lookup", "arguments": "{}"},
    }
    requests: list[dict] = []

    def lookup() -> str:
        return "42"

    def capture(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        first_turn = len(requests) == 1
        message = {"role": "assistant", "content": "Checking." if first_turn else "42"}
        if first_turn:
            message.update(reasoning_content=reasoning, tool_calls=[tool_call])
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": model_id,
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "tool_calls" if first_turn else "stop",
                    }
                ],
            },
        )

    fn = Function.from_callable(lookup)
    with httpx.Client(transport=httpx.MockTransport(capture)) as client:
        model.client_params = {"http_client": client}
        result = model.response(
            messages=[Message(role="user", content="Check the value.")],
            tools=[{"type": "function", "function": fn.to_dict()}],
            functions={"lookup": fn},
        )
    assert result.content.endswith("42")
    assert len(requests) == 2
    assert requests[1]["messages"][1:] == [
        {
            "role": "assistant",
            "content": "Checking.",
            "reasoning_content": reasoning,
            "tool_calls": [tool_call],
        },
        {"role": "tool", "tool_call_id": "call_value", "content": "42"},
    ]


@pytest.mark.parametrize("model_id", ["MiniMax-M3", "MiniMax-M2.7", "custom-model"])
def test_other_models_keep_standard_openai_tool_history(model_id: str) -> None:
    model = MiniMaxProvider(
        _provider_config("https://api.minimax.io/v1", model_id)
    ).create_model()
    message = Message(
        role="assistant",
        content="Checking.",
        reasoning_content="detail",
        tool_calls=[
            {
                "id": "call_value",
                "type": "function",
                "function": {"name": "lookup", "arguments": "{}"},
            }
        ],
    )
    assert "reasoning_content" not in model._format_message(message)


def test_minimax_provider_is_registered() -> None:
    assert ModelFactory._providers["minimax"] is MiniMaxProvider


@pytest.mark.parametrize(
    "base_url",
    [
        "https://api.minimax.io/v1",
        "https://api.minimaxi.com/v1",
    ],
)
@pytest.mark.parametrize("model_id", ["MiniMax-M3.1-Flash", "MiniMax-M4"])
def test_openai_adaptive_model_preserves_effort_and_content(
    base_url: str, model_id: str,
) -> None:
    model = MiniMaxProvider(_provider_config(base_url, model_id)).create_model()
    captured_payloads: list[dict] = []

    def capture(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": model.id,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "ok"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 1,
                    "completion_tokens": 1,
                    "total_tokens": 2,
                },
            },
        )

    model.client_params = {
        "http_client": httpx.Client(transport=httpx.MockTransport(capture)),
    }
    client = model.get_client()
    try:
        client.chat.completions.create(
            model=model.id,
            messages=[
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "hello"}],
                }
            ],
            **model.get_request_params(),
        )
    finally:
        client.close()

    assert captured_payloads == [
        {
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "hello"}],
                }
            ],
            "model": model_id,
            "reasoning_effort": "max",
        }
    ]


@pytest.mark.parametrize(
    "base_url",
    [
        "https://api.minimax.io/anthropic",
        "https://api.minimaxi.com/anthropic",
    ],
)
@pytest.mark.parametrize("model_id", ["MiniMax-M3.1-Flash", "MiniMax-M4"])
def test_anthropic_adaptive_model_sends_output_effort(base_url: str, model_id: str) -> None:
    model = MiniMaxProvider(_provider_config(base_url, model_id)).create_model()
    captured_requests: list[tuple[str, dict]] = []

    def capture(request: httpx.Request) -> httpx.Response:
        captured_requests.append((str(request.url), json.loads(request.content)))
        return httpx.Response(
            200,
            json={
                "id": "message-id",
                "type": "message",
                "role": "assistant",
                "content": [{"type": "text", "text": "ok"}],
                "model": model.id,
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        )

    model.client_params = {
        **model.client_params,
        "http_client": httpx.Client(transport=httpx.MockTransport(capture)),
    }
    client = model.get_client()
    try:
        client.messages.create(
            model=model.id,
            messages=[{"role": "user", "content": "hello"}],
            **model.get_request_params(),
        )
    finally:
        client.close()

    assert captured_requests == [
        (
            f"{base_url}/v1/messages",
            {
                "model": model_id,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": "hello"}],
                "output_config": {"effort": "max"},
            },
        )
    ]


def test_explicit_m3_preserves_multimodal_inputs_without_flash_effort() -> None:
    model = MiniMaxProvider(
        _provider_config(
            "https://api.minimax.io/v1",
            default_model="MiniMax-M3",
        )
    ).create_model()

    assert model.id == "MiniMax-M3"
    assert "reasoning_effort" not in model.get_request_params()

    captured_payloads: list[dict] = []

    def capture(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-m3",
                "object": "chat.completion",
                "created": 0,
                "model": model.id,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "ok"},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    model.client_params = {
        "http_client": httpx.Client(transport=httpx.MockTransport(capture)),
    }
    client = model.get_client()
    try:
        client.chat.completions.create(
            model=model.id,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "describe this"},
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/png;base64,fixture"},
                        },
                    ],
                }
            ],
            **model.get_request_params(),
        )
    finally:
        client.close()

    assert captured_payloads[0]["model"] == "MiniMax-M3"
    assert captured_payloads[0]["messages"][0]["content"][1]["type"] == "image_url"
    assert "reasoning_effort" not in captured_payloads[0]


def test_explicit_legacy_m27_remains_creatable_when_hidden_from_catalog() -> None:
    model = MiniMaxProvider(
        _provider_config(
            "https://api.minimax.io/v1",
            default_model="MiniMax-M3.1-Flash",
        )
    ).create_model(model_id="MiniMax-M2.7")

    assert model.id == "MiniMax-M2.7"
    assert "reasoning_effort" not in model.get_request_params()


def test_provider_yaml_contains_target_models_and_endpoints() -> None:
    config = _provider_yaml()
    models = {model["id"]: model for model in config["models"]}

    assert config["default_model"] == "MiniMax-M3.1-Flash"
    assert [model["id"] for model in config["models"][:3]] == [
        "MiniMax-M3.1-Flash",
        "MiniMax-M4",
        "MiniMax-M3",
    ]
    assert config["endpoints"] == {
        "global_en": {
            "openai_base_url": "https://api.minimax.io/v1",
            "anthropic_base_url": "https://api.minimax.io/anthropic",
            "docs_root": "https://platform.minimax.io/docs",
        },
        "cn_zh": {
            "openai_base_url": "https://api.minimaxi.com/v1",
            "anthropic_base_url": "https://api.minimaxi.com/anthropic",
            "docs_root": "https://platform.minimaxi.com/docs",
        },
    }
    assert models["MiniMax-M4"]["max_output_tokens"] == 262144
    assert models["MiniMax-M3.1-Flash"]["context_length"] == 1000000
    assert models["MiniMax-M3.1-Flash"]["max_output_tokens"] == 524288
    assert models["MiniMax-M3.1-Flash"]["supported_inputs"] == [
        "text",
        "image",
        "video",
    ]
    assert models["MiniMax-M3.1-Flash"]["thinking"] == ["adaptive"]
    assert models["MiniMax-M3.1-Flash"]["request"] == {
        "reasoning_effort": "max",
        "anthropic_request_params": {"output_config": {"effort": "max"}},
    }
    assert models["MiniMax-M3.1-Flash"]["pricing_usd_per_million_tokens"] == {
        "input": 0.15,
        "output": 0.6,
        "cache_read": 0.015,
        "cache_write": None,
    }
    assert models["MiniMax-M3"]["context_length"] == 1000000
    assert models["MiniMax-M3"]["supported_inputs"] == ["text", "image", "video"]
    assert models["MiniMax-M3"]["thinking"] == ["adaptive", "disabled"]
    assert models["MiniMax-M3"]["pricing_usd_per_million_tokens"] == {
        "input": 0.3,
        "output": 1.2,
        "cache_read": 0.06,
        "cache_write": None,
    }
    assert "MiniMax-M2.7" not in models


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [
        (
            "https://api.minimax.io/v1",
            ("https://api.minimax.io/v1/chat/completions", "openai_like"),
        ),
        (
            "https://api.minimaxi.com/v1",
            ("https://api.minimaxi.com/v1/chat/completions", "openai_like"),
        ),
        (
            "https://api.minimax.io/anthropic",
            ("https://api.minimax.io/anthropic/v1/messages", "anthropic"),
        ),
        (
            "https://api.minimaxi.com/anthropic",
            ("https://api.minimaxi.com/anthropic/v1/messages", "anthropic"),
        ),
    ],
)
def test_minimax_probe_endpoints(base_url: str, expected: tuple[str, str]) -> None:
    assert _resolve_minimax_probe_endpoint(base_url) == expected
