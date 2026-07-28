"""Headed Playwright Sprint 2 journey: sites, assets, duplicate detection.

Usage (system Python with playwright, not the Odoo venv):
  python odoo19/scripts/playwright_techserve_sprint2.py
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19techserve"
ADMIN_LOGIN = "hassankirwa@gmail.com"
ADMIN_PASSWORD = "openpgpwd"
CREATOR_LOGIN = "helpdesk.creator@demo.local"
CREATOR_PASSWORD = "HdCreator@Demo19!"
PORTAL_LOGIN = "helpdesk.customer.a@demo.local"
PORTAL_PASSWORD = "HdCustomerA@Demo19!"
INTAKE_ACTION_ID = 245
SITES_ACTION_ID = 247
ASSETS_ACTION_ID = 248
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_s2"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    login_input = page.locator('input[name="login"]')
    login_input.wait_for(state="visible", timeout=20000)
    login_input.fill(user)
    page.locator('input[name="password"]').fill(password)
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
    page.wait_for_timeout(3500)


def dismiss_error(page) -> None:
    for selector in (
        ".o_error_dialog .btn-primary",
        ".o_dialog .modal-footer button:has-text('Ok')",
        ".o_dialog .modal-footer button:has-text('Close')",
        ".modal-footer button:has-text('Ok')",
    ):
        btn = page.locator(selector)
        if btn.count() and btn.first.is_visible():
            btn.first.click()
            page.wait_for_timeout(500)
            return


def fill_many2one(page, field_name: str, value: str) -> None:
    field = page.locator(f".o_field_widget[name='{field_name}'] input").first
    field.click()
    field.fill(value)
    page.wait_for_timeout(1200)
    opt = page.locator(
        ".o-autocomplete--dropdown-menu .o-autocomplete--dropdown-item"
    ).filter(has_text=value)
    if opt.count():
        opt.first.click()
    else:
        page.get_by_text(value, exact=False).first.click()
    page.wait_for_timeout(400)


def select_selection(page, field_name: str, label: str) -> None:
    widget = page.locator(f".o_field_widget[name='{field_name}']")
    if widget.locator("select").count():
        widget.locator("select").select_option(label=label)
        return
    widget.click()
    page.wait_for_timeout(300)
    option = page.get_by_role("option", name=label)
    if option.count():
        option.first.click()
    else:
        page.locator(
            f".o-dropdown-item:has-text('{label}'), .dropdown-item:has-text('{label}')"
        ).first.click()


def ensure_force_create(page) -> None:
    warning = page.locator(".o_field_widget[name='duplicate_warning'], .alert")
    body = page.locator("body").inner_text()
    if "duplicate" in body.lower() or "open ticket" in body.lower() or warning.count():
        checkbox = page.locator(".o_field_widget[name='force_create'] input")
        if checkbox.count() and not checkbox.first.is_checked():
            checkbox.first.check()
            page.wait_for_timeout(400)


def submit_intake(page) -> None:
    ensure_force_create(page)
    page.get_by_role("button", name="Submit Ticket").click()
    page.wait_for_timeout(2500)
    # ValidationError dialog -> dismiss, tick force, retry
    if page.locator(".o_error_dialog, .o_technical_modal, .modal-title").filter(
        has_text=re.compile(r"duplicate|Validation|Odoo", re.I)
    ).count():
        dismiss_error(page)
        ensure_force_create(page)
        page.get_by_role("button", name="Submit Ticket").click()
        page.wait_for_timeout(3500)
    elif page.locator(".o_field_widget[name='force_create']").count():
        ensure_force_create(page)
        if page.get_by_role("button", name="Submit Ticket").count():
            page.get_by_role("button", name="Submit Ticket").click()
            page.wait_for_timeout(3500)


def select_portal_option(page, select_name: str, contains: str) -> bool:
    select = page.locator(f'select[name="{select_name}"]')
    if not select.count():
        return False
    options = select.locator("option")
    for i in range(options.count()):
        text = (options.nth(i).inner_text() or "").strip()
        value = options.nth(i).get_attribute("value") or ""
        if value and contains.lower() in text.lower():
            select.select_option(value=value)
            return True
    return False


def main() -> int:
    checks: list[dict] = []
    subject = f"Sprint2 CCTV offline {int(time.time())}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=150)

        def new_session():
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.set_default_timeout(25000)
            return context, page

        page = None
        try:
            context, page = new_session()
            login(page, ADMIN_LOGIN, ADMIN_PASSWORD)
            goto_action(page, SITES_ACTION_ID)
            page.screenshot(path=str(OUT_DIR / "01_sites.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Westlands" in body or "GreenMart" in body or "Head Office" in body,
                    "admin_sites",
                    body[:240],
                )
            )
            goto_action(page, ASSETS_ACTION_ID)
            page.screenshot(path=str(OUT_DIR / "02_assets.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "CCTV" in body or "Cam-01" in body or "Printer" in body or "Switch" in body,
                    "admin_assets",
                    body[:240],
                )
            )
            context.close()

            context, page = new_session()
            login(page, CREATOR_LOGIN, CREATOR_PASSWORD)
            goto_action(page, INTAKE_ACTION_ID)
            page.screenshot(path=str(OUT_DIR / "03_intake.png"), full_page=True)
            fill_many2one(page, "partner_id", "GreenMart Retail Ltd")
            fill_many2one(page, "site_id", "GreenMart Westlands")
            fill_many2one(page, "asset_id", "Entrance CCTV")
            page.locator(".o_field_widget[name='name'] input").first.fill(subject)
            fill_many2one(page, "ticket_type_id", "Incident")
            fill_many2one(page, "category_id", "CCTV")
            select_selection(page, "impact", "One branch")
            select_selection(page, "urgency", "High")
            page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT_DIR / "04_intake_filled.png"), full_page=True)
            submit_intake(page)
            page.screenshot(path=str(OUT_DIR / "05_submitted.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    subject in body
                    or "Submitted" in body
                    or "My Submitted" in body
                    or page.locator(".o_data_row").count() > 0,
                    "intake_with_asset",
                    body[:240],
                )
            )

            goto_action(page, INTAKE_ACTION_ID)
            fill_many2one(page, "partner_id", "GreenMart Retail Ltd")
            fill_many2one(page, "site_id", "GreenMart Westlands")
            fill_many2one(page, "asset_id", "Entrance CCTV")
            page.locator(".o_field_widget[name='name'] input").first.fill(subject + " again")
            fill_many2one(page, "ticket_type_id", "Incident")
            select_selection(page, "impact", "One branch")
            select_selection(page, "urgency", "High")
            page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT_DIR / "06_duplicate_warning.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "duplicate" in body.lower()
                    or "open ticket" in body.lower()
                    or "Create anyway" in body
                    or page.locator(".o_field_widget[name='duplicate_ticket_ids']").count() > 0,
                    "duplicate_warning",
                    body[:240],
                )
            )
            context.close()

            context, page = new_session()
            login(page, PORTAL_LOGIN, PORTAL_PASSWORD)
            page.goto(f"{BASE}/my/tickets/new", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT_DIR / "07_portal.png"), full_page=True)
            if page.locator('input[name="name"]').count():
                page.fill('input[name="name"]', f"Portal CCTV check {int(time.time())}")
                page.fill('textarea[name="description"]', "Camera offline at Westlands")
                select_portal_option(page, "site_id", "Westlands")
                select_portal_option(page, "asset_id", "CCTV")
                if page.locator('select[name="impact"]').count():
                    page.select_option('select[name="impact"]', "one_branch")
                if page.locator('select[name="urgency"]').count():
                    page.select_option('select[name="urgency"]', "high")
                page.locator('button:has-text("Submit Ticket")').click()
                page.wait_for_timeout(3500)
                page.screenshot(path=str(OUT_DIR / "08_portal_done.png"), full_page=True)
                checks.append(
                    result(
                        "/my/tickets/" in page.url
                        and "/new" not in page.url
                        and "/create" not in page.url,
                        "portal_site_asset",
                        page.url,
                    )
                )
            else:
                checks.append(result(False, "portal_site_asset", "form missing"))
            context.close()

        except PlaywrightTimeoutError as exc:
            checks.append(result(False, "timeout", str(exc)[:400]))
            try:
                page.screenshot(path=str(OUT_DIR / "error_timeout.png"), full_page=True)
            except Exception:
                pass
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
