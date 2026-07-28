{
    "name": "Helpdesk AI",
    "version": "19.0.1.0.0",
    "category": "Services/Helpdesk",
    "summary": "Provider-neutral AI assistance with human-approved suggestions only",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
        "helpdesk_knowledge",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/helpdesk_ai_rules.xml",
        "data/helpdesk_ai_data.xml",
        "views/helpdesk_ai_provider_views.xml",
        "views/helpdesk_ai_request_views.xml",
        "views/helpdesk_ai_suggestion_views.xml",
        "views/helpdesk_ticket_views.xml",
    ],
    "installable": True,
    "application": False,
}
