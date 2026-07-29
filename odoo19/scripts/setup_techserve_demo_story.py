"""Idempotent TechServe demo story seed for odoo19techserve.

Creates GreenMart / AfyaCare sites, assets, and DEMO/ story tickets used by
TECHSERVE_DEMO_WALKTHROUGH.md and playwright_techserve_demo.py.

Run through the Odoo shell:

    Get-Content .\\odoo19\\scripts\\setup_techserve_demo_story.py |
        .\\odoo19\\.venv\\Scripts\\python.exe .\\odoo19\\server\\odoo-bin shell `
            --config .\\odoo19\\config\\odoo.conf `
            --database odoo19techserve `
            --no-http
"""

from odoo import fields


def first_or_create(model, domain, values):
    record = env[model].sudo().search(domain, limit=1)
    if record:
        return record
    return env[model].sudo().create(values)


def module_installed(name):
    return bool(
        env["ir.module.module"]
        .sudo()
        .search([("name", "=", name), ("state", "=", "installed")], limit=1)
    )


def user_by_login(login):
    return env["res.users"].sudo().search([("login", "=", login)], limit=1)


print("=== TechServe demo story seed ===")

company = env.company
if "TechServe" not in (company.name or ""):
    company.write({"name": "TechServe Kenya Ltd"})

agent = user_by_login("helpdesk.agent@demo.local")
manager = user_by_login("helpdesk.manager@demo.local")
customer_a = user_by_login("helpdesk.customer.a@demo.local")
customer_b = user_by_login("helpdesk.customer.b@demo.local")

if not customer_a or not customer_b:
    raise SystemExit(
        "Portal demo users missing. Run setup_techserve_demo_users.py first."
    )

greenmart = customer_a.partner_id.commercial_partner_id
afyacare = customer_b.partner_id.commercial_partner_id
print(f"GreenMart={greenmart.name} ({greenmart.id}) AfyaCare={afyacare.name} ({afyacare.id})")

team = env["helpdesk.team"].sudo().search([("name", "ilike", "Service Desk")], limit=1)
if not team:
    team = env["helpdesk.team"].sudo().search([], limit=1)
if team and agent and agent not in team.member_ids:
    team.write({"member_ids": [(4, agent.id)]})

category = env["helpdesk.category"].sudo().search([("active", "=", True)], limit=1)
ticket_type = env["helpdesk.ticket.type"].sudo().search([("active", "=", True)], limit=1)

# Sites + assets
site_gm = first_or_create(
    "helpdesk.site",
    [("name", "=", "DEMO/GreenMart Westlands"), ("partner_id", "=", greenmart.id)],
    {
        "name": "DEMO/GreenMart Westlands",
        "partner_id": greenmart.id,
        "company_id": company.id,
        "city": "Nairobi",
        "contact_partner_id": customer_a.partner_id.id,
        "opening_hours": "Mon–Sat 08:00–20:00",
        "team_id": team.id if team else False,
        "travel_zone": "nairobi",
    },
)
site_ac = first_or_create(
    "helpdesk.site",
    [("name", "=", "DEMO/AfyaCare Kilimani"), ("partner_id", "=", afyacare.id)],
    {
        "name": "DEMO/AfyaCare Kilimani",
        "partner_id": afyacare.id,
        "company_id": company.id,
        "city": "Nairobi",
        "contact_partner_id": customer_b.partner_id.id,
        "opening_hours": "Mon–Fri 07:00–19:00",
        "team_id": team.id if team else False,
        "travel_zone": "nairobi",
    },
)

asset_nvr = first_or_create(
    "helpdesk.asset",
    [("name", "=", "DEMO/GreenMart NVR-01"), ("partner_id", "=", greenmart.id)],
    {
        "name": "DEMO/GreenMart NVR-01",
        "partner_id": greenmart.id,
        "site_id": site_gm.id,
        "company_id": company.id,
        "asset_category": "nvr",
        "product_model": "Hikvision DS-7608",
        "serial_number": "DEMO-NVR-GM-001",
    },
)
asset_printer = first_or_create(
    "helpdesk.asset",
    [("name", "=", "DEMO/GreenMart POS Printer"), ("partner_id", "=", greenmart.id)],
    {
        "name": "DEMO/GreenMart POS Printer",
        "partner_id": greenmart.id,
        "site_id": site_gm.id,
        "company_id": company.id,
        "asset_category": "printer",
        "product_model": "Epson TM-T20III",
        "serial_number": "DEMO-POS-GM-001",
    },
)
print(f"sites={site_gm.id},{site_ac.id} assets={asset_nvr.id},{asset_printer.id}")


