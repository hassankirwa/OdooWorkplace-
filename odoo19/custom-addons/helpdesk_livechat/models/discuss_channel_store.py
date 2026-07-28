from odoo.addons.mail.tools.discuss import Store
from odoo import fields, models
from odoo.tools.translate import _


class DiscussChannel(models.Model):
    _inherit = "discuss.channel"

    def _get_livechat_session_fields_to_store(self):
        fields_to_store = super()._get_livechat_session_fields_to_store()
        if self.env["helpdesk.ticket"].has_access("read"):
            fields_to_store.append(Store.One("helpdesk_ticket_id", ["id", "display_name", "ticket_number"]))
        return fields_to_store
