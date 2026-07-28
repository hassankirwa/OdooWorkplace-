"""Run end-to-end Helpdesk Timesheet, After-Sales, and Field Service demos.

Usage (Odoo shell):

    Get-Content .\\odoo19\\scripts\\run_helpdesk_ops_demo.py |
        .\\odoo19\\.venv\\Scripts\\python.exe .\\odoo19\\server\\odoo-bin shell `
            --config .\\odoo19\\config\\odoo.conf `
            --database odoo19db `
            --no-http
"""

from base64 import b64encode
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError


def ref(xmlid, default=None):
    try:
        return env.ref(xmlid)
    except ValueError:
        return default


def ensure_employee(user):
    employee = user.employee_id
    if employee:
        return employee
    return env["hr.employee"].sudo().create(
        {
            "name": user.name,
            "user_id": user.id,
            "company_id": env.company.id,
        }
    )


def first_or_create(model, domain, values):
    record = env[model].sudo().search(domain, limit=1)
    if record:
        return record
    return env[model].sudo().create(values)


print("=== Helpdesk ops demo starting ===")

company = env.company
Users = env["res.users"].sudo()
agent = Users.search([("login", "=", "helpdesk.agent@demo.local")], limit=1)
manager = Users.search([("login", "=", "helpdesk.manager@demo.local")], limit=1)
team_lead = Users.search([("login", "=", "helpdesk.teamlead@demo.local")], limit=1)
admin = Users.browse(2)

if not agent or not manager:
    raise SystemExit("Helpdesk demo users missing. Run setup_helpdesk_demo_users.py first.")

ensure_employee(agent)
ensure_employee(manager)
ensure_employee(admin)
print("employees linked for agent/manager/admin")

partner = first_or_create(
    "res.partner",
    [("name", "=", "Helpdesk Ops Customer"), ("is_company", "=", True)],
    {
        "name": "Helpdesk Ops Customer",
        "is_company": True,
        "street": "12 Support Avenue",
        "city": "Nairobi",
        "email": "ops.customer@demo.local",
        "company_id": company.id,
    },
)

channel = env["helpdesk.channel"].sudo().search([], limit=1)
if not channel and "helpdesk.channel" in env:
    channel = env["helpdesk.channel"].sudo().create({"name": "Phone"})

category = env["helpdesk.category"].sudo().search([], limit=1)
if not category:
    category = env["helpdesk.category"].sudo().create({"name": "General Support"})

team = first_or_create(
    "helpdesk.team",
    [("name", "=", "Demo Support Team")],
    {
        "name": "Demo Support Team",
        "member_ids": [Command.set([agent.id, team_lead.id, manager.id])],
        "team_leader_id": team_lead.id,
    },
)

project = first_or_create(
    "project.project",
    [("name", "=", "Helpdesk Support Project")],
    {
        "name": "Helpdesk Support Project",
        "partner_id": partner.id,
        "allow_timesheets": True,
        "company_id": company.id,
    },
)
if not project.allow_timesheets:
    project.allow_timesheets = True

product = first_or_create(
    "product.product",
    [("name", "=", "Helpdesk Supported Device")],
    {
        "name": "Helpdesk Supported Device",
        "type": "consu",
        "is_storable": True,
        "list_price": 250.0,
        "company_id": False,
    },
)

# Sale order with delivered qty for RMA
order = first_or_create(
    "sale.order",
    [
        ("partner_id", "=", partner.id),
        ("client_order_ref", "=", "HELPDESK-OPS-DEMO"),
    ],
    {
        "partner_id": partner.id,
        "company_id": company.id,
        "client_order_ref": "HELPDESK-OPS-DEMO",
        "order_line": [
            Command.create(
                {
                    "product_id": product.id,
                    "product_uom_qty": 2.0,
                    "price_unit": 250.0,
                }
            )
        ],
    },
)
sale_line = order.order_line[:1]
if sale_line.qty_delivered < 2.0:
    sale_line.qty_delivered = 2.0
print(f"sale order {order.name} line delivered={sale_line.qty_delivered}")

# Ticket
ticket_vals = {
    "name": "Ops demo: timesheet / after-sales / field visit",
    "partner_id": partner.id,
    "team_id": team.id,
    "company_id": company.id,
    "project_id": project.id,
    "billable": True,
    "user_id": agent.id,
}
if category:
    ticket_vals["category_id"] = category.id
if channel:
    ticket_vals["channel_id"] = channel.id

ticket = env["helpdesk.ticket"].sudo().search(
    [("name", "=", ticket_vals["name"])], limit=1
)
if ticket:
    ticket.write({k: v for k, v in ticket_vals.items() if k != "name"})
