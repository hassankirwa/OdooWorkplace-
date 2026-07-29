"""Print install state of TechServe helpdesk modules (current DB).

Usage (Odoo shell):

    Get-Content .\\odoo19\\scripts\\print_helpdesk_module_states.py |
        .\\odoo19\\.venv\\Scripts\\python.exe .\\odoo19\\server\\odoo-bin shell `
            --config .\\odoo19\\config\\odoo.conf `
            --database odoo19techserve `
            --no-http
"""

MODULES = [
    "support_helpdesk_ticket",
    "helpdesk_core",
    "helpdesk_website",
    "helpdesk_timesheet",
    "helpdesk_after_sales",
    "helpdesk_field_service",
    "helpdesk_knowledge",
    "helpdesk_livechat",
    "helpdesk_telephony",
    "helpdesk_api",
    "helpdesk_ai",
    "website",
    "portal",
    "project",
    "hr_timesheet",
    "im_livechat",
]

Module = env["ir.module.module"].sudo()
print(f"database={env.cr.dbname} company={env.company.name}")
print(f"{'module':<28} {'state':<14} version")
print("-" * 60)
for name in MODULES:
    mod = Module.search([("name", "=", name)], limit=1)
    if not mod:
        print(f"{name:<28} {'MISSING':<14}")
        continue
    print(f"{name:<28} {mod.state:<14} {mod.latest_version or ''}")

stack = [n for n in MODULES if n.startswith("helpdesk_") or n == "support_helpdesk_ticket"]
missing = [
    name
    for name in stack
    if not Module.search([("name", "=", name), ("state", "=", "installed")], limit=1)
]
if missing:
    print("\nNot installed (helpdesk stack):", ", ".join(missing))
else:
    print("\nAll helpdesk stack modules are installed.")
