from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare


class HelpdeskReturnRequest(models.Model):
    _name = "helpdesk.return.request"
    _description = "Helpdesk Return Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"
    _check_company_auto = True

    name = fields.Char(
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env._("New"),
    )
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )
    ticket_id = fields.Many2one(
        "helpdesk.ticket", required=True, index=True, tracking=True, check_company=True
    )
    partner_id = fields.Many2one(
        "res.partner",
        related="ticket_id.partner_id",
        store=True,
        index=True,
        check_company=True,
    )
    sale_order_id = fields.Many2one(
        "sale.order", string="Source Sale Order", tracking=True, check_company=True
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("approved", "Approved"),
            ("received", "Received"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
        index=True,
    )
    reason = fields.Text(required=True)
    line_ids = fields.One2many(
        "helpdesk.return.request.line", "request_id", string="Return Lines"
    )
    approved_by_id = fields.Many2one("res.users", readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    received_at = fields.Datetime(readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", self.env._("New")) == self.env._("New"):
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("helpdesk.return.request")
                    or self.env._("New")
                )
        return super().create(vals_list)

    def action_submit(self):
        for request in self:
            if not request.line_ids:
                raise UserError(self.env._("Add at least one return line."))
            request.line_ids._check_returnable_quantity()
        self.write({"state": "submitted"})

    def action_approve(self):
        self.mapped("line_ids")._check_returnable_quantity()
        self.write(
            {
                "state": "approved",
                "approved_by_id": self.env.user.id,
                "approved_at": fields.Datetime.now(),
            }
        )

    def action_receive(self):
        self.write({"state": "received", "received_at": fields.Datetime.now()})

    def action_reject(self):
        self.write({"state": "rejected"})

    def action_cancel(self):
        self.write({"state": "cancelled"})

    def action_reset_draft(self):
        self.write({"state": "draft"})


class HelpdeskReturnRequestLine(models.Model):
    _name = "helpdesk.return.request.line"
    _description = "Helpdesk Return Request Line"
    _check_company_auto = True

    request_id = fields.Many2one(
        "helpdesk.return.request",
        required=True,
        ondelete="cascade",
        index=True,
        check_company=True,
    )
    company_id = fields.Many2one(related="request_id.company_id", store=True)
    sale_order_line_id = fields.Many2one(
        "sale.order.line",
        string="Delivered Sale Line",
        required=True,
        check_company=True,
        domain="[('order_id', '=', parent.sale_order_id)]",
    )
    product_id = fields.Many2one(
        "product.product", related="sale_order_line_id.product_id", store=True
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot/Serial Number",
        check_company=True,
        domain="[('product_id', '=', product_id)]",
    )
    quantity = fields.Float(required=True, default=1.0, digits="Product Unit")
    delivered_quantity = fields.Float(
        related="sale_order_line_id.qty_delivered",
        string="Delivered",
        digits="Product Unit",
    )
    previously_returned_quantity = fields.Float(
        compute="_compute_previously_returned_quantity", digits="Product Unit"
    )
    returnable_quantity = fields.Float(
        compute="_compute_previously_returned_quantity", digits="Product Unit"
    )

    @api.depends(
        "sale_order_line_id",
        "sale_order_line_id.qty_delivered",
        "request_id.state",
    )
    def _compute_previously_returned_quantity(self):
        active_states = ("submitted", "approved", "received")
        for line in self:
            previous = 0.0
            if line.sale_order_line_id:
                domain = [
                    ("sale_order_line_id", "=", line.sale_order_line_id.id),
                    ("request_id.state", "in", active_states),
                    ("id", "!=", line.id),
                ]
                previous = sum(self.search(domain).mapped("quantity"))
            line.previously_returned_quantity = previous
            line.returnable_quantity = max(line.delivered_quantity - previous, 0.0)

    @api.constrains("quantity", "sale_order_line_id", "request_id")
    def _check_returnable_quantity(self):
        for line in self:
            if float_compare(
                line.quantity,
                0.0,
                precision_rounding=line.sale_order_line_id.product_uom_id.rounding,
            ) <= 0:
                raise ValidationError(
                    self.env._("The return quantity must be greater than zero.")
                )
            if float_compare(
                line.quantity,
                line.returnable_quantity,
                precision_rounding=line.sale_order_line_id.product_uom_id.rounding,
            ) > 0:
                raise ValidationError(
                    self.env._(
                        "You cannot return %(requested)s %(uom)s; only %(available)s "
                        "was delivered and remains returnable.",
                        requested=line.quantity,
                        available=line.returnable_quantity,
                        uom=line.sale_order_line_id.product_uom_id.name,
                    )
                )
