from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HelpdeskSupportEntitlement(models.Model):
    _name = "helpdesk.support.entitlement"
    _description = "Helpdesk Support Entitlement"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "end_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("active", "Active"),
            ("expired", "Expired"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        required=True,
        tracking=True,
        check_company=True,
        domain="[('is_company', '=', True)]",
    )
    start_date = fields.Date(required=True, default=fields.Date.context_today)
    end_date = fields.Date(required=True)
    prepaid_hours = fields.Float(required=True, tracking=True)
    consumed_hours = fields.Float(
        compute="_compute_hours",
        store=True,
        compute_sudo=True,
    )
    remaining_hours = fields.Float(
        compute="_compute_hours",
        store=True,
        compute_sudo=True,
    )
    allow_overage = fields.Boolean(
        help="Allow approved time to exceed the prepaid balance."
    )
    project_id = fields.Many2one(
        "project.project",
        required=True,
        check_company=True,
        domain="[('company_id', 'in', [False, company_id]), ('allow_timesheets', '=', True)]",
    )
    sale_order_id = fields.Many2one(
        "sale.order",
        check_company=True,
        domain="[('partner_id', 'child_of', partner_id), ('company_id', '=', company_id)]",
    )
    sale_order_line_id = fields.Many2one(
        "sale.order.line",
        check_company=True,
        domain="[('order_id', '=', sale_order_id), ('is_service', '=', True)]",
    )
    ticket_ids = fields.One2many(
        "helpdesk.ticket",
        "entitlement_id",
        string="Tickets",
    )

    @api.depends(
        "prepaid_hours",
        "ticket_ids.timesheet_line_ids.unit_amount",
        "ticket_ids.timesheet_line_ids.helpdesk_billable",
    )
    def _compute_hours(self):
        for entitlement in self:
            lines = entitlement.ticket_ids.timesheet_line_ids.filtered(
                "helpdesk_billable"
            )
            entitlement.consumed_hours = sum(lines.mapped("unit_amount"))
            entitlement.remaining_hours = (
                entitlement.prepaid_hours - entitlement.consumed_hours
            )

    @api.constrains("start_date", "end_date", "prepaid_hours")
    def _check_terms(self):
        for entitlement in self:
            if entitlement.end_date < entitlement.start_date:
                raise ValidationError(
                    self.env._("The entitlement end date cannot precede its start date.")
                )
            if entitlement.prepaid_hours < 0:
                raise ValidationError(
                    self.env._("Prepaid support hours cannot be negative.")
                )

    @api.constrains("remaining_hours", "allow_overage", "state")
    def _check_overage(self):
        for entitlement in self:
            if (
                entitlement.state == "active"
                and not entitlement.allow_overage
                and entitlement.remaining_hours < -0.00001
            ):
                raise ValidationError(
                    self.env._("This timesheet would exceed the prepaid support hours.")
                )

    def action_activate(self):
        self.write({"state": "active"})

    def action_cancel(self):
        self.write({"state": "cancelled"})
