import json
import logging
from datetime import timedelta

from odoo import fields, http
from odoo.http import request


_logger = logging.getLogger(__name__)


class HelpdeskTelephonyWebhookController(http.Controller):
    @http.route(
        "/helpdesk/telephony/webhook/<string:provider_code>",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def telephony_webhook(self, provider_code, **kwargs):
        raw = request.httprequest.get_data()
        headers = {key: value for key, value in request.httprequest.headers.items()}
        Provider = request.env["helpdesk.telephony.provider"].sudo()
        provider = Provider.search(
            [("code", "=", provider_code), ("active", "=", True)], limit=1
        )
        if not provider:
            return request.make_json_response(
                {"ok": False, "error": "unknown_provider"}, status=404
            )
        if not provider._verify_signature(raw, headers):
            _logger.warning(
                "Rejected telephony webhook for provider %s: bad signature",
                provider_code,
            )
            return request.make_json_response(
                {"ok": False, "error": "invalid_signature"}, status=401
            )

        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return request.make_json_response(
                {"ok": False, "error": "invalid_json"}, status=400
            )

        result = self._upsert_call_log(provider, payload)
        return request.make_json_response(result)

    def _upsert_call_log(self, provider, payload):
        CallLog = request.env["helpdesk.call.log"].sudo()
        external_id = str(
            payload.get("call_id")
            or payload.get("CallSid")
            or payload.get("sessionId")
            or ""
        ).strip()
        if not external_id:
            return {"ok": False, "error": "missing_call_id"}

        existing = CallLog.search(
            [
                ("provider_id", "=", provider.id),
                ("external_call_id", "=", external_id),
            ],
            limit=1,
        )

        direction = (payload.get("direction") or "inbound").lower()
        if direction not in ("inbound", "outbound"):
            direction = "inbound"
        phone = (
            payload.get("phone")
            or payload.get("From")
            or payload.get("caller")
            or payload.get("caller_number")
            or ""
        )
        callee = (
            payload.get("to")
            or payload.get("To")
            or payload.get("callee")
            or payload.get("callee_number")
            or ""
        )
        partner = CallLog._find_partner_by_phone(phone, company=provider.company_id)
        ticket = False
        if partner and provider.auto_link_open_ticket:
            ticket = CallLog._find_open_ticket_for_partner(
                partner, company=provider.company_id
            )

        duration_seconds = float(payload.get("duration_seconds") or payload.get("Duration") or 0)
        call_date = fields.Datetime.now()
        if payload.get("started_at"):
            call_date = fields.Datetime.to_datetime(payload["started_at"])
        call_end = False
        if duration_seconds:
            call_end = call_date + timedelta(seconds=duration_seconds)
        elif payload.get("ended_at"):
            call_end = fields.Datetime.to_datetime(payload["ended_at"])

        outcome = payload.get("outcome") or payload.get("CallStatus") or "other"
        outcome_map = {
            "completed": "resolved",
            "answered": "resolved",
            "busy": "busy",
            "no-answer": "no_answer",
            "no_answer": "no_answer",
            "failed": "missed",
            "canceled": "missed",
            "cancelled": "missed",
            "voicemail": "voicemail",
        }
        call_outcome = outcome_map.get(str(outcome).lower(), "other")
        if call_outcome not in dict(CallLog._fields["call_outcome"].selection):
            call_outcome = "other"

        agent = request.env.user
        if payload.get("agent_email"):
            agent = (
                request.env["res.users"]
                .sudo()
                .search([("login", "=", payload["agent_email"])], limit=1)
                or agent
            )

        vals = {
            "provider_id": provider.id,
            "external_call_id": external_id,
            "direction": direction,
            "phone_number": phone or callee or "unknown",
            "caller_number": phone or False,
            "callee_number": callee or False,
            "partner_id": partner.id if partner else False,
            "contact_name": payload.get("contact_name")
            or (partner.name if partner else False),
            "subject": payload.get("subject")
            or request.env._("Telephony call %s", external_id),
            "description": payload.get("notes") or payload.get("description") or False,
            "recording_url": payload.get("recording_url") or payload.get("RecordingUrl"),
            "duration_seconds": duration_seconds,
            "call_date": call_date,
            "call_end_date": call_end,
            "call_outcome": call_outcome,
            "state": "completed" if call_end else "in_progress",
            "agent_id": agent.id,
        }
        if ticket:
            vals["ticket_id"] = ticket.id

        if existing:
            existing.write(vals)
            call = existing
            created = False
        else:
            # Avoid polluted defaults from other flows.
            call = CallLog.with_context(default_state="draft", default_name=False).create(
                vals
            )
            created = True

        return {
            "ok": True,
            "created": created,
            "call_log_id": call.id,
            "ticket_id": call.ticket_id.id if call.ticket_id else False,
            "partner_id": call.partner_id.id if call.partner_id else False,
        }
