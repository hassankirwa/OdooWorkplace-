from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HelpdeskCustomerAsset(models.Model):
    _name = "helpdesk.customer.asset"
    _description = "Customer Product Asset"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "warranty_end desc, id desc"
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )
    partner_id = fields.Many2one(
        "res.partner", required=True, index=True, tracking=True, check_company=True
    )
    product_id = fields.Many2one(
        "product.product", required=True, index=True, tracking=True, check_company=True
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot/Serial Number",
        index=True,
        tracking=True,
        check_company=True,
        domain="[('product_id', '=', product_id)]",
    )
    sale_order_line_id = fields.Many2one(
        "sale.order.line", string="Source Sale Line", index=True, check_company=True
    )
    delivered_on = fields.Date(tracking=True)
    warranty_start = fields.Date(tracking=True)
    warranty_end = fields.Date(tracking=True)
    warranty_status = fields.Selection(
        [
            ("unknown", "Unknown"),
            ("not_started", "Not Started"),
            ("active", "Under Warranty"),
            ("expired", "Expired"),
        ],
        compute="_compute_warranty_status",
        search="_search_warranty_status",
    )
    notes = fields.Html()
    ticket_ids = fields.One2many("helpdesk.ticket", "customer_asset_id", string="Tickets")

    @api.depends("warranty_start", "warranty_end")
    def _compute_warranty_status(self):
        today = fields.Date.context_today(self)
        for asset in self:
            if not asset.warranty_start and not asset.warranty_end:
                asset.warranty_status = "unknown"
            elif asset.warranty_start and today < asset.warranty_start:
                asset.warranty_status = "not_started"
            elif not asset.warranty_end or today <= asset.warranty_end:
                asset.warranty_status = "active"
            else:
                asset.warranty_status = "expired"

    def _search_warranty_status(self, operator, value):
        today = fields.Date.context_today(self)
        domains = {
            "unknown": [("warranty_start", "=", False), ("warranty_end", "=", False)],
            "not_started": [("warranty_start", ">", today)],
            "active": [
                "|",
                ("warranty_start", "=", False),
                ("warranty_start", "<=", today),
                "|",
                ("warranty_end", "=", False),
                ("warranty_end", ">=", today),
            ],
            "expired": [("warranty_end", "<", today)],
        }
        domain = domains.get(value, [])
        return domain if operator == "=" else ["!"] + domain

    @api.constrains("warranty_start", "warranty_end")
    def _check_warranty_dates(self):
        for asset in self:
            if (
                asset.warranty_start
                and asset.warranty_end
                and asset.warranty_end < asset.warranty_start
            ):
                raise ValidationError(
                    self.env._("The warranty end date cannot precede its start date.")
                )

    @api.onchange("sale_order_line_id")
    def _onchange_sale_order_line_id(self):
        if self.sale_order_line_id:
            self.partner_id = self.sale_order_line_id.order_id.partner_id
            self.product_id = self.sale_order_line_id.product_id
            self.company_id = self.sale_order_line_id.company_id
