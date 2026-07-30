"""Headed Playwright: All Tickets + Unassigned stage kanban and Assign colors."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19techserve"
USER = ("helpdesk.manager@demo.local", "HdManager@Demo19!")
OUT = Path(__file__).resolve().parents[1] / "logs" / "techserve_playwright_kanban_uniform"
OUT.mkdir(parents=True, exist_ok=True)
STAMP = str(int(time.time()))
RESULTS: list[dict] = []

HEADER_JS = """els => els.slice(0, 8).map(e => {
  const t = e.querySelector('.o_column_title, .o_kanban_header_title, .o_kanban_header');
  const text = ((t && t.innerText) || e.innerText || '').trim();
  return text.split('\\n')[0];
})"""


def wait(page, ms=1500):
    page.wait_for_timeout(ms)


def dismiss_modals(page):
    for _ in range(6):
        if not page.locator(".modal.d-block, .o_technical_modal, .o_dialog").count():
            break
        closed = False
        for sel in [
            ".modal button:has-text('Ok')",
            ".modal button:has-text('OK')",
            ".modal button:has-text('Close')",
            ".o_dialog button:has-text('Ok')",
            ".o_dialog button:has-text('OK')",
            ".modal .btn-close",
            ".o_dialog .btn-close",
            ".modal button.btn-primary",
        ]:
            btn = page.locator(sel).first
            try:
                if btn.count() and btn.is_visible():
                    btn.click(timeout=1500, force=True)
                    wait(page, 400)
                    closed = True
                    break
            except Exception:
                continue
        if not closed:
            page.keyboard.press("Escape")
            wait(page, 400)


def login(page):
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    wait(page, 1200)
    page.evaluate("() => { try { localStorage.clear(); sessionStorage.clear(); } catch (e) {} }")
    page.locator('input[name="login"]').first.fill(USER[0], force=True)
    page.locator('input[name="password"]').first.fill(USER[1], force=True)
    page.locator('button.btn-primary[type="submit"]').first.click()
    wait(page, 3500)
    dismiss_modals(page)
    page.evaluate(
        """() => {
        const keys = [];
        for (let i = 0; i < localStorage.length; i++) {
            const k = localStorage.key(i);
            if (k && /(search|helpdesk|group|action)/i.test(k)) keys.push(k);
        }
        keys.forEach((k) => localStorage.removeItem(k));
    }"""
    )


def open_action(page, action_id: int, label: str) -> dict:
    page.goto(
        f"{BASE}/web#action={action_id}&model=helpdesk.ticket&view_type=kanban",
        wait_until="domcontentloaded",
    )
    wait(page, 2500)
    dismiss_modals(page)
    page.reload(wait_until="domcontentloaded")
    wait(page, 2500)
    dismiss_modals(page)

    if page.locator(".o_kanban_renderer, .o_kanban_view").count() == 0:
        switches = page.locator(".o_cp_switch_buttons button, button.o_switch_view")
        if switches.count():
            switches.first.click()
            wait(page, 1500)

    path = OUT / f"{label}_{STAMP}.png"
    page.screenshot(path=str(path), full_page=False)

    headers = []
    if page.locator(".o_kanban_group").count():
        headers = page.locator(".o_kanban_group").evaluate_all(HEADER_JS)

    assign = page.locator("button.o_helpdesk_btn_assign")
    assigned = page.locator("button.o_helpdesk_btn_assigned")
    assign_bg = (
        assign.first.evaluate("el => getComputedStyle(el).backgroundColor")
        if assign.count()
        else None
    )
    assigned_bg = (
        assigned.first.evaluate("el => getComputedStyle(el).backgroundColor")
        if assigned.count()
        else None
    )
    stage_words = ("new", "acknowledged", "triage", "progress", "waiting", "resolved", "closed")
    looks_stage = any(any(w in (h or "").lower() for w in stage_words) for h in headers)

    info = {
        "label": label,
        "action": action_id,
        "url": page.url,
        "headers": headers,
        "looks_stage_grouped": looks_stage,
        "orange_assign": assign.count(),
        "green_assigned": assigned.count(),
        "assign_bg": assign_bg,
        "assigned_bg": assigned_bg,
        "screenshot": str(path),
        "modal_blocking": page.locator(".modal.d-block, .o_technical_modal").count() > 0,
    }
    RESULTS.append(info)
    print(json.dumps(info, indent=2))
    return info


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=150)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        login(page)

        all_info = open_action(page, 219, "all_tickets")
        if all_info["orange_assign"]:
            page.locator("button.o_helpdesk_btn_assign").first.click()
            wait(page, 2000)
            page.screenshot(path=str(OUT / f"assign_wizard_{STAMP}.png"), full_page=False)
            RESULTS.append(
                {
                    "label": "assign_click",
                    "dialogs": page.locator(".modal, .o_dialog").count(),
                }
            )
            page.keyboard.press("Escape")
            wait(page, 600)

        un_info = open_action(page, 222, "unassigned")
        if un_info["orange_assign"]:
            page.locator("button.o_helpdesk_btn_assign").first.scroll_into_view_if_needed()
            wait(page, 800)
            page.screenshot(
                path=str(OUT / f"unassigned_focus_assign_{STAMP}.png"),
                full_page=False,
            )

        # Contrast: Advanced Views > Ticket Assignment (still by assignee)
        open_action(page, 203, "ticket_assignment_contrast")

        (OUT / f"result_{STAMP}.json").write_text(
            json.dumps(RESULTS, indent=2), encoding="utf-8"
        )

        ok = (
            all_info["looks_stage_grouped"]
            and un_info["looks_stage_grouped"]
            and (all_info["orange_assign"] + all_info["green_assigned"]) > 0
            and un_info["orange_assign"] > 0
            and not all_info["modal_blocking"]
            and not un_info["modal_blocking"]
        )
        print("OVERALL:", "PASS" if ok else "FAIL")
        wait(page, 8000)
        browser.close()
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
