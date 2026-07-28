{
    "name": "Helpdesk Timesheets and Billing",
    "version": "19.0.1.0.0",
    "category": "Services/Helpdesk",
    "summary": "Project tasks, timesheets, entitlements, and delivered-hour billing",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
        "project",
        "hr_timesheet",
        "sale_timesheet",
        "sale_management",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/helpdesk_timesheet_rules.xml",
        "views/helpdesk_entitlement_views.xml",
        "views/helpdesk_ticket_views.xml",
        "views/project_task_views.xml",
    ],
    "installable": True,
    "application": False,
}
