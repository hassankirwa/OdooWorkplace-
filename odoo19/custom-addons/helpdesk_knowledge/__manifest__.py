{
    "name": "Helpdesk Knowledge Extensions",
    "version": "19.0.1.0.1",
    "category": "Services/Helpdesk",
    "summary": "Article review lifecycle, targeting, suggestions, and Help Center polish",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
        "support_helpdesk_ticket",
        "product",
    ],
    "data": [
        "data/helpdesk_knowledge_cron.xml",
        "views/helpdesk_knowledge_article_views.xml",
        "views/helpdesk_ticket_views.xml",
    ],
    "installable": True,
    "application": False,
}
