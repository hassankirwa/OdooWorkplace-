import hashlib
import hmac
import json
import logging
import urllib.request

from odoo import api, fields, models
from odoo.exceptions import UserError


_logger = logging.getLogger(__name__)


class HelpdeskApiWebhook(models.Model):
    _name = "helpdesk.api.webhook"
    _description = "Helpdesk API Outbound Webhook"
    _order = "name"
    _check_company_auto = True

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    url = fields.Char(required=True)
    secret = fields.Char(
        required=True,
        help="HMAC-SHA256 secret. Signature header: X-Helpdesk-Signature: sha256=<hex>",
    )
    event_ticket_created = fields.Boolean(string="ticket.created", default=True)
    event_ticket_updated = fields.Boolean(string="ticket.updated", default=True)
    event_ticket_stage_changed = fields.Boolean(string="ticket.stage_changed", default=True)
    note = fields.Text()
    delivery_ids = fields.One2many(
        "helpdesk.api.webhook.delivery", "webhook_id", string="Deliveries"
    )
    delivery_count = fields.Integer(compute="_compute_delivery_count")

    def _compute_delivery_count(self):
        for webhook in self:
            webhook.delivery_count = len(webhook.delivery_ids)

    def action_view_deliveries(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Webhook Deliveries"),
            "res_model": "helpdesk.api.webhook.delivery",
            "view_mode": "list,form",
            "domain": [("webhook_id", "=", self.id)],
        }

    def action_test_webhook(self):
        self.ensure_one()
        payload = {
            "event": "webhook.test",
            "company_id": self.company_id.id,
            "data": {"message": "TechServe helpdesk webhook test"},
        }
        delivery = self._deliver("webhook.test", payload)
        if delivery.state != "success":
            raise UserError(self.env._("Webhook test failed: %s", delivery.response_body or delivery.error))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": self.env._("Webhook OK"),
                "message": self.env._("Test delivery succeeded with HTTP %s.", delivery.status_code),
                "type": "success",
            },
        }

    def _sign(self, raw_body):
        self.ensure_one()
        digest = hmac.new(
            (self.secret or "").encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return f"sha256={digest}"

    def _deliver(self, event, payload):
        self.ensure_one()
        body = json.dumps(payload, default=str).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Helpdesk-Event": event,
            "X-Helpdesk-Signature": self._sign(body),
            "User-Agent": "TechServe-Helpdesk-API/1.0",
        }
        status_code = 0
        response_body = ""
        error = False
        state = "success"
        try:
            req = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as resp:
                status_code = resp.getcode()
                response_body = resp.read(4096).decode("utf-8", errors="replace")
                if status_code >= 400:
                    state = "failed"
                    error = f"HTTP {status_code}"
        except Exception as exc:  # noqa: BLE001
            state = "failed"
            error = str(exc)[:500]
            _logger.warning("Webhook %s delivery failed: %s", self.name, error)
        return self.env["helpdesk.api.webhook.delivery"].sudo().create(
            {
                "webhook_id": self.id,
                "event": event,
                "payload": body.decode("utf-8"),
                "status_code": status_code,
                "response_body": response_body[:4000],
                "error": error,
                "state": state,
            }
        )

    @api.model
    def _notify_event(self, event, ticket, extra=None):
        domain = [("active", "=", True), ("company_id", "=", ticket.company_id.id)]
        if event == "ticket.created":
            domain.append(("event_ticket_created", "=", True))
        elif event == "ticket.stage_changed":
            domain.append(("event_ticket_stage_changed", "=", True))
        else:
            domain.append(("event_ticket_updated", "=", True))
        webhooks = self.sudo().search(domain)
        payload = {
            "event": event,
            "company_id": ticket.company_id.id,
            "data": ticket._api_v1_serialize(),
        }
        if extra:
            payload["extra"] = extra
        for webhook in webhooks:
            webhook._deliver(event, payload)


class HelpdeskApiWebhookDelivery(models.Model):
    _name = "helpdesk.api.webhook.delivery"
    _description = "Helpdesk API Webhook Delivery"
    _order = "create_date desc, id desc"

    webhook_id = fields.Many2one(
        "helpdesk.api.webhook", required=True, ondelete="cascade", index=True
    )
    event = fields.Char(required=True, index=True)
    payload = fields.Text()
    status_code = fields.Integer()
    response_body = fields.Text()
    error = fields.Char()
    state = fields.Selection(
        [("success", "Success"), ("failed", "Failed")],
        default="success",
        required=True,
        index=True,
    )
    company_id = fields.Many2one(related="webhook_id.company_id", store=True, index=True)
