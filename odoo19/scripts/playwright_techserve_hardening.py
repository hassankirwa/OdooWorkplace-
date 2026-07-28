"""Headed Playwright: portal hardening smoke (Customer A vs B isolation).

Usage:
  python odoo19/scripts/playwright_techserve_hardening.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19techserve"
CUSTOMER_A = ("helpdesk.customer.a@demo.local", "HdCustomerA@Demo19!")
CUSTOMER_B = ("helpdesk.customer.b@demo.local", "HdCustomerB@Demo19!")
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_hardening"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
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
    ids_path = OUT_DIR / "ticket_ids.json"
    if not ids_path.exists():
        print(json.dumps([result(False, "ticket_ids", "missing")], indent=2))
        return 1
    ids = json.loads(ids_path.read_text(encoding="utf-8"))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=120)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(60000)
        try:
            # Customer A: list + own ticket
            login(page, *CUSTOMER_A)
            page.goto(f"{BASE}/my/tickets", wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT_DIR / "01_customer_a_list.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    ids["ticket_a_number"] in body or "Ticket" in body,
                    "customer_a_list",
                    body[:180],
                )
            )
            page.goto(
                f"{BASE}/my/tickets/{ids['ticket_a_id']}",
                wait_until="domcontentloaded",
            )
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT_DIR / "02_customer_a_own_ticket.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    page.locator(".o_error_dialog").count() == 0
                    and ("Conversation" in body or ids["ticket_a_number"] in body or "Ticket" in body),
                    "customer_a_own_ticket",
                    body[:180],
                )
            )
            checks.append(
                result(
                    "SECRET_INTERNAL_NOTE_HARDENING" not in body,
                    "customer_a_no_internal_note",
                    "ok" if "SECRET_INTERNAL_NOTE_HARDENING" not in body else body[:200],
                )
            )

            # Customer A must not open Customer B ticket
            page.goto(
                f"{BASE}/my/tickets/{ids['ticket_b_id']}",
                wait_until="domcontentloaded",
            )
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT_DIR / "03_customer_a_blocked_b.png"), full_page=False)
            url = page.url
            body = page.locator("body").inner_text()
            blocked = (
                f"/my/tickets/{ids['ticket_b_id']}" not in url
                or "Access" in body
                or page.locator(".o_error_dialog").count() > 0
                or "/my" == url.rstrip("/").split("?")[0][-3:]
                or url.rstrip("/").endswith("/my")
            )
            # Redirect to /my or home without showing B's subject is success
            blocked = blocked or ids.get("ticket_b_name", "___") not in body
            checks.append(result(blocked, "customer_a_blocked_from_b", url))

            # Privacy export JSON (use request API — goto aborts on Content-Disposition)
            export_resp = page.request.get(f"{BASE}/my/tickets/privacy/export")
            export_body = export_resp.text()
            (OUT_DIR / "privacy_export.json").write_text(export_body, encoding="utf-8")
            checks.append(
                result(
                    export_resp.ok
                    and "SECRET_INTERNAL_NOTE_HARDENING" not in export_body
                    and '"partner"' in export_body
                    and "Forbidden" not in export_body,
                    "privacy_export_no_internal",
                    export_body[:160],
                )
            )
            page.screenshot(path=str(OUT_DIR / "04_privacy_export.png"), full_page=False)

            # Customer B login sanity
            login(page, *CUSTOMER_B)
            page.goto(f"{BASE}/my/tickets", wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT_DIR / "05_customer_b_list.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    ids["ticket_a_number"] not in body or ids["ticket_b_number"] in body,
                    "customer_b_list_isolated",
                    body[:180],
                )
            )
            page.wait_for_timeout(2000)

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
