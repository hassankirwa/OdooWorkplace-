from odoo import api, fields, models


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    livechat_channel_id = fields.Many2one(
        "discuss.channel",
        string="Live Chat Session",
        index=True,
        copy=False,
        domain="[('channel_type', '=', 'livechat')]",
        ondelete="set null",
    )
    livechat_channel_ids = fields.One2many(
        "discuss.channel",
        "helpdesk_ticket_id",
        string="Live Chat Sessions",
    )
    livechat_count = fields.Integer(compute="_compute_livechat_count")

    @api.depends("livechat_channel_id", "livechat_channel_ids")
    def _compute_livechat_count(self):
        for ticket in self:
            ticket.livechat_count = len(ticket.livechat_channel_ids) or (
                1 if ticket.livechat_channel_id else 0
            )

    def action_view_livechats(self):
        self.ensure_one()
        channels = self.livechat_channel_ids or self.livechat_channel_id
        action = {
            "type": "ir.actions.act_window",
            "name": self.env._("Live Chats"),
            "res_model": "discuss.channel",
            "view_mode": "list,form",
            "domain": [("id", "in", channels.ids)],
            "context": {"default_helpdesk_ticket_id": self.id},
        }
        if len(channels) == 1:
            action["view_mode"] = "form"
            action["res_id"] = channels.id
        return action
