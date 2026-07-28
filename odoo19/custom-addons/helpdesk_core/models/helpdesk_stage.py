from odoo import api, fields, models
from odoo.exceptions import ValidationError


LEGACY_STATES = [
    ("draft", "Draft"),
    ("new", "New"),
    ("assigned", "Assigned"),
    ("in_progress", "In Progress"),
    ("resolved", "Resolved"),
    ("closed", "Closed"),
    ("cancelled", "Cancelled"),
]

STATE_CATEGORIES = [
    ("new", "New"),
    ("open", "Open"),
    ("waiting", "Waiting"),
    ("resolved", "Resolved"),
    ("closed", "Closed"),
    ("cancelled", "Cancelled"),
]


class HelpdeskTicketStage(models.Model):
    _name = "helpdesk.ticket.stage"
    _description = "Helpdesk Ticket Stage"
    _order = "sequence, id"
    _check_company_auto = True

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    fold = fields.Boolean(
        help="Fold this stage in the ticket kanban when it has no records."
    )
    company_id = fields.Many2one(
        "res.company",
        default=lambda self: self.env.company,
        index=True,
        ondelete="cascade",
    )
    team_ids = fields.Many2many(
        "helpdesk.team",
        "helpdesk_ticket_stage_team_rel",
        "stage_id",
        "team_id",
        string="Teams",
        check_company=True,
        help="Leave empty to make this stage available to every team in the company.",
    )
    legacy_state = fields.Selection(
        LEGACY_STATES,
        required=True,
        default="new",
        help="Compatibility state written to the vendor ticket model.",
    )
    state_category = fields.Selection(
        STATE_CATEGORIES,
        required=True,
        default="open",
        index=True,
        help="Technical category used by SLA and reporting, independent of display name.",
    )
    is_resolved = fields.Boolean()
    is_closed = fields.Boolean()
    is_cancelled = fields.Boolean()
    pause_sla = fields.Boolean(
        help="Pause applicable SLA clocks while a ticket is in this stage."
    )
    waiting_reason = fields.Selection(
        [
            ("customer", "Customer"),
            ("vendor", "Vendor"),
            ("parts", "Parts"),
            ("approval", "Approval"),
            ("scheduled", "Scheduled Field Visit"),
            ("third_party", "Third Party"),
        ],
        help="Identifies stages where progress is waiting on an external party.",
    )

    _stage_company_name_uniq = models.Constraint(
        "unique(name, company_id)",
        "A stage name must be unique per company.",
    )

    @api.onchange("state_category")
    def _onchange_state_category(self):
        for stage in self:
            if stage.state_category == "new":
                stage.legacy_state = "new"
            elif stage.state_category == "waiting":
                stage.legacy_state = "in_progress"
                stage.pause_sla = True
            elif stage.state_category == "resolved":
                stage.legacy_state = "resolved"
                stage.is_resolved = True
                stage.is_closed = False
                stage.is_cancelled = False
            elif stage.state_category == "closed":
                stage.legacy_state = "closed"
                stage.is_closed = True
                stage.is_resolved = False
                stage.is_cancelled = False
            elif stage.state_category == "cancelled":
                stage.legacy_state = "cancelled"
                stage.is_cancelled = True
                stage.is_resolved = False
                stage.is_closed = False
            elif stage.state_category == "open":
                if stage.legacy_state in ("new", "resolved", "closed", "cancelled"):
                    stage.legacy_state = "in_progress"

    @api.constrains("is_resolved", "is_closed", "is_cancelled", "legacy_state")
    def _check_stage_semantics(self):
        for stage in self:
            semantic_flags = sum(
                bool(flag)
                for flag in (stage.is_resolved, stage.is_closed, stage.is_cancelled)
            )
            if semantic_flags > 1:
                raise ValidationError(
                    self.env._(
                        "A stage cannot be resolved, closed, and cancelled at the same time."
                    )
                )
            expected = (
                "resolved"
                if stage.is_resolved
                else "closed"
                if stage.is_closed
                else "cancelled"
                if stage.is_cancelled
                else False
            )
            if expected and stage.legacy_state != expected:
                raise ValidationError(
                    self.env._(
                        "The compatibility state must match the stage semantics."
                    )
                )

    @api.constrains("state_category", "is_resolved", "is_closed", "is_cancelled")
    def _check_state_category_alignment(self):
        for stage in self:
            if stage.state_category == "resolved" and not stage.is_resolved:
                raise ValidationError(
                    self.env._("Resolved category stages must set Is Resolved.")
                )
            if stage.state_category == "closed" and not stage.is_closed:
                raise ValidationError(
                    self.env._("Closed category stages must set Is Closed.")
                )
            if stage.state_category == "cancelled" and not stage.is_cancelled:
                raise ValidationError(
                    self.env._("Cancelled category stages must set Is Cancelled.")
                )
            if stage.state_category == "waiting" and not stage.pause_sla:
                raise ValidationError(
                    self.env._("Waiting category stages should pause SLA.")
                )
