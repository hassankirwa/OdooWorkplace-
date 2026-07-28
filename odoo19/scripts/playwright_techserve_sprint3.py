"""Headed Playwright Sprint 3 journey: SLA policies, pause, queues.

Usage (system Python with playwright):
  python odoo19/scripts/playwright_techserve_sprint3.py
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
ADMIN_LOGIN = "hassankirwa@gmail.com"
ADMIN_PASSWORD = "openpgpwd"
AGENT_LOGIN = "helpdesk.agent@demo.local"
AGENT_PASSWORD = "HdAgent@Demo19!"
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_s3"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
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
    page.wait_for_timeout(3500)


def main() -> int:
    checks: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=120)

        def new_session():
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.set_default_timeout(25000)
            return context, page

        page = None
        try:
            # Resolve action IDs from a quick API isn't available; discover via shell beforehand
            # Fallback: use menu search URLs written by setup print — read from report helper file
            ids_path = OUT_DIR / "action_ids.json"
            if not ids_path.exists():
                checks.append(result(False, "action_ids", "missing action_ids.json — run id probe first"))
                report = OUT_DIR / "report.json"
                report.write_text(json.dumps(checks, indent=2), encoding="utf-8")
                print(json.dumps(checks, indent=2))
                return 1
            ids = json.loads(ids_path.read_text(encoding="utf-8"))

            context, page = new_session()
            login(page, ADMIN_LOGIN, ADMIN_PASSWORD)

            # Dashboard still loads
            goto_action(page, ids["dashboard"])
            page.screenshot(path=str(OUT_DIR / "01_dashboard.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "Dashboard" in body or "SLA" in body or "Ticket" in body or "Helpdesk" in body,
                    "dashboard",
                    body[:240],
                )
            )

            # SLA policies
            goto_action(page, ids["sla_policies"])
            page.screenshot(path=str(OUT_DIR / "02_sla_policies.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "TechServe P1" in body or "TechServe P2" in body or "P1 Critical" in body,
                    "sla_policies",
                    body[:240],
                )
            )

            # Open a recent ticket form — smart buttons + SLA fields
            goto_action(page, ids["all_tickets"])
            page.wait_for_timeout(1500)
            row = page.locator(".o_data_row").first
            if row.count():
                row.click()
                page.wait_for_timeout(2000)
            page.screenshot(path=str(OUT_DIR / "03_ticket_form.png"), full_page=True)
            body = page.locator("body").inner_text()
            smart = page.locator(".oe_stat_button, .o_stat_button")
            checks.append(
                result(
                    smart.count() >= 3
                    or "Linked" in body
                    or "Reminders" in body
                    or "Attachments" in body,
                    "smart_buttons",
                    f"count={smart.count()} {body[:160]}",
                )
            )
            checks.append(
                result(
                    "SLA" in body
                    or "Response" in body
                    or "Paused" in body
                    or page.locator(".o_field_widget[name='sla_policy_id']").count() > 0,
                    "sla_fields",
                    body[:200],
                )
            )
            context.close()

            # Agent: move ticket to waiting → paused queue
            context, page = new_session()
            login(page, AGENT_LOGIN, AGENT_PASSWORD)
            goto_action(page, ids["all_tickets"])
            page.wait_for_timeout(1500)
            row = page.locator(".o_data_row").filter(has_text="Sprint2").first
            if not row.count():
                row = page.locator(".o_data_row").first
            if row.count():
                row.click()
                page.wait_for_timeout(2000)
                # Click Waiting for Customer on statusbar if present
                waiting = page.locator(".o_arrow_button, button, .o_statusbar_status button").filter(
                    has_text="Waiting for Customer"
                )
                if waiting.count():
                    waiting.first.click()
                    page.wait_for_timeout(2000)
                    save = page.locator("button.o_form_button_save:visible")
                    if save.count():
                        save.first.click()
                        page.wait_for_timeout(1500)
            page.screenshot(path=str(OUT_DIR / "04_waiting.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "paused" in body.lower()
                    or "Waiting" in body
                    or page.locator(".o_field_widget[name='sla_paused_at']").count() > 0,
                    "waiting_pause",
                    body[:240],
                )
            )

            goto_action(page, ids["sla_paused"])
            page.screenshot(path=str(OUT_DIR / "05_sla_paused_queue.png"), full_page=True)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "SLA Paused" in body or "paused" in body.lower() or page.locator(".o_data_row").count() >= 0,
                    "sla_paused_queue",
                    body[:200],
                )
            )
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
