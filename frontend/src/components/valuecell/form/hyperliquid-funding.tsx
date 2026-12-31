import { useTranslation } from "react-i18next";
import LinkButton from "@/components/valuecell/button/link-button";

export function HyperliquidFunding() {
  const { t } = useTranslation();

  return (
    <div className="space-y-2 text-muted-foreground text-sm">
      <p>{t("strategy.form.exchanges.hyperliquid.safety")}</p>
      <details>
        <summary className="cursor-pointer text-foreground">
          {t("strategy.form.exchanges.hyperliquid.summary")}
        </summary>
        <div className="mt-2 flex flex-col items-start gap-2">
          <p>{t("strategy.form.exchanges.hyperliquid.hint")}</p>
          <LinkButton
            className="text-left text-foreground"
            url="https://www.bitpont.com/bridge/base/usdc/arbitrum/usdc/"
          >
            {t("strategy.form.exchanges.hyperliquid.bridge")}
          </LinkButton>
          <LinkButton
            className="text-left text-foreground"
            url="https://www.bitpont.com/bridge/evm-56/usdc/arbitrum/usdc/"
          >
            {t("strategy.form.exchanges.hyperliquid.bridgeBnb")}
          </LinkButton>
          <LinkButton
            className="text-left text-foreground"
            url="https://www.bitpont.com/bridge/optimism/usdc/arbitrum/usdc/"
          >
            {t("strategy.form.exchanges.hyperliquid.bridgeOptimism")}
          </LinkButton>
          <LinkButton
            className="text-left text-foreground"
            url="https://www.bitpont.com/swap/arbitrum/eth/usdc/"
          >
            {t("strategy.form.exchanges.hyperliquid.swap")}
          </LinkButton>
        </div>
      </details>
    </div>
  );
}
