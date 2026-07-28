"""Verify helpdesk ticket smart-button text no longer overflows."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19db"
LOGIN = "hassankirwa@gmail.com"
PASSWORD = "openpgpwd"
OUT = Path(__file__).resolve().parent.parent / "logs" / "helpdesk_playwright_ops"
TICKET_URL = f"{BASE}/odoo/action-514/81"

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
    hasSmartButtonCss: allCss.includes("max-height: none") && allCss.includes("min-height: 2.5rem"),
    hasImportantHeightAuto: allCss.includes("height: auto !important"),
  };

  const box = document.querySelector(".o-form-buttonbox, .oe_button_box");
  if (!box) return { cssHit, error: "no button box" };

  const wanted = ["Linked", "Status", "Assignments", "Notifications", "Reminders"];
  const buttons = [...box.querySelectorAll("button.oe_stat_button")];
  const details = buttons.map((btn) => {
    const label = (btn.innerText || "").replace(/\n/g, " | ").trim();
    const cs = getComputedStyle(btn);
    const br = btn.getBoundingClientRect();
    const nodes = [...btn.querySelectorAll(".o_stat_text, .o_stat_value")].map((el) => {
      const r = el.getBoundingClientRect();
      return {
        text: (el.innerText || "").trim().replace(/\n/g, " / "),
        clippedTop: r.top < br.top - 0.5,
        clippedBottom: r.bottom > br.bottom + 0.5,
      };
    });
    const lineCount = (btn.innerText || "").split("\n").map((x) => x.trim()).filter(Boolean).length;
    return {
      label,
      lineCount,
      height: cs.height,
      minHeight: cs.minHeight,
      paddingTop: cs.paddingTop,
      paddingBottom: cs.paddingBottom,
      overflowY: btn.scrollHeight > btn.clientHeight + 1,
      clipped: nodes.some((n) => n.clippedTop || n.clippedBottom),
      usesNestedThreeLineMarkup: !!btn.querySelector(".o_stat_info > .o_stat_text + .o_stat_value .o_field_statinfo"),
      nodes,
    };
  });

  const countButtons = details.filter((d) =>
    wanted.some((w) => d.label.toLowerCase().includes(w.toLowerCase()))
  );
  return {
    cssHit,
    countButtons,
    allClipped: details.filter((d) => d.clipped).map((d) => d.label),
    passed:
      cssHit.hasImportantHeightAuto &&
      countButtons.length >= 5 &&
      countButtons.every((d) => !d.clipped && !d.overflowY && !d.usesNestedThreeLineMarkup && d.lineCount <= 2),
  };
}
"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=80)
        context = browser.new_context(viewport={"width": 1500, "height": 950})
        page = context.new_page()
        page.set_default_timeout(90000)
        page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
        page.fill('input[name="login"]', LOGIN)
        page.fill('input[name="password"]', PASSWORD)
        page.locator('input[name="password"]').press("Enter")
        page.wait_for_timeout(4000)
        page.goto(TICKET_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(6000)
        # Wait until smart buttons exist
        page.wait_for_selector(".o-form-buttonbox button.oe_stat_button, .oe_button_box button.oe_stat_button", timeout=60000)
        page.wait_for_timeout(1500)
        info = page.evaluate(INSPECT_JS)
        try:
            page.screenshot(
                path=str(OUT / "smart_buttons_after_fix.png"),
                animations="disabled",
                timeout=5000,
            )
        except Exception as exc:  # noqa: BLE001
            info["screenshot_error"] = str(exc)
        browser.close()

    (OUT / "smart_buttons_verify.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info, indent=2))
    return 0 if info.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
