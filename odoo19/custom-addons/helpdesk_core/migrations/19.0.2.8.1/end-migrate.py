from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.helpdesk_core.hooks import _assign_apps_home_action

    _assign_apps_home_action(env)
