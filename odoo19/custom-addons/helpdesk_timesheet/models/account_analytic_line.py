from odoo import api, fields, models


class AccountAnalyticLine(models.Model):
    _inherit = "account.analytic.line"

    helpdesk_ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Helpdesk Ticket",
        index=True,
        ondelete="set null",
        check_company=True,
    )
    helpdesk_billable = fields.Boolean(
        string="Billable Support Time",
        default=lambda self: bool(
            self.env.context.get("default_helpdesk_billable", False)
        ),
    )

    @api.onchange("helpdesk_ticket_id")
    def _onchange_helpdesk_ticket_id(self):
        if self.helpdesk_ticket_id:
            self.task_id = self.helpdesk_ticket_id.task_id
            self.project_id = self.helpdesk_ticket_id.project_id
            self.helpdesk_billable = self.helpdesk_ticket_id.billable
