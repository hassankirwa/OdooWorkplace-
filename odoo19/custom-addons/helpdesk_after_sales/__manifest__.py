{
    "name": "Helpdesk After-Sales",
    "version": "19.0.1.0.1",
    "category": "Services/Helpdesk",
    "summary": "Customer assets, warranties, returns, and repair links",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
        "sale_stock",
        "repair",
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/helpdesk_after_sales_rules.xml",
        "data/helpdesk_return_sequence.xml",
        "views/helpdesk_asset_views.xml",
        "views/helpdesk_return_views.xml",
        "views/helpdesk_ticket_views.xml",
        "views/repair_order_views.xml",
    ],
    "installable": True,
    "application": False,
}