def ensure_ticket(name, partner, **extra):
    Ticket = env["helpdesk.ticket"].sudo()
    ticket = Ticket.search([("name", "=", name)], limit=1)
    vals = {
        "name": name,
        "partner_id": partner.id,
        "company_id": company.id,
        "channel": "web",
        "state": extra.pop("state", "new"),
        "description": extra.pop(
            "description", "TechServe demo story ticket (seeded)."
        ),
    }
    if category:
        vals["category_id"] = category.id
    if ticket_type:
        vals["ticket_type_id"] = ticket_type.id
    if team:
        vals["team_id"] = team.id
    vals.update(extra)
    if ticket:
        # Never overwrite partner; refresh safe fields.
        write_vals = {
            k: v
            for k, v in vals.items()
            if k not in ("name", "partner_id") and v not in (False, None, "")
        }
        ticket.write(write_vals)
    else:
        ticket = Ticket.create(vals)
    return ticket


# Story tickets
t_cctv = ensure_ticket(
    "DEMO/GreenMart CCTV offline",
    customer_a.partner_id,
    description=(
        "Westlands branch CCTV NVR unreachable since this morning. "
        "Guards report blank monitors."
    ),
    state="assigned",
    user_id=agent.id if agent else False,
    site_id=site_gm.id,
    asset_id=asset_nvr.id,
    priority="2",
)
t_pos = ensure_ticket(
    "DEMO/GreenMart POS printer jam",
    customer_a.partner_id,
    description="Checkout lane 2 thermal printer keeps jamming receipts.",
    state="new",
    site_id=site_gm.id,
    asset_id=asset_printer.id,
    priority="1",
)
t_wifi = ensure_ticket(
    "DEMO/AfyaCare Wi-Fi outage",
    customer_b.partner_id,
    description="Clinic Wi-Fi down on ward wing B. Staff cannot access EMR.",
    state="in_progress",
    user_id=agent.id if agent else False,
    site_id=site_ac.id,
    priority="2",
)

# Public + internal chatter on CCTV ticket
note = env.ref("mail.mt_note", raise_if_not_found=False)
comment = env.ref("mail.mt_comment", raise_if_not_found=False)
bodies = " ".join(t_cctv.message_ids.mapped("body") or [])
if "DEMO_PUBLIC_REPLY_CCTV" not in bodies:
    t_cctv.message_post(
        body="DEMO_PUBLIC_REPLY_CCTV: We are checking the NVR link and will update you shortly.",
        message_type="comment",
        subtype_xmlid="mail.mt_comment",
        author_id=agent.partner_id.id if agent else False,
    )
if "SECRET_INTERNAL_NOTE_DEMO" not in bodies:
    t_cctv.message_post(
        body="SECRET_INTERNAL_NOTE_DEMO: Suspect PoE switch reboot — do not share with customer.",
        message_type="comment",
        subtype_xmlid="mail.mt_note",
        author_id=agent.partner_id.id if agent else False,
    )

# Resolved ticket with optional timesheet / field visit
t_resolved = ensure_ticket(
    "DEMO/GreenMart UPS battery replaced",
    customer_a.partner_id,
    description="UPS battery bank replaced after overnight brownout.",
    state="resolved",
    user_id=agent.id if agent else False,
    site_id=site_gm.id,
    priority="1",
    resolved_date=fields.Datetime.now(),
)