else:
    ticket = env["helpdesk.ticket"].sudo().create(ticket_vals)
print(f"ticket id={ticket.id} stage={ticket.stage_id.name} project={ticket.project_id.name}")

# -------------------------------------------------------------------------
# 1) TIMESHEET
# -------------------------------------------------------------------------
print("\n=== 1) TIMESHEET ===")
entitlement = first_or_create(
    "helpdesk.support.entitlement",
    [("name", "=", "Ops Demo 10h Pack"), ("partner_id", "=", partner.id)],
    {
        "name": "Ops Demo 10h Pack",
        "partner_id": partner.id,
        "company_id": company.id,
        "project_id": project.id,
        "start_date": fields.Date.context_today(env.user),
        "end_date": fields.Date.context_today(env.user) + timedelta(days=90),
        "prepaid_hours": 10.0,
        "allow_overage": False,
    },
)
if entitlement.state == "draft":
    entitlement.action_activate()
print(f"entitlement {entitlement.name} state={entitlement.state} remaining={entitlement.remaining_hours}")

ticket.entitlement_id = entitlement.id
ticket.project_id = project.id
ticket.billable = True

if not ticket.task_id:
    ticket.action_create_task()
print(f"task id={ticket.task_id.id} name={ticket.task_id.name}")

# Start/stop timer as agent
agent_ticket = ticket.with_user(agent).sudo(False)
# elevated path: use sudo with agent env for employee check
agent_env = env(user=agent)
agent_ticket = agent_env["helpdesk.ticket"].browse(ticket.id)
# Ensure no running timer
running = env["helpdesk.ticket.timer"].sudo().search(
    [
        ("ticket_id", "=", ticket.id),
        ("user_id", "=", agent.id),
        ("state", "=", "running"),
    ]
)
if running:
    running.action_stop()

timer = agent_ticket.action_start_timer()
timer.sudo().write(
    {"started_at": fields.Datetime.now() - timedelta(hours=1, minutes=15)}
)
line = timer.action_stop()
print(
    f"timer stopped -> timesheet line id={line.id} hours={line.unit_amount} "
    f"billable={line.helpdesk_billable} ticket_hours={ticket.timesheet_hours} "
    f"entitlement_remaining={entitlement.remaining_hours}"
)

# -------------------------------------------------------------------------
# 2) AFTER-SALES
# -------------------------------------------------------------------------
print("\n=== 2) AFTER-SALES ===")
today = fields.Date.context_today(env.user)
asset = first_or_create(
    "helpdesk.customer.asset",
    [("name", "=", "Ops Device SN-OPS-001")],
    {
        "name": "Ops Device SN-OPS-001",
        "partner_id": partner.id,
        "product_id": product.id,
        "company_id": company.id,
        "sale_order_line_id": sale_line.id,
        "delivered_on": today - timedelta(days=10),
        "warranty_start": today - timedelta(days=10),
        "warranty_end": today + timedelta(days=355),
        "notes": "Demo asset for helpdesk after-sales workflow",
    },
)
ticket.asset_id = asset.id
print(f"asset {asset.name} warranty={asset.warranty_status}")

# Avoid duplicate active returns consuming qty: reuse draft/cancelled or create new
existing_return = env["helpdesk.return.request"].sudo().search(
    [
        ("ticket_id", "=", ticket.id),
        ("reason", "=", "Ops demo defective unit"),
        ("state", "in", ["draft", "submitted", "approved", "received"]),
    ],
    limit=1,
)
if existing_return and existing_return.state == "received":
    rma = existing_return
    print(f"reuse completed RMA {rma.name} state={rma.state}")
else:
    if existing_return and existing_return.state in ("submitted", "approved"):
        rma = existing_return
    elif existing_return and existing_return.state == "draft":
        rma = existing_return
        if not rma.line_ids:
            rma.write(
                {
                    "sale_order_id": order.id,
                    "line_ids": [
                        Command.create(
                            {
                                "sale_order_line_id": sale_line.id,
                                "quantity": 1.0,
                            }
                        )
                    ],
                }
            )
    else:
        rma = env["helpdesk.return.request"].sudo().create(
            {
                "ticket_id": ticket.id,
                "sale_order_id": order.id,
                "reason": "Ops demo defective unit",
                "line_ids": [
                    Command.create(
                        {
                            "sale_order_line_id": sale_line.id,
                            "quantity": 1.0,
                        }
                    )
                ],
            }
        )
    print(f"RMA {rma.name} state={rma.state} lines={len(rma.line_ids)}")
    if rma.state == "draft":
        rma.action_submit()
        print(f"RMA submitted -> {rma.state}")
    if rma.state == "submitted":
        rma.with_user(manager).action_approve()
        print(f"RMA approved by manager -> {rma.state} approved_by={rma.approved_by_id.name}")
    if rma.state == "approved":
        rma.action_receive()
        print(f"RMA received -> {rma.state} at={rma.received_at}")

