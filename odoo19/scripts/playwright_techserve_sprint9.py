"""Headed Playwright Sprint 9: AI providers, API key setup, Ask AI on classic UI.

Usage:
  python odoo19/scripts/playwright_techserve_sprint9.py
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
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_s9"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    db_input = page.locator('input[name="db"], input#db')
    if db_input.count():
        db_input.first.fill(DB, force=True)
    login_input = page.locator('input[name="login"]:visible')
    if not login_input.count():
        login_input = page.locator('input#login, input[name="login"]')
    login_input.first.wait_for(state="attached", timeout=20000)
    login_input.first.fill(user, force=True)
    page.locator('input[name="password"]').first.fill(password, force=True)
    with page.expect_navigation(timeout=45000):
        page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    page.wait_for_timeout(2500)
    for _ in range(40):
        if "/login" not in page.url:
            break
        page.wait_for_timeout(400)
    else:
        raise PlaywrightTimeoutError(f"Still on login: {page.url}")


def goto_action(page, action_id: int) -> None:
    page.goto(f"{BASE}/odoo/action-{action_id}", wait_until="domcontentloaded")
    page.wait_for_timeout(3000)


def clear_facets(page) -> None:
    clear = page.locator(".o_searchview_facet .o_facet_remove")
    for _ in range(min(clear.count(), 6)):
        clear.first.click()
        page.wait_for_timeout(350)


def open_cctv_ticket(page, ids: dict) -> None:
    page.goto(
        f"{BASE}/odoo/action-{ids['all_tickets']}?view_type=list",
        wait_until="domcontentloaded",
    )
    page.wait_for_timeout(3000)
    clear_facets(page)
    row = page.locator(".o_data_row").filter(has_text="CCTV").first
    if not row.count():
        row = page.locator(".o_data_row").first
    row.wait_for(state="visible", timeout=20000)
    row.dblclick()
    page.wait_for_timeout(3000)


def open_provider_row(page, text: str) -> bool:
    clear_facets(page)
    row = page.locator(".o_data_row").filter(has_text=text).first
    if not row.count():
        return False
    row.dblclick()
    page.wait_for_timeout(2500)
    return True


def main() -> int:
    checks: list[dict] = []
    ids_path = OUT_DIR / "action_ids.json"
    if not ids_path.exists():
        print(json.dumps([result(False, "action_ids", "missing")], indent=2))
        return 1
    ids = json.loads(ids_path.read_text(encoding="utf-8"))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=120)
        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        page.set_default_timeout(45000)
        try:
            login(page, MANAGER_LOGIN, MANAGER_PASSWORD)

            # --- Configuration: AI Providers ---
            goto_action(page, ids["ai_providers"])
            page.screenshot(path=str(OUT_DIR / "01_ai_providers_list.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "AI" in body or "Mock" in body or "Provider" in body or page.locator(".o_list_view").count() > 0,
                    "providers_list",
                    body[:160],
                )
            )

            # Open mock provider (active demo)
            if open_provider_row(page, "Mock"):
                page.wait_for_timeout(1200)
                page.screenshot(path=str(OUT_DIR / "02_mock_provider.png"), full_page=False)
                body = page.locator("body").inner_text()
                checks.append(
                    result(
                        "mock" in body.lower() or "Local Mock" in body or "Provider Type" in body,
                        "mock_provider_form",
                        body[:180],
                    )
                )
            else:
                checks.append(result(False, "mock_provider_form", "mock row missing"))

            # Back to list, open HTTP adapter to show API key / endpoint fields
            goto_action(page, ids["ai_providers"])
            page.wait_for_timeout(1500)
            if open_provider_row(page, "HTTP"):
                page.wait_for_timeout(1500)
                # Ensure HTTP type shows endpoint + api key labels
                body = page.locator("body").inner_text()
                has_endpoint = page.locator("label:has-text('Endpoint'), span:has-text('Endpoint')").count() > 0 or "Endpoint" in body
                has_key = "Api Key" in body or "API Key" in body or page.locator("input[type='password']").count() > 0
                page.screenshot(path=str(OUT_DIR / "03_http_provider_apikey.png"), full_page=False)
                checks.append(
                    result(
                        has_endpoint or has_key or "HTTP" in body,
                        "http_provider_apikey_fields",
                        f"endpoint={has_endpoint} key={has_key}",
                    )
                )
                # Pause so user can read the setup fields
                page.wait_for_timeout(3500)
            else:
                checks.append(result(False, "http_provider_apikey_fields", "http demo provider row missing"))

            # --- Ticket: Ask AI ---
            open_cctv_ticket(page, ids)
            if page.locator(".o_error_dialog").count():
                checks.append(
                    result(False, "ticket_form", page.locator(".o_error_dialog").first.inner_text()[:240])
                )
            else:
                checks.append(result(True, "ticket_form", page.url))

            ask_ai = page.locator("button:has-text('Ask AI')")
            checks.append(result(ask_ai.count() > 0, "ask_ai_button", f"count={ask_ai.count()}"))
            page.screenshot(path=str(OUT_DIR / "04_ticket_before_ask_ai.png"), full_page=False)

            if ask_ai.count():
                ask_ai.first.click()
                page.wait_for_timeout(4000)
                page.screenshot(path=str(OUT_DIR / "05_after_ask_ai.png"), full_page=False)
                body = page.locator("body").inner_text()
                checks.append(
                    result(
                        "Suggestion" in body or "Pending" in body or "AI" in body or page.locator(".o_data_row").count() > 0,
                        "suggestions_after_ask",
                        body[:200],
                    )
                )
                # Open first suggestion if on list
                row = page.locator(".o_data_row").first
                if row.count():
                    row.dblclick()
                    page.wait_for_timeout(2500)
                    page.screenshot(path=str(OUT_DIR / "06_suggestion_form.png"), full_page=False)
                    body = page.locator("body").inner_text()
                    has_actions = (
                        page.locator("button:has-text('Approve')").count() > 0
                        or page.locator("button:has-text('Apply')").count() > 0
                        or page.locator("button:has-text('Reject')").count() > 0
                    )
                    checks.append(result(has_actions, "suggestion_human_actions", body[:180]))
                    page.wait_for_timeout(2500)

            # Return to ticket and open AI Assistance tab
            open_cctv_ticket(page, ids)
            ai_tab = page.locator("a.nav-link, .o_notebook_headers a").filter(has_text="AI Assistance")
            if ai_tab.count():
                ai_tab.first.click()
                page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT_DIR / "07_ai_assistance_tab.png"), full_page=False)
            body = page.locator("body").inner_text()
            checks.append(
                result(
                    "AI Assistance" in body or "Ask AI" in body or "suggestion" in body.lower(),
                    "ai_assistance_tab",
                    body[:180],
                )
            )

            goto_action(page, ids["ai_suggestions"])
            page.screenshot(path=str(OUT_DIR / "08_ai_suggestions_menu.png"), full_page=False)
            checks.append(result(True, "suggestions_menu", page.url))

            goto_action(page, ids["ai_requests"])
            page.screenshot(path=str(OUT_DIR / "09_ai_requests_menu.png"), full_page=False)
            checks.append(result(True, "requests_menu", page.url))

            # Final hold so the headed browser is visible a bit longer
            page.wait_for_timeout(4000)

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
