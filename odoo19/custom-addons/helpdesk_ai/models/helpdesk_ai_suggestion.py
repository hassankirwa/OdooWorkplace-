import json

from odoo import api, fields, models
from odoo.exceptions import UserError


class HelpdeskAiSuggestion(models.Model):
    _name = "helpdesk.ai.suggestion"
    _description = "Helpdesk AI Suggestion"
    _order = "create_date desc, id desc"
    _check_company_auto = True

    name = fields.Char(compute="_compute_name", store=True)
    request_id = fields.Many2one(
        "helpdesk.ai.request",
        required=True,
        ondelete="cascade",
        index=True,
    )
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
    suggestion_type = fields.Selection(
        [
            ("summary", "Summary"),
            ("classification", "Classification"),
            ("priority", "Priority"),
            ("team", "Team"),
            ("article", "Knowledge article"),
            ("response_draft", "Response draft"),
            ("action_items", "Action items"),
            ("resolution_summary", "Resolution summary"),
        ],
        required=True,
        index=True,
    )
    title = fields.Char(required=True)
    content = fields.Text(required=True)
    confidence = fields.Float()
    payload_json = fields.Text()
    suggested_priority = fields.Selection(
        selection=lambda self: self.env["helpdesk.ticket"]._fields["priority"].selection
    )
    suggested_team_id = fields.Many2one("helpdesk.team")
    suggested_article_id = fields.Many2one("helpdesk.knowledge.article")
    state = fields.Selection(
        [
            ("pending", "Pending review"),
            ("approved", "Approved"),
            ("applied", "Applied"),
            ("rejected", "Rejected"),
        ],
        default="pending",
        required=True,
        index=True,
    )
    reviewed_by_id = fields.Many2one("res.users")
    reviewed_at = fields.Datetime()
    apply_note = fields.Char()

    @api.depends("title", "suggestion_type")
    def _compute_name(self):
        for rec in self:
            rec.name = rec.title or rec.suggestion_type

    def _mark_reviewed(self, state, note=False):
        self.write(
            {
                "state": state,
                "reviewed_by_id": self.env.user.id,
                "reviewed_at": fields.Datetime.now(),
                "apply_note": note or False,
            }
        )

    def action_reject(self):
        pending = self.filtered(lambda s: s.state == "pending")
        pending._mark_reviewed("rejected", note="Rejected by human reviewer")
        for suggestion in pending:
            suggestion.ticket_id.message_post(
                body=self.env._(
                    "AI suggestion rejected: %s",
                    suggestion.title,
                ),
                message_type="notification",
                subtype_xmlid="mail.mt_note",
            )
        return True

    def action_approve(self):
        """Human approval without side effects (except audit)."""
        pending = self.filtered(lambda s: s.state == "pending")
        pending._mark_reviewed("approved", note="Approved pending apply")
        return True

    def action_approve_and_apply(self):
        """Explicit human confirmation to apply advisory changes."""
        for suggestion in self:
            if suggestion.state not in ("pending", "approved"):
                raise UserError(self.env._("Only pending/approved suggestions can be applied."))
            suggestion._apply()
        return True

    def action_insert_draft_as_note(self):
        """Insert response draft as internal note — never auto-sends to customer."""
        for suggestion in self:
            if suggestion.suggestion_type != "response_draft":
                raise UserError(self.env._("Only response drafts can be inserted as notes."))
            if suggestion.state not in ("pending", "approved", "applied"):
                raise UserError(self.env._("Rejected suggestions cannot be inserted."))
            suggestion.ticket_id.message_post(
                body=self.env._(
                    "<p><b>AI draft (human-reviewed, not sent):</b></p><pre>%s</pre>",
                    suggestion.content,
                ),
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )
            if suggestion.state == "pending":
                suggestion._mark_reviewed("applied", note="Inserted as internal note")
            else:
                suggestion.write(
                    {
                        "state": "applied",
                        "apply_note": "Inserted as internal note",
                        "reviewed_by_id": self.env.user.id,
                        "reviewed_at": fields.Datetime.now(),
                    }
                )
        return True

    def _apply(self):
        self.ensure_one()
        ticket = self.ticket_id
        note = False

        if self.suggestion_type == "priority":
            priority = self.suggested_priority
            if not priority:
                payload = json.loads(self.payload_json or "{}")
                priority = payload.get("priority")
            if not priority:
                raise UserError(self.env._("Suggestion has no priority to apply."))
            vals = {"priority": priority}
            if "priority_override_reason" in ticket._fields:
                vals["priority_override_reason"] = self.env._(
                    "Applied from AI suggestion #%s after human approval.", self.id
                )
            ticket.write(vals)
            note = self.env._("Applied AI priority suggestion.")

        elif self.suggestion_type == "team":
            team = self.suggested_team_id
            if not team:
                payload = json.loads(self.payload_json or "{}")
                team = self.env["helpdesk.team"].browse(payload.get("team_id") or 0)
            if not team:
                raise UserError(self.env._("Suggestion has no team to apply."))
            ticket.write({"team_id": team.id})
            note = self.env._("Applied AI team suggestion: %s", team.display_name)

        elif self.suggestion_type == "article":
            article = self.suggested_article_id
            if not article:
                payload = json.loads(self.payload_json or "{}")
                article = self.env["helpdesk.knowledge.article"].browse(
                    payload.get("article_id") or 0
                )
            if not article:
                raise UserError(self.env._("Suggestion has no article to link."))
            if "suggested_article_ids" in ticket._fields:
                ticket.suggested_article_ids = [(4, article.id)]
            if "knowledge_article_ids" in ticket._fields:
                ticket.knowledge_article_ids = [(4, article.id)]
            ticket.message_post(
                body=self.env._(
                    "AI-suggested article linked after human approval: %s",
                    article.display_name,
                ),
                message_type="notification",
                subtype_xmlid="mail.mt_note",
            )
            note = self.env._("Linked AI-suggested article.")

        elif self.suggestion_type == "response_draft":
            # Applying a draft only stores approval; posting is a separate action.
            note = self.env._(
                "Response draft approved. Use 'Insert as Internal Note' — do not auto-send."
            )

        elif self.suggestion_type in (
            "summary",
            "classification",
            "action_items",
            "resolution_summary",
        ):
            ticket.message_post(
                body=self.env._(
                    "<p><b>AI %(type)s (approved):</b></p><p>%(content)s</p>",
                    type=self.suggestion_type,
                    content=self.content,
                ),
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )
            note = self.env._("Logged approved AI %s as internal note.", self.suggestion_type)

        else:
            raise UserError(self.env._("This suggestion type cannot be applied automatically."))

        self._mark_reviewed("applied", note=note)
        return True
