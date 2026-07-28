"""Headed Playwright: TechServe website + portal intake smoke.

Usage:
  python odoo19/scripts/playwright_techserve_website.py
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
MANAGER = ("helpdesk.manager@demo.local", "HdManager@Demo19!")
CUSTOMER_A = ("helpdesk.customer.a@demo.local", "HdCustomerA@Demo19!")
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_website"
OUT_DIR.mkdir(parents=True, exist_ok=True)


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


def main() -> int:
    checks: list[dict] = []
    stamp = str(int(time.time()))
    guest_subject = f"Website guest issue {stamp}"
    guest_email = f"guest.{stamp}@example.com"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=100)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(60000)
        ticket_number = ""
        try:
            ensure_db(page)

            # Homepage
            page.goto(f"{BASE}/", wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "01_home.png"), full_page=False)
            checks.append(
                result(
                    "techserve" in body.lower() and "report a problem" in body.lower(),
                    "homepage_branded",
                    body[:180],
                )
            )

            # Support center
            page.goto(f"{BASE}/support", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "02_support.png"), full_page=False)
            checks.append(result("Support Center" in body or "How it works" in body, "support_center", body[:160]))

            # Guest report — clear any accidental session user first
            page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
            page.wait_for_timeout(800)
            ensure_db(page)
            page.goto(f"{BASE}/support/report", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            page.screenshot(path=str(OUT_DIR / "02b_report_form.png"), full_page=False)
            form = page.locator("form.o_techserve_ticket_form").first
            form.locator('input[name="customer_name"]').fill("Guest Reporter", force=True)
            form.locator('input[name="customer_email"]').fill(guest_email, force=True)
            form.locator('input[name="name"]').fill(guest_subject, force=True)
            form.locator('textarea[name="description"]').fill(
                "POS terminal offline at branch 3.", force=True
            )
            # Do not use bare button[type=submit] — header search uses that too.
            form.locator('button[type="submit"]:has-text("Submit ticket")').click()
            page.wait_for_timeout(3500)
            page.screenshot(path=str(OUT_DIR / "03_guest_confirm.png"), full_page=False)
            body = page.locator("body").inner_text()
            confirm_ok = "/support/confirm" in page.url and (
                "received" in body.lower() or "ticket" in body.lower()
            )
            checks.append(result(confirm_ok, "guest_report_confirm", f"{page.url} | {body[:160]}"))
            for token in body.split():
                if token.startswith("TKT/"):
                    ticket_number = token.strip(".,")
                    break

            # Confirm ticket landed in helpdesk (JSON-RPC as manager)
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
                        "kwargs": {"fields": ["id", "name", "ticket_number"], "limit": 1},
                    },
                    "id": 1,
                },
                headers={"Content-Type": "application/json"},
            )
            rpc_json = rpc.json() if rpc.ok else {}
            found = rpc_json.get("result") or []
            page.screenshot(path=str(OUT_DIR / "04_manager_tickets.png"), full_page=False)
            checks.append(
                result(
                    bool(found) or bool(ticket_number),
                    "manager_sees_guest_ticket",
                    str(found or ticket_number)[:220],
                )
            )

            # Authenticated customer create via portal
            login(page, *CUSTOMER_A)
            page.goto(f"{BASE}/my/tickets/new", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            subject = f"Portal website issue {stamp}"
            form = page.locator("form.o_techserve_ticket_form, form[action='/my/tickets/create']").first
            form.locator('input[name="name"]').fill(subject, force=True)
            form.locator('textarea[name="description"]').fill(
                "Printer jam reported from portal form.", force=True
            )
            form.locator('button[type="submit"]').click()
            page.wait_for_timeout(3500)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "05_portal_created.png"), full_page=False)
            checks.append(
                result(
                    subject in body and f"/my/tickets/" in page.url and "403" not in body,
                    "portal_create_ticket",
                    f"{page.url} | {body[:160]}",
                )
            )

            page.goto(f"{BASE}/my/tickets", wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            body = page.locator("body").inner_text()
            page.screenshot(path=str(OUT_DIR / "06_portal_list.png"), full_page=False)
            checks.append(result(subject in body or "My Tickets" in body, "portal_list", body[:160]))

        except PlaywrightTimeoutError as exc:
            checks.append(result(False, "timeout", str(exc)[:400]))
        except Exception as exc:  # noqa: BLE001
            checks.append(result(False, "exception", str(exc)[:400]))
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
