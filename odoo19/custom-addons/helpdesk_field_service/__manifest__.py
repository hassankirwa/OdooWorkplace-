{
    "name": "Helpdesk Field Service",
    "version": "19.0.1.0.0",
    "category": "Services/Helpdesk",
    "summary": "Dispatch and execute on-site support visits on project tasks",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_timesheet",
        "stock",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/helpdesk_field_service_rules.xml",
        "data/helpdesk_field_visit_sequence.xml",
        "views/helpdesk_field_visit_views.xml",
        "views/helpdesk_ticket_views.xml",
        "views/project_task_views.xml",
    ],
    "installable": True,
    "application": False,
}
