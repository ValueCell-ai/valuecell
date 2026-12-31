import { expect, test } from "bun:test";
import { createInstance } from "i18next";
import { renderToStaticMarkup } from "react-dom/server";
import { I18nextProvider } from "react-i18next";
import { HyperliquidFunding } from "../src/components/valuecell/form/hyperliquid-funding";
import en from "../src/i18n/locales/en.json";
import ja from "../src/i18n/locales/ja.json";
import zhCN from "../src/i18n/locales/zh_CN.json";
import zhTW from "../src/i18n/locales/zh_TW.json";

for (const [lng, translation] of Object.entries({ en, ja, zhCN, zhTW })) {
  test(`Hyperliquid funding stays collapsed and separate from credentials in ${lng}`, async () => {
    const i18n = createInstance();
    await i18n.init({ lng, resources: { [lng]: { translation } } });
    const html = renderToStaticMarkup(
      <I18nextProvider i18n={i18n}>
        <HyperliquidFunding />
      </I18nextProvider>,
    );
    const copy = translation.strategy.form.exchanges.hyperliquid;
    expect(html).toContain(copy.safety);
    expect(html).toContain("<details>");
    expect(html).toContain(copy.summary);
    expect(html).toContain("Bitpont");
    expect(html).toContain(copy.bridge);
    expect(html).toContain(copy.bridgeBnb);
    expect(html).toContain(copy.bridgeOptimism);
    expect(html).toContain(copy.swap);
    expect(html.match(/type="button"/g)).toHaveLength(4);
    expect(html).not.toContain("<input");
    expect(html).not.toContain("strategy.form.");
  });
}
