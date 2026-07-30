# Helpdesk demo accounts (Odoo 19)

> Demo credentials only. Passwords are stored in plain text by request.
> Do not expose this database to the internet or reuse these credentials in production.

Database: `odoo19db`

Login URL: <http://localhost:8071/web/login?db=odoo19db>

## System administrator

| Role | Login | Password | Notes |
|---|---|---|---|
| System Administrator | `hassankirwa@gmail.com` | `openpgpwd` | Display name is **Administrator**. Login is the email, not the literal string `Administrator`. DB master password in `odoo.conf` is also `openpgpwd`. |

Required ticket fields when creating from UI: **Subject**, **Customer**, **Channel**, **Priority**, **Status/stage**, **Company**.

## Helpdesk internal roles

| Role | Login | Password | Groups / intended access |
|---|---|---|---|
| Ticket Creator | `helpdesk.creator@demo.local` | `HdCreator@Demo19!` | Create tickets only |
| Helpdesk User | `helpdesk.user@demo.local` | `HdUser@Demo19!` | Assigned ticket work |
| Helpdesk Agent | `helpdesk.agent@demo.local` | `HdAgent@Demo19!` | Team ticket work |
| Team Leader | `helpdesk.teamlead@demo.local` | `HdTeamLead@Demo19!` | Lead Demo Support Team |
| Helpdesk Manager | `helpdesk.manager@demo.local` | `HdManager@Demo19!` | Full vendor helpdesk config |
| Billing Officer | `helpdesk.billing@demo.local` | `HdBilling@Demo19!` | Support billing + invoicing |
| Helpdesk Administrator | `helpdesk.admin@demo.local` | `HdAdmin@Demo19!` | All helpdesk extension admin |
| API User | `helpdesk.api@demo.local` | `HdApi@Demo19!` | Versioned Helpdesk API group |

## Portal customers

| Role | Login | Password | Intended access |
|---|---|---|---|
| Portal Customer A | `helpdesk.customer.a@demo.local` | `HdCustomerA@Demo19!` | Own tickets only |
| Portal Customer B | `helpdesk.customer.b@demo.local` | `HdCustomerB@Demo19!` | Own tickets only |

## Demo team

- Team name: **Demo Support Team**
- Members: Helpdesk User, Agent, Team Leader
- Team leader: Helpdesk Team Leader

## HR employees

Internal helpdesk users are linked to `hr.employee` (needed for **Start Timer** / timesheets):

| User | Employee |
|---|---|
| Helpdesk Manager | Yes |
| Helpdesk Team Leader | Yes |
| Helpdesk Agent | Yes |
| Helpdesk User | Yes |
| Helpdesk Billing Officer | Yes |
| Helpdesk Ticket Creator | Yes |
| Helpdesk Administrator | Yes |
| Helpdesk API User | No (internal technical account) |
| Portal Customer A/B | No (portal users, not employees) |

## Recreate or refresh users

```powershell
Get-Content .\odoo19\scripts\setup_helpdesk_demo_users.py |
    .\odoo19\.venv\Scripts\python.exe .\odoo19\server\odoo-bin shell `
        --config .\odoo19\config\odoo.conf `
        --database odoo19db `
        --no-http
```

## Installed helpdesk modules (on `odoo19db`)

- `support_helpdesk_ticket` (vendor base)
- `helpdesk_core`
- `helpdesk_timesheet`
- `helpdesk_after_sales`
- `helpdesk_field_service`

---

# Helpdesk workflow (how to use it)

## 0. Prerequisites

1. Start Odoo 19 (`odoo19\start.ps1` or your usual launcher).
2. Open <http://localhost:8071/web/login?db=odoo19db>.
3. Sign in as Administrator (`hassankirwa@gmail.com` / `openpgpwd`) or a helpdesk role above.
4. Confirm **Helpdesk** appears in the app switcher.

## 1. Configure once (Manager / Helpdesk Admin)

1. Open **Helpdesk → Configuration → Teams**.
2. Open **Demo Support Team** (or create your own) and confirm members.
3. Open **Helpdesk → Configuration → Stages** and confirm stages exist:
   Draft → New → Assigned → In Progress → Waiting for Customer → Waiting for Third Party → Resolved → Closed → Cancelled.
4. Optionally configure **SLA policies**, ticket types/categories, and automation under Configuration.
5. For billing/timesheets: ensure Project / Analytic Accounting dependencies are usable for the company.
6. For after-sales / field service: ensure Stock / Repair / Project are available as needed.

## 2. Customer intake

Use any of these channels:

1. **Backend**: Helpdesk → Tickets → New.
2. **Portal**: customer logs in → Support / Helpdesk portal → submit ticket.
3. **Email-to-ticket** (if alias configured on the team).

Minimum useful fields:

- Subject / description
- Customer (partner)
- Team
- Priority / type / category (if used)
- Stage starts at **New** (or Draft)

## 3. Agent daily workflow

1. Open **Helpdesk → Tickets → My Work** (or All / Unassigned).
2. Claim or assign the ticket (Assign to Me / set assignee / team).
3. Move stage:
   - **New** → **Assigned** → **In Progress**
4. Work the ticket:
   - Reply on **native chatter** (customer-visible messages)
   - Keep internal notes internal
   - Attach files as needed
5. If blocked:
   - **Waiting for Customer** or **Waiting for Third Party** (SLA pause stages from `helpdesk_core`)
6. Optional extensions while In Progress:
   - **Timesheets / Start Work** (`helpdesk_timesheet`)
   - **Field visit** (`helpdesk_field_service`)
   - **Return / repair** (`helpdesk_after_sales`)
7. Finish:
   - Stage **Resolved** → customer confirmation → **Closed**
   - Or **Cancelled** if invalid / duplicate

## 4. Team leader / manager workflow

1. Review Unassigned, SLA At Risk, and SLA Breached queues.
2. Rebalance workload across Demo Support Team members.
3. Escalate when needed; verify SLA calendars and holidays.
4. Audit portal isolation: Customer A must never see Customer B tickets.
5. Approve billing / refund-related actions with Billing Officer + finance rules.

## 5. Suggested smoke-test path

1. Admin installs/upgrades helpdesk modules (already installed on this DB).
2. Agent creates a ticket for Customer A on Demo Support Team.
3. Agent assigns self, moves to In Progress, posts a chatter reply.
4. Customer A opens portal and sees only their ticket.
5. Customer B cannot open Customer A’s ticket.
6. Agent starts a timesheet entry, then resolves and closes the ticket.
7. Manager opens Overview / reporting menus and verifies counts.

## 6. Role cheat-sheet

| Who | Typical actions |
|---|---|
| Ticket Creator | Create only |
| User / Agent | Own/team ticket handling, chatter, timers |
| Team Leader | Team queue, assignment, escalations, field-visit dispatch |
| Manager / Helpdesk Admin | Stages, teams, SLA, RMA approve, config |
| Billing Officer | Entitlements / delivered-hour billing |
| Portal customers | Create/view own tickets only |

---

# Operations workflows (Timesheet / After-Sales / Field Service)

Replay script:

```powershell
Get-Content .\odoo19\scripts\run_helpdesk_ops_demo.py |
    .\odoo19\.venv\Scripts\python.exe .\odoo19\server\odoo-bin shell `
        --config .\odoo19\config\odoo.conf `
        --database odoo19db `
        --no-http
```

