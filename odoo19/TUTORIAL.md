# Helpdesk Tutorial — Odoo 19 Manual Runbook

How tickets enter the system, how agents work them, and how Timesheets, After-Sales, and Field Service connect — with user stories you can check off yourself.

**Environment**

| Item | Value |
|---|---|
| URL | <http://localhost:8071/web/login?db=odoo19db> |
| Database | `odoo19db` |
| Admin | `hassankirwa@gmail.com` / `openpgpwd` |
| Demo users | See [`HELPDESK_DEMO_USERS.md`](HELPDESK_DEMO_USERS.md) |

**Installed stack**

| Module | Role |
|---|---|
| `support_helpdesk_ticket` | Vendor base (tickets, teams, SLA, portal, email, calls, social, knowledge) |
| `helpdesk_core` | Stages, multi-company foundations, native UX hardening |
| `helpdesk_timesheet` | Entitlements, project tasks, timers, analytic timesheets |
| `helpdesk_after_sales` | Customer assets, return (RMA) requests, repair links |
| `helpdesk_field_service` | On-site visits on Community project tasks |

---

## 1. Big picture

```text
 Channel / intake
        │
        ▼
   helpdesk.ticket  ── stages: Draft → New → Assigned → In Progress
        │                              → Waiting* → Resolved → Closed
        │
        ├── Chatter (customer conversation)
        ├── Work & Time  → Project task + timer + timesheets (+ entitlement)
        ├── After-Sales  → Asset → Return (RMA) → Repair order
        └── Field Visit  → Schedule → Dispatch → Travel → On site → Work → Done
```

*Waiting for Customer / Third Party pause SLA when configured.

---

## 2. Who does what (roles)

| Role | Login (demo) | Typical jobs |
|---|---|---|
| Administrator | `hassankirwa@gmail.com` | Install modules, full access |
| Helpdesk Manager | `helpdesk.manager@demo.local` | Teams, stages, SLA, approve RMA, dispatch oversight |
| Team Leader | `helpdesk.teamlead@demo.local` | Queue balance, dispatch visits |
| Agent / User | `helpdesk.agent@demo.local` | Own/team tickets, timer, visits, chatter |
| Billing Officer | `helpdesk.billing@demo.local` | Support entitlements / billing |
| Ticket Creator | `helpdesk.creator@demo.local` | Create only |
| Portal Customer A/B | `helpdesk.customer.a@demo.local` / `.b@` | Own portal tickets only |

Passwords are in `HELPDESK_DEMO_USERS.md`.

---

## 3. One-time setup (do once before your manual run)

Sign in as **Manager** or **Admin**.

### 3.1 Team

1. **Helpdesk → Configuration → Teams**
2. Open or create **Demo Support Team**
3. Set members (Agent, User, Team Leader) and team leader

### 3.2 Stages (`helpdesk_core`)

1. **Helpdesk → Configuration → Ticket Stages** (or Stages)
2. Confirm at least:

| Stage | Meaning |
|---|---|
| Draft | Optional pre-submit |
| New | Just received |
| Assigned | Has an owner |
| In Progress | Being worked |
| Waiting for Customer | SLA pause |
| Waiting for Third Party | SLA pause |
| Resolved | Fixed, awaiting close |
| Closed | Done |
| Cancelled | Invalid / duplicate |

### 3.3 Channel, category, type

1. **Configuration → Channels** — e.g. Phone, Email, Portal, Web
2. **Configuration → Categories / Ticket Types** — create a few demo values

### 3.4 Project for timesheets & visits

1. **Project** app → New project (e.g. **Helpdesk Support Project**)
2. Enable **Timesheets** / allow timesheets
3. Link later from the ticket Work & Time tab

### 3.5 Agent employee (required for timers)

Each user who starts a timer must be linked to an **HR Employee** (`Employees` → employee → Related User).

### 3.6 Optional: support entitlement

1. **Helpdesk → Configuration → Support Entitlements** (billing/manager)
2. New pack: customer **company**, project, dates, prepaid hours → **Activate**

### 3.7 Optional: sale order for returns

For RMA testing you need a Sale Order with **delivered quantity** on a product line for the same customer.

---

## 4. How tickets come in

Required on create (backend): **Subject**, **Customer**, **Channel** (plus defaults for priority/stage/company).

### 4.1 Manual (backend)

**Who:** Creator, Agent, Manager  

1. **Helpdesk → Tickets → New**
2. Fill Subject, Customer, Channel, Team, Category/Type
3. Save → ticket starts in **New** (or Draft if you chose Draft)
4. Use header actions / stage statusbar to progress

