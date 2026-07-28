"""Headed Playwright: Overview (Owl) + Analytics (vendor) coexistence.

Usage:
  python odoo19/scripts/playwright_techserve_overview_analytics.py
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
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_overview_analytics"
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
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    page.wait_for_timeout(3000)
    for _ in range(40):
        if "/login" not in page.url:
            break
        page.wait_for_timeout(400)
    else:
        raise PlaywrightTimeoutError(f"Still on login: {page.url}")


def main() -> int:
    checks: list[dict] = []
    ids_path = OUT_DIR / "action_ids.json"
    if not ids_path.exists():
        print(json.dumps([result(False, "action_ids", "missing")], indent=2))
        return 1
    ids = json.loads(ids_path.read_text(encoding="utf-8"))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=140)
        context = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = context.new_page()
        page.set_default_timeout(90000)
        try:
            login(page, MANAGER_LOGIN, MANAGER_PASSWORD)

            # --- Overview (Owl) ---
            page.goto(f"{BASE}/odoo/action-{ids['overview']}", wait_until="domcontentloaded", timeout=120000)
            page.wait_for_timeout(5000)
            # Assets can take a long time on first load after upgrade
            overview = page.locator(".o_helpdesk_overview")
            for _ in range(60):
                if overview.count() and overview.first.is_visible():
                    break
                page.wait_for_timeout(1000)
            overview.wait_for(state="visible", timeout=120000)
            page.screenshot(path=str(OUT_DIR / "01_overview.png"), full_page=False)
            checks.append(result(overview.count() > 0, "overview_loaded", page.url))

            kpis = page.locator(".o_helpdesk_kpi_card")
            checks.append(result(kpis.count() >= 5, "overview_kpis", f"count={kpis.count()}"))

            nav = page.locator(".o_main_navbar").inner_text() if page.locator(".o_main_navbar").count() else ""
            checks.append(
                result(
                    "Overview" in nav and "Analytics" in nav,
                    "menus_both_visible",
                    nav[:220],
                )
            )

            open_kpi = page.locator('.o_helpdesk_kpi_card[data-kpi="open"]')
            if open_kpi.count():
                open_kpi.click()
                page.wait_for_timeout(3500)
                page.screenshot(path=str(OUT_DIR / "02_overview_open_drilldown.png"), full_page=False)
                checks.append(
                    result(
                        page.locator(".o_list_view, .o_kanban_view").count() > 0,
                        "overview_drilldown",
                        page.url,
                    )
                )

            # --- Analytics (vendor) ---
            page.goto(f"{BASE}/odoo/action-{ids['analytics']}", wait_until="domcontentloaded")
            page.wait_for_timeout(4500)
            page.screenshot(path=str(OUT_DIR / "03_analytics.png"), full_page=False)
            body = page.locator("body").inner_text()
            owl_on_analytics = page.locator(".o_helpdesk_overview").count()
            checks.append(result(owl_on_analytics == 0, "analytics_not_owl", f"owl={owl_on_analytics}"))
            checks.append(
                result(
                    page.locator(".o_error_dialog").count() == 0,
                    "analytics_no_error",
                    page.locator(".o_error_dialog").first.inner_text()[:200]
                    if page.locator(".o_error_dialog").count()
                    else "",
                )
            )
            checks.append(
                result(
                    any(
                        token in body
                        for token in (
                            "Analytics",
                            "Dashboard",
                            "KPI",
                            "My Tickets",
                            "Unassigned",
                            "SLA",
                            "Monitor",
                        )
                    )
                    or page.locator(".o_form_view, canvas, #kpi-cards").count() > 0,
                    "analytics_content",
                    body[:220],
                )
            )

            page.wait_for_timeout(3500)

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
