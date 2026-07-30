"""Headed Playwright: MuK Apps switcher + role-filtered apps for TechServe users.

Usage:
  python odoo19/scripts/playwright_techserve_apps_home_roles.py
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
APPS_HOME_ACTION_ID = 725
OUT = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_apps_home"
OUT.mkdir(parents=True, exist_ok=True)

USERS = [
    ("creator", "helpdesk.creator@demo.local", "HdCreator@Demo19!"),
    ("user", "helpdesk.user@demo.local", "HdUser@Demo19!"),
    ("agent", "helpdesk.agent@demo.local", "HdAgent@Demo19!"),
    ("teamlead", "helpdesk.teamlead@demo.local", "HdTeamLead@Demo19!"),
    ("manager", "helpdesk.manager@demo.local", "HdManager@Demo19!"),
    ("billing", "helpdesk.billing@demo.local", "HdBilling@Demo19!"),
    ("admin", "helpdesk.admin@demo.local", "HdAdmin@Demo19!"),
]

EXPECTED = {
    "creator": {"Discuss", "Helpdesk"},
    "user": {"Discuss", "Helpdesk", "Project", "Timesheets"},
    "agent": {"Discuss", "Helpdesk", "Project", "Timesheets"},
    "teamlead": {"Discuss", "Helpdesk", "Invoicing", "Project", "Timesheets"},
    "manager": {
        "Discuss",
        "Sales",
        "Dashboards",
        "Helpdesk",
        "Invoicing",
        "Project",
        "Timesheets",
    },
    "billing": {
        "Discuss",
        "Sales",
        "Helpdesk",
        "Invoicing",
        "Project",
        "Timesheets",
    },
    "admin": {
        "Discuss",
        "Dashboards",
        "Helpdesk",
        "Invoicing",
        "Project",
        "Timesheets",
    },
}

FORBIDDEN_FOR_ALL = {"Website", "Employees", "Apps", "Inventory", "Repairs", "To-do", "Settings"}


def pause(page, ms: int = 1500) -> None:
    page.wait_for_timeout(ms)


def dismiss_modals(page) -> None:
    for _ in range(4):
        if not page.locator(".modal.d-block, .o_technical_modal").count():
            break
        btn = page.locator(
            ".modal footer button.btn-primary, button:has-text('Ok'), button:has-text('OK')"
        )
        try:
            if btn.count() and btn.first.is_visible():
                btn.first.click(force=True, timeout=1500)
                pause(page, 400)
                continue
        except Exception:
            pass
        page.keyboard.press("Escape")
        pause(page, 300)


def do_login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    pause(page, 1200)
    page.evaluate(
        """() => {
            document.querySelectorAll('.modal, .modal-backdrop, .o_dialog_container')
                .forEach((el) => el.remove());
        }"""
    )
    if page.locator('input[name="db"], input#db').count():
        page.locator('input[name="db"], input#db').first.fill(DB, force=True)
    page.locator('input[name="login"]').first.fill(user, force=True)
    page.locator('input[name="password"]').first.fill(password, force=True)
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click(
        force=True
    )
    try:
        page.wait_for_url(re.compile(r"/odoo|/web(?!/login)"), timeout=20000)
    except PlaywrightTimeoutError:
        pass
    pause(page, 3500)
    dismiss_modals(page)
    if "/login" in page.url:
        raise PlaywrightTimeoutError(f"Login failed for {user}: {page.url}")


def open_muk_apps_menu(page) -> bool:
    """Open the real MuK fullscreen Apps switcher."""
    if page.locator(".mk_app_menu .o_app, .mk_app_menu .mk_app_name").count():
        return True
    # Home action may already try to open it; click navbar Apps button if needed
    toggle = page.locator(
        '.o_navbar_apps_menu button[title="Home Menu"], '
        '.o_navbar_apps_menu button[data-hotkey="h"], '
        ".o_navbar_apps_menu button"
    )
    if toggle.count():
        toggle.first.click()
        pause(page, 1500)
    if page.locator(".mk_app_menu .mk_app_name, .mk_app_menu .o_app").count():
        return True
    # Force home action then open menu
    page.goto(f"{BASE}/odoo/action-{APPS_HOME_ACTION_ID}", wait_until="domcontentloaded")
    pause(page, 2500)
    dismiss_modals(page)
    if toggle.count():
        toggle.first.click()
        pause(page, 1500)
    return page.locator(".mk_app_menu .mk_app_name, .mk_app_menu .o_app").count() > 0


def collect_muk_apps(page) -> list[str]:
    names = page.locator(".mk_app_menu .mk_app_name").all_inner_texts()
    if names:
        return [re.sub(r"\s+", " ", n).strip() for n in names if n.strip()]
    # fallback sidebar
    names = page.locator(".mk_apps_sidebar_menu .mk_apps_sidebar_name").all_inner_texts()
    return [re.sub(r"\s+", " ", n).strip() for n in names if n.strip()]


def check_role(page, role: str, stamp: str) -> dict:
    expected = EXPECTED[role]
    menu_open = open_muk_apps_menu(page)
    apps = collect_muk_apps(page)
    seen = set(apps)
    missing = sorted(expected - seen)
    forbidden = sorted(seen & FORBIDDEN_FOR_ALL)
    extras = sorted(seen - expected - FORBIDDEN_FOR_ALL)
    shot = OUT / f"{role}_{stamp}.png"
    page.screenshot(path=str(shot), full_page=False)
    ok = menu_open and not missing and not forbidden
    return {
        "role": role,
        "ok": ok,
        "muk_menu_open": menu_open,
        "apps": apps,
        "expected": sorted(expected),
        "missing": missing,
        "forbidden_present": forbidden,
        "extras": extras,
        "url": page.url,
        "screenshot": str(shot),
    }


def main() -> int:
    stamp = str(int(time.time()))
    results: list[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=80)

        for role, user_login, password in USERS:
            print(f"=== {role}: {user_login} ===")
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.set_default_timeout(35000)
            try:
                do_login(page, user_login, password)
                pause(page, 2000)
                dismiss_modals(page)
                info = check_role(page, role, stamp)
            except Exception as exc:
                info = {"role": role, "ok": False, "error": str(exc), "login": user_login}
                try:
                    page.screenshot(path=str(OUT / f"{role}_FAIL_{stamp}.png"), full_page=False)
                except Exception:
                    pass
            results.append(info)
            print(json.dumps(info, indent=2))
            context.close()

        (OUT / f"result_{stamp}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        failed = [r for r in results if not r.get("ok")]
        print("OVERALL:", "PASS" if not failed else "FAIL", f"({len(results) - len(failed)}/{len(results)})")
        browser.close()
        return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
