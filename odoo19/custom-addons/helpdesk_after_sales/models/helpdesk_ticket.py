from odoo import api, fields, models


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    customer_asset_id = fields.Many2one(
        "helpdesk.customer.asset",
        string="Customer Asset",
        tracking=True,
        check_company=True,
        domain="[('partner_id', 'child_of', partner_id)]",
    )
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        related="customer_asset_id.product_id",
        store=True,
        readonly=False,
        tracking=True,
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot/Serial Number",
        related="customer_asset_id.lot_id",
        store=True,
        readonly=False,
        tracking=True,
    )
    warranty_status = fields.Selection(
        related="customer_asset_id.warranty_status", string="Warranty Status"
    )
    return_request_ids = fields.One2many(
        "helpdesk.return.request", "ticket_id", string="Returns"
    )
    return_request_count = fields.Integer(compute="_compute_after_sales_counts")
    repair_order_ids = fields.One2many(
        "repair.order", "helpdesk_ticket_id", string="Repairs"
    )
    repair_order_count = fields.Integer(compute="_compute_after_sales_counts")

    @api.depends("return_request_ids", "repair_order_ids")
    def _compute_after_sales_counts(self):
        for ticket in self:
            ticket.return_request_count = len(ticket.return_request_ids)
            ticket.repair_order_count = len(ticket.repair_order_ids)

    def action_view_returns(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "helpdesk_after_sales.action_helpdesk_return_request"
        )
        action["domain"] = [("ticket_id", "=", self.id)]
        action["context"] = {
            "default_ticket_id": self.id,
            "default_sale_order_id": False,
        }
        return action

    def action_view_repairs(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "repair.action_repair_order_tree"
        )
        action["domain"] = [("helpdesk_ticket_id", "=", self.id)]
        action["context"] = {
            "default_helpdesk_ticket_id": self.id,
            "default_partner_id": self.partner_id.id,
            "default_product_id": self.product_id.id,
            "default_lot_id": self.lot_id.id,
            "default_under_warranty": self.warranty_status == "active",
        }
        return action
