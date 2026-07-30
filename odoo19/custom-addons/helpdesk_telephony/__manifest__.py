{
    "name": "Helpdesk Telephony",
    "version": "19.0.1.0.1",
    "category": "Services/Helpdesk",
    "summary": "Provider-neutral telephony webhooks, caller matching, and click-to-call",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
        "phone_validation",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/helpdesk_telephony_rules.xml",
        "views/helpdesk_telephony_provider_views.xml",
        "views/helpdesk_call_log_views.xml",
        "views/helpdesk_ticket_views.xml",
    ],
    "installable": True,
    "application": False,
}
