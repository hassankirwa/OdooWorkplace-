from odoo import fields, models


class ResGroups(models.Model):
    _inherit = "res.groups"

    def _apply_group_helpdesk_api_defaults(self):
        """Ensure API group implies internal helpdesk user access."""
        api_group = self.env.ref("helpdesk_core.group_helpdesk_api", raise_if_not_found=False)
        user_group = self.env.ref(
            "support_helpdesk_ticket.group_helpdesk_user", raise_if_not_found=False
        )
        if api_group and user_group and user_group not in api_group.implied_ids:
            api_group.implied_ids = [(4, user_group.id)]
