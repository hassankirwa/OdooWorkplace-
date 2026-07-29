# What stays local (not in git)

This GitHub repo is **public**. These paths remain on your machine only
(see root `.gitignore`):

| Path | Why local |
|------|-----------|
| `*/.venv/` | Python environments |
| `*/server/` | Full Odoo source (clone upstream separately) |
| `*/data/`, `*/logs/`, `*/backups/` | Runtime filestore & logs |
| `*/config/odoo.conf` | DB / admin secrets — use `odoo.conf.example` |
| `*DEMO_USERS.md`, `TECHSERVE_DEMO_USERS.md` | Demo passwords |
| `*/scripts/setup_*demo_users.py` | Seed scripts with passwords |
| `*/custom-addons/support_helpdesk_ticket/` | Purchased vendor addon |
| `odoo17/`, `odoo18/` | Legacy trees (work continues on odoo19) |
| `muk_web_*`, `openeducat_*`, etc. | Third-party / large marketplace addons |
| `*.gif`, `*.zip`, `static/description` images | Marketing binaries |

Your local copies are **not deleted** by connecting git. After clone, restore
`odoo.conf`, venv, Odoo `server/`, vendor helpdesk, and any third-party addons before running.

Fresh install / upgrade / seed / verify for TechServe: [odoo19/TECHSERVE_OPS.md](odoo19/TECHSERVE_OPS.md).
