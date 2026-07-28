from odoo import api, fields, models
from odoo.exceptions import UserError


class HelpdeskCallLog(models.Model):
    _inherit = "helpdesk.call.log"

    provider_id = fields.Many2one(
        "helpdesk.telephony.provider",
        string="Telephony Provider",
        index=True,
        check_company=True,
    )
    external_call_id = fields.Char(index=True, copy=False)
    recording_url = fields.Char()
    duration_seconds = fields.Float(
        help="Provider-reported duration in seconds (optional).",
    )
    caller_number = fields.Char()
    callee_number = fields.Char()
    open_ticket_ids = fields.Many2many(
        "helpdesk.ticket",
        compute="_compute_open_ticket_ids",
        string="Open Tickets for Caller",
    )
    open_ticket_count = fields.Integer(compute="_compute_open_ticket_ids")

    _sql_constraints = [
        (
            "external_call_provider_uniq",
            "unique(provider_id, external_call_id)",
            "External call IDs must be unique per telephony provider.",
        )
    ]

    @api.depends("partner_id", "phone_number")
    def _compute_open_ticket_ids(self):
        Ticket = self.env["helpdesk.ticket"]
        for call in self:
            domain = [("stage_id.state_category", "not in", ("closed", "cancelled", "resolved"))]
            if call.partner_id:
                domain.append(("partner_id", "child_of", call.partner_id.commercial_partner_id.id))
            elif call.phone_number:
                domain.append(("phone_number", "=", call.phone_number))
            else:
                call.open_ticket_ids = False
                call.open_ticket_count = 0
                continue
            tickets = Ticket.search(domain, limit=20)
            call.open_ticket_ids = tickets
            call.open_ticket_count = len(tickets)

    @api.model
    def _normalize_phone(self, phone, country=None):
        if not phone:
            return False
        try:
            from odoo.addons.phone_validation.tools import phone_validation

            return phone_validation.phone_format(
                phone,
                country.code if country else None,
                country.phone_code if country else None,
                force_format="E164",
                raise_exception=False,
            ) or phone
        except Exception:
            return phone

    @api.model
    def _find_partner_by_phone(self, phone, company=None):
        normalized = self._normalize_phone(phone)
        if not normalized:
            return self.env["res.partner"]
        Partner = self.env["res.partner"].sudo()
        domain = ["|", ("phone", "=", normalized), ("mobile", "=", normalized)]
        # Also try raw / contains for loosely stored numbers
        digits = "".join(ch for ch in normalized if ch.isdigit())
        if digits:
            domain = [
                "|",
                "|",
                "|",
                ("phone", "=", normalized),
                ("mobile", "=", normalized),
                ("phone", "ilike", digits[-9:]),
                ("mobile", "ilike", digits[-9:]),
            ]
        if company:
            domain = ["|", ("company_id", "=", False), ("company_id", "=", company.id)] + domain
        return Partner.search(domain, limit=1)

    @api.model
    def _find_open_ticket_for_partner(self, partner, company=None):
        if not partner:
            return self.env["helpdesk.ticket"]
        domain = [
            ("partner_id", "child_of", partner.commercial_partner_id.id),
            ("stage_id.state_category", "not in", ("closed", "cancelled")),
        ]
        if company:
            domain.append(("company_id", "=", company.id))
        return self.env["helpdesk.ticket"].sudo().search(domain, order="create_date desc", limit=1)

    def action_click_to_call(self):
        self.ensure_one()
        phone = self.phone_number or self.caller_number or self.callee_number
        if not phone:
            raise UserError(self.env._("Set a phone number before using click-to-call."))
        provider = self.provider_id or self.env["helpdesk.telephony.provider"].search(
            [("company_id", "in", [False, self.env.company.id]), ("active", "=", True)],
            limit=1,
        )
        url = (
            provider._build_click_to_call_url(phone, self.ticket_id)
            if provider
            else f"tel:{phone}"
        )
        return {
            "type": "ir.actions.act_url",
            "url": url,
            "target": "new",
        }

    def action_link_suggested_open_ticket(self):
        self.ensure_one()
        if not self.open_ticket_ids:
            raise UserError(self.env._("No open tickets were found for this caller."))
        ticket = self.open_ticket_ids[:1]
        self.ticket_id = ticket.id
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Ticket"),
            "res_model": "helpdesk.ticket",
            "res_id": ticket.id,
            "view_mode": "form",
        }
