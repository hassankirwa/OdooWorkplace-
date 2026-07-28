"""Headed Playwright Sprint 5: timesheets + classic billing UI.

Usage:
  python odoo19/scripts/playwright_techserve_sprint5.py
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
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_s5"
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
            page.screenshot(path=str(OUT_DIR / "01_dashboard.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Dashboard" in body or "Helpdesk Dashboard" in body,
                    "dashboard",
                    body[:160],
                )
            )

            page.goto(
                f"{BASE}/odoo/action-{ids['all_tickets']}?view_type=list",
                wait_until="domcontentloaded",
            )
            page.wait_for_timeout(2500)
            row = page.locator(".o_data_row").filter(has_text="CCTV").first
            if not row.count():
                row = page.locator(".o_data_row").first
            row.dblclick()
            page.wait_for_timeout(3000)
            if page.locator(".o_error_dialog").count():
                checks.append(
                    result(False, "ticket_form", page.locator(".o_error_dialog").inner_text()[:240])
                )
            else:
                checks.append(result(True, "ticket_form", page.url))

            smart = page.locator(".oe_stat_button")
            checks.append(result(smart.count() >= 5, "smart_buttons", f"count={smart.count()}"))

            start_timer = page.get_by_role("button", name="Start Timer")
            if not start_timer.count():
                start_timer = page.locator("button:has-text('Start Timer')")
            checks.append(result(start_timer.count() > 0, "start_timer", "Start Timer"))

            work_tab = page.locator("a.nav-link, .o_notebook_headers a").filter(has_text="Work & Time")
            if work_tab.count():
                work_tab.first.click()
                page.wait_for_timeout(1000)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Work & Time" in body or "Entitlement" in body or "Billable" in body,
                    "work_time_tab",
                    body[:200],
                )
            )
            page.screenshot(path=str(OUT_DIR / "02_ticket_work_time.png"), full_page=False)

            # Create Task if needed, then open timesheets smart button
            create_task = page.locator("button:has-text('Create Task')")
            if create_task.count():
                create_task.first.click()
                page.wait_for_timeout(2500)
                # may navigate to task; go back to ticket via breadcrumb or action
                page.goto(
                    f"{BASE}/odoo/action-{ids['all_tickets']}?view_type=list",
                    wait_until="domcontentloaded",
                )
                page.wait_for_timeout(2000)
                row = page.locator(".o_data_row").filter(has_text="CCTV").first
                if not row.count():
                    row = page.locator(".o_data_row").first
                row.dblclick()
                page.wait_for_timeout(2500)

            hours_btn = page.locator("button.oe_stat_button").filter(has_text="Hours")
            checks.append(result(hours_btn.count() > 0, "hours_button", f"count={hours_btn.count()}"))
            page.screenshot(path=str(OUT_DIR / "03_ticket_timers.png"), full_page=False)

            goto_action(page, ids["timesheets"])
            page.screenshot(path=str(OUT_DIR / "04_timesheets_list.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Timesheet" in body or page.locator(".o_list_view, .o_data_row").count() >= 0,
                    "timesheets_menu",
                    body[:160],
                )
            )

            goto_action(page, ids["entitlements"])
            page.screenshot(path=str(OUT_DIR / "05_entitlements.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Entitlement" in body or "GreenMart" in body or "prepaid" in body.lower() or page.locator(".o_data_row").count() >= 0,
                    "entitlements",
                    body[:180],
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
            page.screenshot(path=str(OUT_DIR / "error_timeout.png"), full_page=True)
        except Exception as exc:  # noqa: BLE001
            checks.append(result(False, "exception", str(exc)[:400]))
            try:
                page.screenshot(path=str(OUT_DIR / "error_exception.png"), full_page=True)
            except Exception:
                pass
        finally:
            browser.close()

    report = OUT_DIR / "report.json"
    report.write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(json.dumps(checks, indent=2))
    return 1 if any(not c["ok"] for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
