# TechServe Kenya — Helpdesk demo accounts (Odoo 19)

> Demo credentials only. Passwords are stored in plain text by request.
> Do not expose this database to the internet or reuse these credentials in production.

Ops checklist (install / upgrade / seed / verify): [TECHSERVE_OPS.md](TECHSERVE_OPS.md)

Database: `odoo19techserve`

Login URL: <http://localhost:8071/web/login?db=odoo19techserve>

Website (open login with `db=` once so the session picks this database):

- Home: <http://localhost:8071/>
- Support Center: <http://localhost:8071/support>
- Report a problem: <http://localhost:8071/support/report>
- My tickets (portal): <http://localhost:8071/my/tickets>

Company: **TechServe Kenya Ltd**

## System administrator

| Role | Login | Password | Notes |
|---|---|---|---|
| System Administrator | `hassankirwa@gmail.com` | `openpgpwd` | DB master password in `odoo.conf` is also `openpgpwd`. |

## Helpdesk internal roles

| Role | Login | Password | Groups / intended access |
|---|---|---|---|
| Ticket Creator | `helpdesk.creator@demo.local` | `HdCreator@Demo19!` | Ticket Intake only (create + read own) |
| Helpdesk User | `helpdesk.user@demo.local` | `HdUser@Demo19!` | Assigned ticket work |
| Helpdesk Agent | `helpdesk.agent@demo.local` | `HdAgent@Demo19!` | Team ticket work |
| Team Leader | `helpdesk.teamlead@demo.local` | `HdTeamLead@Demo19!` | Lead Service Desk L1 |
| Helpdesk Manager | `helpdesk.manager@demo.local` | `HdManager@Demo19!` | Full vendor helpdesk config |
| Billing Officer | `helpdesk.billing@demo.local` | `HdBilling@Demo19!` | Billing group |
| Helpdesk Administrator | `helpdesk.admin@demo.local` | `HdAdmin@Demo19!` | Extension admin |
| API User | `helpdesk.api@demo.local` | `HdApi@Demo19!` | API group |

## Portal customers

| Role | Login | Password | Customer |
|---|---|---|---|
| Portal Customer A | `helpdesk.customer.a@demo.local` | `HdCustomerA@Demo19!` | GreenMart Retail Ltd |
| Portal Customer B | `helpdesk.customer.b@demo.local` | `HdCustomerB@Demo19!` | AfyaCare Medical Centre |

## Website + Portal Intake

Module: `helpdesk_website` (depends on `website` + `helpdesk_core`).

- Guests submit at **/support/report** → creates `helpdesk.ticket` (`channel=web`) immediately.
- Signed-in customers are sent to **/my/tickets/new**.
- Vendor **/support/ticket** redirects to **/support/report**.
- Portal list/detail/reply/privacy use Community-safe TechServe templates (vendor QWeb ternaries broken on Odoo 19).
- Internal notes never appear on portal pages or privacy export.

Headed walkthroughs:

```powershell
cd odoo19
python .\scripts\playwright_techserve_hardening.py
python .\scripts\playwright_techserve_website.py
```

## Demo polish (Step 3)

End-to-end story pack for live demos:

- Seed: [`scripts/setup_techserve_demo_story.py`](scripts/setup_techserve_demo_story.py) → `DEMO/` tickets, sites, assets
- Operator script: [`TECHSERVE_DEMO_WALKTHROUGH.md`](TECHSERVE_DEMO_WALKTHROUGH.md) (~15–20 min)
- Master headed smoke: [`scripts/playwright_techserve_demo.py`](scripts/playwright_techserve_demo.py)

```powershell
cd odoo19
Get-Content .\scripts\setup_techserve_demo_story.py |
  .\.venv\Scripts\python.exe .\server\odoo-bin shell --config .\config\odoo.conf -d odoo19techserve --no-http
python .\scripts\playwright_techserve_demo.py
```

## Ticket Intake (Sprint 1)

Menu: **Helpdesk → Ticket Intake → Create Ticket**

Creators use the intake wizard (customer, request, type/channel, impact/urgency). After submit they only see **My Submitted Tickets** (read-only).

Priority is calculated from impact + urgency (P1–P4). Agents may override with a reason.

## Overview + Analytics (Community)

- **Helpdesk → Overview** — Owl work queue (clickable KPIs, stage/SLA, team workload). Custom Community client action.
- **Helpdesk → Analytics** — existing vendor Chart.js analytics dashboard (trends / distributions).

No Enterprise Spreadsheet Dashboards required.

Headed walkthrough:

```powershell
cd odoo19
python .\scripts\playwright_techserve_overview_analytics.py
```

## Stages

New → Acknowledged → Triage → In Progress → Resolved → Customer Confirmation → Closed

Waiting: Customer / Vendor / Parts / Approval / Scheduled for Field Visit

Exceptions: Cancelled / Duplicate / Rejected

## Recreate or refresh users

```powershell
Get-Content .\odoo19\scripts\setup_techserve_demo_users.py |
    .\odoo19\.venv\Scripts\python.exe .\odoo19\server\odoo-bin shell `
        --config .\odoo19\config\odoo.conf `
        --database odoo19techserve `
        --no-http
```

## Installed helpdesk modules

See also [TECHSERVE_OPS.md](TECHSERVE_OPS.md) and [custom-addons/README.md](custom-addons/README.md).

- `support_helpdesk_ticket` — vendor base (local only)
- `helpdesk_core` — intake, stages, sites/assets, portal harden, Overview
- `helpdesk_website` — Support Center / public report
- `helpdesk_timesheet` — tasks, timers, entitlements, billing
- `helpdesk_after_sales` — assets, warranties, returns, repairs
- `helpdesk_field_service` — on-site visits
- `helpdesk_knowledge` — articles / Help Center polish
- `helpdesk_livechat` — chat → ticket
- `helpdesk_telephony` — call webhooks
- `helpdesk_api` — REST `/api/v1/helpdesk`
- `helpdesk_ai` — AI suggestions (human-approved)