**Check:** Ticket number generated; appears in All Tickets / My Tickets.

### 4.2 Portal (customer)

**Who:** Portal Customer A  

1. Log in as portal user
2. Open Support / Helpdesk portal (Help Center / My Tickets)
3. Submit a ticket with subject + description
4. Log out; log in as Agent and find the ticket

**Check:** Ticket channel reflects portal/web; customer sees only their tickets.  
**Check isolation:** Customer B must **not** open Customer A’s ticket.

### 4.3 Email-to-ticket

**Who:** Manager configures; mail creates tickets  

1. On the **Team**, configure email alias / incoming mail (if mail server is set up)
2. Send an email to that alias
3. Ticket appears with email channel / chatter message

**Check:** Subject from email; partner matched or created; reply in chatter sends mail (if outgoing mail works).

> If mail is not configured in this DB, skip and mark as “blocked by infra,” not a helpdesk feature gap.

### 4.4 Call log

**Who:** Agent  

1. **Helpdesk → Call Logs → New** (or create from ticket)
2. Log caller, notes, outcome
3. Link / create ticket if the call needs follow-up

**Check:** Call appears on ticket / Operations.

### 4.5 Social media intake

**Who:** Agent / Manager  

1. **Helpdesk → Social Media → Posts / Platforms**
2. Convert or link a post into a ticket (per vendor flow)

**Check:** Ticket reference to social source exists.

### 4.6 Template / quick create

**Who:** Agent  

1. Use **Apply Template** on ticket form if templates exist  
2. Or Configuration → Templates first

---

## 5. Core ticket lifecycle (every ticket)

Use **Agent** on an open ticket.

| Step | Action | Expected |
|---|---|---|
| 1 | Open ticket | Form shows stage statusbar + header actions |
| 2 | **Assign to Me** / set assignee | Stage can move to **Assigned** |
| 3 | Move to **In Progress** / Start Progress | Work started |
| 4 | Reply in **chatter** (Send message) | Customer-visible thread |
| 5 | Add **internal note** | Not visible on portal |
| 6 | If blocked → **Waiting for Customer** | Waiting stage; SLA pause if configured |
| 7 | Resume → **In Progress** | Work continues |
| 8 | **Resolved** | Resolved stage / date set |
| 9 | **Closed** | Closed; folded in kanban |

**Smart buttons to notice:** Linked records, Status/Assignments/Notifications/Reminders counts, Hours, Returns, Repairs, Visits, Attachments, Articles.

**Do not expect:** Enterprise Helpdesk stages from Odoo Enterprise — this stack uses `helpdesk_core` stages + vendor state compatibility.

---

## 6. Timesheet / billing workflow (`helpdesk_timesheet`)

### Preconditions

- Ticket has a **Project** (or active **Entitlement** that supplies a project)
- Agent has an **Employee**
- Agent has Timesheets access (demo agents were granted this)

### Happy path

1. Open ticket → **Work & Time** tab  
2. Set **Entitlement** (optional) and/or **Project**, mark **Billable**  
3. Click **Create Task** (or **Start Timer**, which creates the task if missing)  
4. Click **Start Timer** → work → **Stop Timer**  
5. Confirm analytic timesheet line and Hours smart button  
6. Entitlement **remaining hours** decrease for billable time  
7. Invoicing of delivered hours uses standard **Sales / Timesheets** (sale order line), not a custom “Invoice” button on the ticket

### Checks

- [ ] Task linked both ways (ticket ↔ task)
- [ ] Timer creates timesheet with `helpdesk_ticket_id`
- [ ] Cannot silently burn more than prepaid hours unless **Allow overage**
- [ ] Portal customer never sees timesheet costs

---

## 7. After-sales workflow (`helpdesk_after_sales`)

### 7.1 Customer asset

1. **Helpdesk → Operations → Customer Assets → New**  
   Name, customer, product, optional lot, warranty dates  
2. On ticket, set **Asset**

**Check:** Warranty status shows active/expired/unknown; product appears on ticket.

### 7.2 Return request (RMA)

Preconditions: Sale Order for customer with **qty delivered** ≥ return qty.

1. Ticket **Returns** smart button (or **Operations → Returns**) → New  
2. Set Sale Order, reason, add line(s) with qty ≤ returnable  
3. **Submit** (Agent)  
4. **Approve** (Manager)  
5. **Mark Received**

States: `draft → submitted → approved → received` (or reject/cancel).

### 7.3 Repair

1. Ticket **Repairs** → New repair order (partner/product/asset defaults from ticket)  
2. Continue with **native Odoo Repair** confirm / under repair / done  

