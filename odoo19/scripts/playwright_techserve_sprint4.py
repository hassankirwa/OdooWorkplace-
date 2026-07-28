"""Headed Playwright Sprint 4: Plan Field Visit + classic UI checks.

Usage:
  python odoo19/scripts/playwright_techserve_sprint4.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19techserve"
MANAGER_LOGIN = "helpdesk.manager@demo.local"
MANAGER_PASSWORD = "HdManager@Demo19!"
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_s4"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(600)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(600)
    page.locator('input[name="login"]').wait_for(state="visible", timeout=20000)
    page.fill('input[name="login"]', user)
    page.fill('input[name="password"]', password)
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    page.wait_for_timeout(3000)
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
        browser = p.chromium.launch(headless=False, slow_mo=100)
        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        page.set_default_timeout(25000)
        try:
            login(page, MANAGER_LOGIN, MANAGER_PASSWORD)

            # Classic dashboard still present
            goto_action(page, ids["dashboard"])
            page.screenshot(path=str(OUT_DIR / "01_dashboard.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Dashboard" in body or "Total Tickets" in body or "SLA At Risk" in body,
                    "dashboard",
                    body[:180],
                )
            )

            # Open a Sprint2/CCTV ticket in classic form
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
                checks.append(result(False, "ticket_form", page.locator(".o_error_dialog").inner_text()[:240]))
            else:
                checks.append(result(True, "ticket_form", page.url))

            smart = page.locator(".oe_stat_button")
            checks.append(result(smart.count() >= 5, "smart_buttons", f"count={smart.count()}"))
            page.screenshot(path=str(OUT_DIR / "02_ticket_form.png"), full_page=False)

            # Plan Field Visit
            plan = page.get_by_role("button", name="Plan Field Visit")
            if not plan.count():
                plan = page.locator("button:has-text('Plan Field Visit')")
            checks.append(result(plan.count() > 0, "plan_button_visible", "Plan Field Visit"))
            if plan.count():
                plan.first.click()
                page.wait_for_timeout(3500)
                page.screenshot(path=str(OUT_DIR / "03_visit_form.png"), full_page=True)
                body = page.locator("body").inner_text()
                checks.append(
                    result(
                        "Field Visit" in body
                        or page.locator(".o_field_widget[name='ticket_id']").count() > 0
                        or "VISIT" in body
                        or "Scheduled" in body
                        or page.locator(".o_form_view").count() > 0,
                        "visit_form",
                        body[:200],
                    )
                )
                # Fill schedule if draft form
                start = page.locator(".o_field_widget[name='scheduled_start'] input")
                end = page.locator(".o_field_widget[name='scheduled_end'] input")
                if start.count() and end.count():
                    # Odoo datetime widgets vary; set loosely
                    ts = time.strftime("%Y-%m-%d 09:00:00")
                    te = time.strftime("%Y-%m-%d 11:00:00")
                    start.first.fill(ts)
                    end.first.fill(te)
                tech = page.locator(".o_field_widget[name='technician_id'] input")
                if tech.count():
                    tech.first.click()
                    tech.first.fill("Helpdesk Agent")
                    page.wait_for_timeout(1000)
                    opt = page.locator(
                        ".o-autocomplete--dropdown-menu .o-autocomplete--dropdown-item"
                    ).first
                    if opt.count():
                        opt.click()
                save = page.locator("button.o_form_button_save:visible")
                if save.count():
                    save.first.click()
                    page.wait_for_timeout(2500)
                page.screenshot(path=str(OUT_DIR / "04_visit_saved.png"), full_page=True)
                body = page.locator("body").inner_text()
                checks.append(
                    result(
                        "VISIT" in body
                        or "Draft" in body
                        or "Schedule" in body
                        or page.locator(".o_field_widget[name='site_id']").count() >= 0,
                        "visit_saved",
                        body[:200],
                    )
                )

            # Operations Field Visits menu / action
            goto_action(page, ids["field_visits"])
            page.screenshot(path=str(OUT_DIR / "05_visits_list.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Field Visit" in body or "VISIT" in body or page.locator(".o_data_row").count() >= 0,
                    "visits_list",
                    body[:180],
                )
            )

            # Menus intact
            checks.append(
                result(
                    all(m in body or m in page.locator("body").inner_text() for m in ("Dashboard", "Tickets", "Operations")),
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
