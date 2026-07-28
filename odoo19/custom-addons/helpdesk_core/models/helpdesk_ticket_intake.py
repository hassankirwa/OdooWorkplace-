from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .helpdesk_priority import (
    IMPACT_SELECTION,
    PRIORITY_LABELS,
    URGENCY_SELECTION,
    compute_priority,
)


class HelpdeskTicketIntakeWizard(models.TransientModel):
    _name = "helpdesk.ticket.intake.wizard"
    _description = "Helpdesk Ticket Intake"

    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        domain="[('parent_id', '=', False)]",
    )
    contact_partner_id = fields.Many2one(
        "res.partner",
        string="Contact",
        domain="[('parent_id', '=', partner_id)]",
    )
    site_id = fields.Many2one(
        "helpdesk.site",
        string="Site",
        domain="[('partner_id', '=', partner_id)]",
    )
    asset_id = fields.Many2one(
        "helpdesk.asset",
        string="Supported Asset",
        domain="[('partner_id', '=', partner_id), '|', ('site_id', '=', False), ('site_id', '=', site_id)]",
    )
    name = fields.Char(string="Subject", required=True)
    description = fields.Html(string="Description")
    ticket_type_id = fields.Many2one("helpdesk.ticket.type", string="Ticket Type", required=True)
    category_id = fields.Many2one("helpdesk.category", string="Service / Category")
    channel_id = fields.Many2one(
        "helpdesk.channel",
        string="Channel",
        required=True,
        default=lambda self: self.env["helpdesk.channel"].search(
            [("code", "=", "phone")], limit=1
        ),
    )
    impact = fields.Selection(IMPACT_SELECTION, required=True, default="one_user")
    urgency = fields.Selection(URGENCY_SELECTION, required=True, default="normal")
    priority = fields.Selection(
        [
            ("0", "P4 Low"),
            ("1", "P3 Medium"),
            ("2", "P2 High"),
            ("3", "P1 Critical"),
        ],
        string="Calculated Priority",
        compute="_compute_priority",
        store=True,
    )
    priority_label = fields.Char(compute="_compute_priority_label")
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
    )
    team_id = fields.Many2one(
        "helpdesk.team",
        string="Suggested Team",
        compute="_compute_team_id",
        store=True,
        readonly=False,
    )
    phone_number = fields.Char(string="Callback Phone")
    duplicate_ticket_ids = fields.Many2many(
        "helpdesk.ticket",
        string="Possible Duplicates",
        compute="_compute_duplicate_ticket_ids",
    )
    duplicate_warning = fields.Char(compute="_compute_duplicate_ticket_ids")
    force_create = fields.Boolean(
        string="Create anyway",
        help="Create a new ticket even if possible duplicates were found.",
    )
    link_ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Link to Existing Ticket",
        domain="[('id', 'in', duplicate_ticket_ids)]",
    )

    @api.depends("impact", "urgency")
    def _compute_priority(self):
        for wizard in self:
            wizard.priority = compute_priority(wizard.impact, wizard.urgency)

    @api.depends("priority")
    def _compute_priority_label(self):
        for wizard in self:
            wizard.priority_label = PRIORITY_LABELS.get(wizard.priority, wizard.priority)

    @api.depends("ticket_type_id", "channel_id", "company_id", "category_id")
    def _compute_team_id(self):
        Ticket = self.env["helpdesk.ticket"]
        for wizard in self:
            vals = {
                "ticket_type_id": wizard.ticket_type_id.id,
                "channel_id": wizard.channel_id.id,
                "company_id": wizard.company_id.id,
                "category_id": wizard.category_id.id,
            }
            team_id = Ticket._suggest_team_id(vals)
            if not team_id and wizard.category_id and wizard.category_id.default_team_id:
                team_id = wizard.category_id.default_team_id.id
            wizard.team_id = team_id

    @api.depends("partner_id", "site_id", "asset_id", "category_id", "name")
    def _compute_duplicate_ticket_ids(self):
        Ticket = self.env["helpdesk.ticket"]
        for wizard in self:
            duplicates = Ticket._find_duplicate_candidates(
                partner_id=wizard.partner_id.id,
                site_id=wizard.site_id.id,
                asset_id=wizard.asset_id.id,
                category_id=wizard.category_id.id,
                name=wizard.name,
            )
            wizard.duplicate_ticket_ids = duplicates
            if duplicates:
                wizard.duplicate_warning = self.env._(
                    "There are %s open ticket(s) that may match this request. "
                    "Continue creating a new ticket or open an existing one."
                ) % len(duplicates)
            else:
                wizard.duplicate_warning = False

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if self.contact_partner_id and self.contact_partner_id.parent_id != self.partner_id:
            self.contact_partner_id = False
        if self.site_id and self.site_id.partner_id != self.partner_id:
            self.site_id = False
        if self.asset_id and self.asset_id.partner_id != self.partner_id:
            self.asset_id = False

    @api.onchange("site_id")
    def _onchange_site_id(self):
        if self.site_id:
            self.partner_id = self.site_id.partner_id
            if self.asset_id and self.asset_id.site_id and self.asset_id.site_id != self.site_id:
                self.asset_id = False

    @api.onchange("asset_id")
    def _onchange_asset_id(self):
        if self.asset_id:
            self.partner_id = self.asset_id.partner_id
            if self.asset_id.site_id:
                self.site_id = self.asset_id.site_id

    def action_open_duplicate(self):
        self.ensure_one()
        ticket = self.link_ticket_id or self.duplicate_ticket_ids[:1]
        if not ticket:
            raise UserError(self.env._("Select an existing ticket to open."))
        return {
            "type": "ir.actions.act_window",
            "res_model": "helpdesk.ticket",
            "res_id": ticket.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_submit(self):
        self.ensure_one()
        if not self.name:
            raise ValidationError(self.env._("Subject is required."))
        if self.duplicate_ticket_ids and not self.force_create and not self.link_ticket_id:
            raise ValidationError(
                self.env._(
                    "Possible duplicates were found. Tick 'Create anyway' to submit a "
                    "new ticket, or choose an existing ticket and use Open Existing."
                )
            )
        if self.link_ticket_id and not self.force_create:
            return self.action_open_duplicate()
        Ticket = self.env["helpdesk.ticket"]
        values = {
            "name": self.name,
            "description": self.description,
            "partner_id": self.partner_id.id,
            "contact_partner_id": self.contact_partner_id.id,
            "site_id": self.site_id.id,
            "asset_id": self.asset_id.id,
            "ticket_type_id": self.ticket_type_id.id,
            "category_id": self.category_id.id,
            "channel_id": self.channel_id.id,
            "impact": self.impact,
            "urgency": self.urgency,
            "priority": self.priority,
            "company_id": self.company_id.id,
            "team_id": self.team_id.id,
            "phone_number": self.phone_number,
            "state": "new",
        }
        ticket = Ticket.create(values)
        if not ticket:
            raise UserError(self.env._("Ticket creation failed."))
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("My Submitted Tickets"),
            "res_model": "helpdesk.ticket",
            "view_mode": "list,form",
            "domain": [("create_uid", "=", self.env.uid)],
            "views": [
                (self.env.ref("helpdesk_core.view_helpdesk_ticket_list_creator").id, "list"),
                (self.env.ref("helpdesk_core.view_helpdesk_ticket_form_creator").id, "form"),
            ],
            "target": "current",
        }