**Check:** Repair shows `helpdesk_ticket_id`; ticket repair count increments.

### Known gaps (do not treat as broken tickets)

- RMA does **not** auto-create stock return pickings  
- RMA does **not** auto-create credit notes / refunds  
- Repair is **linked**, not a full custom repair engine  

---

## 8. Field service workflow (`helpdesk_field_service`)

### Preconditions

- Ticket has **Project**
- Technician assigned
- Team Leader or Manager for **Dispatch**
- Completion report required; signature required unless you turn it off on the visit

### Happy path

1. On ticket → **Plan Field Visit** (or **Operations → Field Visits**)  
2. Set technician, scheduled start/end, instructions, optional materials → Save  
   (Creates a **project task** automatically)  
3. **Schedule**  
4. Leader/Manager → **Dispatch**  
5. Technician → **Start Travel** → **Arrived** → **Start Work**  
6. Open **Evidence & Completion** → fill completion report (+ signature if required)  
7. **Complete** → visit **Completed**; task marked done  

State chain (cannot skip):

```text
draft → scheduled → dispatched → travel → onsite → working → done
```

Cancel only from draft/scheduled/dispatched.

### Checks

- [ ] Visit task linked to ticket and visit  
- [ ] Dispatch blocked without technician / without leader-manager rights  
- [ ] Complete blocked without completion report (and signature if required)  
- [ ] Materials lines are informational; stock moves are not auto-consumed  

---

## 9. End-to-end manual run (one full story)

Use this as your single confirmation pass.

### Story: “Broken device needs remote diagnosis, on-site swap, and RMA”

| # | Actor | Action | Pass? |
|---|---|---|---|
| 1 | Admin/Manager | Confirm team, stages, channel, project, agent employee | ☐ |
| 2 | Billing/Manager | Create & activate 10h entitlement for customer company | ☐ |
| 3 | Sales (or Admin) | Confirm SO with delivered qty for customer product | ☐ |
| 4 | Portal Customer A | Submit portal ticket “Device won’t power on” | ☐ |
| 5 | Agent | Claim ticket, set team/project/entitlement, In Progress | ☐ |
| 6 | Agent | Public chatter reply + internal note | ☐ |
| 7 | Agent | Start Timer → Stop Timer; confirm hours | ☐ |
| 8 | Agent | Create asset on ticket; plan field visit | ☐ |
| 9 | Team Leader | Dispatch visit | ☐ |
| 10 | Agent | Travel → Arrive → Start Work → Complete visit | ☐ |
| 11 | Agent | Create RMA for 1 delivered unit → Submit | ☐ |
| 12 | Manager | Approve RMA → Mark Received | ☐ |
| 13 | Agent | Create linked Repair order | ☐ |
| 14 | Agent | Resolve → Close ticket | ☐ |
| 15 | Portal Customer A | Sees resolution/conversation; no internal note/timesheets | ☐ |
| 16 | Portal Customer B | Cannot open Customer A ticket | ☐ |

Optional extras on the same or another ticket:

| # | Action | Pass? |
|---|---|---|
| A | Create ticket manually from backend | ☐ |
| B | Create ticket from Call Log | ☐ |
| C | Email-to-ticket (if mail configured) | ☐ |
| D | Social post → ticket (if used) | ☐ |
| E | Waiting for Customer stage then resume | ☐ |
| F | SLA at-risk / breached menus show expected tickets | ☐ |
| G | Knowledge article link / suggestion | ☐ |

---

## 10. User stories (by persona)

### US-01 — Customer submits support request (portal)

**As a** portal customer  
**I want to** create and track my own tickets  
**So that** I get help without calling the office  

**Acceptance**

- Can create ticket when logged into portal  
- Sees own ticket list and conversation  
- Cannot see other customers’ tickets  
- Cannot see internal notes, costs, or timesheets  

### US-02 — Agent triages inbound ticket

**As an** agent  
**I want to** assign and progress tickets through stages  
**So that** work is visible and SLA can be tracked  

**Acceptance**

- Can open Unassigned / My Tickets  
- Can assign to self and move New → Assigned → In Progress  
- Can use Waiting stages when blocked  
- Can resolve and close  

### US-03 — Agent tracks billable time

**As an** agent  
**I want to** start/stop a timer on a ticket  
**So that** support hours are recorded against entitlement/project  

**Acceptance**

- Start/Stop Timer on ticket header  
- Timesheet line created on stop  
- Entitlement remaining updates when billable  
- Requires employee + project/task  

### US-04 — Billing officer manages prepaid support

**As a** billing officer  
**I want to** activate prepaid hour packs  
**So that** agents consume tracked support hours  

**Acceptance**

