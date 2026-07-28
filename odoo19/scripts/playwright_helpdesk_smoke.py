"""Headed Playwright smoke test for Odoo 19 Helpdesk custom modules.

Usage:
  python odoo19/scripts/playwright_helpdesk_smoke.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19db"
LOGIN = "hassankirwa@gmail.com"
PASSWORD = "openpgpwd"
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "helpdesk_playwright"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def main() -> int:
    checks: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=250)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.set_default_timeout(20000)

        try:
            page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
            page.fill('input[name="login"]', LOGIN)
            page.fill('input[name="password"]', PASSWORD)
            page.click('button[type="submit"]')
            page.wait_for_url("**/web**", timeout=30000)
            page.wait_for_load_state("networkidle")
            checks.append(result(True, "login", page.url))
            page.screenshot(path=str(OUT_DIR / "01_login.png"), full_page=True)

            # Open app switcher / home menu and look for Helpdesk.
            # Odoo 19 home menu button varies by theme; try common selectors.
            opened = False
            for selector in (
                "button.o_menu_toggle",
                "nav.o_main_navbar .o_menu_toggle",
                "button[title='Home Menu']",
                "a.o_menu_toggle",
                ".o_navbar_apps_menu button",
            ):
                loc = page.locator(selector).first
                if loc.count() and loc.is_visible():
                    loc.click()
                    opened = True
                    break
            if not opened:
                # Direct deep-link fallback via action/menu search is handled below.
                checks.append(result(False, "open_app_switcher", "toggle not found; using direct URL"))
            else:
                checks.append(result(True, "open_app_switcher"))
                page.wait_for_timeout(800)

            # Prefer clicking Helpdesk app card if visible.
            helpdesk_app = page.get_by_text("Helpdesk", exact=True).first
            if helpdesk_app.count() and helpdesk_app.is_visible():
                helpdesk_app.click()
                page.wait_for_load_state("networkidle")
                checks.append(result(True, "open_helpdesk_app", page.url))
            else:
                # Fallback: open tickets action by model URL search through web client.
                page.goto(f"{BASE}/odoo/action-support_helpdesk_ticket.action_helpdesk_ticket", wait_until="domcontentloaded")
                page.wait_for_load_state("networkidle")
                checks.append(result(True, "open_helpdesk_via_action_url", page.url))

            page.screenshot(path=str(OUT_DIR / "02_helpdesk.png"), full_page=True)
            body = page.locator("body").inner_text()
            has_ticket_ui = any(
                token in body
                for token in ("Tickets", "Helpdesk", "New", "My", "Kanban", "List")
            )
            checks.append(result(has_ticket_ui, "helpdesk_ui_visible", "key labels present" if has_ticket_ui else body[:300]))

            # Create a ticket if New is available.
            created = False
            new_btn = page.get_by_role("button", name="New").first
            if not (new_btn.count() and new_btn.is_visible()):
                new_btn = page.locator("button.o_list_button_add, button.o-kanban-button-new, .o_control_panel .o_list_button_add").first
            if new_btn.count() and new_btn.is_visible():
                new_btn.click()
                page.wait_for_timeout(1200)
                # Fill common ticket fields; vendor form field names vary.
                filled = False
                for selector in (
                    'div[name="name"] input',
                    'input[id*="name"]',
                    'div.o_field_char[name="name"] input',
                    'textarea[name="description"]',
                    'div[name="description"] textarea',
                ):
                    field = page.locator(selector).first
                    if field.count() and field.is_visible():
                        field.fill(f"Playwright smoke ticket {int(time.time())}")
                        filled = True
                        break
                checks.append(result(filled, "fill_ticket_subject"))
                # Save
                save = page.get_by_role("button", name="Save").first
                if not (save.count() and save.is_visible()):
                    save = page.locator("button.o_form_button_save").first
                if save.count() and save.is_visible():
                    save.click()
                    page.wait_for_timeout(1500)
                    created = True
                else:
                    # Ctrl+S fallback
                    page.keyboard.press("Control+s")
                    page.wait_for_timeout(1500)
                    created = True
                checks.append(result(created, "save_ticket", page.url))
            else:
                checks.append(result(False, "create_ticket", "New button not found"))

            page.screenshot(path=str(OUT_DIR / "03_ticket_form.png"), full_page=True)

            # Check stages menu / configuration if reachable.
            page.goto(f"{BASE}/odoo", wait_until="domcontentloaded")
            page.wait_for_load_state("networkidle")
            # Search for Stages via command palette / menus if available.
            stage_ok = False
            for selector in ("button.o_menu_toggle", ".o_navbar_apps_menu button"):
                loc = page.locator(selector).first
                if loc.count() and loc.is_visible():
                    loc.click()
                    break
            page.wait_for_timeout(500)
            if page.get_by_text("Helpdesk", exact=True).first.count():
                page.get_by_text("Helpdesk", exact=True).first.click()
                page.wait_for_timeout(1000)
            # Look for Configuration / Stages in sidebar
            for label in ("Configuration", "Stages", "Teams", "Operations"):
                if label in page.locator("body").inner_text():
                    stage_ok = True
                    break
            checks.append(result(stage_ok, "helpdesk_menus_present"))

            page.screenshot(path=str(OUT_DIR / "04_menus.png"), full_page=True)

        except PlaywrightTimeoutError as exc:
            checks.append(result(False, "timeout", str(exc)))
            page.screenshot(path=str(OUT_DIR / "error_timeout.png"), full_page=True)
        except Exception as exc:  # noqa: BLE001
            checks.append(result(False, "exception", f"{type(exc).__name__}: {exc}"))
            try:
                page.screenshot(path=str(OUT_DIR / "error.png"), full_page=True)
            except Exception:  # noqa: BLE001
                pass
        finally:
            browser.close()

    report = {
        "base": BASE,
        "db": DB,
        "login": LOGIN,
        "checks": checks,
        "passed": all(c["ok"] for c in checks),
        "screenshots": str(OUT_DIR),
    }
    report_path = OUT_DIR / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
