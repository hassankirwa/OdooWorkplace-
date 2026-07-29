# TechServe Kenya — Ops checklist (Odoo 19)

Target database: **`odoo19techserve`**  
Control: `odoo19/scripts/odoo_ctl.sh` · HTTP: <http://localhost:8071>

Credentials and demo passwords live in local-only files — see [LOCAL_ONLY.md](../LOCAL_ONLY.md) and [TECHSERVE_DEMO_USERS.md](TECHSERVE_DEMO_USERS.md) (not in git).

Demo narrative: [TECHSERVE_DEMO_WALKTHROUGH.md](TECHSERVE_DEMO_WALKTHROUGH.md)

## Prerequisites

| Item | Notes |
|------|--------|
| PostgreSQL | `127.0.0.1:5433`, role `odoo` |
| Odoo 19 source | `odoo19/server/` (not in git — clone/install locally) |
| Python venv | `odoo19/.venv/` |
| Config | Copy [`config/odoo.conf.example`](config/odoo.conf.example) → `config/odoo.conf` and set secrets |
| Vendor addon | `custom-addons/support_helpdesk_ticket/` present locally (purchased; not in git) |
| `dbfilter` | `^odoo19.*$` so only `odoo19*` DBs bind |

```powershell
cd odoo19
.\scripts\odoo_ctl.sh status
```

## Recommended install order

Community apps are pulled in by module depends. Install / upgrade helpdesk addons in this order:

1. `support_helpdesk_ticket` (vendor)
2. `helpdesk_core`
3. `helpdesk_website` (needs `website`)
4. `helpdesk_timesheet`
5. `helpdesk_after_sales`
6. `helpdesk_field_service` (after timesheet)
7. `helpdesk_knowledge`
8. `helpdesk_livechat`
9. `helpdesk_telephony`
10. `helpdesk_api`
11. `helpdesk_ai` (after knowledge)

Full inventory: [custom-addons/README.md](custom-addons/README.md)

## Fresh database

```powershell
cd odoo19
.\scripts\odoo_ctl.sh stop

# Create DB if needed (example — adjust for your Postgres tooling)
# createdb -h 127.0.0.1 -p 5433 -U odoo odoo19techserve

.\.venv\Scripts\python.exe .\server\odoo-bin -c .\config\odoo.conf `
  -d odoo19techserve -i base --stop-after-init

.\.venv\Scripts\python.exe .\server\odoo-bin -c .\config\odoo.conf `
  -d odoo19techserve `
  -i support_helpdesk_ticket,helpdesk_core,website,helpdesk_website,helpdesk_timesheet,helpdesk_after_sales,helpdesk_field_service,helpdesk_knowledge,helpdesk_livechat,helpdesk_telephony,helpdesk_api,helpdesk_ai `
  --stop-after-init

.\scripts\odoo_ctl.sh start
```

Rename company to **TechServe Kenya Ltd** if still default (also done by `helpdesk_core` post-init / story seed).

## Upgrade existing DB

```powershell
cd odoo19
.\scripts\odoo_ctl.sh stop

.\.venv\Scripts\python.exe .\server\odoo-bin -c .\config\odoo.conf `
  -d odoo19techserve `
  -u helpdesk_core,helpdesk_website,helpdesk_timesheet,helpdesk_after_sales,helpdesk_field_service,helpdesk_knowledge,helpdesk_livechat,helpdesk_telephony,helpdesk_api,helpdesk_ai `
  --stop-after-init

.\scripts\odoo_ctl.sh start
```

Narrow `-u` to modules you actually changed when iterating.

Check states:

```powershell
Get-Content .\scripts\print_helpdesk_module_states.py |
  .\.venv\Scripts\python.exe .\server\odoo-bin shell `
    --config .\config\odoo.conf -d odoo19techserve --no-http
```

## Seed

```powershell
# Users (local/gitignored — restore from your secure copy)
Get-Content .\scripts\setup_techserve_demo_users.py |
  .\.venv\Scripts\python.exe .\server\odoo-bin shell `
    --config .\config\odoo.conf -d odoo19techserve --no-http

# DEMO/ story tickets, sites, assets
Get-Content .\scripts\setup_techserve_demo_story.py |
  .\.venv\Scripts\python.exe .\server\odoo-bin shell `
    --config .\config\odoo.conf -d odoo19techserve --no-http
```

## Verify

```powershell
cd odoo19
python .\scripts\playwright_techserve_demo.py
```

Then walk [TECHSERVE_DEMO_WALKTHROUGH.md](TECHSERVE_DEMO_WALKTHROUGH.md) (~15–20 min).

Useful extras:

| Script | Purpose |
|--------|---------|
| `playwright_techserve_website.py` | Website + portal create |
| `playwright_techserve_hardening.py` | Portal isolation / privacy export |
| `playwright_techserve_overview_analytics.py` | Overview + Analytics menus |

## Troubleshooting

| Symptom | Check |
|---------|--------|
| Public `/` or `/support` 404 | Hit `/web/login?db=odoo19techserve` once to bind the DB session |
| Module `to upgrade` stuck | Ensure manifest exists; `-u` that module; check log for ParseError |
| Portal 500 on vendor templates | Use TechServe portal routes (`helpdesk_core` / `helpdesk_website`) |
| Cron noise on other DBs | Ignore `odoo18db` / non-19 bases; keep `dbfilter` |

## Git / public repo

Tracked helpdesk work lives on branch **`development`**:  
https://github.com/hassankirwa/OdooWorkplace-

Do not commit `odoo.conf`, demo password docs/scripts, vendor `support_helpdesk_ticket`, or `server/` / `.venv/`.
