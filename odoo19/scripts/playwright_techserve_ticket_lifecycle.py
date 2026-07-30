"""Slow headed Playwright: tag create, call log, SLA, ticket to closed.

Designed so you can watch each step (~2-4s pauses).

Usage:
  python odoo19/scripts/playwright_techserve_ticket_lifecycle.py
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
AGENT = ("helpdesk.agent@demo.local", "HdAgent@Demo19!")
MANAGER = ("helpdesk.manager@demo.local", "HdManager@Demo19!")
OUT_DIR = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_lifecycle"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Known action ids on odoo19techserve (from ir.model.data)
ACTION_TICKETS = 217
ACTION_MY_TICKETS = 220
ACTION_CALLS = 228

PAUSE_MS = 2500  # slow enough to follow on screen


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail}


def pause(page, ms: int = PAUSE_MS) -> None:
    page.wait_for_timeout(ms)


def dismiss_errors(page) -> str:
    detail = ""
    for _ in range(4):
        modal = page.locator(".o_error_dialog, .modal.o_technical_modal.d-block")
        # Prefer error-looking modals; skip benign Create dialogs
        if modal.count():
            text = modal.first.inner_text()
            if not re.search(
                r"Oops|RPC_ERROR|Odoo Server Error|Failed to read|Access Error|"
                r"Validation Error|Invalid status|Traceback|KeyError|Something went wrong",
                text,
                re.I,
            ):
                break
            detail = text[:500]
            closer = modal.first.locator(
                "footer button.btn-primary, button.btn-primary, "
                "button:has-text('Ok'), button:has-text('OK'), button:has-text('Close')"
            )
            if closer.count():
                # avoid statusbar "Close" by preferring footer
                footer = modal.first.locator("footer button").first
                if footer.count():
                    footer.click(force=True)
                else:
                    closer.first.click(force=True)
                pause(page, 800)
                continue
            page.keyboard.press("Escape")
            pause(page, 500)
            continue
        break
    return detail


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    pause(page, 1000)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    pause(page, 1200)
    if page.locator('input[name="db"], input#db').count():
        page.locator('input[name="db"], input#db').first.fill(DB, force=True)
    page.locator('input[name="login"]').first.fill(user, force=True)
    page.locator('input[name="password"]').first.fill(password, force=True)
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    pause(page, 3500)
    for _ in range(40):
        if "/login" not in page.url:
            break
        pause(page, 400)
    else:
        raise PlaywrightTimeoutError(f"Still on login: {page.url}")


def fill_many2one(page, field_name: str, value: str) -> None:
    field = page.locator(
        f".o_field_widget[name='{field_name}'] input, "
        f".o_field_widget[name='{field_name}'] .o-autocomplete--input"
    ).first
    field.click()
    field.fill(value)
    pause(page, 1500)
    opt = page.locator(
        ".o-autocomplete--dropdown-menu .o-autocomplete--dropdown-item, .ui-menu-item"
    ).filter(has_text=re.compile(re.escape(value), re.I))
    if opt.count():
        opt.first.click()
    else:
        page.keyboard.press("Enter")
    pause(page, 800)


def open_action(page, action_id: int, view_type: str = "list") -> None:
    page.goto(
        f"{BASE}/web#action={action_id}&model=helpdesk.ticket&view_type={view_type}"
        if action_id in (ACTION_TICKETS, ACTION_MY_TICKETS)
        else f"{BASE}/web#action={action_id}&view_type={view_type}",
        wait_until="domcontentloaded",
    )
    pause(page, 2800)
    dismiss_errors(page)


def click_new(page) -> None:
    btn = page.locator(
        "button.o_list_button_add, button.o-kanban-button-new, "
        ".o_control_panel button:has-text('New'), button:has-text('New')"
    ).first
    btn.click()
    pause(page, 2500)


def main() -> int:
    checks: list[dict] = []
    stamp = str(int(time.time()))
    subject = f"Lifecycle E2E {stamp}"
    tag_name = f"E2E-Tag-{stamp}"
    phone = f"+2547{stamp[-7:]}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=250)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.set_default_timeout(35000)

        try:
            # ---------- 1) Agent login ----------
            print("STEP 1/7 - Login as Helpdesk Agent")
            login(page, *AGENT)
            page.screenshot(path=str(OUT_DIR / f"01_login_{stamp}.png"))
            checks.append(result(True, "login_agent", AGENT[0]))

            # ---------- 2) Create ticket ----------
            print("STEP 2/7 - Create ticket on My Tickets")
            open_action(page, ACTION_MY_TICKETS, "kanban")
            # clear facets
            for _ in range(4):
                chip = page.locator(".o_searchview_facet .o_facet_remove, .o_facet_remove")
                if chip.count():
                    chip.first.click()
                    pause(page, 400)
                else:
                    break
            click_new(page)
            # subject
            name_input = page.locator(
                ".o_field_widget[name='name'] input, textarea[name='name'], "
                ".o_field_widget[name='name'] textarea"
            ).first
            name_input.fill(subject)
            pause(page)
            # customer
            if page.locator(".o_field_widget[name='partner_id']").count():
                try:
                    fill_many2one(page, "partner_id", "GreenMart")
                except Exception as exc:
                    checks.append(result(False, "partner_fill", str(exc)))
            page.screenshot(path=str(OUT_DIR / f"02_ticket_draft_{stamp}.png"))
            checks.append(result(True, "ticket_draft", subject))

            # ---------- 3) Create tag (the bug we fixed) ----------
            print("STEP 3/7 - Create a new Tag on the ticket (quick-create)")
            tag_field = page.locator(".o_field_widget[name='tag_ids'] input").first
            if not tag_field.count():
                # maybe tags on another tab / further down
                page.locator(".o_notebook_headers a, .nav-link").filter(
                    has_text=re.compile(r"Extra|Other|Tags|General", re.I)
                ).first.click() if page.locator(".o_notebook_headers a, .nav-link").count() else None
                pause(page, 800)
                tag_field = page.locator(".o_field_widget[name='tag_ids'] input").first
            err_before = ""
            if tag_field.count():
                tag_field.click()
                tag_field.fill(tag_name)
                pause(page, 1500)
                # Prefer "Create ..." option
                create_opt = page.locator(
                    ".o-autocomplete--dropdown-item, .ui-menu-item, .o_m2o_dropdown_option"
                ).filter(has_text=re.compile(r"Create|Créer", re.I))
                if create_opt.count():
                    create_opt.first.click()
                else:
                    page.keyboard.press("Enter")
                pause(page, 2000)
                # If a create dialog opens, confirm
                dialog_create = page.locator(
                    ".modal footer button.btn-primary, .o_form_button_save"
                ).filter(has_text=re.compile(r"Save|Create|Save & Close", re.I))
                if page.locator(".modal:has-text('Tag'), .modal .o_form_view").count():
                    # ensure name filled
                    if page.locator(".modal .o_field_widget[name='name'] input").count():
                        page.locator(".modal .o_field_widget[name='name'] input").first.fill(tag_name)
                    if dialog_create.count():
                        dialog_create.first.click()
                    pause(page, 2000)
                err_before = dismiss_errors(page)
                page.screenshot(path=str(OUT_DIR / f"03_tag_{stamp}.png"))
                checks.append(
                    result(
                        not err_before,
                        "create_tag",
                        err_before or tag_name,
                    )
                )
            else:
                checks.append(result(False, "create_tag", "tag_ids field not found on form"))

            # Save ticket
            print("STEP 4/7 - Save ticket, set SLA policy if possible, inspect SLA")
            save = page.locator(
                "button.o_form_button_save, .o_form_button_save, "
                "button[data-hotkey='s']"
            )
            if save.count():
                save.first.click()
            pause(page, 3000)
            err_save = dismiss_errors(page)
            checks.append(result(not err_save, "save_ticket", err_save or "saved"))

            # Try set SLA policy (field may be readonly after create - fill before save next time)
            if page.locator(".o_field_widget[name='sla_policy_id'] input").count():
                try:
                    fill_many2one(page, "sla_policy_id", "Standard")
                    if save.count():
                        save.first.click()
                        pause(page, 2000)
                except Exception:
                    pass
            # Open SLA tab if present
            sla_tab = page.locator(".o_notebook_headers a, .nav-link").filter(
                has_text=re.compile(r"SLA", re.I)
            )
            if sla_tab.count():
                sla_tab.first.click()
                pause(page, 2000)
            sla_policy = page.locator(".o_field_widget[name='sla_policy_id']")
            sla_resp = page.locator(
                ".o_field_widget[name='sla_response_deadline'], "
                ".o_field_widget[name='sla_resolution_deadline'], "
                ".o_field_widget[name='sla_response_status'], "
                ".o_field_widget[name='sla_resolution_status']"
            )
            page.screenshot(path=str(OUT_DIR / f"04_sla_{stamp}.png"))
            checks.append(
                result(
                    True,
                    "sla_fields",
                    f"policy_visible={bool(sla_policy.count())} deadlines={sla_resp.count()}",
                )
            )

            # Capture ticket id from URL if present
            ticket_url = page.url
            m = re.search(r"[?&#]id=(\d+)", ticket_url)
            ticket_id = m.group(1) if m else ""

            # ---------- 5) Call log ----------
            print("STEP 5/7 - Log a phone call and link/create ticket context")
            page.goto(
                f"{BASE}/web#action={ACTION_CALLS}&model=helpdesk.call.log&view_type=list",
                wait_until="domcontentloaded",
            )
            pause(page, 2800)
            dismiss_errors(page)
            click_new(page)
            # required fields
            if page.locator(".o_field_widget[name='direction']").count():
                # selection
                sel = page.locator(
                    ".o_field_widget[name='direction'] select, "
                    ".o_field_widget[name='direction'] .o_input"
                )
                if page.locator(".o_field_widget[name='direction'] select").count():
                    page.locator(".o_field_widget[name='direction'] select").first.select_option(
                        label="Inbound"
                    )
                else:
                    page.locator(".o_field_widget[name='direction']").first.click()
                    pause(page, 600)
                    page.get_by_text("Inbound", exact=False).first.click()
            pause(page)
            phone_in = page.locator(
                ".o_field_widget[name='phone_number'] input, input[name='phone_number']"
            ).first
            if phone_in.count():
                phone_in.fill(phone)
            pause(page, 1500)
            dismiss_errors(page)  # catch phone onchange errors early
            pause(page)
            # Contact Name is independent of partner_id — always fill it
            contact_name = "GreenMart Front Desk"
            contact_in = page.locator(
                ".o_field_widget[name='contact_name'] input, input[name='contact_name']"
            )
            if contact_in.count():
                contact_in.first.click()
                contact_in.first.fill(contact_name)
                pause(page, 800)
                checks.append(result(True, "call_contact_name", contact_name))
            else:
                checks.append(result(False, "call_contact_name", "contact_name field missing"))
            # agent often defaults to current user
            if page.locator(".o_field_widget[name='agent_id'] input").count():
                try:
                    fill_many2one(page, "agent_id", "Helpdesk Agent")
                except Exception:
                    pass
            if page.locator(".o_field_widget[name='partner_id']").count():
                try:
                    fill_many2one(page, "partner_id", "GreenMart")
                except Exception:
                    pass
            # Keep contact name if partner onchange cleared/overwrote it
            if contact_in.count():
                val = contact_in.first.input_value()
                if not val:
                    contact_in.first.fill(contact_name)
                    pause(page, 500)
            if page.locator(".o_field_widget[name='subject'] input, .o_field_widget[name='subject'] textarea").count():
                page.locator(
                    ".o_field_widget[name='subject'] input, .o_field_widget[name='subject'] textarea"
                ).first.fill(f"Call about {subject}")
            # link ticket if field exists
            if ticket_id and page.locator(".o_field_widget[name='ticket_id']").count():
                try:
                    fill_many2one(page, "ticket_id", subject[:20])
                except Exception:
                    pass
            page.screenshot(path=str(OUT_DIR / f"05_call_draft_{stamp}.png"))
            dismiss_errors(page)
            save_btn = page.locator("button.o_form_button_save:visible, .o_form_button_save:visible")
            if save_btn.count():
                save_btn.first.click()
            pause(page, 3000)
            err_call = dismiss_errors(page)
            # Start + End call if buttons available
            if page.locator("button[name='action_start_call'], button:has-text('Start Call')").count():
                page.locator(
                    "button[name='action_start_call'], button:has-text('Start Call')"
                ).first.click()
                pause(page, 2000)
                err_call = err_call or dismiss_errors(page)
            if page.locator("button[name='action_end_call'], button:has-text('End Call')").count():
                page.locator(
                    "button[name='action_end_call'], button:has-text('End Call')"
                ).first.click()
                pause(page, 2000)
                err_call = err_call or dismiss_errors(page)
            page.screenshot(path=str(OUT_DIR / f"06_call_done_{stamp}.png"))
            checks.append(result(not err_call, "call_log", err_call or phone))

            # ---------- 6) Process ticket to closed ----------
            print("STEP 6/7 - Process ticket: Start Progress -> Resolve -> Close")
            if ticket_id:
                page.goto(
                    f"{BASE}/web#action={ACTION_MY_TICKETS}&id={ticket_id}"
                    f"&model=helpdesk.ticket&view_type=form",
                    wait_until="domcontentloaded",
                )
            else:
                open_action(page, ACTION_MY_TICKETS, "list")
                search = page.locator(".o_searchview_input")
                if search.count():
                    search.first.fill(subject)
                    search.first.press("Enter")
                    pause(page, 1500)
                row = page.locator(".o_data_row, .o_kanban_record").filter(has_text=subject)
                if row.count():
                    row.first.click()
            pause(page, 2800)
            dismiss_errors(page)

            for btn_name, label in [
                ("action_start_progress", "Start Progress"),
                ("action_resolve", "Resolve"),
                ("action_close", "Close"),
            ]:
                btn = page.locator(
                    f".o_form_view button[name='{btn_name}'], "
                    f".o_form_view button:has-text('{label}')"
                )
                if btn.count():
                    print(f"  -> click {label}")
                    btn.first.click()
                    pause(page, 2500)
                    err = dismiss_errors(page)
                    checks.append(result(not err, f"workflow_{btn_name}", err or label))
                else:
                    checks.append(result(False, f"workflow_{btn_name}", f"{label} not visible"))
            page.screenshot(path=str(OUT_DIR / f"07_ticket_closed_{stamp}.png"))

            # ---------- 7) Manager spot-check tag exists ----------
            print("STEP 7/7 - Manager confirms tag exists")
            login(page, *MANAGER)
            page.goto(
                f"{BASE}/web#model=helpdesk.tag&view_type=list",
                wait_until="domcontentloaded",
            )
            pause(page, 2500)
            search = page.locator(".o_searchview_input")
            if search.count():
                search.first.fill(tag_name)
                search.first.press("Enter")
                pause(page, 1500)
            found = page.locator(".o_data_row, .o_kanban_record, .o_list_table").filter(
                has_text=tag_name
            )
            # also try name_search via tickets
            page.screenshot(path=str(OUT_DIR / f"08_tag_list_{stamp}.png"))
            checks.append(
                result(
                    found.count() > 0,
                    "tag_persisted",
                    f"list_hits={found.count()} name={tag_name}",
                )
            )

            print("DONE - review screenshots in", OUT_DIR)

        except Exception as exc:
            page.screenshot(path=str(OUT_DIR / f"err_{stamp}.png"))
            checks.append(result(False, "exception", str(exc)))
        finally:
            pause(page, 1500)
            browser.close()

    print(json.dumps(checks, indent=2))
    (OUT_DIR / f"results_{stamp}.json").write_text(
        json.dumps(checks, indent=2), encoding="utf-8"
    )
    return 0 if checks and all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
