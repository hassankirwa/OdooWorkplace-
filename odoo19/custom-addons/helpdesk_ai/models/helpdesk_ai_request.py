import json

from odoo import api, fields, models
from odoo.exceptions import UserError


class HelpdeskAiRequest(models.Model):
    _name = "helpdesk.ai.request"
    _description = "Helpdesk AI Request"
    _order = "create_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(required=True, default=lambda self: self.env._("AI Request"))
    ticket_id = fields.Many2one(
        "helpdesk.ticket",
        required=True,
        ondelete="cascade",
        index=True,
        check_company=True,
    )
    company_id = fields.Many2one(
        related="ticket_id.company_id", store=True, index=True, readonly=True
    )
    provider_id = fields.Many2one(
        "helpdesk.ai.provider",
        required=True,
        check_company=True,
    )
    request_type = fields.Selection(
        [
            ("assist", "General assistance"),
            ("summary", "Summary"),
            ("classify", "Classification"),
            ("reply_draft", "Reply draft"),
            ("resolution_summary", "Resolution summary"),
        ],
        default="assist",
        required=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("queued", "Queued"),
            ("running", "Running"),
            ("done", "Done"),
            ("failed", "Failed"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        index=True,
    )
    requested_by_id = fields.Many2one(
        "res.users",
        default=lambda self: self.env.user,
        required=True,
    )
    prompt = fields.Text()
    response_payload = fields.Text()
    error_message = fields.Char()
    suggestion_ids = fields.One2many(
        "helpdesk.ai.suggestion", "request_id", string="Suggestions"
    )
    suggestion_count = fields.Integer(compute="_compute_suggestion_count")

    @api.depends("suggestion_ids")
    def _compute_suggestion_count(self):
        for rec in self:
            rec.suggestion_count = len(rec.suggestion_ids)

    def action_queue(self):
        for rec in self:
            if rec.state not in ("draft", "failed", "cancelled"):
                continue
            rec.state = "queued"
        return True

    def action_cancel(self):
        self.filtered(lambda r: r.state in ("draft", "queued")).write({"state": "cancelled"})
        return True

    def action_run(self):
        for rec in self:
            rec._run()
        return True

    def action_view_suggestions(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("AI Suggestions"),
            "res_model": "helpdesk.ai.suggestion",
            "view_mode": "list,form",
            "domain": [("request_id", "=", self.id)],
            "context": {"default_request_id": self.id, "default_ticket_id": self.ticket_id.id},
        }

    def _run(self):
        self.ensure_one()
        if self.state == "cancelled":
            raise UserError(self.env._("Cancelled AI requests cannot be run."))
        self.write({"state": "running", "error_message": False})
        try:
            result = self.provider_id._run(self)
            self._create_suggestions_from_result(result)
            self.write(
                {
                    "state": "done",
                    "response_payload": json.dumps(result, default=str),
                }
            )
            self.ticket_id.message_post(
                body=self.env._(
                    "AI request %(name)s completed with %(count)s suggestion(s). Human review required.",
                    name=self.display_name,
                    count=len(self.suggestion_ids),
                ),
                message_type="notification",
                subtype_xmlid="mail.mt_note",
            )
        except Exception as exc:  # noqa: BLE001
            self.write({"state": "failed", "error_message": str(exc)[:500]})
            raise

    def _create_suggestions_from_result(self, result):
        self.ensure_one()
        Suggestion = self.env["helpdesk.ai.suggestion"]
        # Replace previous pending suggestions from this request.
        self.suggestion_ids.filtered(lambda s: s.state == "pending").unlink()
        for item in result.get("suggestions") or []:
            suggestion_type = item.get("suggestion_type") or "summary"
            if suggestion_type not in dict(Suggestion._fields["suggestion_type"].selection):
                suggestion_type = "summary"
            payload = item.get("payload") or {}
            Suggestion.create(
                {
                    "request_id": self.id,
                    "ticket_id": self.ticket_id.id,
                    "suggestion_type": suggestion_type,
                    "title": (item.get("title") or suggestion_type)[:200],
                    "content": item.get("content") or "",
                    "confidence": float(item.get("confidence") or 0.0),
                    "payload_json": json.dumps(payload, default=str),
                    "suggested_priority": payload.get("priority"),
                    "suggested_team_id": payload.get("team_id") or False,
                    "suggested_article_id": payload.get("article_id") or False,
                }
            )