# Repair linked to ticket
repair = env["repair.order"].sudo().search(
    [("helpdesk_ticket_id", "=", ticket.id)], limit=1
)
if not repair:
    repair_vals = {
        "product_id": product.id,
        "partner_id": partner.id,
        "helpdesk_ticket_id": ticket.id,
        "product_qty": 1.0,
        "company_id": company.id,
    }
    # Odoo 19 repair fields vary; create with minimal then confirm if possible
    repair = env["repair.order"].sudo().create(repair_vals)
print(
    f"repair id={repair.id} name={repair.name} state={repair.state} "
    f"ticket={repair.helpdesk_ticket_id.id} asset={getattr(repair, 'helpdesk_asset_id', False) and repair.helpdesk_asset_id.name}"
)
try:
    if hasattr(repair, "action_validate") and repair.state in ("draft", "confirmed"):
        # Prefer confirm if available
        pass
    if hasattr(repair, "action_confirm") and repair.state == "draft":
        repair.action_confirm()
        print(f"repair confirmed -> {repair.state}")
except UserError as exc:
    print(f"repair confirm skipped: {exc}")

print(f"ticket return_count={ticket.return_request_count} repair_count={ticket.repair_order_count}")

# -------------------------------------------------------------------------
# 3) FIELD SERVICE
# -------------------------------------------------------------------------
print("\n=== 3) FIELD SERVICE ===")
start = fields.Datetime.now() + timedelta(hours=2)
visit = env["helpdesk.field.visit"].sudo().search(
    [
        ("ticket_id", "=", ticket.id),
        ("state", "not in", ["cancelled"]),
    ],
    limit=1,
    order="id desc",
)
if not visit:
    visit = env["helpdesk.field.visit"].sudo().create(
        {
            "ticket_id": ticket.id,
            "project_id": project.id,
            "company_id": company.id,
            "technician_id": agent.id,
            "scheduled_start": start,
            "scheduled_end": start + timedelta(hours=2),
            "signature_required": True,
            "instructions": "Diagnose device on site and replace defective unit if needed.",
        }
    )
else:
    visit.write(
        {
            "technician_id": agent.id,
            "scheduled_start": start,
            "scheduled_end": start + timedelta(hours=2),
            "signature_required": True,
        }
    )
print(f"visit {visit.name} state={visit.state} task={visit.task_id.id}")

# Material line (optional)
consu = first_or_create(
    "product.product",
    [("name", "=", "Field Service Spare Part")],
    {"name": "Field Service Spare Part", "type": "consu", "list_price": 25.0},
)
if not visit.material_line_ids:
    env["helpdesk.field.visit.material"].sudo().create(
        {
            "visit_id": visit.id,
            "product_id": consu.id,
            "planned_quantity": 1.0,
            "used_quantity": 1.0,
        }
    )

manager_visit = visit.with_user(manager)
if visit.state == "draft":
    manager_visit.action_schedule()
    print(f"visit scheduled -> {visit.state}")
if visit.state == "scheduled":
    manager_visit.action_dispatch()
    print(f"visit dispatched -> {visit.state} at={visit.dispatched_at}")
if visit.state == "dispatched":
    visit.action_start_travel()
    print(f"visit travel -> {visit.state}")
if visit.state == "travel":
    visit.action_arrive()
    print(f"visit onsite -> {visit.state}")
if visit.state == "onsite":
    visit.action_start_work()
    print(f"visit working -> {visit.state}")
if visit.state == "working":
    visit.write(
        {
            "completion_report": "<p>On-site diagnosis complete. Defective unit swapped. Customer signed off.</p>",
            "signed_by": "Helpdesk Ops Customer",
            "customer_signature": b64encode(b"ops-demo-signature"),
        }
    )
    visit.action_complete()
    print(
        f"visit done -> {visit.state} completed_at={visit.completed_at} "
        f"task_state={visit.task_id.state} signed_by={visit.signed_by}"
    )

print(f"ticket field_visit_count={ticket.field_visit_count}")

env.cr.commit()
print("\n=== COMMITTED ===")
print(
    {
        "ticket_id": ticket.id,
        "entitlement_id": entitlement.id,
        "timesheet_hours": ticket.timesheet_hours,
        "asset_id": asset.id,
        "rma_id": rma.id,
        "rma_state": rma.state,
        "repair_id": repair.id,
        "visit_id": visit.id,
        "visit_state": visit.state,
    }
)