if module_installed("helpdesk_timesheet") and "project.project" in env and agent:
    project = first_or_create(
        "project.project",
        [("name", "=", "DEMO/TechServe Support")],
        {
            "name": "DEMO/TechServe Support",
            "partner_id": greenmart.id,
            "allow_timesheets": True,
            "company_id": company.id,
        },
    )
    if hasattr(t_resolved, "project_id") and not t_resolved.project_id:
        t_resolved.project_id = project.id
    employee = agent.employee_id
    if not employee and "hr.employee" in env:
        employee = env["hr.employee"].sudo().create(
            {
                "name": agent.name,
                "user_id": agent.id,
                "company_id": company.id,
            }
        )
    if employee and "account.analytic.line" in env:
        existing_ts = env["account.analytic.line"].sudo().search(
            [
                ("name", "=", "DEMO/UPS battery swap"),
                ("helpdesk_ticket_id", "=", t_resolved.id),
            ],
            limit=1,
        ) if "helpdesk_ticket_id" in env["account.analytic.line"]._fields else False
        if existing_ts is False:
            existing_ts = env["account.analytic.line"].sudo().search(
                [("name", "=", "DEMO/UPS battery swap")], limit=1
            )
        if not existing_ts:
            ts_vals = {
                "name": "DEMO/UPS battery swap",
                "project_id": project.id,
                "employee_id": employee.id,
                "unit_amount": 1.5,
                "date": fields.Date.context_today(env.user),
            }
            if "helpdesk_ticket_id" in env["account.analytic.line"]._fields:
                ts_vals["helpdesk_ticket_id"] = t_resolved.id
            env["account.analytic.line"].sudo().create(ts_vals)
            print("timesheet linked")

if module_installed("helpdesk_field_service") and "helpdesk.field.visit" in env:
    Visit = env["helpdesk.field.visit"].sudo()
    visit = Visit.search([("ticket_id", "=", t_resolved.id)], limit=1)
    if not visit:
        project_fs = first_or_create(
            "project.project",
            [("name", "=", "DEMO/TechServe Field Service")],
            {
                "name": "DEMO/TechServe Field Service",
                "partner_id": greenmart.id,
                "company_id": company.id,
            },
        )
        visit_vals = {
            "ticket_id": t_resolved.id,
            "company_id": company.id,
            "project_id": project_fs.id,
            "state": "done",
        }
        if agent:
            visit_vals["technician_id"] = agent.id
        if "scheduled_start" in Visit._fields:
            visit_vals["scheduled_start"] = fields.Datetime.now()
        Visit.create(visit_vals)
        print("field visit linked")
    else:
        print(f"field visit already linked id={visit.id}")

if module_installed("helpdesk_knowledge") and "helpdesk.knowledge.article" in env:
    try:
        Article = env["helpdesk.knowledge.article"].sudo()
        article = Article.search(
            [("name", "=", "DEMO/Reset PoE switch for CCTV")], limit=1
        )
        if not article:
            art_vals = {"name": "DEMO/Reset PoE switch for CCTV"}
            if "company_id" in Article._fields:
                art_vals["company_id"] = company.id
            if "content" in Article._fields:
                art_vals["content"] = (
                    "<p>Power-cycle the PoE switch, wait 60s, confirm NVR cameras online.</p>"
                )
            if "body" in Article._fields:
                art_vals["body"] = art_vals.get("content", "PoE reset steps.")
            article = Article.create(art_vals)
        print(f"knowledge article id={article.id}")
    except Exception as exc:  # noqa: BLE001
        print(f"knowledge article skipped: {exc}")

# Export ids for Playwright
import json
from pathlib import Path

out = Path("logs/techserve_playwright_demo")
out.mkdir(parents=True, exist_ok=True)
payload = {
    "greenmart_partner_id": greenmart.id,
    "afyacare_partner_id": afyacare.id,
    "ticket_cctv_id": t_cctv.id,
    "ticket_cctv_number": t_cctv.ticket_number,
    "ticket_pos_id": t_pos.id,
    "ticket_pos_number": t_pos.ticket_number,
    "ticket_wifi_id": t_wifi.id,
    "ticket_wifi_number": t_wifi.ticket_number,
    "ticket_resolved_id": t_resolved.id,
    "overview_action_id": env.ref("helpdesk_core.action_helpdesk_overview").id,
    "intake_action_id": env.ref("helpdesk_core.action_helpdesk_ticket_intake").id,
}
(out / "story_ids.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
print("wrote", out / "story_ids.json")
print(
    "tickets:",
    t_cctv.ticket_number,
    t_pos.ticket_number,
    t_wifi.ticket_number,
    t_resolved.ticket_number,
)
env.cr.commit()
print("=== TechServe demo story seed done ===")
