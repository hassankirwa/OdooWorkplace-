# TechServe Kenya — Demo walkthrough (~15–20 min)

Database: `odoo19techserve`  
Login: <http://localhost:8071/web/login?db=odoo19techserve>

Accounts and passwords: see [TECHSERVE_DEMO_USERS.md](TECHSERVE_DEMO_USERS.md).

Rebuild / upgrade from a fresh machine: [TECHSERVE_OPS.md](TECHSERVE_OPS.md).

## One-time prep

```powershell
cd odoo19
.\scripts\odoo_ctl.sh start

# Refresh users if needed (gitignored local script)
Get-Content .\scripts\setup_techserve_demo_users.py |
  .\.venv\Scripts\python.exe .\server\odoo-bin shell `
    --config .\config\odoo.conf -d odoo19techserve --no-http

# Seed DEMO/ story tickets, sites, assets
Get-Content .\scripts\setup_techserve_demo_story.py |
  .\.venv\Scripts\python.exe .\server\odoo-bin shell `
    --config .\config\odoo.conf -d odoo19techserve --no-http
```

Headed smoke (optional but recommended):

```powershell
python .\scripts\playwright_techserve_demo.py
```

## Story cast

| Role | Who | Use for |
|------|-----|---------|
| Guest | (no login) | Website report |
| Portal A | GreenMart | Own tickets, isolation |
| Portal B | AfyaCare | Other customer (blocked for A) |
| Creator | Ticket Intake | Phone/email intake |
| Agent / Manager | Service desk | Overview, assignment, work |

Seeded tickets (names start with `DEMO/`):

- **DEMO/GreenMart CCTV offline** — assigned, public reply + internal note
- **DEMO/GreenMart POS printer jam** — open, portal-visible
- **DEMO/AfyaCare Wi-Fi outage** — open (Customer A must not see)
- **DEMO/GreenMart UPS battery replaced** — resolved (+ timesheet/visit if modules installed)

## Walkthrough

### 1. Website guest report (3 min)

1. Open <http://localhost:8071/web/login?db=odoo19techserve> once (sets DB session), then <http://localhost:8071/>.
2. Confirm **TechServe Kenya** branding and **Report a problem**.
3. Open <http://localhost:8071/support/report>, submit as a guest (name, email, subject, description).
4. Confirm page shows a `TKT/…` reference.
5. Log in as **Helpdesk Manager** → Helpdesk → All Tickets → find the new guest ticket.

### 2. Portal Customer A (4 min)

1. Log in as **Portal Customer A**.
2. Open <http://localhost:8071/my/tickets>.
3. Open **DEMO/GreenMart CCTV offline** (or POS jam).
4. Confirm conversation shows the public reply, **not** `SECRET_INTERNAL_NOTE_DEMO`.
5. Post a short customer reply with the form at the bottom.

### 3. Isolation (2 min)

1. Still as Customer A, try opening the AfyaCare Wi-Fi ticket URL  
   `/my/tickets/<afyacare_ticket_id>` (id is in `logs/techserve_playwright_demo/story_ids.json`).
2. Expect redirect to `/my` (or no AfyaCare subject on the page).

### 4. Ticket Intake → Overview (5 min)

1. Log in as **Ticket Creator** → **Helpdesk → Ticket Intake → Create Ticket**.
2. Customer GreenMart, subject like `Walkthrough intake CCTV follow-up`, impact/urgency → submit.
3. Log in as **Helpdesk Manager** → **Helpdesk → Overview**.
4. Confirm Owl KPI cards load; click **Open** (or similar) to drill into the ticket list.
5. Optional: **Helpdesk → Analytics** still opens the vendor Chart.js dashboard.

### 5. Optional deep links (if modules installed)

- Open resolved UPS ticket → timesheet / field visit smart buttons.
- Knowledge: article **DEMO/Reset PoE switch for CCTV**.
- AI: Manager → Ask AI on a ticket (mock provider; no live OpenAI required).

## Done when

- Guest ticket visible to manager  
- Portal A sees own DEMO tickets without internal notes  
- Portal A cannot open AfyaCare ticket  
- Overview loads for manager  
- Intake creates a ticket for creator  
