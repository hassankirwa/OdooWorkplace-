from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    project_id = fields.Many2one(
        "project.project",
        check_company=True,
        domain="[('company_id', 'in', [False, company_id]), ('allow_timesheets', '=', True)]",
    )
    task_id = fields.Many2one(
        "project.task",
        check_company=True,
        domain="[('project_id', '=', project_id)]",
        copy=False,
    )
    entitlement_id = fields.Many2one(
        "helpdesk.support.entitlement",
        string="Support Entitlement",
        check_company=True,
        domain="[('partner_id', 'child_of', commercial_partner_id), ('company_id', '=', company_id), ('state', '=', 'active')]",
    )
    sale_order_id = fields.Many2one(
        "sale.order",
        check_company=True,
        domain="[('partner_id', 'child_of', commercial_partner_id), ('company_id', '=', company_id)]",
    )
    sale_order_line_id = fields.Many2one(
        "sale.order.line",
        check_company=True,
        domain="[('order_id', '=', sale_order_id), ('is_service', '=', True)]",
    )
    billable = fields.Boolean(tracking=True)
    timesheet_line_ids = fields.One2many(
        "account.analytic.line",
        "helpdesk_ticket_id",
        string="Timesheets",
    )
    timesheet_hours = fields.Float(
        compute="_compute_timesheet_hours",
        store=True,
        compute_sudo=True,
    )
    billable_hours = fields.Float(
        compute="_compute_timesheet_hours",
        store=True,
        compute_sudo=True,
    )
    prepaid_hours_remaining = fields.Float(
        related="entitlement_id.remaining_hours",
    )
    contract_expiry_date = fields.Date(related="entitlement_id.end_date")
    active_timer_id = fields.Many2one(
        "helpdesk.ticket.timer",
        compute="_compute_active_timer",
    )
    sale_order_count = fields.Integer(compute="_compute_billing_counts")
    invoice_count = fields.Integer(compute="_compute_billing_counts")

    @api.depends("timesheet_line_ids.unit_amount", "timesheet_line_ids.helpdesk_billable")
    def _compute_timesheet_hours(self):
        for ticket in self:
            ticket.timesheet_hours = sum(ticket.timesheet_line_ids.mapped("unit_amount"))
            ticket.billable_hours = sum(
                ticket.timesheet_line_ids.filtered(
                    "helpdesk_billable"
                ).mapped("unit_amount")
            )

    def _compute_active_timer(self):
        timers = self.env["helpdesk.ticket.timer"].search(
            [
                ("ticket_id", "in", self.ids),
                ("user_id", "=", self.env.user.id),
                ("state", "=", "running"),
            ]
        )
        timer_by_ticket = {timer.ticket_id.id: timer for timer in timers}
        for ticket in self:
            ticket.active_timer_id = timer_by_ticket.get(ticket.id)

    def _compute_billing_counts(self):
        for ticket in self:
            orders = ticket.sale_order_id
            ticket.sale_order_count = 1 if orders else 0
            ticket.invoice_count = len(orders.invoice_ids) if orders else 0

    @api.onchange("entitlement_id")
    def _onchange_entitlement_id(self):
        if self.entitlement_id:
            self.project_id = self.entitlement_id.project_id
            self.sale_order_id = self.entitlement_id.sale_order_id
            self.sale_order_line_id = self.entitlement_id.sale_order_line_id
            self.billable = True

    def _ensure_billable_project(self, project):
        """Timesheet invoicing needs allow_billable on the project."""
        self.ensure_one()
        if not project:
            return project
        vals = {}
        if "allow_timesheets" in project._fields and not project.allow_timesheets:
            vals["allow_timesheets"] = True
        if "allow_billable" in project._fields and not project.allow_billable:
            vals["allow_billable"] = True
        if vals:
            project.sudo().write(vals)
        return project

    def action_create_task(self):
        self.ensure_one()
        if self.task_id:
            return self.action_view_task()
        project = self.project_id or self.entitlement_id.project_id
        if not project:
            raise ValidationError(
                self.env._("Select a timesheet-enabled project before creating a task.")
            )
        project = self._ensure_billable_project(project)
        task_vals = {
            "name": f"{self.ticket_number} - {self.name}",
            "project_id": project.id,
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            "helpdesk_ticket_id": self.id,
            "description": self.description,
        }
        if self.sale_order_line_id:
            task_vals["sale_line_id"] = self.sale_order_line_id.id
        if "allocated_hours" in self.env["project.task"]._fields:
            task_vals["allocated_hours"] = max(self.prepaid_hours_remaining, 0.0)
        task = self.env["project.task"].create(task_vals)
        self.write({"project_id": project.id, "task_id": task.id})
        return self.action_view_task()

    def action_view_task(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Support Task"),
            "res_model": "project.task",
            "res_id": self.task_id.id,
            "view_mode": "form",
        }

    def action_view_timesheets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Ticket Timesheets"),
            "res_model": "account.analytic.line",
            "view_mode": "list,form",
            "domain": [("helpdesk_ticket_id", "=", self.id)],
            "context": {
                "default_helpdesk_ticket_id": self.id,
                "default_project_id": self.project_id.id,
                "default_task_id": self.task_id.id,
                "default_helpdesk_billable": self.billable,
                "default_so_line": self.sale_order_line_id.id,
                "default_is_so_line_edited": True,
            },
        }

    def action_view_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(self.env._("This ticket has no linked sales order."))
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Sales Order"),
            "res_model": "sale.order",
            "res_id": self.sale_order_id.id,
            "view_mode": "form",
        }

    def action_view_invoices(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(self.env._("This ticket has no linked sales order."))
        invoices = self.sale_order_id.invoice_ids
        action = {
            "type": "ir.actions.act_window",
            "name": self.env._("Invoices"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("id", "in", invoices.ids)],
        }
        if len(invoices) == 1:
            action["view_mode"] = "form"
            action["res_id"] = invoices.id
        return action

    def _get_or_create_support_service_product(self):
        Product = self.env["product.product"].sudo()
        product = Product.search(
            [
                ("default_code", "=", "TECH-SUPPORT-HR"),
                ("company_id", "in", [False, self.company_id.id]),
            ],
            limit=1,
        )
        if product:
            return product
        hour_uom = self.env.ref("uom.product_uom_hour", raise_if_not_found=False)
        vals = {
            "name": "Technical Support Hour",
            "default_code": "TECH-SUPPORT-HR",
            "type": "service",
            "list_price": 5000.0,
            "standard_price": 2500.0,
            "invoice_policy": "delivery",
            "service_type": "timesheet",
            "service_tracking": "no",
            "company_id": self.company_id.id,
            "taxes_id": False,
        }
        if hour_uom:
            vals["uom_id"] = hour_uom.id
        return Product.create(vals)

    def action_create_sale_order(self):
        """Create a delivered-timesheet quotation for this ticket (billing role)."""
        self.ensure_one()
        if not self.env.user.has_group(
            "helpdesk_core.group_helpdesk_billing"
        ) and not self.env.user.has_group(
            "support_helpdesk_ticket.group_helpdesk_manager"
        ):
            raise AccessError(
                self.env._("Only billing officers can create support sales orders.")
            )
        if self.sale_order_id:
            return self.action_view_sale_order()
        if not self.partner_id:
            raise ValidationError(
                self.env._("Set a customer before creating a sales order.")
            )
        product = self._get_or_create_support_service_product()
        project = self.project_id or self.entitlement_id.project_id
        if project:
            project = self._ensure_billable_project(project)
        order = self.env["sale.order"].create(
            {
                "partner_id": self.commercial_partner_id.id or self.partner_id.id,
                "company_id": self.company_id.id,
                "origin": self.ticket_number,
                "client_order_ref": self.ticket_number,
            }
        )
        qty = self.entitlement_id.prepaid_hours if self.entitlement_id else 1.0
        line = self.env["sale.order.line"].create(
            {
                "order_id": order.id,
                "product_id": product.id,
                "product_uom_qty": max(qty, 1.0),
                "name": f"{self.ticket_number} - {self.name}",
            }
        )
        self.write(
            {
                "sale_order_id": order.id,
                "sale_order_line_id": line.id,
                "billable": True,
                "project_id": project.id if project else self.project_id.id,
            }
        )
        if self.entitlement_id and not self.entitlement_id.sale_order_id:
            self.entitlement_id.write(
                {
                    "sale_order_id": order.id,
                    "sale_order_line_id": line.id,
                }
            )
        return self.action_view_sale_order()

    def action_create_invoice(self):
        """Invoice delivered timesheet hours on the linked sales order."""
        self.ensure_one()
        if not self.env.user.has_group(
            "helpdesk_core.group_helpdesk_billing"
        ) and not self.env.user.has_group(
            "support_helpdesk_ticket.group_helpdesk_manager"
        ):
            raise AccessError(
                self.env._("Only billing officers can create invoices from tickets.")
            )
        if not self.sale_order_id:
            raise UserError(
                self.env._("Create or link a sales order before invoicing.")
            )
        order = self.sale_order_id
        if order.state in ("draft", "sent"):
            order.action_confirm()
        lines = self.timesheet_line_ids.filtered(
            lambda line: line.helpdesk_billable and not line.timesheet_invoice_id
        )
        for line in lines:
            vals = {}
            if self.sale_order_line_id and line.so_line != self.sale_order_line_id:
                vals["so_line"] = self.sale_order_line_id.id
                vals["is_so_line_edited"] = True
            if vals:
                line.write(vals)
        invoices = order._create_invoices()
        if not invoices:
            raise UserError(
                self.env._(
                    "No invoiceable amounts found. Log billable timesheets on the sales order line first."
                )
            )
        self.invalidate_recordset(["invoice_count"])
        if len(invoices) == 1:
            return {
                "type": "ir.actions.act_window",
                "name": self.env._("Invoice"),
                "res_model": "account.move",
                "res_id": invoices.id,
                "view_mode": "form",
            }
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Invoices"),
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("id", "in", invoices.ids)],
        }

    def action_start_timer(self):
        self.ensure_one()
        if not self.task_id:
            self.action_create_task()
        if not self.env.user.employee_id:
            raise ValidationError(
                self.env._("Your user must be linked to an employee to track time.")
            )
        return (
            self.env["helpdesk.ticket.timer"]
            .with_context(default_state="running")
            .create(
                {
                    "ticket_id": self.id,
                    "user_id": self.env.user.id,
                    "state": "running",
                }
            )
        )

    def action_stop_timer(self):
        self.ensure_one()
        timer = self.env["helpdesk.ticket.timer"].search(
            [
                ("ticket_id", "=", self.id),
                ("user_id", "=", self.env.user.id),
                ("state", "=", "running"),
            ],
            limit=1,
        )
        if not timer:
            raise ValidationError(self.env._("There is no running timer to stop."))
        timer.action_stop()
        return self.action_view_timesheets()
