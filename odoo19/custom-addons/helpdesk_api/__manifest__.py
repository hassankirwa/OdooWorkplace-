{
    "name": "Helpdesk API",
    "version": "19.0.1.0.0",
    "category": "Services/Helpdesk",
    "summary": "Versioned /api/v1/helpdesk REST API with bearer auth, idempotency, and webhooks",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/helpdesk_api_rules.xml",
        "data/helpdesk_api_data.xml",
        "views/helpdesk_api_views.xml",
    ],
    "installable": True,
    "application": False,
}