- Can create entitlement with company partner, project, hours, dates  
- Activate / cancel  
- Ticket can link entitlement  

### US-05 — Customer needs on-site technician

**As a** team leader  
**I want to** schedule and dispatch field visits  
**So that** technicians complete on-site work with evidence  

**Acceptance**

- Visit created from ticket with project  
- Strict milestone buttons  
- Completion requires report (+ signature if enabled)  
- Linked project task completes with visit  

### US-06 — Defective product return

**As a** manager  
**I want to** approve returns that do not exceed delivered qty  
**So that** RMA is controlled  

**Acceptance**

- Return lines limited by returnable qty  
- Submit → Approve → Receive  
- Reject/cancel available per rights  

### US-07 — Device needs repair

**As an** agent  
**I want to** open a repair from the ticket  
**So that** workshop work stays linked to the case  

**Acceptance**

- Repair created with ticket link  
- Native repair workflow usable  
- Ticket shows repair count  

### US-08 — Multi-channel intake

**As a** support org  
**I want** tickets from portal, email, phone, and social  
**So that** one queue handles all channels  

**Acceptance**

- Channel field set appropriately  
- Same lifecycle after creation  
- Source-specific records (call/social) link when used  

### US-09 — Manager monitors quality & SLA

**As a** manager  
**I want** dashboards and SLA queues  
**So that** I can unblock risk  

**Acceptance**

- Dashboard / SLA monitoring menus open  
- SLA At Risk / Breached filters usable when policies exist  

### US-10 — Security boundaries

**As an** administrator  
**I want** company and portal isolation  
**So that** data does not leak across customers/companies  

**Acceptance**

- Portal A ≠ Portal B tickets  
- Internal notes stay internal  
- Helpdesk groups separate creator vs agent vs manager  

---

## 11. Feature capture checklist (is it in this stack?)

Use this to confirm “all workflows are captured” vs “planned but not built.”

| Capability | Status in current DB modules |
|---|---|
| Manual ticket create | Yes (vendor) |
| Portal ticket create / track | Yes (vendor; hardened goals in core) |
| Email-to-ticket | Yes (vendor; needs mail config) |
| Call logs | Yes (vendor) |
| Social intake | Yes (vendor) |
| Teams / assignment / templates | Yes (vendor) |
| Configurable stages | Yes (`helpdesk_core`) |
| SLA policies / monitoring | Yes (vendor) |
| Knowledge articles | Yes (vendor) |
| Timers + timesheets + entitlements | Yes (`helpdesk_timesheet`) |
| Field visits on project tasks | Yes (`helpdesk_field_service`) |
| Assets + RMA + repair link | Yes (`helpdesk_after_sales`) |
| Auto stock return from RMA | **Not implemented** |
| Auto credit note / refund approval flow | **Not implemented** (vision only) |
| Versioned Helpdesk REST API | **Not in installed modules yet** (`helpdesk_api` planned) |
| Live chat → ticket | **Not installed** (`helpdesk_livechat` planned) |
| Telephony webhooks | **Not installed** (`helpdesk_telephony` planned) |
| AI assistance | **Not installed** (`helpdesk_ai` planned) |

If your manual run fails only on the “Not implemented / Not installed” rows, the core ticket → time → visit → RMA → repair story is still complete for what is shipped today.

---

## 12. Quick navigation map

| Need | Go to |
|---|---|
| All tickets | Helpdesk → Tickets → All Tickets |
| My work | Helpdesk → Tickets → My Tickets |
| Unassigned | Helpdesk → Tickets → Unassigned |
| Field visits | Helpdesk → Operations → Field Visits |
| Returns | Helpdesk → Operations → Returns |
| Assets | Helpdesk → Operations → Customer Assets |
| Repairs | Repairs app / ticket Repairs smart button |
| Entitlements | Helpdesk → Configuration → Support Entitlements |
| Stages | Helpdesk → Configuration → Ticket Stages |
| Teams / Channels / SLA | Helpdesk → Configuration → … |
| Demo passwords | `odoo19/HELPDESK_DEMO_USERS.md` |

---

## 13. Suggested order for your first manual day

1. Setup (section 3) — 15–20 min  
2. Portal intake + agent lifecycle (sections 4.2 + 5) — 20 min  
3. Timesheet timer (section 6) — 10 min  
4. Field visit full chain (section 8) — 15 min  
5. Asset + RMA + repair (section 7) — 20 min  
6. Isolation checks (Customer A vs B) — 10 min  
7. Tick section 9 table and section 11 gaps  

When that passes, the workflows that exist in this helpdesk custom stack are confirmed end-to-end.
