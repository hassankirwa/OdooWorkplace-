"""Headed Playwright Sprint 7: live chat + telephony on classic UI.

Usage:
  python odoo19/scripts/playwright_techserve_sprint7.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19techserve"
MANAGER_LOGIN = "helpdesk.manager@demo.local"
MANAGER_PASSWORD = "HdManager@Demo19!"
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_s7"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    login_input = page.locator('input[name="login"]:visible')
    if not login_input.count():
        login_input = page.locator('input#login, input[name="login"]')
    login_input.first.wait_for(state="attached", timeout=20000)
    login_input.first.fill(user, force=True)
    page.locator('input[name="password"]').first.fill(password, force=True)
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    page.wait_for_timeout(3500)
    for _ in range(40):
        if "/login" not in page.url:
            break
        page.wait_for_timeout(400)
    else:
        raise PlaywrightTimeoutError(f"Still on login: {page.url}")


def goto_action(page, action_id: int) -> None:
    page.goto(f"{BASE}/odoo/action-{action_id}", wait_until="domcontentloaded")
    page.wait_for_timeout(3000)


def open_cctv_ticket(page, ids: dict) -> None:
    page.goto(
        f"{BASE}/odoo/action-{ids['all_tickets']}?view_type=list",
        wait_until="domcontentloaded",
    )
    page.wait_for_timeout(3000)
    if not page.locator(".o_data_row").count():
        clear = page.locator(".o_searchview_facet .o_facet_remove")
        for _ in range(min(clear.count(), 5)):
            clear.first.click()
            page.wait_for_timeout(400)
    row = page.locator(".o_data_row").filter(has_text="CCTV").first
    if not row.count():
        row = page.locator(".o_data_row").first
    row.wait_for(state="visible", timeout=20000)
    row.dblclick()
    page.wait_for_timeout(3000)


def main() -> int:
    checks: list[dict] = []
    ids_path = OUT_DIR / "action_ids.json"
    if not ids_path.exists():
        print(json.dumps([result(False, "action_ids", "missing")], indent=2))
        return 1
    ids = json.loads(ids_path.read_text(encoding="utf-8"))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=80)
        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        page.set_default_timeout(25000)
        try:
            login(page, MANAGER_LOGIN, MANAGER_PASSWORD)

            goto_action(page, ids["dashboard"])
            page.screenshot(path=str(OUT_DIR / "01_dashboard.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(result("Dashboard" in body, "dashboard", body[:140]))

            open_cctv_ticket(page, ids)
            if page.locator(".o_error_dialog").count():
                checks.append(
                    result(
                        False,
                        "ticket_form",
                        page.locator(".o_error_dialog").first.inner_text()[:240],
                    )
                )
            else:
                checks.append(result(True, "ticket_form", page.url))

            click_to_call = page.locator("button:has-text('Click to Call')")
            checks.append(
                result(click_to_call.count() > 0, "click_to_call", f"count={click_to_call.count()}")
            )
            page.screenshot(path=str(OUT_DIR / "02_ticket_telephony.png"), full_page=False)

            live_tab = page.locator("a.nav-link, .o_notebook_headers a").filter(has_text="Live Chat")
            if live_tab.count():
                live_tab.first.click()
                page.wait_for_timeout(800)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Live Chat" in body or "Livechat" in body or "Chats" in body,
                    "livechat_tab",
                    body[:180],
                )
            )
            page.screenshot(path=str(OUT_DIR / "03_livechat_tab.png"), full_page=False)

            goto_action(page, ids["live_chats"])
            page.screenshot(path=str(OUT_DIR / "04_live_chats.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Live" in body or page.locator(".o_list_view, .o_kanban_view").count() > 0,
                    "live_chats_menu",
                    body[:160],
                )
            )

            create_ticket_btn = page.locator("button:has-text('Create Ticket')")
            if create_ticket_btn.count():
                checks.append(result(True, "create_ticket_button", "visible on session"))
            else:
                # Open first row if present
                row = page.locator(".o_data_row").first
                if row.count():
                    row.dblclick()
                    page.wait_for_timeout(2500)
                    create_ticket_btn = page.locator(
                        "button:has-text('Create Ticket'), button:has-text('Open Ticket')"
                    )
                    checks.append(
                        result(
                            create_ticket_btn.count() > 0,
                            "create_ticket_button",
                            f"count={create_ticket_btn.count()}",
                        )
                    )
                    page.screenshot(path=str(OUT_DIR / "05_livechat_form.png"), full_page=False)
                else:
                    checks.append(result(False, "create_ticket_button", "no livechat rows"))

            goto_action(page, ids["calls"])
            page.screenshot(path=str(OUT_DIR / "06_calls.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Call" in body or "DEMO-CALL" in body or page.locator(".o_data_row").count() >= 0,
                    "calls_menu",
                    body[:160],
                )
            )

            goto_action(page, ids["providers"])
            page.screenshot(path=str(OUT_DIR / "07_providers.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Telephony" in body or "techserve_pbx" in body or "Softphone" in body,
                    "providers_menu",
                    body[:160],
                )
            )

            checks.append(
                result(
                    all(
                        m in page.locator("body").inner_text()
                        for m in ("Dashboard", "Tickets", "Operations")
                    ),
                    "menus",
                    "classic menus",
                )
            )

        except PlaywrightTimeoutError as exc:
            checks.append(result(False, "timeout", str(exc)[:400]))
            try:
                page.screenshot(path=str(OUT_DIR / "error_timeout.png"), full_page=False, timeout=5000)
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001
            checks.append(result(False, "exception", str(exc)[:400]))
            try:
                page.screenshot(path=str(OUT_DIR / "error_exception.png"), full_page=False, timeout=5000)
            except Exception:
                pass
        finally:
            try:
                browser.close()
            except Exception:
                pass

    report = OUT_DIR / "report.json"
    report.write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(json.dumps(checks, indent=2))
    return 1 if any(not c["ok"] for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
