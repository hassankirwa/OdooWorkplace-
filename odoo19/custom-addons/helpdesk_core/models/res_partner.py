from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    helpdesk_company_ticket_access = fields.Boolean(
        string="Company-wide Helpdesk Access",
        help=(
            "Allow this portal contact to access tickets belonging to contacts under "
            "the same commercial entity."
        ),
        # Readable by portal for ir.rule / _portal_domain evaluation.
        # UI edit stays manager-only via the partner form view groups=.
    )
