{
    "name": "Helpdesk Website Support Center",
    "version": "19.0.1.0.0",
    "category": "Website/Website",
    "summary": "TechServe Kenya branded website Support Center and public ticket intake",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "website",
        "portal",
        "helpdesk_core",
    ],
    "data": [
        "views/website_templates.xml",
        "views/support_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "helpdesk_website/static/src/scss/techserve_support.scss",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
