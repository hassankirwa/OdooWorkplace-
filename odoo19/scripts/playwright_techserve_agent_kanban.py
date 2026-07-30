"""Headed Playwright: agent stage kanban + assign wizard.

Seeds a ticket via HTTP/UI when possible; prefers finding DEMO/ tickets.

Usage:
  python odoo19/scripts/playwright_techserve_agent_kanban.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8071"
DB = "odoo19techserve"
AGENT = ("helpdesk.agent@demo.local", "HdAgent@Demo19!")
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "logs" / "techserve_playwright_agent_kanban"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
ODOO_BIN = ROOT / "server" / "odoo-bin"
CONF = ROOT / "config" / "odoo.conf"


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def seed_ticket(subject: str) -> dict:
    """Create/assign a ticket via Odoo shell so UI tests stay focused."""
    script = f"""
agent = env['res.users'].search([('login','=','helpdesk.agent@demo.local')], limit=1)
partner = env['res.partner'].search([('name','ilike','GreenMart')], limit=1) or env['res.partner'].search([('is_company','=',True)], limit=1)
team = env['helpdesk.team'].search([('member_ids','in',agent.ids)], limit=1)
new_stage = env.ref('helpdesk_core.stage_new')
t = env['helpdesk.ticket'].sudo().create({{
    'name': {subject!r},
    'partner_id': partner.id,
    'user_id': agent.id,
    'team_id': team.id if team else False,
    'stage_id': new_stage.id,
}})
env.cr.commit()
print('TICKET_ID=' + str(t.id))
print('TICKET_NUM=' + str(t.ticket_number or ''))
"""
    proc = subprocess.run(
        [
            str(PYTHON),
            str(ODOO_BIN),
            "shell",
            "--config",
            str(CONF),
            "-d",
            DB,
            "--no-http",
        ],
        input=script,
        text=True,
        capture_output=True,
        cwd=str(ROOT),
        timeout=120,
    )
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    tid = ""
    tnum = ""
    for line in out.splitlines():
        if line.startswith("TICKET_ID="):
            tid = line.split("=", 1)[1].strip()
        if line.startswith("TICKET_NUM="):
            tnum = line.split("=", 1)[1].strip()
    return {"ok": proc.returncode == 0 and bool(tid), "id": tid, "number": tnum, "out": out[-500:]}


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    page.wait_for_timeout(800)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    page.wait_for_timeout(1000)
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


def open_my_tickets_kanban(page, action_id: int = 220) -> None:
    page.goto(
        f"{BASE}/web#action={action_id}&model=helpdesk.ticket&view_type=kanban",
        wait_until="domcontentloaded",
    )
    page.wait_for_timeout(2500)
    # Clear leftover search facets so New-stage tickets are visible
    for _ in range(5):
        chip = page.locator(".o_searchview_facet .o_facet_remove, .o_facet_remove")
        if chip.count():
            chip.first.click()
            page.wait_for_timeout(400)
        else:
            break
    kanban_btn = page.locator(
        "button.o_switch_view.o_kanban, button[data-tooltip='Kanban'], "
        ".o_cp_switch_buttons button[aria-label='Kanban']"
    )
    if kanban_btn.count():
        cls = kanban_btn.first.get_attribute("class") or ""
        if "active" not in cls:
            kanban_btn.first.click()
            page.wait_for_timeout(1500)
    page.locator(".o_kanban_view, .o_kanban_renderer").first.wait_for(
        state="visible", timeout=20000
    )


def dismiss_errors(page) -> str:
    detail = ""
    for _ in range(3):
        modal = page.locator(".o_error_dialog")
        if not modal.count():
            modal = page.locator(".modal.d-block").filter(
                has_text=re.compile(
                    r"Failed to read|Access Error|Validation Error|Invalid status|Traceback|Odoo Server Error",
                    re.I,
                )
            )
        if not modal.count():
            break
        detail = modal.first.inner_text()[:400]
        closer = modal.first.locator(
            "footer button.btn-primary, button.btn-primary, "
            "button:has-text('Ok'), button:has-text('OK')"
        )
        if closer.count():
            closer.first.click(force=True)
            page.wait_for_timeout(500)
        else:
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
            break
    return detail


def main() -> int:
    checks: list[dict] = []
    stamp = str(int(time.time()))
    subject = f"Agent kanban {stamp}"

    seeded = seed_ticket(subject)
    checks.append(
        result(seeded["ok"], "seed_ticket", f"id={seeded.get('id')} num={seeded.get('number')} {seeded.get('out','')[:120]}")
    )
    if not seeded["ok"]:
        print(json.dumps(checks, indent=2))
        return 1

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.set_default_timeout(25000)

        try:
            login(page, *AGENT)
            open_my_tickets_kanban(page, 220)
            page.screenshot(path=str(OUT_DIR / f"02_kanban_{stamp}.png"))

            groups = page.locator(".o_kanban_group")
            checks.append(result(groups.count() >= 2, "stage_columns", f"groups={groups.count()}"))

            assign_on_board = page.locator(".o_kanban_record button:has-text('Assign')")
            checks.append(
                result(
                    assign_on_board.count() > 0,
                    "card_assign_button",
                    f"count={assign_on_board.count()}",
                )
            )

            tid = seeded["id"]
            page.goto(
                f"{BASE}/web#action=220&id={tid}&model=helpdesk.ticket&view_type=form",
                wait_until="domcontentloaded",
            )
            page.wait_for_timeout(2500)
            dismiss_errors(page)
            page.wait_for_timeout(800)
            form = page.locator(".o_form_view")
            wizard_btn = page.locator(".o_form_view button[name='action_open_assign_wizard']")
            checks.append(
                result(
                    form.count() > 0 and wizard_btn.count() > 0,
                    "find_card",
                    f"form id={tid} wizard_btn={wizard_btn.count()}",
                )
            )
            page.screenshot(path=str(OUT_DIR / f"02b_form_{stamp}.png"))

            if wizard_btn.count():
                wizard_btn.first.click()
                page.wait_for_timeout(1500)
                dialog = page.locator(".modal-content, .o_dialog")
                checks.append(result(dialog.count() > 0, "assign_wizard_open", ""))
                page.screenshot(path=str(OUT_DIR / f"04_assign_{stamp}.png"))
                user_field = page.locator(
                    ".modal .o_field_widget[name='user_id'] input, "
                    ".o_dialog .o_field_widget[name='user_id'] input"
                )
                if user_field.count():
                    user_field.first.click()
                    page.wait_for_timeout(1200)
                    items = page.locator(
                        ".o-autocomplete--dropdown-item:visible, .ui-menu-item:visible"
                    )
                    checks.append(
                        result(
                            items.count() > 0,
                            "assignable_users_listed",
                            f"options={items.count()}",
                        )
                    )
                    if items.count():
                        items.first.click()
                        page.wait_for_timeout(400)
                confirm = page.locator(
                    ".modal-footer button.btn-primary, "
                    ".modal footer button.btn-primary, "
                    ".o_form_button_save"
                ).filter(has_text=re.compile(r"^Assign$", re.I))
                if not confirm.count():
                    confirm = page.locator(".modal-footer button.btn-primary, .modal footer button.btn-primary")
                confirm.first.click()
                page.wait_for_timeout(2500)
                still_open = page.locator(".modal-title:has-text('Assign Ticket')").count()
                err_detail = dismiss_errors(page)
                checks.append(
                    result(
                        still_open == 0 and not err_detail,
                        "assign_confirm",
                        err_detail or f"still_open={still_open}",
                    )
                )

                page.goto(
                    f"{BASE}/web#action=220&id={tid}&model=helpdesk.ticket&view_type=form",
                    wait_until="domcontentloaded",
                )
                page.wait_for_timeout(2500)
                dismiss_errors(page)
                visible_stage = page.locator(
                    ".o_form_view .o_field_widget[name='stage_id'] button.o_arrow_button:visible"
                ).filter(has_text=re.compile(r"In Progress|Triage|Acknowledged|Waiting|Resolved", re.I))
                start = page.locator(
                    ".o_form_view button[name='action_start_progress'], "
                    ".o_form_view button:has-text('Start Progress')"
                )
                if visible_stage.count():
                    visible_stage.first.click()
                    page.wait_for_timeout(2000)
                    err_detail = dismiss_errors(page)
                    page.screenshot(path=str(OUT_DIR / f"03_stage_{stamp}.png"))
                    checks.append(
                        result(not err_detail, "statusbar_stage_change", err_detail or "statusbar")
                    )
                elif start.count():
                    start.first.click()
                    page.wait_for_timeout(2000)
                    err_detail = dismiss_errors(page)
                    page.screenshot(path=str(OUT_DIR / f"03_stage_{stamp}.png"))
                    checks.append(
                        result(
                            not err_detail,
                            "statusbar_stage_change",
                            err_detail or "start_progress",
                        )
                    )
                else:
                    # Last resort: JS click a folded statusbar stage
                    handled = page.evaluate(
                        """() => {
                          const btns = [...document.querySelectorAll(
                            ".o_form_view .o_field_widget[name='stage_id'] button.o_arrow_button"
                          )];
                          const target = btns.find(b => /In Progress|Resolved/i.test(b.textContent || ''))
                            || btns[1];
                          if (!target) return false;
                          target.click();
                          return true;
                        }"""
                    )
                    page.wait_for_timeout(2000)
                    err_detail = dismiss_errors(page)
                    page.screenshot(path=str(OUT_DIR / f"03_stage_{stamp}.png"))
                    checks.append(
                        result(
                            bool(handled) and not err_detail,
                            "statusbar_stage_change",
                            err_detail or ("js_click" if handled else "no controls"),
                        )
                    )
            else:
                checks.append(result(False, "assign_wizard_open", "no Assign wizard button on form"))
                checks.append(result(False, "statusbar_stage_change", "wrong form"))

        except Exception as exc:
            page.screenshot(path=str(OUT_DIR / f"err_{stamp}.png"))
            checks.append(result(False, "exception", str(exc)))
        finally:
            browser.close()

    print(json.dumps(checks, indent=2))
    (OUT_DIR / f"results_{stamp}.json").write_text(
        json.dumps(checks, indent=2), encoding="utf-8"
    )
    return 0 if checks and all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
