from __future__ import annotations

from typing import TYPE_CHECKING, Any

from agno.models.openai import OpenAILike

if TYPE_CHECKING:
    from agno.models.message import Message


class MiniMaxOpenAIChat(OpenAILike):
    def _format_message(self, message: Message) -> dict[str, Any]:
        payload = super()._format_message(message)
        # MiniMax requires the assistant's reasoning alongside its tool calls on replay.
        if (
            self.id in {"MiniMax-M4", "MiniMax-M3.1-Flash"}
            and message.role == "assistant"
            and message.tool_calls
            and message.reasoning_content is not None
        ):
            payload["reasoning_content"] = message.reasoning_content
        return payload
