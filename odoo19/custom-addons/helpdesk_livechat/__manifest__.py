{
    "name": "Helpdesk Live Chat",
    "version": "19.0.1.0.0",
    "category": "Services/Helpdesk",
    "summary": "Convert unresolved live chats into helpdesk tickets with transcript",
    "author": "Hassan Kirwa",
    "license": "LGPL-3",
    "depends": [
        "helpdesk_core",
        "im_livechat",
    ],
    "data": [
        "views/discuss_channel_views.xml",
        "views/helpdesk_ticket_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "helpdesk_livechat/static/src/core/channel_commands.js",
        ],
    },
    "installable": True,
    "application": False,
}
