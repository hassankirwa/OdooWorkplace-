from odoo import api, fields, models
from odoo.exceptions import UserError


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    ai_request_ids = fields.One2many("helpdesk.ai.request", "ticket_id", string="AI Requests")
    ai_suggestion_ids = fields.One2many(
        "helpdesk.ai.suggestion", "ticket_id", string="AI Suggestions"
    )
    ai_suggestion_count = fields.Integer(compute="_compute_ai_suggestion_count")
    ai_pending_suggestion_count = fields.Integer(compute="_compute_ai_suggestion_count")

    @api.depends("ai_suggestion_ids", "ai_suggestion_ids.state")
    def _compute_ai_suggestion_count(self):
        for ticket in self:
            suggestions = ticket.ai_suggestion_ids
            ticket.ai_suggestion_count = len(suggestions)
            ticket.ai_pending_suggestion_count = len(
                suggestions.filtered(lambda s: s.state == "pending")
            )

    def action_view_ai_suggestions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("AI Suggestions"),
            "res_model": "helpdesk.ai.suggestion",
            "view_mode": "list,form",
            "domain": [("ticket_id", "=", self.id)],
            "context": {
                "default_ticket_id": self.id,
                "search_default_pending": 1,
            },
        }

    def action_ask_ai_assist(self):
        self.ensure_one()
        return self._create_and_run_ai_request("assist")

    def action_ask_ai_summary(self):
        self.ensure_one()
        return self._create_and_run_ai_request("summary")

    def action_ask_ai_reply_draft(self):
        self.ensure_one()
        return self._create_and_run_ai_request("reply_draft")

    def _create_and_run_ai_request(self, request_type):
        self.ensure_one()
        provider = self.env["helpdesk.ai.provider"]._get_default_provider(self.company_id)
        if not provider:
            raise UserError(
                self.env._(
                    "No active AI provider configured. "
                    "Create one under Configuration → AI Providers."
                )
            )
        request = self.env["helpdesk.ai.request"].create(
            {
                "name": self.env._("AI %(type)s for %(ticket)s", type=request_type, ticket=self.ticket_number),
                "ticket_id": self.id,
                "provider_id": provider.id,
                "request_type": request_type,
                "state": "queued",
                "prompt": self.env._(
                    "Generate advisory helpdesk suggestions. Never send or close without human approval."
                ),
            }
        )
        request.action_run()
        return self.action_view_ai_suggestions()
