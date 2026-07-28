from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HelpdeskFieldVisit(models.Model):
    _name = "helpdesk.field.visit"
    _description = "Helpdesk Field Visit"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "scheduled_start desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        required=True,
        readonly=True,
        copy=False,
        default=lambda self: self.env._("New"),
    )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )
    ticket_id = fields.Many2one(
        "helpdesk.ticket",
        required=True,
        index=True,
        tracking=True,
        check_company=True,
        ondelete="restrict",
    )
    partner_id = fields.Many2one(
        "res.partner",
        related="ticket_id.partner_id",
        store=True,
        index=True,
        check_company=True,
    )
    project_id = fields.Many2one(
        "project.project",
        required=True,
        tracking=True,
        check_company=True,
        domain="[('company_id', 'in', [False, company_id])]",
    )
    task_id = fields.Many2one(
        "project.task",
        readonly=True,
        copy=False,
        index=True,
        check_company=True,
        ondelete="restrict",
    )
    technician_id = fields.Many2one(
        "res.users",
        string="Technician",
        tracking=True,
        check_company=True,
        domain="[('share', '=', False), ('active', '=', True)]",
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("scheduled", "Scheduled"),
            ("dispatched", "Dispatched"),
            ("travel", "Travelling"),
            ("onsite", "On Site"),
            ("working", "In Progress"),
            ("done", "Completed"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
        index=True,
    )
    scheduled_start = fields.Datetime(tracking=True, index=True)
    scheduled_end = fields.Datetime(tracking=True)
    dispatched_at = fields.Datetime(readonly=True, copy=False)
    travel_started_at = fields.Datetime(readonly=True, copy=False)
    arrived_at = fields.Datetime(readonly=True, copy=False)
    work_started_at = fields.Datetime(readonly=True, copy=False)
    completed_at = fields.Datetime(readonly=True, copy=False)
    travel_minutes = fields.Float(compute="_compute_durations")
    work_minutes = fields.Float(compute="_compute_durations")
    street = fields.Char()
    street2 = fields.Char()
    city = fields.Char()
    zip = fields.Char()
    state_id = fields.Many2one("res.country.state", string="Region/State")
    country_id = fields.Many2one("res.country")
    latitude = fields.Float(digits=(10, 7))
    longitude = fields.Float(digits=(10, 7))
    instructions = fields.Html()
    material_line_ids = fields.One2many(
        "helpdesk.field.visit.material", "visit_id", string="Materials"
    )
    photo_ids = fields.Many2many(
        "ir.attachment",
        "helpdesk_field_visit_attachment_rel",
        "visit_id",
        "attachment_id",
        string="Photos",
    )
    completion_report = fields.Html(copy=False)
    signature_required = fields.Boolean(default=True)
    customer_signature = fields.Binary(copy=False, attachment=True)
    signed_by = fields.Char(copy=False)
    signed_at = fields.Datetime(readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        visits = self.browse()
        for vals in vals_list:
            vals = dict(vals)
            ticket = self.env["helpdesk.ticket"].browse(vals.get("ticket_id"))
            if ticket:
                vals.setdefault("company_id", ticket.company_id.id)
                vals.setdefault("project_id", ticket.project_id.id)
                partner = ticket.partner_id
                vals.setdefault("street", partner.street)
                vals.setdefault("street2", partner.street2)
                vals.setdefault("city", partner.city)
                vals.setdefault("zip", partner.zip)
                vals.setdefault("state_id", partner.state_id.id)
                vals.setdefault("country_id", partner.country_id.id)
            if vals.get("name", self.env._("New")) == self.env._("New"):
                vals["name"] = (
                    self.env["ir.sequence"].next_by_code("helpdesk.field.visit")
                    or self.env._("New")
                )
            visit = super().create(vals)
            task = visit._create_field_task()
            visit.with_context(skip_field_task_sync=True).task_id = task
            visits |= visit
        return visits

    def write(self, vals):
        result = super().write(vals)
        if not self.env.context.get("skip_field_task_sync"):
            for visit in self.filtered("task_id"):
                task_vals = {}
                if "technician_id" in vals:
                    task_vals["user_ids"] = (
                        [Command.set([visit.technician_id.id])]
                        if visit.technician_id
                        else [Command.clear()]
                    )
                if "scheduled_end" in vals:
                    task_vals["date_deadline"] = visit.scheduled_end
                if task_vals:
                    visit.task_id.write(task_vals)
        return result

    def _create_field_task(self):
        self.ensure_one()
        return self.env["project.task"].create(
            {
                "name": f"{self.name} - {self.ticket_id.name}",
                "project_id": self.project_id.id,
                "partner_id": self.partner_id.id,
                "company_id": self.company_id.id,
                "helpdesk_ticket_id": self.ticket_id.id,
                "helpdesk_field_visit_id": self.id,
                "user_ids": (
                    [Command.set([self.technician_id.id])]
                    if self.technician_id
                    else False
                ),
                "date_deadline": self.scheduled_end,
                "description": self.instructions or self.ticket_id.description,
            }
        )

    @api.depends(
        "travel_started_at", "arrived_at", "work_started_at", "completed_at"
    )
    def _compute_durations(self):
        for visit in self:
            visit.travel_minutes = (
                max(
                    (visit.arrived_at - visit.travel_started_at).total_seconds()
                    / 60.0,
                    0.0,
                )
                if visit.travel_started_at and visit.arrived_at
                else 0.0
            )
            visit.work_minutes = (
                max(
                    (visit.completed_at - visit.work_started_at).total_seconds()
                    / 60.0,
                    0.0,
                )
                if visit.work_started_at and visit.completed_at
                else 0.0
            )

    @api.onchange("ticket_id")
    def _onchange_ticket_id(self):
        if self.ticket_id:
            self.company_id = self.ticket_id.company_id
            self.project_id = self.ticket_id.project_id
            partner = self.ticket_id.partner_id
            self.street = partner.street
            self.street2 = partner.street2
            self.city = partner.city
            self.zip = partner.zip
            self.state_id = partner.state_id
            self.country_id = partner.country_id

    @api.constrains("scheduled_start", "scheduled_end")
    def _check_schedule(self):
        for visit in self:
            if (
                visit.scheduled_start
                and visit.scheduled_end
                and visit.scheduled_end <= visit.scheduled_start
            ):
                raise ValidationError(
                    self.env._("The visit end must be later than its start.")
                )

    def _transition(self, expected_states, target_state, timestamp_field=None):
        now = fields.Datetime.now()
        for visit in self:
            if visit.state not in expected_states:
                raise UserError(
                    self.env._(
                        "%(visit)s cannot move from %(current)s to %(target)s.",
                        visit=visit.display_name,
                        current=visit.state,
                        target=target_state,
                    )
                )
            values = {"state": target_state}
            if timestamp_field:
                values[timestamp_field] = now
            visit.write(values)
        return True

    def action_schedule(self):
        for visit in self:
            if not visit.scheduled_start or not visit.scheduled_end:
                raise UserError(self.env._("Set the visit start and end first."))
        return self._transition(("draft",), "scheduled")

    def action_dispatch(self):
        if not (
            self.env.user.has_group(
                "support_helpdesk_ticket.group_helpdesk_manager"
            )
            or self.env.user.has_group("helpdesk_core.group_helpdesk_team_leader")
        ):
            raise UserError(
                self.env._("Only a helpdesk team leader or manager can dispatch visits.")
            )
        for visit in self:
            if not visit.technician_id:
                raise UserError(self.env._("Assign a technician before dispatch."))
        return self._transition(("scheduled",), "dispatched", "dispatched_at")

    def action_start_travel(self):
        return self._transition(("dispatched",), "travel", "travel_started_at")

    def action_arrive(self):
        return self._transition(("travel",), "onsite", "arrived_at")

    def action_start_work(self):
        return self._transition(("onsite",), "working", "work_started_at")

    def action_complete(self):
        for visit in self:
            if not visit.completion_report:
                raise UserError(self.env._("Add a completion report first."))
            if visit.signature_required and (
                not visit.customer_signature or not visit.signed_by
            ):
                raise UserError(
                    self.env._("Capture the customer signature and signer name first.")
                )
        result = self._transition(("working",), "done", "completed_at")
        self.filtered("customer_signature").write({"signed_at": fields.Datetime.now()})
        self.mapped("task_id").write({"state": "1_done"})
        return result

    def action_cancel(self):
        return self._transition(
            ("draft", "scheduled", "dispatched"), "cancelled"
        )

    def action_reset_draft(self):
        return self._transition(("cancelled",), "draft")

    def action_view_task(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Field Service Task"),
            "res_model": "project.task",
            "res_id": self.task_id.id,
            "view_mode": "form",
        }


class HelpdeskFieldVisitMaterial(models.Model):
    _name = "helpdesk.field.visit.material"
    _description = "Field Visit Material"
    _check_company_auto = True

    visit_id = fields.Many2one(
        "helpdesk.field.visit",
        required=True,
        ondelete="cascade",
        index=True,
        check_company=True,
    )
    company_id = fields.Many2one(related="visit_id.company_id", store=True)
    product_id = fields.Many2one(
        "product.product",
        required=True,
        check_company=True,
        domain="[('type', '=', 'consu')]",
    )
    planned_quantity = fields.Float(default=1.0, digits="Product Unit")
    used_quantity = fields.Float(digits="Product Unit")
    product_uom_id = fields.Many2one(
        "uom.uom", related="product_id.uom_id", string="Unit"
    )
    stock_move_id = fields.Many2one(
        "stock.move",
        string="Inventory Move",
        readonly=True,
        copy=False,
        check_company=True,
        help="Optional canonical inventory movement for consumed material.",
    )

    @api.constrains("planned_quantity", "used_quantity")
    def _check_quantities(self):
        for line in self:
            if line.planned_quantity < 0 or line.used_quantity < 0:
                raise ValidationError(
                    self.env._("Material quantities cannot be negative.")
                )
