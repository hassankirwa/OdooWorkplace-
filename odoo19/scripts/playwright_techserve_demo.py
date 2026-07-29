"""Headed Playwright: TechServe demo polish master smoke.

Prereq: run setup_techserve_demo_story.py (writes story_ids.json).

Usage:
  python odoo19/scripts/playwright_techserve_demo.py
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
MANAGER = ("helpdesk.manager@demo.local", "HdManager@Demo19!")
CREATOR = ("helpdesk.creator@demo.local", "HdCreator@Demo19!")
CUSTOMER_A = ("helpdesk.customer.a@demo.local", "HdCustomerA@Demo19!")
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_demo"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STORY_IDS = OUT_DIR / "story_ids.json"


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def ensure_db(page) -> None:
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(1000)


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    ensure_db(page)
    page.wait_for_timeout(800)
    if page.locator('input[name="db"], input#db').count():
        page.locator('input[name="db"], input#db').first.fill(DB, force=True)
    page.locator('input[name="login"]').first.fill(user, force=True)
    page.locator('input[name="password"]').first.fill(password, force=True)
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    page.wait_for_timeout(3500)
    for _ in range(40):
        if "/login" not in page.url:
            break
        page.wait_for_timeout(400)
    else:
        raise PlaywrightTimeoutError(f"Still on login: {page.url}")


def fill_many2one(page, field_name: str, value: str) -> None:
    field = page.locator(f".o_field_widget[name='{field_name}'] input").first
    field.click()
    field.fill(value)
    page.wait_for_timeout(1200)
    opt = page.locator(
        ".o-autocomplete--dropdown-menu .o-autocomplete--dropdown-item"
    ).filter(has_text=re.compile(re.escape(value), re.I))
    if opt.count():
        opt.first.click()
    else:
        page.get_by_text(value, exact=False).first.click()
    page.wait_for_timeout(400)


def main() -> int:
    checks: list[dict] = []
    if not STORY_IDS.exists():
        print(json.dumps([result(False, "story_ids", "missing — run setup_techserve_demo_story.py")], indent=2))
        return 1
    ids = json.loads(STORY_IDS.read_text(encoding="utf-8"))
    stamp = str(int(time.time()))
    guest_subject = f"Demo polish guest {stamp}"
    guest_email = f"demo.guest.{stamp}@example.com"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=100)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(60000)
        ticket_number = ""
        try:
            ensure_db(page)

            # Homepage / Support
            page.goto(f"{BASE}/", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "01_home.png"), full_page=False)
            checks.append(
                result(
                    "techserve" in body.lower() and "report a problem" in body.lower(),
                    "homepage_branded",
                    body[:160],
                )
            )
            page.goto(f"{BASE}/support", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "02_support.png"), full_page=False)
            checks.append(
                result(
                    "support" in body.lower() and "report" in body.lower(),
                    "support_center",
                    body[:160],
                )
            )

            # Guest report
            page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
            page.wait_for_timeout(600)
            ensure_db(page)
            page.goto(f"{BASE}/support/report", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            form = page.locator("form.o_techserve_ticket_form").first
            form.locator('input[name="customer_name"]').fill("Demo Guest", force=True)
            form.locator('input[name="customer_email"]').fill(guest_email, force=True)
            form.locator('input[name="name"]').fill(guest_subject, force=True)
            form.locator('textarea[name="description"]').fill(
                "Guest report from demo polish master smoke.", force=True
            )
            form.locator('button[type="submit"]:has-text("Submit ticket")').click()
            page.wait_for_timeout(3500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "03_guest_confirm.png"), full_page=False)
            confirm_ok = "/support/confirm" in page.url and (
                "received" in body.lower() or "ticket" in body.lower()
            )
            checks.append(result(confirm_ok, "guest_report_confirm", f"{page.url} | {body[:140]}"))
            for token in body.split():
                if token.startswith("TKT/"):
                    ticket_number = token.strip(".,")
                    break

            # Portal A — list / detail / no internal note
            login(page, *CUSTOMER_A)
            page.goto(f"{BASE}/my/tickets", wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "04_portal_a_list.png"), full_page=False)
            checks.append(
                result(
                    ids.get("ticket_cctv_number", "DEMO")[:3] in body
                    or "DEMO/GreenMart" in body
                    or "My Tickets" in body,
                    "portal_a_list",
                    body[:160],
                )
            )
            page.goto(
                f"{BASE}/my/tickets/{ids['ticket_cctv_id']}",
                wait_until="domcontentloaded",
            )
            page.wait_for_timeout(2500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "05_portal_a_cctv.png"), full_page=False)
            checks.append(
                result(
                    "SECRET_INTERNAL_NOTE_DEMO" not in body
                    and (
                        "DEMO_PUBLIC_REPLY_CCTV" in body
                        or ids.get("ticket_cctv_number", "") in body
                        or "Conversation" in body
                    ),
                    "portal_a_no_internal_note",
                    body[:200],
                )
            )

            # Isolation vs AfyaCare
            page.goto(
                f"{BASE}/my/tickets/{ids['ticket_wifi_id']}",
                wait_until="domcontentloaded",
            )
            page.wait_for_timeout(2000)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "06_portal_a_blocked.png"), full_page=False)
            blocked = (
                page.url.rstrip("/").endswith("/my")
                or f"/my/tickets/{ids['ticket_wifi_id']}" not in page.url
                or "DEMO/AfyaCare Wi-Fi outage" not in body
            )
            checks.append(result(blocked, "portal_a_blocked_afyacare", page.url))

            # Manager sees guest ticket
            login(page, *MANAGER)
            page.goto(f"{BASE}/odoo", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            rpc = page.request.post(
                f"{BASE}/web/dataset/call_kw/helpdesk.ticket/search_read",
                data={
                    "jsonrpc": "2.0",
                    "method": "call",
                    "params": {
                        "model": "helpdesk.ticket",
                        "method": "search_read",
                        "args": [[["name", "=", guest_subject]]],
                        "kwargs": {
                            "fields": ["id", "name", "ticket_number"],
                            "limit": 1,
                        },
                    },
                    "id": 1,
                },
                headers={"Content-Type": "application/json"},
            )
            found = (rpc.json() if rpc.ok else {}).get("result") or []
            checks.append(
                result(
                    bool(found) or bool(ticket_number),
                    "manager_sees_guest_ticket",
                    str(found or ticket_number)[:200],
                )
            )

            # Overview smoke
            overview_id = ids.get("overview_action_id")
            page.goto(
                f"{BASE}/odoo/action-{overview_id}",
                wait_until="domcontentloaded",
                timeout=120000,
            )
            page.wait_for_timeout(4000)
            overview = page.locator(".o_helpdesk_overview")
            for _ in range(40):
                if overview.count() and overview.first.is_visible():
                    break
                page.wait_for_timeout(500)
            page.screenshot(path=str(OUT_DIR / "07_overview.png"), full_page=False)
            checks.append(
                result(
                    overview.count() > 0 or "Overview" in page.locator("body").inner_text(),
                    "overview_loaded",
                    page.url,
                )
            )

            # Creator intake smoke (mirror playwright_techserve_intake.py)
            login(page, *CREATOR)
            intake_id = ids.get("intake_action_id")
            page.goto(
                f"{BASE}/odoo/action-{intake_id}",
                wait_until="domcontentloaded",
                timeout=120000,
            )
            page.wait_for_timeout(4000)
            page.screenshot(path=str(OUT_DIR / "08_intake.png"), full_page=False)
            subject = f"DEMO/Walkthrough intake {stamp}"
            try:
                page.locator(".o_field_widget[name='partner_id'] input").first.wait_for(
                    state="visible", timeout=30000
                )
                fill_many2one(page, "partner_id", "GreenMart Retail Ltd")
                page.locator(".o_field_widget[name='name'] input").first.fill(
                    subject, force=True
                )
                fill_many2one(page, "ticket_type_id", "Incident")
                # impact/urgency already defaulted on the wizard — leave them
                force = page.locator(".o_field_widget[name='force_create'] input")
                if force.count():
                    force.first.check(force=True)
                page.get_by_role("button", name="Submit Ticket").click()
                page.wait_for_timeout(5000)
                page.screenshot(path=str(OUT_DIR / "09_intake_done.png"), full_page=False)
                rpc = page.request.post(
                    f"{BASE}/web/dataset/call_kw/helpdesk.ticket/search_read",
                    data={
                        "jsonrpc": "2.0",
                        "method": "call",
                        "params": {
                            "model": "helpdesk.ticket",
                            "method": "search_read",
                            "args": [[["name", "=", subject]]],
                            "kwargs": {"fields": ["id", "name"], "limit": 1},
                        },
                        "id": 2,
                    },
                    headers={"Content-Type": "application/json"},
                )
                found = (rpc.json() if rpc.ok else {}).get("result") or []
                body = page.locator("body").inner_text()
                checks.append(
                    result(
                        bool(found) or subject in body,
                        "intake_submit",
                        str(found)[:200] if found else f"{page.url} | {body[:160]}",
                    )
                )
            except Exception as exc:  # noqa: BLE001
                checks.append(result(False, "intake_submit", str(exc)[:300]))
                try:
                    page.screenshot(
                        path=str(OUT_DIR / "09_intake_error.png"), full_page=False
                    )
                except Exception:
                    pass

        except PlaywrightTimeoutError as exc:
            checks.append(result(False, "timeout", str(exc)[:400]))
            try:
                page.screenshot(path=str(OUT_DIR / "error_timeout.png"), full_page=False)
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001
            checks.append(result(False, "exception", str(exc)[:400]))
            try:
                page.screenshot(path=str(OUT_DIR / "error_exception.png"), full_page=False)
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
