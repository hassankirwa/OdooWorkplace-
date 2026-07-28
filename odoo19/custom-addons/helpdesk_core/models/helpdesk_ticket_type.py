from odoo import fields, models


class HelpdeskTicketType(models.Model):
    _inherit = "helpdesk.ticket.type"

    allow_field_work = fields.Boolean(
        string="Allow Field Work",
        default=True,
        help="When enabled, agents may create field work orders from tickets of this type.",
    )
    billing_expected = fields.Boolean(
        string="Billing Expected",
        help="Hints billing review that chargeable work is expected for this type.",
    )
    approval_required = fields.Boolean(
        string="Customer Approval Required",
        help="Requires customer confirmation or quotation approval before closing.",
    )
    code = fields.Char(
        string="Code",
        index=True,
        help="Stable technical code for demo data and routing rules.",
    )
