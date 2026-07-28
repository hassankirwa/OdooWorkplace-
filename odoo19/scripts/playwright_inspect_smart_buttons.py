from playwright.sync_api import sync_playwright
import json
from pathlib import Path

OUT = Path(r"C:\Users\hassan.kirwa\OdooWorkplace\odoo19\logs\helpdesk_playwright_ops")
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8071"
DB = "odoo19db"

INSPECT_JS = r"""
() => {
  const cssTexts = [];
  for (const s of document.styleSheets) {
    try {
      for (const r of s.cssRules) cssTexts.push(r.cssText);
    } catch (e) {}
  }
  const allCss = cssTexts.join("\n");
  const cssHit = {
    hasMinHeight3rem: allCss.includes("min-height: 3rem") || allCss.includes("min-height:3rem"),
    hasHelpdeskSelector: allCss.includes(".o-form-buttonbox .oe_stat_button"),
    vendorPadding12: allCss.includes("padding: 12px 16px") || allCss.includes("padding:12px 16px"),
  };

  const box = document.querySelector(".o-form-buttonbox, .oe_button_box");
  if (!box) return { cssHit, error: "no button box" };

  const buttons = [...box.querySelectorAll("button.oe_stat_button")].slice(0, 10);
  const details = buttons.map((btn) => {
    const cs = getComputedStyle(btn);
    const br = btn.getBoundingClientRect();
    const nodes = [...btn.querySelectorAll(".o_stat_text, .o_stat_value")].map((el) => {
      const r = el.getBoundingClientRect();
      return {
        text: (el.innerText || "").trim().replace(/\n/g, " / "),
        className: el.className,
        fontSize: getComputedStyle(el).fontSize,
        lineHeight: getComputedStyle(el).lineHeight,
        marginBottom: getComputedStyle(el).marginBottom,
        top: r.top,
        bottom: r.bottom,
        height: r.height,
        clippedTop: r.top < br.top - 0.5,
        clippedBottom: r.bottom > br.bottom + 0.5,
      };
    });
    return {
      label: (btn.innerText || "").replace(/\n/g, " | ").slice(0, 100),
      height: cs.height,
      minHeight: cs.minHeight,
      paddingTop: cs.paddingTop,
      paddingBottom: cs.paddingBottom,
      overflow: cs.overflow,
      boxHeight: br.height,
      scrollHeight: btn.scrollHeight,
      clientHeight: btn.clientHeight,
      overflowY: btn.scrollHeight > btn.clientHeight + 1,
      clipped: nodes.some((n) => n.clippedTop || n.clippedBottom),
      nodes,
    };
  });
  return { cssHit, details };
}
"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=60)
        page = browser.new_page(viewport={"width": 1500, "height": 950})
        page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
        page.fill('input[name="login"]', "hassankirwa@gmail.com")
        page.fill('input[name="password"]', "openpgpwd")
        page.locator('input[name="password"]').press("Enter")
        page.wait_for_timeout(3500)
        page.goto(f"{BASE}/odoo/action-514/81", wait_until="domcontentloaded")
        page.wait_for_timeout(4500)
        info = page.evaluate(INSPECT_JS)
        (OUT / "smart_buttons_inspect.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        print(json.dumps(info, indent=2))
        try:
            page.screenshot(path=str(OUT / "smart_buttons_current.png"), animations="disabled", timeout=5000)
        except Exception as exc:
            print("screenshot skipped", exc)
        browser.close()


if __name__ == "__main__":
    main()
