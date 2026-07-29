# Local Odoo workspace

**Odoo 19 TechServe helpdesk** (`odoo19techserve`): install/upgrade checklist in
[`odoo19/TECHSERVE_OPS.md`](odoo19/TECHSERVE_OPS.md); live demo script in
[`odoo19/TECHSERVE_DEMO_WALKTHROUGH.md`](odoo19/TECHSERVE_DEMO_WALKTHROUGH.md).
Credentials stay local — see [`LOCAL_ONLY.md`](LOCAL_ONLY.md).

This workspace keeps each Odoo release self-contained:

```text
odoo17/
  .venv/
  config/odoo.conf
  custom-addons/
  data/
  logs/
  server/
  start.ps1
odoo18/
  .venv/
  config/odoo.conf
  custom-addons/
  data/
  logs/
  server/
  start.ps1
odoo19/
  .venv/
  config/odoo.conf
  custom-addons/
  data/
  logs/
  server/
  start.ps1
```

All three instances connect to PostgreSQL at `127.0.0.1:5433` using the dedicated
`odoo` login role.

- Odoo 17: <http://localhost:8069>
- Odoo 18: <http://localhost:8070>
- Odoo 19: <http://localhost:8071>

Odoo 19 only opens databases whose names begin with `odoo19`, preventing it
from loading databases belonging to earlier Odoo versions.

OpenEduCat ERP `19.0.1.0` is installed in the Odoo 19 `odoo19db` database.
The MuK Community Backend Theme for Odoo 19 is installed with its official
AppsBar, Chatter, Colors, Dialog, Group, and Refresh dependencies.

Role-based demo credentials are documented in `odoo19/DEMO_USERS.md`.

The local `openeducat_launcher` add-on exposes installed Course, Financial, and
Faculty features as MuK application tiles and normalizes the OpenEduCat tile
names used by the product showcase.

Start both in the background:

```powershell
.\start-all.ps1
```

Stop the instances started by that script:

```powershell
.\stop-all.ps1
```

To run one instance in the foreground, use `.\odoo17\start.ps1`,
`.\odoo18\start.ps1`, or `.\odoo19\start.ps1`.