## A. Timesheet process (`helpdesk_timesheet`)

Prerequisites:

1. Agent has Timesheets / Project / Analytic groups (demo users already updated).
2. Agent user is linked to an `hr.employee`.
3. A Project with **Allow Timesheets** exists.
4. Optional: Support Entitlement (prepaid hours) for the customer company.

UI steps:

1. **Helpdesk → Configuration → Support Entitlements** → New.
2. Set customer company, project, dates, prepaid hours → **Activate**.
3. Open ticket → Work & Time tab → set **Entitlement** / **Project** → mark **Billable**.
4. Click **Create Task** (or **Start Timer**, which also creates the task).
5. Click **Start Timer**, work, then **Stop Timer**.
6. Confirm analytic timesheet line appears; entitlement remaining hours decrease.
7. Invoice delivered hours later via standard Sale Timesheet / SO line flow.

## Verified demo result (live Playwright button drive)

On ticket `#81` (`LIVE UI ops 081132`):

| Flow | UI actions driven | Result |
|---|---|---|
| Timesheet | **Start Timer** → **Stop Timer** | Pass (after timer `default_state` fix) |
| After-sales RMA | **Submit** → **Approve** → **Mark Received** | `RMA/2026/00002` → **received** |
| Field visit | **Schedule** → **Dispatch** → **Start Travel** → **Arrived** → **Start Work** → fill report → **Complete** | `VISIT/2026/00002` → **Completed** |

Replay scripts:

```powershell
# Prep draft records
# (see odoo19/scripts/run_helpdesk_ops_demo.py for backend demo)

# Live UI button drive
python .\odoo19\scripts\playwright_helpdesk_live_drive.py
```

Bug fixed during live drive: Start Timer failed from the ticket form because form context injected `default_state='new'` into `helpdesk.ticket.timer`. `action_start_timer` now forces `state='running'`.

## B. After-sales process (`helpdesk_after_sales`)

Prerequisites:

1. Customer has a Sale Order with **delivered** quantity on a product line.
2. Optional: customer asset with warranty dates.

UI steps (Return / RMA):

1. **Helpdesk → Operations → Customer Assets** → create asset (product, partner, warranty).
2. On ticket, set **Asset**.
3. **Helpdesk → Operations → Return Requests** (or ticket **Returns** smart button) → New.
4. Link Sale Order, reason, add line(s) with qty ≤ returnable.
5. **Submit** → Manager **Approve** → **Receive**.

UI steps (Repair):

1. Ticket **Repairs** smart button → New repair order (ticket/partner/product/asset defaults).
2. Continue with native Odoo Repair confirm/done flow.

Verified demo result:

- Asset `Ops Device SN-OPS-001` warranty **active**
- RMA `RMA/2026/00001` → submitted → approved → **received**
- Repair `WH/RO/00001` linked to ticket `#80`

Gap note: this module links RMA/repair/assets; it does **not** auto-create stock return pickings or credit notes.

## C. Field service process (`helpdesk_field_service`)

Prerequisites:

1. Ticket has a **Project**.
2. Team Leader or Manager dispatches.
3. Completion needs report; if signature required, also signer + signature.

UI steps:

1. On ticket with project → **Plan Field Visit**.
2. Set technician, scheduled start/end, optional materials → Save (creates project task).
3. **Schedule** → Manager/Team Lead **Dispatch**.
4. Technician: **Start Travel** → **Arrive** → **Start Work**.
5. Fill completion report (+ signature if required) → **Complete**.
6. Visit becomes **done**; linked project task is marked done.

State chain (cannot skip):

`draft → scheduled → dispatched → travel → onsite → working → done`

Verified demo result:

- Visit `VISIT/2026/00001` completed to **done**
- Task state `1_done`, signed by `Helpdesk Ops Customer`
