from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .helpdesk_priority import (
    IMPACT_SELECTION,
    PRIORITY_LABELS,
    URGENCY_SELECTION,
    compute_priority,
)


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"
    _check_company_auto = True

    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
        tracking=True,
    )
    commercial_partner_id = fields.Many2one(
        "res.partner",
        related="partner_id.commercial_partner_id",
        store=True,
        index=True,
    )
    stage_id = fields.Many2one(
        "helpdesk.ticket.stage",
        string="Stage",
        index=True,
        tracking=True,
        check_company=True,
        group_expand="_read_group_stage_ids",
    )
    external_reference = fields.Char(index=True, copy=False)
    sla_response_status = fields.Selection(
        selection_add=[("paused", "Paused")],
        ondelete={"paused": "set null"},
    )
    sla_resolution_status = fields.Selection(
        selection_add=[("paused", "Paused")],
        ondelete={"paused": "set null"},
    )
    sla_paused_at = fields.Datetime(readonly=True, copy=False)
    sla_paused_seconds = fields.Integer(
        readonly=True,
        copy=False,
        default=0,
        help="Total accumulated time for which SLA clocks were paused.",
    )

    impact = fields.Selection(
        IMPACT_SELECTION,
        tracking=True,
        help="Business impact reported at intake.",
    )
    urgency = fields.Selection(
        URGENCY_SELECTION,
        tracking=True,
        help="Urgency reported at intake.",
    )
    priority_label = fields.Char(
        string="Priority Level",
        compute="_compute_priority_label",
    )
    priority_override_reason = fields.Text(
        string="Priority Override Reason",
        tracking=True,
        help="Required when an agent overrides the calculated priority.",
    )
    needs_field_visit = fields.Boolean(
        string="Needs Field Visit",
        tracking=True,
        help="Set during triage when remote resolution is not sufficient.",
    )
    site_id = fields.Many2one(
        "helpdesk.site",
        string="Site",
        index=True,
        tracking=True,
        check_company=True,
        domain="[('partner_id', '=', commercial_partner_id)]",
    )
    asset_id = fields.Many2one(
        "helpdesk.asset",
        string="Supported Asset",
        index=True,
        tracking=True,
        check_company=True,
        domain="[('partner_id', '=', commercial_partner_id), '|', ('site_id', '=', False), ('site_id', '=', site_id)]",
    )
    contact_partner_id = fields.Many2one(
        "res.partner",
        string="Contact",
        tracking=True,
        domain="[('id', 'child_of', partner_id)]",
        help="Person who reported the request (child contact of the customer).",
    )

    @api.depends("priority")
    def _compute_priority_label(self):
        for ticket in self:
            ticket.priority_label = PRIORITY_LABELS.get(ticket.priority, ticket.priority)

    @api.model
    def _portal_domain(self, partner=None):
        partner = partner or self.env.user.partner_id
        if partner.helpdesk_company_ticket_access:
            return [
                ("commercial_partner_id", "=", partner.commercial_partner_id.id),
                ("company_id", "in", self.env.companies.ids),
            ]
        return [
            ("partner_id", "=", partner.id),
            ("company_id", "in", self.env.companies.ids),
        ]

    @api.model
    def _find_duplicate_candidates(
        self,
        partner_id=None,
        site_id=None,
        asset_id=None,
        category_id=None,
        name=None,
        hours=72,
        limit=10,
    ):
        """Open tickets that may represent the same request."""
        if not partner_id:
            return self.browse()
        Stage = self.env["helpdesk.ticket.stage"]
        closed_stages = Stage.search(
            [("state_category", "in", ("closed", "cancelled"))]
        )
        domain = [
            ("partner_id.commercial_partner_id", "=", self.env["res.partner"].browse(partner_id).commercial_partner_id.id),
            ("stage_id", "not in", closed_stages.ids),
        ]
        if asset_id:
            domain.append(("asset_id", "=", asset_id))
        elif site_id:
            domain.append(("site_id", "=", site_id))
        if category_id:
            domain.append(("category_id", "=", category_id))
        if name:
            # Match similar subject words (first meaningful token)
            token = (name or "").strip().split()
            if token:
                domain.append(("name", "ilike", token[0][:40]))
        if hours:
            since = fields.Datetime.now() - timedelta(hours=hours)
            domain.append(("create_date", ">=", since))
        return self.search(domain, order="create_date desc", limit=limit)

    @api.onchange("site_id")
    def _onchange_site_id_context(self):
        for ticket in self:
            if ticket.site_id:
                ticket.partner_id = ticket.site_id.partner_id
                if ticket.asset_id and ticket.asset_id.site_id and ticket.asset_id.site_id != ticket.site_id:
                    ticket.asset_id = False

    @api.onchange("asset_id")
    def _onchange_asset_id_context(self):
        for ticket in self:
            if ticket.asset_id:
                ticket.partner_id = ticket.asset_id.partner_id
                if ticket.asset_id.site_id:
                    ticket.site_id = ticket.asset_id.site_id

    @api.model
    def _stage_domain(self, company_id=None, team_id=None):
        domain = [("company_id", "in", [False, company_id or self.env.company.id])]
        if team_id:
            domain += ["|", ("team_ids", "=", False), ("team_ids", "in", [team_id])]
        return domain

    @api.model
    def _find_stage_for_state(self, state, company_id=None, team_id=None):
        return self.env["helpdesk.ticket.stage"].search(
            self._stage_domain(company_id, team_id)
            + [("legacy_state", "=", state)],
            order="company_id desc, sequence, id",
            limit=1,
        )

    @api.model
    def _find_stage_by_category(self, category, company_id=None, team_id=None):
        return self.env["helpdesk.ticket.stage"].search(
            self._stage_domain(company_id, team_id)
            + [("state_category", "=", category)],
            order="company_id desc, sequence, id",
            limit=1,
        )

    @api.model
    def _read_group_stage_ids(self, stages, domain):
        return self.env["helpdesk.ticket.stage"].search(
            self._stage_domain(), order="sequence, id"
        )

    @api.model
    def _suggest_team_id(self, vals):
        """Heuristic team preview for intake (full routing rules come later)."""
        company_id = vals.get("company_id") or self.env.company.id
        Team = self.env["helpdesk.team"]
        if vals.get("ticket_type_id"):
            ticket_type = self.env["helpdesk.ticket.type"].browse(vals["ticket_type_id"])
            if ticket_type.default_team_id:
                return ticket_type.default_team_id.id
            code = (ticket_type.code or "").lower()
            name_hints = []
            if code in ("incident", "service_request", "access_request"):
                name_hints = ["Service Desk"]
            elif code in ("change_request", "preventive_maintenance"):
                name_hints = ["Projects"]
            elif code == "billing_query":
                name_hints = ["Billing"]
            elif code in ("warranty_claim", "complaint"):
                name_hints = ["Service Desk"]
            for hint in name_hints:
                team = Team.search(
                    [
                        ("company_id", "in", [False, company_id]),
                        ("name", "ilike", hint),
                    ],
                    limit=1,
                )
                if team:
                    return team.id
        if vals.get("channel_id"):
            channel = self.env["helpdesk.channel"].browse(vals["channel_id"])
            if channel.default_team_id:
                return channel.default_team_id.id
        team = Team.search(
            [("company_id", "in", [False, company_id]), ("name", "ilike", "Service Desk")],
            limit=1,
        )
        return team.id if team else False

    @api.onchange("impact", "urgency")
    def _onchange_impact_urgency(self):
        for ticket in self:
            if ticket.impact and ticket.urgency and not ticket.priority_override_reason:
                ticket.priority = compute_priority(ticket.impact, ticket.urgency)

    @api.onchange("partner_id")
    def _onchange_partner_id_contact(self):
        for ticket in self:
            if (
                ticket.contact_partner_id
                and ticket.partner_id
                and ticket.contact_partner_id.commercial_partner_id
                != ticket.partner_id.commercial_partner_id
            ):
                ticket.contact_partner_id = False

    def _prepare_intake_vals(self, vals):
        vals = dict(vals)
        company_id = vals.get("company_id") or self.env.company.id
        vals["company_id"] = company_id
        if vals.get("impact") and vals.get("urgency") and "priority" not in vals:
            vals["priority"] = compute_priority(vals["impact"], vals["urgency"])
        if not vals.get("team_id"):
            suggested = self._suggest_team_id(vals)
            if suggested:
                vals["team_id"] = suggested
        if not vals.get("stage_id"):
            stage = self._find_stage_by_category(
                "new", company_id=company_id, team_id=vals.get("team_id")
            ) or self._find_stage_for_state(
                vals.get("state", "new"),
                company_id=company_id,
                team_id=vals.get("team_id"),
            )
            if stage:
                vals["stage_id"] = stage.id
                vals.setdefault("state", stage.legacy_state)
        elif "state" not in vals:
            stage = self.env["helpdesk.ticket.stage"].browse(vals["stage_id"])
            vals["state"] = stage.legacy_state
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        prepared = [self._prepare_intake_vals(vals) for vals in vals_list]
        # Odoo 19 sudo() keeps the same uid and only bypasses ACL, so create_uid
        # stays the Ticket Creator while vendor post-create SLA writes succeed.
        create_self = self
        if not self.env.su and self.env.user.has_group(
            "support_helpdesk_ticket.group_helpdesk_ticket_creator"
        ):
            create_self = self.sudo()
        return super(HelpdeskTicket, create_self).create(prepared)

    def write(self, vals):
        vals = dict(vals)
        if "priority" in vals and self and not self.env.context.get(
            "helpdesk_skip_priority_override_check"
        ):
            changing = self.filtered(lambda t: t.priority != vals["priority"])
            if changing and not vals.get("priority_override_reason"):
                if any(
                    ticket.impact and ticket.urgency and not vals.get("impact")
                    for ticket in changing
                ):
                    # Agent changing priority away from calculated value
                    calculated = {
                        ticket.id: compute_priority(ticket.impact, ticket.urgency)
                        for ticket in changing
                    }
                    needs_reason = changing.filtered(
                        lambda t: calculated.get(t.id) != vals["priority"]
                        and not t.priority_override_reason
                    )
                    if needs_reason and not self.env.su:
                        if self.env.user.has_group(
                            "support_helpdesk_ticket.group_helpdesk_user"
                        ) or self.env.user.has_group(
                            "support_helpdesk_ticket.group_helpdesk_agent"
                        ) or self.env.user.has_group(
                            "support_helpdesk_ticket.group_helpdesk_manager"
                        ):
                            raise ValidationError(
                                self.env._(
                                    "Provide a priority override reason when changing "
                                    "the calculated priority."
                                )
                            )
        if vals.get("impact") or vals.get("urgency"):
            if "priority" not in vals and not vals.get("priority_override_reason"):
                for ticket in self:
                    impact = vals.get("impact", ticket.impact)
                    urgency = vals.get("urgency", ticket.urgency)
                    if impact and urgency and not ticket.priority_override_reason:
                        # Recalculate per record via context batch is awkward; set once
                        # only when all tickets share the same new impact/urgency.
                        pass
                impacts = {vals.get("impact", t.impact) for t in self}
                urgencies = {vals.get("urgency", t.urgency) for t in self}
                if (
                    len(impacts) == 1
                    and len(urgencies) == 1
                    and impacts != {False}
                    and urgencies != {False}
                    and not any(t.priority_override_reason for t in self)
                ):
                    vals["priority"] = compute_priority(next(iter(impacts)), next(iter(urgencies)))

        old_pause_state = {
            ticket.id: bool(ticket.stage_id.pause_sla) for ticket in self
        }
        # Capture before sync may inject stage_id from a direct state write.
        stage_driven = bool(vals.get("stage_id")) and not self.env.context.get(
            "helpdesk_skip_stage_sync"
        )
        if not self.env.context.get("helpdesk_skip_stage_sync"):
            if vals.get("stage_id"):
                stage = self.env["helpdesk.ticket.stage"].browse(vals["stage_id"])
                if len(self.mapped("company_id")) == 1:
                    company = self.company_id
                    if stage.company_id and stage.company_id != company:
                        raise ValidationError(
                            self.env._("The stage must belong to the ticket company.")
                        )
                if stage.team_ids and any(
                    ticket.team_id and ticket.team_id not in stage.team_ids
                    for ticket in self
                ):
                    raise ValidationError(
                        self.env._("The selected stage is not available for this team.")
                    )
                vals.setdefault("state", stage.legacy_state)
            elif vals.get("state"):
                stages = self.mapped(
                    lambda ticket: ticket._find_stage_for_state(
                        vals["state"],
                        company_id=vals.get("company_id", ticket.company_id.id),
                        team_id=vals.get("team_id", ticket.team_id.id),
                    )
                )
                if len(stages) == 1:
                    vals["stage_id"] = stages.id
        # Stage is the operational workflow; skip vendor state-transition matrix
        # when stage_id drives the write (statusbar / kanban drag).
        records = (
            self.with_context(skip_state_validation=True) if stage_driven else self
        )
        result = super(HelpdeskTicket, records).write(vals)
        if not self.env.context.get("helpdesk_skip_sla_pause"):
            now = fields.Datetime.now()
            for ticket in self:
                was_paused = old_pause_state.get(ticket.id, False)
                is_paused = bool(ticket.stage_id.pause_sla)
                if is_paused and not was_paused and not ticket.sla_paused_at:
                    ticket.with_context(
                        helpdesk_skip_sla_pause=True,
                        helpdesk_skip_stage_sync=True,
                    ).write({"sla_paused_at": now})
                elif was_paused and not is_paused and ticket.sla_paused_at:
                    paused_delta = now - ticket.sla_paused_at
                    paused_seconds = max(int(paused_delta.total_seconds()), 0)
                    pause_values = {
                        "sla_paused_at": False,
                        "sla_paused_seconds": ticket.sla_paused_seconds
                        + paused_seconds,
                    }
                    if ticket.sla_response_deadline and not ticket.assigned_date:
                        pause_values["sla_response_deadline"] = (
                            ticket.sla_response_deadline
                            + timedelta(seconds=paused_seconds)
                        )
                    if ticket.sla_resolution_deadline and not ticket.resolved_date:
                        pause_values["sla_resolution_deadline"] = (
                            ticket.sla_resolution_deadline
                            + timedelta(seconds=paused_seconds)
                        )
                    ticket.with_context(
                        helpdesk_skip_sla_pause=True,
                        helpdesk_skip_stage_sync=True,
                    ).write(pause_values)
        return result

    @api.depends(
        "sla_response_deadline",
        "sla_resolution_deadline",
        "state",
        "stage_id",
        "stage_id.pause_sla",
    )
    def _compute_sla_status(self):
        super()._compute_sla_status()
        for ticket in self.filtered("stage_id.pause_sla"):
            if ticket.sla_response_deadline and not ticket.assigned_date:
                ticket.sla_response_status = "paused"
            if ticket.sla_resolution_deadline and not ticket.resolved_date:
                ticket.sla_resolution_status = "paused"

    @api.depends(
        "sla_response_deadline",
        "sla_resolution_deadline",
        "state",
        "assigned_date",
        "resolved_date",
        "stage_id",
        "stage_id.pause_sla",
        "sla_paused_at",
    )
    def _compute_sla_time_remaining(self):
        super()._compute_sla_time_remaining()
        for ticket in self.filtered(
            lambda item: item.stage_id.pause_sla and item.sla_paused_at
        ):
            if ticket.sla_response_deadline and not ticket.assigned_date:
                delta = ticket.sla_response_deadline - ticket.sla_paused_at
                ticket.sla_response_time_remaining = max(
                    delta.total_seconds() / 3600.0, 0.0
                )
            if ticket.sla_resolution_deadline and not ticket.resolved_date:
                delta = ticket.sla_resolution_deadline - ticket.sla_paused_at
                ticket.sla_resolution_time_remaining = max(
                    delta.total_seconds() / 3600.0, 0.0
                )

    @api.constrains("stage_id", "company_id", "team_id")
    def _check_stage_scope(self):
        for ticket in self:
            if not ticket.stage_id:
                raise ValidationError(self.env._("A ticket stage is required."))
            if (
                ticket.stage_id.company_id
                and ticket.stage_id.company_id != ticket.company_id
            ):
                raise ValidationError(
                    self.env._("The stage and ticket must belong to the same company.")
                )
            if (
                ticket.stage_id.team_ids
                and ticket.team_id
                and ticket.team_id not in ticket.stage_id.team_ids
            ):
                raise ValidationError(
                    self.env._("The stage is not available for the selected team.")
                )

    def _execute_workflow_rules(self, trigger_type, changed_fields=None):
        # Vendor workflow matching reads ir.model.fields, which Ticket Creators
        # cannot access. Run the rule engine elevated; actions remain rule-defined.
        return super(HelpdeskTicket, self.sudo())._execute_workflow_rules(
            trigger_type, changed_fields
        )

    @api.depends("message_ids.tracking_value_ids")
    def _compute_priority_change_count(self):
        """Vendor compute reads ir.model.fields; agents/managers lack that ACL."""
        Tracking = self.env["mail.tracking.value"].sudo()
        priority_field = (
            self.env["ir.model.fields"]
            .sudo()
            .search(
                [("model", "=", self._name), ("name", "=", "priority")],
                limit=1,
            )
        )
        for ticket in self:
            if not ticket.id or not priority_field:
                ticket.priority_change_count = 0
                continue
            ticket.priority_change_count = Tracking.search_count(
                [
                    ("field_id", "=", priority_field.id),
                    ("mail_message_id.model", "=", self._name),
                    ("mail_message_id.res_id", "=", ticket.id),
                ]
            )

    def check_access(self, operation):
        """Block Ticket Creator writes after create, even if elevated callers intervene."""
        result = super().check_access(operation)
        if (
            operation == "write"
            and not self.env.su
            and self.env.user.has_group(
                "support_helpdesk_ticket.group_helpdesk_ticket_creator"
            )
            and not self.env.user.has_group(
                "support_helpdesk_ticket.group_helpdesk_user"
            )
            and not self.env.user.has_group(
                "support_helpdesk_ticket.group_helpdesk_agent"
            )
            and not self.env.user.has_group(
                "support_helpdesk_ticket.group_helpdesk_manager"
            )
        ):
            raise AccessError(
                self.env._(
                    "Ticket Creators cannot edit tickets after submission. "
                    "Use Ticket Intake to create a new ticket."
                )
            )
        return result

    # ==================== Sprint 3 — SLA pause + deadline-based alerts ====================
    @api.model
    def _techserve_configure_sla(self):
        """Seed default SLA parameter after policy XML load (callable from data)."""
        ICP = self.env["ir.config_parameter"].sudo()
        policy = self.env.ref(
            "helpdesk_core.sla_policy_techserve_p3", raise_if_not_found=False
        )
        if policy:
            ICP.set_param("helpdesk.default_sla_policy_id", str(policy.id))
        return True

    def _assign_sla_policy(self):
        """Prefer priority-matched TechServe policies over the global default."""
        for ticket in self:
            if ticket.sla_policy_id:
                continue
            if ticket.ticket_type_id and ticket.ticket_type_id.default_sla_policy_id:
                ticket.sla_policy_id = ticket.ticket_type_id.default_sla_policy_id.id
                ticket._calculate_sla_deadlines()
                continue
            matched = self.env["helpdesk.sla.policy"]._find_matching_policy(ticket)
            if matched:
                ticket.sla_policy_id = matched.id
                ticket._calculate_sla_deadlines()
                continue
            default_sla_policy_id = ticket._get_config_param(
                "helpdesk.default_sla_policy_id", False
            )
            if default_sla_policy_id:
                try:
                    policy = self.env["helpdesk.sla.policy"].browse(
                        int(default_sla_policy_id)
                    )
                    if policy.exists():
                        ticket.sla_policy_id = policy.id
                        ticket._calculate_sla_deadlines()
                        continue
                except (ValueError, TypeError):
                    pass
            default_response = ticket._get_config_param(
                "helpdesk.default_response_time", False
            )
            default_resolution = ticket._get_config_param(
                "helpdesk.default_resolution_time", False
            )
            now = fields.Datetime.now()
            if default_response:
                try:
                    ticket.sla_response_deadline = now + timedelta(
                        hours=float(default_response)
                    )
                except (ValueError, TypeError):
                    pass
            if default_resolution:
                try:
                    ticket.sla_resolution_deadline = now + timedelta(
                        hours=float(default_resolution)
                    )
                except (ValueError, TypeError):
                    pass

    def _sla_clock_running(self):
        """True when SLA wall-clock / deadline consumption should advance."""
        self.ensure_one()
        return not bool(self.stage_id and self.stage_id.pause_sla)

    def _sla_progress_percentage(self, sla_type):
        """Elapsed % of SLA window using deadline (respects pause extensions)."""
        self.ensure_one()
        policy = self.sla_policy_id
        if not policy:
            return 0.0
        if sla_type == "response":
            deadline = self.sla_response_deadline
            total_hours = policy.response_time or 0.0
        else:
            deadline = self.sla_resolution_deadline
            total_hours = policy.resolution_time or 0.0
        if not deadline or total_hours <= 0:
            return 0.0
        reference = (
            self.sla_paused_at
            if self.stage_id.pause_sla and self.sla_paused_at
            else fields.Datetime.now()
        )
        remaining_hours = (deadline - reference).total_seconds() / 3600.0
        used = total_hours - remaining_hours
        return max(min((used / total_hours) * 100.0, 200.0), 0.0)

    @api.model
    def _check_sla_status(self):
        """Skip warn/escalate/breach while paused; still refresh stored status."""
        open_tickets = self.search(
            [
                ("state", "not in", ["resolved", "closed", "cancelled"]),
                ("sla_policy_id", "!=", False),
            ]
        )
        for ticket in open_tickets:
            ticket._compute_sla_status()
            if not ticket._sla_clock_running():
                continue
            ticket._check_sla_warnings()
            ticket._check_sla_escalations()
            ticket._check_sla_breaches()
            ticket._check_escalation_rules()
            ticket._check_reminder_rules()
        return True

    def _check_sla_warnings(self):
        self.ensure_one()
        if not self.sla_policy_id or not self._sla_clock_running():
            return
        now = fields.Datetime.now()
        policy = self.sla_policy_id

        if self.sla_response_deadline and not self.assigned_date:
            percentage = self._sla_progress_percentage("response")
            warning_threshold = policy.response_warning_threshold or 80.0
            escalation_threshold = policy.response_escalation_threshold or 90.0
            if warning_threshold <= percentage < escalation_threshold:
                last_warning = self.message_ids.filtered(
                    lambda m: "SLA Warning" in (m.subject or "")
                )[:1]
                if (
                    not last_warning
                    or (now - last_warning.date).total_seconds() > 3600
                ):
                    self._send_sla_warning_alert("response", percentage)

        if self.sla_resolution_deadline and self.state not in ["resolved", "closed"]:
            percentage = self._sla_progress_percentage("resolution")
            warning_threshold = policy.resolution_warning_threshold or 80.0
            escalation_threshold = policy.resolution_escalation_threshold or 90.0
            if warning_threshold <= percentage < escalation_threshold:
                last_warning = self.message_ids.filtered(
                    lambda m: "SLA Warning" in (m.subject or "")
                )[:1]
                if (
                    not last_warning
                    or (now - last_warning.date).total_seconds() > 3600
                ):
                    self._send_sla_warning_alert("resolution", percentage)

    def _check_sla_escalations(self):
        self.ensure_one()
        if not self.sla_policy_id or not self._sla_clock_running():
            return
        now = fields.Datetime.now()
        policy = self.sla_policy_id

        if self.sla_response_deadline and not self.assigned_date:
            percentage = self._sla_progress_percentage("response")
            escalation_threshold = policy.response_escalation_threshold or 90.0
            if escalation_threshold <= percentage < 100:
                last_escalation = self.message_ids.filtered(
                    lambda m: "SLA Escalation" in (m.subject or "")
                )[:1]
                if (
                    not last_escalation
                    or (now - last_escalation.date).total_seconds() > 3600
                ):
                    self._send_sla_escalation_alert("response", percentage)

        if self.sla_resolution_deadline and self.state not in ["resolved", "closed"]:
            percentage = self._sla_progress_percentage("resolution")
            escalation_threshold = policy.resolution_escalation_threshold or 90.0
            if escalation_threshold <= percentage < 100:
                last_escalation = self.message_ids.filtered(
                    lambda m: "SLA Escalation" in (m.subject or "")
                )[:1]
                if (
                    not last_escalation
                    or (now - last_escalation.date).total_seconds() > 3600
                ):
                    self._send_sla_escalation_alert("resolution", percentage)

    def _check_sla_breaches(self):
        self.ensure_one()
        if not self.sla_policy_id or not self._sla_clock_running():
            return
        now = fields.Datetime.now()

        if self.sla_response_deadline and self.sla_response_deadline < now:
            if not self.assigned_date or self.assigned_date > self.sla_response_deadline:
                last_breach = self.message_ids.filtered(
                    lambda m: "SLA Breach" in (m.subject or "")
                    and "response" in (m.body or "").lower()
                )[:1]
                if not last_breach:
                    self._handle_sla_breach("response")

        if self.sla_resolution_deadline and self.sla_resolution_deadline < now:
            if self.state not in ["resolved", "closed"]:
                last_breach = self.message_ids.filtered(
                    lambda m: "SLA Breach" in (m.subject or "")
                    and "resolution" in (m.body or "").lower()
                )[:1]
                if not last_breach:
                    self._handle_sla_breach("resolution")

    # -------------------- Owl Overview dashboard (Community) --------------------

    @api.model
    def _overview_terminal_domain(self):
        return [("stage_id.state_category", "not in", ("resolved", "closed", "cancelled"))]

    @api.model
    def _overview_kpi_defs(self):
        """Stage-aware KPI definitions used by the Owl overview and drill-downs."""
        uid = self.env.uid
        today = fields.Date.context_today(self)
        day_start = fields.Datetime.to_datetime(today)
        day_end = day_start + timedelta(days=1)
        open_domain = self._overview_terminal_domain()
        return [
            {
                "key": "open",
                "label": self.env._("Open"),
                "icon": "fa-folder-open",
                "tone": "primary",
                "domain": list(open_domain),
            },
            {
                "key": "my_work",
                "label": self.env._("My Work"),
                "icon": "fa-user",
                "tone": "info",
                "domain": open_domain + [("user_id", "=", uid)],
            },
            {
                "key": "unassigned",
                "label": self.env._("Unassigned"),
                "icon": "fa-user-plus",
                "tone": "warning",
                "domain": open_domain + [("user_id", "=", False)],
            },
            {
                "key": "due_today",
                "label": self.env._("Due Today"),
                "icon": "fa-calendar",
                "tone": "danger",
                "domain": open_domain
                + [
                    ("sla_resolution_deadline", ">=", fields.Datetime.to_string(day_start)),
                    ("sla_resolution_deadline", "<", fields.Datetime.to_string(day_end)),
                ],
            },
            {
                "key": "waiting",
                "label": self.env._("Waiting"),
                "icon": "fa-hourglass-half",
                "tone": "secondary",
                "domain": [("stage_id.state_category", "=", "waiting")],
            },
            {
                "key": "sla_at_risk",
                "label": self.env._("SLA At Risk"),
                "icon": "fa-exclamation-triangle",
                "tone": "warning",
                "domain": open_domain
                + [
                    "|",
                    ("sla_response_status", "=", "at_risk"),
                    ("sla_resolution_status", "=", "at_risk"),
                ],
            },
            {
                "key": "sla_breached",
                "label": self.env._("SLA Breached"),
                "icon": "fa-times-circle",
                "tone": "danger",
                "domain": open_domain
                + [
                    "|",
                    ("sla_response_status", "=", "breached"),
                    ("sla_resolution_status", "=", "breached"),
                ],
            },
        ]

    @api.model
    def get_overview_dashboard(self):
        """JSON payload for the Owl Helpdesk Overview client action."""
        Ticket = self.env["helpdesk.ticket"]
        kpis = []
        for definition in self._overview_kpi_defs():
            domain = definition["domain"]
            kpis.append(
                {
                    "key": definition["key"],
                    "label": definition["label"],
                    "icon": definition["icon"],
                    "tone": definition["tone"],
                    "count": Ticket.search_count(domain),
                    "domain": domain,
                }
            )

        open_domain = self._overview_terminal_domain()
        stage_groups = Ticket.read_group(
            open_domain,
            ["stage_id"],
            ["stage_id"],
            orderby="stage_id",
        )
        stage_distribution = []
        for group in stage_groups:
            stage = group.get("stage_id")
            if not stage:
                continue
            stage_distribution.append(
                {
                    "id": stage[0],
                    "label": stage[1],
                    "count": group.get("stage_id_count") or group.get("__count") or 0,
                    "domain": open_domain + [("stage_id", "=", stage[0])],
                }
            )

        team_groups = Ticket.read_group(
            open_domain,
            ["team_id"],
            ["team_id"],
            orderby="team_id",
            limit=12,
        )
        team_workload = []
        for group in team_groups:
            team = group.get("team_id")
            team_id = team[0] if team else False
            team_label = team[1] if team else self.env._("No Team")
            team_workload.append(
                {
                    "id": team_id or 0,
                    "label": team_label,
                    "count": group.get("team_id_count") or group.get("__count") or 0,
                    "domain": open_domain + [("team_id", "=", team_id)],
                }
            )

        today = fields.Date.context_today(self)
        trend = []
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            start = fields.Datetime.to_datetime(day)
            end = start + timedelta(days=1)
            start_s = fields.Datetime.to_string(start)
            end_s = fields.Datetime.to_string(end)
            received = Ticket.search_count(
                [("create_date", ">=", start_s), ("create_date", "<", end_s)]
            )
            resolved = Ticket.search_count(
                [
                    ("resolved_date", ">=", start_s),
                    ("resolved_date", "<", end_s),
                ]
            )
            trend.append(
                {
                    "date": fields.Date.to_string(day),
                    "label": day.strftime("%a"),
                    "received": received,
                    "resolved": resolved,
                    "received_domain": [
                        ("create_date", ">=", start_s),
                        ("create_date", "<", end_s),
                    ],
                    "resolved_domain": [
                        ("resolved_date", ">=", start_s),
                        ("resolved_date", "<", end_s),
                    ],
                }
            )

        queue = Ticket.search(
            open_domain,
            order="priority asc, sla_resolution_deadline asc, id desc",
            limit=8,
        )
        work_queue = [
            {
                "id": ticket.id,
                "name": ticket.name,
                "number": ticket.ticket_number or "",
                "priority": ticket.priority,
                "priority_label": getattr(ticket, "priority_label", False)
                or ticket.priority,
                "stage": ticket.stage_id.name if ticket.stage_id else "",
                "team": ticket.team_id.name if ticket.team_id else "",
                "assignee": ticket.user_id.name
                if ticket.user_id
                else self.env._("Unassigned"),
                "sla": ticket.sla_resolution_status or "",
            }
            for ticket in queue
        ]

        return {
            "kpis": kpis,
            "stage_distribution": stage_distribution,
            "team_workload": team_workload,
            "trend": trend,
            "work_queue": work_queue,
        }

    @api.model
    def action_open_overview_tickets(self, name, domain):
        """Helper used by Owl drill-downs (and tests)."""
        return {
            "type": "ir.actions.act_window",
            "name": name or self.env._("Tickets"),
            "res_model": "helpdesk.ticket",
            "view_mode": "list,kanban,form",
            "views": [[False, "list"], [False, "kanban"], [False, "form"]],
            "domain": domain or [],
            "target": "current",
        }

    def action_open_assign_wizard(self):
        """Open assign wizard from form header or kanban card."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Assign Ticket"),
            "res_model": "helpdesk.ticket.assign.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_ticket_id": self.id,
            },
        }

    def action_open_stage_change_wizard(self):
        """Open stage change wizard with optional customer/team notifications."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Change Stage"),
            "res_model": "helpdesk.ticket.stage.change.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_ticket_id": self.id,
            },
        }

    @api.model
    def _fix_odoo19_act_window(self, action):
        """Odoo 19 removed the `tree` view type; vendor actions still return it."""
        if not isinstance(action, dict):
            return action
        view_mode = action.get("view_mode")
        if view_mode and "tree" in view_mode:
            action = dict(action)
            action["view_mode"] = ",".join(
                "list" if part.strip() == "tree" else part.strip()
                for part in view_mode.split(",")
                if part.strip()
            )
        views = action.get("views")
        if views:
            action = dict(action)
            action["views"] = [
                (view_id, "list" if view_type == "tree" else view_type)
                for view_id, view_type in views
            ]
        return action

    def action_open_linked_records(self):
        return self._fix_odoo19_act_window(super().action_open_linked_records())

    def action_manage_links(self):
        return self._fix_odoo19_act_window(super().action_manage_links())

    def action_view_status_history(self):
        return self._fix_odoo19_act_window(super().action_view_status_history())

    def action_view_assignment_history(self):
        return self._fix_odoo19_act_window(super().action_view_assignment_history())

    def action_view_notification_history(self):
        return self._fix_odoo19_act_window(super().action_view_notification_history())

    def action_view_knowledge_articles(self):
        return self._fix_odoo19_act_window(super().action_view_knowledge_articles())

    def action_view_reminders(self):
        return self._fix_odoo19_act_window(super().action_view_reminders())

    def action_view_child_tickets(self):
        return self._fix_odoo19_act_window(super().action_view_child_tickets())
