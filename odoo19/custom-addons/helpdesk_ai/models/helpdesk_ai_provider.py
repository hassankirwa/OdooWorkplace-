import json
import logging
import urllib.request

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext


_logger = logging.getLogger(__name__)


class HelpdeskAiProvider(models.Model):
    _name = "helpdesk.ai.provider"
    _description = "Helpdesk AI Provider"
    _order = "sequence, name"
    _check_company_auto = True

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    provider_type = fields.Selection(
        [
            ("mock", "Local Mock (demo)"),
            ("http", "HTTP JSON adapter"),
        ],
        default="mock",
        required=True,
    )
    endpoint_url = fields.Char(
        help="HTTP adapter URL. Receives JSON prompt payload and should return suggestions JSON.",
    )
    api_key = fields.Char()
    model_name = fields.Char(default="techserve-mock-v1")
    timeout_seconds = fields.Integer(default=20)
    note = fields.Text()

    _code_company_uniq = models.Constraint(
        "unique(code, company_id)",
        "Provider code must be unique per company.",
    )

    @api.model
    def _get_default_provider(self, company=None):
        company = company or self.env.company
        return self.search(
            [("company_id", "=", company.id), ("active", "=", True)],
            order="sequence, id",
            limit=1,
        )

    def _run(self, ai_request):
        self.ensure_one()
        if self.provider_type == "mock":
            return self._run_mock(ai_request)
        if self.provider_type == "http":
            return self._run_http(ai_request)
        raise UserError(self.env._("Unsupported AI provider type: %s", self.provider_type))

    def _ticket_context(self, ticket):
        body = html2plaintext(ticket.description or "")[:4000]
        return {
            "ticket_id": ticket.id,
            "ticket_number": ticket.ticket_number,
            "name": ticket.name,
            "description": body,
            "priority": ticket.priority,
            "team": ticket.team_id.name if ticket.team_id else False,
            "category": ticket.category_id.name if ticket.category_id else False,
            "ticket_type": ticket.ticket_type_id.name if ticket.ticket_type_id else False,
            "partner": ticket.partner_id.name if ticket.partner_id else ticket.partner_name,
        }

    def _run_mock(self, ai_request):
        ticket = ai_request.ticket_id
        ctx = self._ticket_context(ticket)
        text = f"{ctx['name']} {ctx['description']}".lower()
        suggestions = []

        suggestions.append(
            {
                "suggestion_type": "summary",
                "title": "Ticket summary",
                "content": (
                    f"Customer reports: {ticket.name}. "
                    f"Current priority {ticket.priority_label or ticket.priority}. "
                    "AI draft only — review before acting."
                ),
                "confidence": 0.72,
            }
        )

        if any(token in text for token in ("camera", "cctv", "nvr", "offline")):
            suggestions.append(
                {
                    "suggestion_type": "classification",
                    "title": "Likely incident class",
                    "content": "Hardware / CCTV connectivity incident",
                    "confidence": 0.81,
                    "payload": {"labels": ["cctv", "connectivity"]},
                }
            )
            suggestions.append(
                {
                    "suggestion_type": "priority",
                    "title": "Suggested priority",
                    "content": "Raise to High (P2) if site monitoring is impacted.",
                    "confidence": 0.64,
                    "payload": {"priority": "1"},
                }
            )
            draft = (
                "Hello,\n\nThanks for reporting the CCTV issue. "
                "Please confirm whether the NVR is reachable on the LAN and share "
                "the camera channel IDs affected. We will check PoE/switch ports next.\n\n"
                "Regards,\nTechServe Support"
            )
            suggestions.append(
                {
                    "suggestion_type": "response_draft",
                    "title": "Customer reply draft",
                    "content": draft,
                    "confidence": 0.7,
                }
            )
            suggestions.append(
                {
                    "suggestion_type": "action_items",
                    "title": "Suggested action items",
                    "content": "1) Verify PoE port LEDs\n2) Power-cycle camera\n3) Confirm NVR channel status",
                    "confidence": 0.68,
                }
            )

        if ticket.team_id:
            alt_team = self.env["helpdesk.team"].search(
                [
                    ("company_id", "in", [False, ticket.company_id.id]),
                    ("id", "!=", ticket.team_id.id),
                ],
                limit=1,
            )
            if alt_team and any(token in text for token in ("field", "onsite", "visit", "install")):
                suggestions.append(
                    {
                        "suggestion_type": "team",
                        "title": "Suggested team",
                        "content": f"Consider routing to {alt_team.name}",
                        "confidence": 0.55,
                        "payload": {"team_id": alt_team.id},
                    }
                )

        Article = self.env["helpdesk.knowledge.article"]
        if "name" in Article._fields:
            articles = Article.search(
                [
                    ("company_id", "in", [False, ticket.company_id.id]),
                    ("state", "=", "published"),
                ],
                limit=5,
            )
            for article in articles:
                hay = f"{article.name} {html2plaintext(article.content or '')}".lower()
                if any(token in hay and token in text for token in ("cctv", "camera", "nvr", "offline")):
                    suggestions.append(
                        {
                            "suggestion_type": "article",
                            "title": f"Suggested article: {article.name}",
                            "content": article.name,
                            "confidence": 0.6,
                            "payload": {"article_id": article.id},
                        }
                    )
                    break

        if ai_request.request_type == "resolution_summary" or ticket.stage_id.is_resolved:
            suggestions.append(
                {
                    "suggestion_type": "resolution_summary",
                    "title": "Resolution summary draft",
                    "content": (
                        f"Issue '{ticket.name}' addressed. "
                        "Confirm customer acceptance before closure."
                    ),
                    "confidence": 0.58,
                }
            )

        return {
            "provider": self.code,
            "model": self.model_name,
            "suggestions": suggestions,
            "raw_text": json.dumps({"mock": True, "ticket": ctx["ticket_number"]}),
        }

    def _run_http(self, ai_request):
        self.ensure_one()
        if not self.endpoint_url:
            raise UserError(self.env._("HTTP AI provider requires an endpoint URL."))
        payload = {
            "request_type": ai_request.request_type,
            "model": self.model_name,
            "ticket": self._ticket_context(ai_request.ticket_id),
            "instructions": (
                "Return JSON with key suggestions: "
                "[{suggestion_type, title, content, confidence, payload}]. "
                "Do not execute actions; advisory only."
            ),
        }
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "User-Agent": "TechServe-Helpdesk-AI/1.0"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(self.endpoint_url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds or 20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                data = json.loads(raw or "{}")
        except Exception as exc:  # noqa: BLE001
            _logger.warning("AI HTTP provider failed: %s", exc)
            raise UserError(self.env._("AI provider call failed: %s", exc)) from exc
        if "suggestions" not in data:
            raise UserError(self.env._("AI provider response missing 'suggestions'."))
        data.setdefault("provider", self.code)
        data.setdefault("model", self.model_name)
        data.setdefault("raw_text", raw)
        return data
