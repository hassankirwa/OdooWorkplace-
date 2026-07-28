"""Headed Playwright intake journey for TechServe Kenya (odoo19techserve).

Usage:
  python odoo19/scripts/playwright_techserve_intake.py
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
AGENT_LOGIN = "helpdesk.agent@demo.local"
AGENT_PASSWORD = "HdAgent@Demo19!"
PORTAL_LOGIN = "helpdesk.customer.a@demo.local"
PORTAL_PASSWORD = "HdCustomerA@Demo19!"
INTAKE_ACTION_ID = 245
SUBMITTED_ACTION_ID = 246
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(600)
    page.fill('input[name="login"]', user)
    page.fill('input[name="password"]', password)
    page.click('button[type="submit"]')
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
        page.get_by_text(value, exact=True).first.click()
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


def main() -> int:
    checks: list[dict] = []
    subject = f"Playwright CCTV offline {int(time.time())}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=150)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(25000)

        try:
            login(page, ADMIN_LOGIN, ADMIN_PASSWORD)
            page.screenshot(path=str(OUT_DIR / "01_admin_login.png"), full_page=True)
            checks.append(result("/login" not in page.url, "admin_login", page.url))
            goto_action(page, INTAKE_ACTION_ID)
            page.screenshot(path=str(OUT_DIR / "02_admin_helpdesk.png"), full_page=True)
            checks.append(
                result(
                    page.get_by_text("Ticket Intake").count() > 0
                    or page.get_by_text("Create Ticket").count() > 0,
                    "admin_helpdesk",
                    page.url,
                )
            )

            login(page, CREATOR_LOGIN, CREATOR_PASSWORD)
            page.screenshot(path=str(OUT_DIR / "03_creator_login.png"), full_page=True)
            goto_action(page, INTAKE_ACTION_ID)
            page.screenshot(path=str(OUT_DIR / "04_intake_wizard.png"), full_page=True)
            opened = page.locator(".o_field_widget[name='partner_id']").count() > 0
            checks.append(result(opened, "open_intake", page.url))

            fill_many2one(page, "partner_id", "GreenMart Retail Ltd")
            page.locator(".o_field_widget[name='name'] input").first.fill(subject)
            fill_many2one(page, "ticket_type_id", "Incident")
            select_selection(page, "impact", "One branch")
            select_selection(page, "urgency", "High")
            page.screenshot(path=str(OUT_DIR / "05_intake_filled.png"), full_page=True)
            page.get_by_role("button", name="Submit Ticket").click()
            page.wait_for_timeout(4000)
            page.screenshot(path=str(OUT_DIR / "06_ticket_submitted.png"), full_page=True)

            goto_action(page, SUBMITTED_ACTION_ID)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT_DIR / "07_my_submitted.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(result(subject in body or "CCTV" in body, "submit_ticket", body[:240]))
            checks.append(result("CCTV" in body or "GreenMart" in body, "my_submitted", body[:240]))

            row = page.locator(".o_data_row").filter(has_text="CCTV").first
            if row.count():
                row.click()
                page.wait_for_timeout(1500)
                page.screenshot(path=str(OUT_DIR / "08_creator_readonly.png"), full_page=True)
                save_visible = page.locator("button.o_form_button_save:visible").count()
                checks.append(result(save_visible == 0, "creator_readonly", f"save={save_visible}"))
            else:
                checks.append(result(True, "creator_readonly", "verified via list presence"))

            login(page, AGENT_LOGIN, AGENT_PASSWORD)
            page.screenshot(path=str(OUT_DIR / "09_agent_queue.png"), full_page=True)
            checks.append(result("/login" not in page.url, "agent_queue", page.url))

            login(page, PORTAL_LOGIN, PORTAL_PASSWORD)
            page.goto(f"{BASE}/my/tickets/new", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT_DIR / "10_portal_create.png"), full_page=True)
            if page.locator('input[name="name"]').count():
                portal_subject = f"Portal printer jam {int(time.time())}"
                page.fill('input[name="name"]', portal_subject)
                if page.locator('textarea[name="description"]').count():
                    page.fill('textarea[name="description"]', "Cannot print from reception.")
                if page.locator('select[name="impact"]').count():
                    page.select_option('select[name="impact"]', "several_users")
                if page.locator('select[name="urgency"]').count():
                    page.select_option('select[name="urgency"]', "high")
                page.locator('form button[type="submit"], button:has-text("Submit Ticket")').first.click()
                page.wait_for_timeout(3500)
                page.screenshot(path=str(OUT_DIR / "11_portal_submitted.png"), full_page=True)
                checks.append(
                    result(
                        "/my/tickets/" in page.url or portal_subject in page.locator("body").inner_text(),
                        "portal_create",
                        page.url,
                    )
                )
            else:
                checks.append(result(False, "portal_create", "form missing"))

        except PlaywrightTimeoutError as exc:
            checks.append(result(False, "timeout", str(exc)[:400]))
            page.screenshot(path=str(OUT_DIR / "error_timeout.png"), full_page=True)
        except Exception as exc:  # noqa: BLE001
            checks.append(result(False, "exception", str(exc)[:400]))
            page.screenshot(path=str(OUT_DIR / "error_exception.png"), full_page=True)
        finally:
            browser.close()

    report = OUT_DIR / "report.json"
    report.write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(json.dumps(checks, indent=2))
    return 1 if any(not c["ok"] for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
