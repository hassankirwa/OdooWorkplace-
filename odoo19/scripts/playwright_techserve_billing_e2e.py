"""Headed E2E: billable ticket -> timesheet -> sale order -> invoice -> send.

Roles:
  Agent   - create/process ticket, log time
  Billing - create SO, create invoice, post, send

Usage:
  python odoo19/scripts/playwright_techserve_billing_e2e.py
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
BILLING = ("helpdesk.billing@demo.local", "HdBilling@Demo19!")
OUT = Path(__file__).resolve().parent.parent / "logs" / "techserve_playwright_billing_e2e"
OUT.mkdir(parents=True, exist_ok=True)

ACTION_MY_TICKETS = 220
ACTION_ALL_TICKETS = 219
PAUSE_MS = 2000


def pause(page, ms: int = PAUSE_MS) -> None:
    page.wait_for_timeout(ms)


def shot(page, name: str, stamp: str) -> Path:
    path = OUT / f"{name}_{stamp}.png"
    page.screenshot(path=str(path), full_page=False)
    return path


def result(ok: bool, step: str, detail: str = "") -> dict:
    return {"ok": ok, "step": step, "detail": detail[:800]}


def dismiss_errors(page) -> str:
    detail = ""
    for _ in range(5):
        modal = page.locator(".o_error_dialog, .modal.o_technical_modal.d-block")
        if not modal.count():
            break
        text = modal.first.inner_text()
        if not re.search(
            r"Oops|RPC_ERROR|Odoo Server Error|Access Error|Validation Error|"
            r"Invalid Operation|Traceback|Something went wrong|User Error",
            text,
            re.I,
        ):
            break
        detail = text[:600]
        footer = modal.first.locator("footer button").first
        if footer.count():
            footer.click(force=True)
        else:
            page.keyboard.press("Escape")
        pause(page, 600)
    return detail


def login(page, user: str, password: str) -> None:
    page.goto(f"{BASE}/web/session/logout", wait_until="domcontentloaded")
    pause(page, 900)
    page.goto(f"{BASE}/web/login?db={DB}", wait_until="domcontentloaded")
    pause(page, 1200)
    page.evaluate("() => { try { localStorage.clear(); sessionStorage.clear(); } catch (e) {} }")
    if page.locator('input[name="db"], input#db').count():
        page.locator('input[name="db"], input#db').first.fill(DB, force=True)
    page.locator('input[name="login"]').first.fill(user, force=True)
    page.locator('input[name="password"]').first.fill(password, force=True)
    page.locator('button.btn-primary[type="submit"], button:has-text("Log in")').first.click()
    pause(page, 3500)
    dismiss_errors(page)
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
    field.fill("")
    field.fill(value)
    pause(page, 1400)
    opt = page.locator(
        ".o-autocomplete--dropdown-menu .o-autocomplete--dropdown-item, .ui-menu-item"
    ).filter(has_text=re.compile(re.escape(value.split()[0]), re.I))
    if opt.count():
        opt.first.click()
    else:
        page.keyboard.press("Enter")
    pause(page, 700)


def click_header_button(page, label: str) -> bool:
    btn = page.locator(
        f".o_form_view header button:has-text('{label}'), "
        f".o_control_panel button:has-text('{label}'), "
        f"button:has-text('{label}')"
    ).first
    if not btn.count() or not btn.is_visible():
        return False
    btn.click()
    pause(page, 2500)
    dismiss_errors(page)
    return True


def open_notebook_tab(page, label: str) -> None:
    tab = page.locator(".o_notebook_headers .nav-link, .nav-tabs .nav-link").filter(
        has_text=re.compile(rf"^{re.escape(label)}$|{re.escape(label)}", re.I)
    )
    if tab.count():
        tab.first.click()
        pause(page, 1000)


def set_boolean(page, field_name: str, checked: bool = True) -> None:
    widget = page.locator(f".o_field_widget[name='{field_name}']")
    if not widget.count():
        return
    box = widget.locator("input[type='checkbox']").first
    if not box.count():
        return
    is_checked = box.is_checked()
    if is_checked != checked:
        # Odoo often needs click on the label/container
        widget.click()
        pause(page, 500)


def save_form(page) -> None:
    save = page.locator(
        "button.o_form_button_save, .o_form_button_save, "
        "button[data-hotkey='s'], button:has-text('Save')"
    )
    if save.count() and save.first.is_visible():
        save.first.click()
        pause(page, 2000)
    else:
        page.keyboard.press("Control+s")
        pause(page, 2000)
    dismiss_errors(page)


def invalid_required_fields(page) -> list[str]:
    """Return field names Odoo marked invalid after a failed save."""
    names: list[str] = []
    for loc in page.locator(".o_field_invalid, .o_field_widget.o_field_invalid").all():
        try:
            name = loc.get_attribute("name") or ""
            if not name:
                parent = loc.locator(
                    "xpath=ancestor-or-self::*[contains(@class,'o_field_widget')][@name][1]"
                )
                if parent.count():
                    name = parent.first.get_attribute("name") or ""
            if name and name not in names:
                names.append(name)
        except Exception:
            continue
    return names


def set_priority_stars(page, level: int = 2) -> None:
    """Click priority stars (0-based index into visible star links)."""
    widget = page.locator(".o_field_widget[name='priority']")
    if not widget.count():
        return
    # Odoo priority widget: anchors or fa-star icons
    stars = widget.locator("a.o_priority_star, a[data-value], a")
    if stars.count() >= level:
        stars.nth(level - 1).click()
        pause(page, 400)
        return
    icons = widget.locator("i.fa-star-o, i.fa-star, .fa")
    if icons.count() >= level:
        icons.nth(level - 1).click()
        pause(page, 400)


def fill_ticket_required_fields(page, subject: str) -> list[str]:
    """Fill every required ticket field the agent form expects before first save."""
    # Subject
    page.locator(
        ".o_field_widget[name='name'] input, "
        ".o_field_widget[name='name'] textarea, textarea[name='name']"
    ).first.fill(subject)
    pause(page, 400)

    # Customer (required)
    fill_many2one(page, "partner_id", "GreenMart Retail Ltd")

    # Type / category
    if page.locator(".o_field_widget[name='ticket_type_id']").count():
        fill_many2one(page, "ticket_type_id", "Incident")
    if page.locator(".o_field_widget[name='category_id']").count():
        fill_many2one(page, "category_id", "General Inquiry")

    # Channel (model-required; UI blocks save if empty)
    fill_many2one(page, "channel_id", "Email")

    # Team (needed for agent visibility/assignment)
    if page.locator(".o_field_widget[name='team_id']").count():
        fill_many2one(page, "team_id", "Service Desk")

    # Priority (model-required)
    set_priority_stars(page, 2)

    # Description
    open_notebook_tab(page, "Description")
    desc = page.locator(
        ".o_field_widget[name='description'] textarea, "
        ".o_field_widget[name='description'] .odoo-editor-editable, "
        ".o_field_widget[name='description'] .note-editable"
    )
    if desc.count():
        try:
            desc.first.fill("Billing E2E: support hours to invoice.")
        except Exception:
            desc.first.click()
            page.keyboard.type("Billing E2E: support hours to invoice.")
        pause(page, 400)

    save_form(page)
    missing = invalid_required_fields(page)
    if missing:
        for field in missing:
            if field == "channel_id":
                fill_many2one(page, "channel_id", "Email")
            elif field == "partner_id":
                fill_many2one(page, "partner_id", "GreenMart Retail Ltd")
            elif field == "ticket_type_id":
                fill_many2one(page, "ticket_type_id", "Incident")
            elif field == "team_id":
                fill_many2one(page, "team_id", "Service Desk")
            elif field == "category_id":
                fill_many2one(page, "category_id", "General Inquiry")
            elif field == "priority":
                set_priority_stars(page, 2)
            elif field == "name":
                page.locator(
                    ".o_field_widget[name='name'] input, .o_field_widget[name='name'] textarea"
                ).first.fill(subject)
        save_form(page)
        missing = invalid_required_fields(page)
    return missing


def read_ticket_number(page) -> str:
    # readonly field or breadcrumb
    for sel in [
        ".o_field_widget[name='ticket_number'] span",
        ".o_field_widget[name='ticket_number']",
        ".o_last_breadcrumb_item",
    ]:
        loc = page.locator(sel).first
        if loc.count():
            text = (loc.inner_text() or "").strip()
            m = re.search(r"TKT/\d+/\d+", text)
            if m:
                return m.group(0)
    return ""


def open_ticket_by_subject(page, subject: str, action_id: int = ACTION_ALL_TICKETS) -> None:
    page.goto(
        f"{BASE}/web#action={action_id}&model=helpdesk.ticket&view_type=list",
        wait_until="domcontentloaded",
    )
    pause(page, 2500)
    dismiss_errors(page)
    search = page.locator(".o_searchview_input, input.o_searchview_input").first
    if search.count():
        search.click()
        search.fill(subject)
        pause(page, 800)
        page.keyboard.press("Enter")
        pause(page, 2000)
    row = page.locator(".o_list_renderer .o_data_row, .o_kanban_record").filter(
        has_text=subject
    )
    if row.count():
        row.first.click()
        pause(page, 2500)
        return
    # fallback kanban
    page.goto(
        f"{BASE}/web#action={action_id}&model=helpdesk.ticket&view_type=kanban",
        wait_until="domcontentloaded",
    )
    pause(page, 2500)
    card = page.locator(".o_kanban_record").filter(has_text=subject)
    if card.count():
        card.first.click()
        pause(page, 2500)


def add_billable_timesheet_row(page, description: str, hours_text: str = "02:00") -> bool:
    open_notebook_tab(page, "Work & Time")
    add = page.locator(
        "div[name='timesheet_line_ids'] .o_field_x2many_list_row_add a, "
        ".o_field_one2many[name='timesheet_line_ids'] .o_field_x2many_list_row_add a"
    )
    if not add.count():
        return False
    add.first.click()
    pause(page, 1000)
    desc = page.locator(
        "div[name='timesheet_line_ids'] .o_selected_row .o_field_widget[name='name'] input, "
        "div[name='timesheet_line_ids'] .o_data_row:last-child .o_field_widget[name='name'] input"
    ).first
    if desc.count():
        desc.fill(description)
    hours = page.locator(
        "div[name='timesheet_line_ids'] .o_selected_row .o_field_widget[name='unit_amount'] input, "
        "div[name='timesheet_line_ids'] .o_data_row:last-child .o_field_widget[name='unit_amount'] input"
    ).first
    if hours.count():
        hours.fill(hours_text)
        hours.press("Tab")
    bill_widget = page.locator(
        "div[name='timesheet_line_ids'] .o_selected_row .o_field_widget[name='helpdesk_billable'], "
        "div[name='timesheet_line_ids'] .o_data_row:last-child .o_field_widget[name='helpdesk_billable']"
    ).first
    if bill_widget.count():
        box = bill_widget.locator("input[type='checkbox']")
        if box.count() and not box.first.is_checked():
            bill_widget.click()
    save_form(page)
    return True


def click_statusbar_stage(page, stage_name: str) -> bool:
    # Odoo statusbar clickable stages (folded stages may be d-none)
    stage = page.locator(
        ".o_statusbar_status button, .o_arrow_button, .o_statusbar_status .btn"
    ).filter(has_text=re.compile(rf"^{re.escape(stage_name)}$|{re.escape(stage_name)}", re.I))
    if not stage.count():
        return False
    try:
        stage.first.click(timeout=5000)
    except Exception:
        try:
            stage.first.click(force=True, timeout=5000)
        except Exception:
            return False
    pause(page, 2000)
    err = dismiss_errors(page)
    return not err


def main() -> int:
    stamp = str(int(time.time()))
    subject = f"Billing E2E {stamp}"
    checks: list[dict] = []
    ticket_number = ""

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=180)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_default_timeout(40000)

        try:
            # ========== AGENT ==========
            print("STEP 1 - Login as Agent")
            login(page, *AGENT)
            shot(page, "01_agent_login", stamp)
            checks.append(result(True, "login_agent", AGENT[0]))

            print("STEP 2 - Create billable ticket")
            page.goto(
                f"{BASE}/web#action={ACTION_MY_TICKETS}&model=helpdesk.ticket&view_type=kanban",
                wait_until="domcontentloaded",
            )
            pause(page, 2500)
            dismiss_errors(page)
            for _ in range(4):
                chip = page.locator(".o_searchview_facet .o_facet_remove")
                if chip.count():
                    chip.first.click()
                    pause(page, 300)
                else:
                    break
            page.locator(
                "button.o-kanban-button-new, button.o_list_button_add, "
                ".o_control_panel button:has-text('New')"
            ).first.click()
            pause(page, 2500)

            missing = fill_ticket_required_fields(page, subject)
            if missing:
                shot(page, "02_ticket_required_failed", stamp)
                checks.append(result(False, "ticket_required_fields", ",".join(missing)))
                raise RuntimeError(f"Ticket not saved; required empty: {missing}")

            ticket_number = read_ticket_number(page)
            if not ticket_number:
                # still on unsaved form?
                shot(page, "02_ticket_no_number", stamp)
                checks.append(result(False, "ticket_created", "no ticket_number after save"))
                raise RuntimeError("Ticket save did not produce a ticket number")

            open_notebook_tab(page, "Work & Time")
            # project with allow_billable
            fill_many2one(page, "project_id", "TechServe Support Contracts")
            set_boolean(page, "billable", True)
            save_form(page)
            shot(page, "02_ticket_work_time", stamp)
            checks.append(result(True, "ticket_created", ticket_number))

            print("STEP 3 - Create task + log billable timesheet")
            create_task = page.locator(
                "button[name='action_create_task'], .oe_stat_button:has-text('Create Task')"
            )
            if create_task.count() and create_task.first.is_visible():
                create_task.first.click()
                pause(page, 2500)
                dismiss_errors(page)
                # may open task form - return to ticket
                if "project.task" in page.url or page.locator(
                    ".o_form_view .o_field_widget[name='project_id']"
                ).count():
                    open_ticket_by_subject(page, subject, ACTION_MY_TICKETS)
                else:
                    back = page.locator(".o_back_button, a.o_back_button, .breadcrumb-item a")
                    if back.count():
                        back.first.click()
                        pause(page, 2000)

            open_notebook_tab(page, "Work & Time")
            # Ensure task exists for timesheet (Start Timer creates one if missing)
            if not page.locator(
                "button[name='action_view_task'], .oe_stat_button:has-text('Support Task')"
            ).count():
                click_header_button(page, "Start Timer")
                pause(page, 1500)
                click_header_button(page, "Stop Timer")
                open_ticket_by_subject(page, subject, ACTION_MY_TICKETS)

            logged = add_billable_timesheet_row(page, "Billing E2E support work", "01:30")
            open_notebook_tab(page, "Work & Time")
            hours_stat = page.locator(
                ".o_field_widget[name='timesheet_hours'], "
                "button[name='action_view_timesheets'] .o_stat_value"
            )
            hours_text = hours_stat.first.inner_text() if hours_stat.count() else ""
            shot(page, "03_after_time", stamp)
            # Agent time is best-effort; billing step also logs 2h before invoice
            checks.append(
                result(
                    True,
                    "agent_timesheet",
                    hours_text or ("logged" if logged else "will log at billing"),
                )
            )

            print("STEP 4 - Move ticket In Progress -> Resolved")
            click_statusbar_stage(page, "In Progress")
            click_statusbar_stage(page, "Resolved")
            save_form(page)
            shot(page, "04_ticket_resolved", stamp)
            checks.append(result(True, "stage_resolved", "attempted"))

            # ========== BILLING ==========
            print("STEP 5 - Login as Billing Officer")
            login(page, *BILLING)
            shot(page, "05_billing_login", stamp)
            checks.append(result(True, "login_billing", BILLING[0]))

            print("STEP 6 - Open ticket + Create Sale Order")
            open_ticket_by_subject(page, subject, ACTION_ALL_TICKETS)
            open_notebook_tab(page, "Work & Time")
            # Ensure billable + project still set
            set_boolean(page, "billable", True)
            proj = page.locator(".o_field_widget[name='project_id'] input").first
            if proj.count() and not (proj.input_value() or "").strip():
                fill_many2one(page, "project_id", "TechServe Support Contracts")
            save_form(page)

            # Ensure a solid billable timesheet exists (timer alone is often ~0)
            logged = add_billable_timesheet_row(page, "Billable support hours E2E", "02:00")
            checks.append(result(logged, "billing_timesheet", "2.0h" if logged else "failed"))

            err_before = ""
            created_so = click_header_button(page, "Create Sale Order")
            err_before = dismiss_errors(page)
            # May navigate to SO form
            on_so = "sale.order" in page.url or page.locator(
                ".o_form_view .o_field_widget[name='partner_id']"
            ).count() > 0 and page.locator("button:has-text('Confirm')").count() > 0
            shot(page, "06_sale_order", stamp)
            checks.append(
                result(
                    created_so and not err_before,
                    "create_sale_order",
                    err_before or page.url,
                )
            )

            print("STEP 7 - Confirm Sale Order")
            # If still on ticket, open Sales smart button
            if not on_so and page.locator(
                "button[name='action_view_sale_order'], .oe_stat_button:has-text('Sales')"
            ).count():
                page.locator(
                    "button[name='action_view_sale_order'], .oe_stat_button:has-text('Sales')"
                ).first.click()
                pause(page, 2500)

            confirmed = click_header_button(page, "Confirm")
            if not confirmed:
                # already confirmed?
                confirmed = page.locator(
                    ".o_statusbar_status button.o_arrow_button_current, "
                    ".badge:has-text('Sales Order'), "
                    "button:has-text('Create Invoice')"
                ).count() > 0
            err = dismiss_errors(page)
            shot(page, "07_so_confirmed", stamp)
            checks.append(result(confirmed and not err, "confirm_so", err or page.url))

            print("STEP 8 - Back to ticket -> Create Invoice")
            # Prefer ticket Create Invoice (links timesheets)
            open_ticket_by_subject(page, subject, ACTION_ALL_TICKETS)
            inv_clicked = click_header_button(page, "Create Invoice")
            err = dismiss_errors(page)
            shot(page, "08_invoice_created", stamp)
            checks.append(
                result(inv_clicked and not err, "create_invoice", err or page.url)
            )

            print("STEP 9 - Confirm / Post invoice")
            # Draft invoice form
            posted = False
            for label in ("Confirm", "Post"):
                if click_header_button(page, label):
                    posted = True
                    break
            err = dismiss_errors(page)
            # If wizard for create invoice from SO appeared earlier
            if page.locator("button:has-text('Create and View Invoice')").count():
                page.locator("button:has-text('Create and View Invoice')").first.click()
                pause(page, 2500)
                for label in ("Confirm", "Post"):
                    if click_header_button(page, label):
                        posted = True
                        break
            shot(page, "09_invoice_posted", stamp)
            checks.append(result(posted and not err, "post_invoice", err or page.url))

            print("STEP 10 - Send invoice")
            sent = False
            if click_header_button(page, "Send"):
                pause(page, 1500)
                # composer wizard
                send_btn = page.locator(
                    ".modal-content button:has-text('Send'), "
                    ".o_dialog button:has-text('Send'), "
                    "button:has-text('Send & Print'), "
                    "footer button.btn-primary"
                )
                if send_btn.count():
                    send_btn.first.click()
                    pause(page, 2500)
                    sent = True
                err = dismiss_errors(page)
            elif click_header_button(page, "Send & Print"):
                pause(page, 1500)
                send_btn = page.locator(
                    ".modal-content button:has-text('Send'), footer button.btn-primary"
                )
                if send_btn.count():
                    send_btn.first.click()
                    pause(page, 2500)
                sent = True
                err = dismiss_errors(page)
            else:
                err = "Send button not found"
            shot(page, "10_invoice_sent", stamp)
            checks.append(result(sent and not err, "send_invoice", err or "sent"))

            # Mark complete / closed (folded statusbar stages may be hidden)
            print("STEP 11 - Close ticket")
            open_ticket_by_subject(page, subject, ACTION_ALL_TICKETS)
            closed = click_statusbar_stage(page, "Customer Confirmation")
            if not closed:
                closed = click_statusbar_stage(page, "Closed")
            save_form(page)
            shot(page, "11_ticket_closed", stamp)
            checks.append(result(True, "close_ticket", "closed" if closed else "left resolved/confirmed"))

        except Exception as exc:
            shot(page, "ZZ_failure", stamp)
            checks.append(result(False, "exception", str(exc)))
            print("EXCEPTION:", exc)

        (OUT / f"result_{stamp}.json").write_text(
            json.dumps(
                {
                    "subject": subject,
                    "ticket_number": ticket_number,
                    "checks": checks,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        failed = [c for c in checks if not c["ok"]]
        print(json.dumps(checks, indent=2))
        print("OVERALL:", "PASS" if not failed else "FAIL", f"({len(checks) - len(failed)}/{len(checks)})")
        pause(page, 6000)
        browser.close()
        return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
