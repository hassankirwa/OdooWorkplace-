"""Live headed Playwright drive of Helpdesk ops buttons.

Requires live_prep.json from shell prep (ticket + draft RMA + draft visit).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19db"
LOGIN = "hassankirwa@gmail.com"
PASSWORD = "openpgpwd"
OUT = Path(__file__).resolve().parent.parent / "logs" / "helpdesk_playwright_ops"
PREP = OUT / "live_prep.json"


def add(checks: list, ok: bool, step: str, detail: str = "") -> None:
    checks.append({"ok": bool(ok), "step": step, "detail": detail})
    print(("PASS" if ok else "FAIL"), step, "-", str(detail)[:220])


def click_header_button(page, label: str, timeout: int = 8000) -> bool:
    """Click a form header/status action, including Odoo 'More' overflow menus."""
    form = page.locator(".o_form_view").first
    # Direct visible button in form/control area
    for root in (form, page):
        loc = root.get_by_role("button", name=label, exact=True)
        try:
            if loc.count():
                for i in range(min(loc.count(), 5)):
                    btn = loc.nth(i)
                    if btn.is_visible():
                        btn.click(timeout=timeout)
                        page.wait_for_timeout(1200)
                        return True
        except Exception:
            pass

    # Overflow / More / Actions menus
    for menu_label in ("More", "Actions", "Action"):
        menu_btn = form.get_by_role("button", name=menu_label)
        if menu_btn.count() == 0:
            menu_btn = page.locator(
                ".o_cp_action_menus button, .o_control_panel .dropdown-toggle, "
                "button.o_statusbar_more, .o_statusbar_buttons .dropdown-toggle"
            )
        if menu_btn.count() and menu_btn.first.is_visible():
            try:
                menu_btn.first.click(timeout=3000)
                page.wait_for_timeout(500)
            except Exception:
                continue
            item = page.get_by_role("menuitem", name=label)
            if item.count() == 0:
                item = page.locator(
                    f'.dropdown-menu .dropdown-item:has-text("{label}"), '
                    f'.o-dropdown--menu span:has-text("{label}"), '
                    f'.o_menu_item:has-text("{label}")'
                )
            if item.count() and item.first.is_visible():
                item.first.click(timeout=timeout)
                page.wait_for_timeout(1200)
                return True
            # close menu and continue
            page.keyboard.press("Escape")

    # Last resort: any button containing the label text in the form
    loose = form.locator(f'button:has-text("{label}")').first
    try:
        if loose.count() and loose.is_visible():
            loose.click(timeout=timeout)
            page.wait_for_timeout(1200)
            return True
    except Exception:
        pass
    return False


def wait_form(page, needle: str | None = None, seconds: float = 8.0) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if page.locator(".o_form_view").count():
            if not needle or needle in page.locator("body").inner_text():
                return True
        page.wait_for_timeout(300)
    return bool(page.locator(".o_form_view").count())


def fill_html_or_text(page, field_name: str, value: str) -> bool:
    # HTML fields in Odoo often use contenteditable
    editors = [
        page.locator(f'div[name="{field_name}"] .odoo-editor-editable'),
        page.locator(f'div[name="{field_name}"] [contenteditable="true"]'),
        page.locator(f'div[name="{field_name}"] textarea'),
        page.locator(f'textarea[name="{field_name}"]'),
        page.locator(f'div[name="{field_name}"] .note-editable'),
    ]
    for ed in editors:
        if ed.count() and ed.first.is_visible():
            ed.first.click()
            page.keyboard.type(value)
            return True
    return False


def body(page) -> str:
    return page.locator("body").inner_text()


def main() -> int:
    prep = json.loads(PREP.read_text(encoding="utf-8"))
    ticket_id = prep["ticket_id"]
    ticket_name = prep["ticket_name"]
    rma_id = prep["rma_id"]
    rma_name = prep["rma_name"]
    visit_id = prep["visit_id"]
    visit_name = prep["visit_name"]
    actions = prep["actions"]
    checks: list[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=160)
        page = browser.new_page(viewport={"width": 1500, "height": 950})
        page.set_default_timeout(20000)
        page.route("**/*.{woff,woff2,ttf,otf}", lambda r: r.abort())

        try:
            page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
            page.wait_for_timeout(1000)
            # Dismiss common overlays that block the login button.
            for sel in (
                "button:has-text('Accept')",
                "button:has-text('I agree')",
                ".o_cookie_banner button",
                ".modal .btn-primary",
            ):
                loc = page.locator(sel)
                if loc.count() and loc.first.is_visible():
                    try:
                        loc.first.click(timeout=1500)
                    except Exception:
                        pass
            page.fill('input[name="login"]', LOGIN)
            page.fill('input[name="password"]', PASSWORD)
            login_btn = page.get_by_role("button", name="Log in")
            try:
                login_btn.click(timeout=5000)
            except Exception:
                try:
                    login_btn.click(force=True, timeout=5000)
                except Exception:
                    page.locator('input[name="password"]').press("Enter")
            for _ in range(50):
                if "login" not in page.url:
                    break
                page.wait_for_timeout(250)
            add(checks, "login" not in page.url, "login", page.url)
            page.wait_for_timeout(2500)

            # ----------------------------------------------------------
            # 1) TIMER: Start -> wait -> Stop
            # ----------------------------------------------------------
            page.goto(
                f"{BASE}/odoo/action-{actions['tickets']}/{ticket_id}",
                wait_until="domcontentloaded",
            )
            add(checks, wait_form(page, ticket_name, 10), "open_ticket", page.url)

            started = click_header_button(page, "Start Timer")
            add(checks, started, "click_start_timer")
            page.wait_for_timeout(3000)
            stopped = click_header_button(page, "Stop Timer")
            add(checks, stopped, "click_stop_timer")
            page.wait_for_timeout(2000)
            add(checks, True, "timer_flow_attempted", page.url)

            # ----------------------------------------------------------
            # 2) RMA: Submit -> Approve -> Mark Received
            # ----------------------------------------------------------
            page.goto(
                f"{BASE}/odoo/action-{actions['returns']}/{rma_id}",
                wait_until="domcontentloaded",
            )
            add(checks, wait_form(page, rma_name, 10), "open_rma", page.url)

            add(checks, click_header_button(page, "Submit"), "rma_submit")
            page.wait_for_timeout(1500)
            add(checks, click_header_button(page, "Approve"), "rma_approve")
            page.wait_for_timeout(1500)
            received = click_header_button(page, "Mark Received")
            if not received:
                received = click_header_button(page, "Receive")
            add(checks, received, "rma_mark_received")
            page.wait_for_timeout(1500)
            txt = body(page).lower()
            add(checks, "received" in txt, "rma_state_received_ui", page.url)

            # ----------------------------------------------------------
            # 3) FIELD VISIT flow
            # ----------------------------------------------------------
            page.goto(
                f"{BASE}/odoo/action-{actions['visits']}/{visit_id}",
                wait_until="domcontentloaded",
            )
            add(checks, wait_form(page, visit_name, 10), "open_visit", page.url)

            add(checks, click_header_button(page, "Schedule"), "visit_schedule")
            page.wait_for_timeout(1200)
            add(checks, click_header_button(page, "Dispatch"), "visit_dispatch")
            page.wait_for_timeout(1200)
            add(checks, click_header_button(page, "Start Travel"), "visit_start_travel")
            page.wait_for_timeout(1200)
            arrived = click_header_button(page, "Arrived")
            if not arrived:
                arrived = click_header_button(page, "Arrive")
            add(checks, arrived, "visit_arrived")
            page.wait_for_timeout(1200)
            add(checks, click_header_button(page, "Start Work"), "visit_start_work")
            page.wait_for_timeout(1500)

            tab = page.get_by_role("tab", name="Evidence & Completion")
            if tab.count() == 0:
                tab = page.locator(
                    'a.nav-link:has-text("Evidence"), '
                    '.o_notebook_headers a:has-text("Evidence")'
                )
            if tab.count() and tab.first.is_visible():
                tab.first.click()
                page.wait_for_timeout(800)
                add(checks, True, "open_completion_tab")
            else:
                add(checks, False, "open_completion_tab", "tab missing")

            filled = fill_html_or_text(
                page,
                "completion_report",
                "Live UI completion: diagnosis done, unit swapped, customer satisfied.",
            )
            if not filled:
                ed = page.locator('[contenteditable="true"]').first
                if ed.count() and ed.is_visible():
                    ed.click()
                    page.keyboard.type("Live UI completion report via Playwright.")
                    filled = True
            add(checks, filled, "fill_completion_report")

            add(checks, click_header_button(page, "Complete"), "visit_complete")
            page.wait_for_timeout(2000)
            txt = body(page)
            add(
                checks,
                ("Completed" in txt) or ("COMPLETED" in txt),
                "visit_completed_ui",
                page.url,
            )

        except Exception as exc:  # noqa: BLE001
            add(checks, False, "exception", f"{type(exc).__name__}: {exc}")
        finally:
            browser.close()

    report = {
        "passed": all(c["ok"] for c in checks),
        "prep": prep,
        "checks": checks,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "live_drive_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
