from odoo import fields, models


class RepairOrder(models.Model):
    _inherit = "repair.order"

    helpdesk_ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Helpdesk Ticket",
        index=True,
        tracking=True,
        check_company=True,
    )
    helpdesk_asset_id = fields.Many2one(
        "helpdesk.customer.asset",
        string="Customer Asset",
        related="helpdesk_ticket_id.customer_asset_id",
        store=True,
        check_company=True,
    )
