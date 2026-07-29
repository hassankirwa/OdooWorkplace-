# Odoo 19 custom add-ons

Primary focus: **TechServe Kenya** helpdesk suite on database `odoo19techserve`.

Ops checklist: [../TECHSERVE_OPS.md](../TECHSERVE_OPS.md)

## Helpdesk modules (tracked in git)

| Module | Role | Depends on (high level) |
|--------|------|-------------------------|
| `helpdesk_core` | Intake, stages, sites/assets, portal harden, Owl Overview | `support_helpdesk_ticket`, `web` |
| `helpdesk_website` | Branded Support Center + guest report form | `website`, `portal`, `helpdesk_core` |
| `helpdesk_timesheet` | Tasks, timers, entitlements, delivered-hour billing | `helpdesk_core`, `project`, `hr_timesheet`, `sale_timesheet` |
| `helpdesk_after_sales` | Customer assets, warranties, returns, repairs | `helpdesk_core`, `sale_stock`, `repair` |
| `helpdesk_field_service` | On-site visits on project tasks | `helpdesk_timesheet`, `stock` |
| `helpdesk_knowledge` | Article review, suggestions, Help Center polish | `helpdesk_core`, vendor knowledge |
| `helpdesk_livechat` | Live chat → ticket conversion | `helpdesk_core`, `im_livechat` |
| `helpdesk_telephony` | Provider-neutral call webhooks | `helpdesk_core`, `phone_validation` |
| `helpdesk_api` | `/api/v1/helpdesk` REST + webhooks | `helpdesk_core` |
| `helpdesk_ai` | Provider-neutral AI suggestions (human-approved) | `helpdesk_core`, `helpdesk_knowledge` |

## Vendor base (local only — not in git)

| Module | Role |
|--------|------|
| `support_helpdesk_ticket` | Purchased WebbyCrown helpdesk; required by all `helpdesk_*` extensions |

Restore this folder under `custom-addons/` before install. See [../../LOCAL_ONLY.md](../../LOCAL_ONLY.md).

## Install order

```text
support_helpdesk_ticket
  → helpdesk_core
      → helpdesk_website
      → helpdesk_timesheet → helpdesk_field_service
      → helpdesk_after_sales
      → helpdesk_knowledge → helpdesk_ai
      → helpdesk_livechat
      → helpdesk_telephony
      → helpdesk_api
```

## Other addons in this folder (not TechServe helpdesk)

May exist locally and are **gitignored** or unrelated:

- `muk_web_*` — MuK Community backend theme (used with `odoo19db` showcase)
- `openeducat_*` / `openeducat_launcher` — OpenEduCat on `odoo19db`
- Marketplace / legacy modules — do not treat as part of the TechServe helpdesk delivery sequence

## Place new modules here

Drop Odoo 19-compatible custom modules under this directory and ensure
`addons_path` in `config/odoo.conf` includes `…/odoo19/custom-addons`.
