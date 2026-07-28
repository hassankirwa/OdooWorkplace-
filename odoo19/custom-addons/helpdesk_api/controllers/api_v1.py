import base64
import hashlib
import json
import logging
import time

from odoo import http
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request
from odoo.osv import expression


_logger = logging.getLogger(__name__)

ALLOWED_SORTS = {
    "id": "id",
    "create_date": "create_date",
    "write_date": "write_date",
    "priority": "priority",
    "ticket_number": "ticket_number",
    "name": "name",
}
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
ALLOWED_MIME_PREFIXES = (
    "image/",
    "text/",
    "application/pdf",
    "application/msword",
    "application/vnd.",
)


class HelpdeskApiV1Controller(http.Controller):
    # ------------------------------------------------------------------ helpers
    def _json(self, payload, status=200, headers=None):
        hdrs = [("Content-Type", "application/json")]
        if headers:
            hdrs.extend(headers)
        return request.make_json_response(payload, status=status, headers=hdrs)

    def _error(self, status, code, message, **extra):
        body = {"ok": False, "error": {"code": code, "message": message}}
        if extra:
            body["error"].update(extra)
        return self._json(body, status=status)

    def _require_api_user(self):
        user = request.env.user
        if user._is_public() or not user.has_group("helpdesk_core.group_helpdesk_api"):
            return self._error(403, "forbidden", "Helpdesk API access required.")
        return None

    def _rate_limit_or_error(self):
        limit = int(
            request.env["ir.config_parameter"]
            .sudo()
            .get_param("helpdesk_api.rate_limit_per_minute", "120")
        )
        count = request.env["helpdesk.api.request.log"]._count_recent(request.env.user, 60)
        if count >= limit:
            return self._error(429, "rate_limited", f"Rate limit exceeded ({limit}/min).")
        return None

    def _parse_json_body(self):
        raw = request.httprequest.get_data() or b"{}"
        if not raw.strip():
            return {}, b"{}"
        try:
            return json.loads(raw.decode("utf-8")), raw
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, raw

    def _idempotency_key(self):
        return (request.httprequest.headers.get("Idempotency-Key") or "").strip() or False

    def _body_hash(self, raw):
        return hashlib.sha256(raw or b"").hexdigest()

    def _log(self, method, path, status, started, idempotency_key=False, error=False):
        duration = max(0.0, (time.monotonic() - started) * 1000.0)
        try:
            request.env["helpdesk.api.request.log"]._log(
                method,
                path,
                status,
                duration_ms=duration,
                idempotency_key=idempotency_key,
                error=error,
            )
        except Exception:  # noqa: BLE001
            _logger.exception("Failed to write helpdesk API request log")

    def _ticket_domain_from_query(self, params):
        domain = []
        if params.get("ticket_number"):
            domain.append(("ticket_number", "=", params["ticket_number"]))
        if params.get("external_reference"):
            domain.append(("external_reference", "=", params["external_reference"]))
        if params.get("partner_id"):
            domain.append(("partner_id", "=", int(params["partner_id"])))
        if params.get("partner_email"):
            domain.append(("partner_email", "ilike", params["partner_email"]))
        if params.get("team_id"):
            domain.append(("team_id", "=", int(params["team_id"])))
        if params.get("user_id"):
            domain.append(("user_id", "=", int(params["user_id"])))
        if params.get("stage_id"):
            domain.append(("stage_id", "=", int(params["stage_id"])))
        if params.get("priority"):
            domain.append(("priority", "=", params["priority"]))
        if params.get("state_category"):
            domain.append(("stage_id.state_category", "=", params["state_category"]))
        if params.get("company_id"):
            domain.append(("company_id", "=", int(params["company_id"])))
        if params.get("q"):
            q = params["q"]
            domain = expression.AND(
                [
                    domain,
                    [
                        "|",
                        "|",
                        ("name", "ilike", q),
                        ("ticket_number", "ilike", q),
                        ("external_reference", "ilike", q),
                    ],
                ]
            )
        return domain

    def _sort_order(self, params):
        sort = (params.get("sort") or "id").strip()
        direction = (params.get("order") or "desc").strip().lower()
        if direction not in ("asc", "desc"):
            direction = "desc"
        field = ALLOWED_SORTS.get(sort, "id")
        return f"{field} {direction}, id {direction}"

    def _pagination(self, params):
        try:
            page = max(1, int(params.get("page") or 1))
        except ValueError:
            page = 1
        try:
            page_size = int(params.get("page_size") or DEFAULT_PAGE_SIZE)
        except ValueError:
            page_size = DEFAULT_PAGE_SIZE
        page_size = max(1, min(page_size, MAX_PAGE_SIZE))
        offset = (page - 1) * page_size
        return page, page_size, offset

    def _get_ticket(self, ticket_id):
        ticket = request.env["helpdesk.ticket"].browse(ticket_id)
        ticket.check_access("read")
        if not ticket.exists():
            raise MissingError("Ticket not found")
        return ticket

    def _vals_from_payload(self, payload, creating=False):
        allowed = {
            "name",
            "description",
            "partner_id",
            "partner_name",
            "partner_email",
            "partner_phone",
            "phone_number",
            "team_id",
            "user_id",
            "category_id",
            "ticket_type_id",
            "channel_id",
            "priority",
            "impact",
            "urgency",
            "stage_id",
            "external_reference",
            "company_id",
            "site_id",
            "asset_id",
        }
        vals = {key: payload[key] for key in allowed if key in payload}
        if creating and not vals.get("name"):
            raise ValidationError("Field 'name' is required.")
        return vals

    def _serialize_message(self, message):
        return {
            "id": message.id,
            "date": message.date.isoformat(sep=" ") if message.date else False,
            "body": message.body,
            "message_type": message.message_type,
            "subtype": message.subtype_id.name if message.subtype_id else False,
            "author": {
                "id": message.author_id.id,
                "name": message.author_id.name,
            }
            if message.author_id
            else None,
            "is_internal": bool(
                message.subtype_id and message.subtype_id == request.env.ref("mail.mt_note")
            ),
            "attachments": [
                {
                    "id": att.id,
                    "name": att.name,
                    "mimetype": att.mimetype,
                    "file_size": att.file_size,
                }
                for att in message.attachment_ids
            ],
        }

    def _guard(self, started, path, method="GET"):
        denied = self._require_api_user()
        if denied:
            self._log(method, path, 403, started, error="forbidden")
            return denied
        limited = self._rate_limit_or_error()
        if limited:
            self._log(method, path, 429, started, error="rate_limited")
            return limited
        return None

    # ------------------------------------------------------------------ tickets
    @http.route(
        "/api/v1/helpdesk/tickets",
        type="http",
        auth="bearer",
        methods=["GET"],
        csrf=False,
        save_session=False,
        readonly=True,
    )
    def tickets_list(self, **params):
        started = time.monotonic()
        path = "/api/v1/helpdesk/tickets"
        if err := self._guard(started, path):
            return err
        try:
            domain = self._ticket_domain_from_query(params)
            page, page_size, offset = self._pagination(params)
            Ticket = request.env["helpdesk.ticket"]
            total = Ticket.search_count(domain)
            tickets = Ticket.search(domain, order=self._sort_order(params), limit=page_size, offset=offset)
            payload = {
                "ok": True,
                "page": page,
                "page_size": page_size,
                "total": total,
                "sort": params.get("sort") or "id",
                "order": (params.get("order") or "desc").lower(),
                "data": [t._api_v1_serialize() for t in tickets],
            }
            self._log("GET", path, 200, started)
            return self._json(payload)
        except (AccessError, MissingError, ValidationError, UserError, ValueError) as exc:
            self._log("GET", path, 400, started, error=str(exc))
            return self._error(400, "bad_request", str(exc))
        except Exception as exc:  # noqa: BLE001
            _logger.exception("tickets_list failed")
            self._log("GET", path, 500, started, error=str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    @http.route(
        "/api/v1/helpdesk/tickets",
        type="http",
        auth="bearer",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def tickets_create(self, **kwargs):
        started = time.monotonic()
        path = "/api/v1/helpdesk/tickets"
        if err := self._guard(started, path, method="POST"):
            return err
        idem = self._idempotency_key()
        payload, raw = self._parse_json_body()
        if payload is None:
            self._log("POST", path, 400, started, idem, "invalid_json")
            return self._error(400, "invalid_json", "Request body must be JSON.")
        Idem = request.env["helpdesk.api.idempotency"]
        if idem:
            cached = Idem._get_cached(idem)
            if cached:
                self._log("POST", path, cached.response_status, started, idem)
                return self._json(
                    cached.get_response_payload(),
                    status=cached.response_status,
                    headers=[("Idempotent-Replay", "true")],
                )
        try:
            vals = self._vals_from_payload(payload, creating=True)
            ticket = (
                request.env["helpdesk.ticket"]
                .with_context(default_state=False, default_name=False)
                .create(vals)
            )
            body = {"ok": True, "data": ticket._api_v1_serialize()}
            Idem._store(
                idem,
                "POST",
                path,
                201,
                body,
                request_hash=self._body_hash(raw),
                record=ticket,
            )
            self._log("POST", path, 201, started, idem)
            return self._json(body, status=201)
        except (AccessError, ValidationError, UserError) as exc:
            self._log("POST", path, 400, started, idem, str(exc))
            return self._error(400, "bad_request", str(exc))
        except Exception as exc:  # noqa: BLE001
            _logger.exception("tickets_create failed")
            self._log("POST", path, 500, started, idem, str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    @http.route(
        "/api/v1/helpdesk/tickets/<int:ticket_id>",
        type="http",
        auth="bearer",
        methods=["GET"],
        csrf=False,
        save_session=False,
        readonly=True,
    )
    def tickets_get(self, ticket_id, **kwargs):
        started = time.monotonic()
        path = f"/api/v1/helpdesk/tickets/{ticket_id}"
        if err := self._guard(started, path):
            return err
        try:
            ticket = self._get_ticket(ticket_id)
            payload = {"ok": True, "data": ticket._api_v1_serialize()}
            self._log("GET", path, 200, started)
            return self._json(payload)
        except MissingError:
            self._log("GET", path, 404, started, error="not_found")
            return self._error(404, "not_found", "Ticket not found.")
        except AccessError:
            self._log("GET", path, 403, started, error="forbidden")
            return self._error(403, "forbidden", "Access denied.")
        except Exception as exc:  # noqa: BLE001
            _logger.exception("tickets_get failed")
            self._log("GET", path, 500, started, error=str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    @http.route(
        "/api/v1/helpdesk/tickets/<int:ticket_id>",
        type="http",
        auth="bearer",
        methods=["PATCH"],
        csrf=False,
        save_session=False,
    )
    def tickets_patch(self, ticket_id, **kwargs):
        started = time.monotonic()
        path = f"/api/v1/helpdesk/tickets/{ticket_id}"
        if err := self._guard(started, path, method="PATCH"):
            return err
        payload, _raw = self._parse_json_body()
        if payload is None:
            self._log("PATCH", path, 400, started, error="invalid_json")
            return self._error(400, "invalid_json", "Request body must be JSON.")
        try:
            ticket = self._get_ticket(ticket_id)
            ticket.check_access("write")
            vals = self._vals_from_payload(payload, creating=False)
            if not vals:
                return self._error(400, "bad_request", "No updatable fields provided.")
            ticket.write(vals)
            body = {"ok": True, "data": ticket._api_v1_serialize()}
            self._log("PATCH", path, 200, started)
            return self._json(body)
        except MissingError:
            self._log("PATCH", path, 404, started, error="not_found")
            return self._error(404, "not_found", "Ticket not found.")
        except AccessError:
            self._log("PATCH", path, 403, started, error="forbidden")
            return self._error(403, "forbidden", "Access denied.")
        except (ValidationError, UserError) as exc:
            self._log("PATCH", path, 400, started, error=str(exc))
            return self._error(400, "bad_request", str(exc))
        except Exception as exc:  # noqa: BLE001
            _logger.exception("tickets_patch failed")
            self._log("PATCH", path, 500, started, error=str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    # ------------------------------------------------------------------ messages
    @http.route(
        "/api/v1/helpdesk/tickets/<int:ticket_id>/messages",
        type="http",
        auth="bearer",
        methods=["GET"],
        csrf=False,
        save_session=False,
        readonly=True,
    )
    def ticket_messages_list(self, ticket_id, **params):
        started = time.monotonic()
        path = f"/api/v1/helpdesk/tickets/{ticket_id}/messages"
        if err := self._guard(started, path):
            return err
        try:
            ticket = self._get_ticket(ticket_id)
            include_internal = str(params.get("include_internal") or "").lower() in (
                "1",
                "true",
                "yes",
            )
            if include_internal and not request.env.user.has_group(
                "support_helpdesk_ticket.group_helpdesk_manager"
            ):
                self._log("GET", path, 403, started, error="include_internal_forbidden")
                return self._error(
                    403,
                    "forbidden",
                    "include_internal requires Helpdesk Manager.",
                )
            messages = ticket.message_ids.sorted(key=lambda m: (m.date or m.create_date, m.id))
            data = []
            note = request.env.ref("mail.mt_note", raise_if_not_found=False)
            for message in messages:
                if message.message_type not in ("comment", "email"):
                    continue
                is_internal = bool(note and message.subtype_id == note)
                if is_internal and not include_internal:
                    continue
                data.append(self._serialize_message(message))
            payload = {"ok": True, "ticket_id": ticket.id, "total": len(data), "data": data}
            self._log("GET", path, 200, started)
            return self._json(payload)
        except MissingError:
            self._log("GET", path, 404, started, error="not_found")
            return self._error(404, "not_found", "Ticket not found.")
        except AccessError:
            self._log("GET", path, 403, started, error="forbidden")
            return self._error(403, "forbidden", "Access denied.")
        except Exception as exc:  # noqa: BLE001
            _logger.exception("ticket_messages_list failed")
            self._log("GET", path, 500, started, error=str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    @http.route(
        "/api/v1/helpdesk/tickets/<int:ticket_id>/messages",
        type="http",
        auth="bearer",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def ticket_messages_create(self, ticket_id, **kwargs):
        started = time.monotonic()
        path = f"/api/v1/helpdesk/tickets/{ticket_id}/messages"
        if err := self._guard(started, path, method="POST"):
            return err
        payload, _raw = self._parse_json_body()
        if payload is None:
            self._log("POST", path, 400, started, error="invalid_json")
            return self._error(400, "invalid_json", "Request body must be JSON.")
        try:
            ticket = self._get_ticket(ticket_id)
            ticket.check_access("write")
            body = (payload.get("body") or payload.get("message") or "").strip()
            if not body:
                return self._error(400, "bad_request", "Message body is required.")
            # Public customer-facing comments only; never default to internal notes.
            subtype = request.env.ref("mail.mt_comment")
            message = ticket.message_post(
                body=body,
                message_type="comment",
                subtype_id=subtype.id,
            )
            result = {"ok": True, "data": self._serialize_message(message)}
            self._log("POST", path, 201, started)
            return self._json(result, status=201)
        except MissingError:
            self._log("POST", path, 404, started, error="not_found")
            return self._error(404, "not_found", "Ticket not found.")
        except AccessError:
            self._log("POST", path, 403, started, error="forbidden")
            return self._error(403, "forbidden", "Access denied.")
        except (ValidationError, UserError) as exc:
            self._log("POST", path, 400, started, error=str(exc))
            return self._error(400, "bad_request", str(exc))
        except Exception as exc:  # noqa: BLE001
            _logger.exception("ticket_messages_create failed")
            self._log("POST", path, 500, started, error=str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    # ------------------------------------------------------------------ attachments
    @http.route(
        "/api/v1/helpdesk/tickets/<int:ticket_id>/attachments",
        type="http",
        auth="bearer",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def ticket_attachments_create(self, ticket_id, **kwargs):
        started = time.monotonic()
        path = f"/api/v1/helpdesk/tickets/{ticket_id}/attachments"
        if err := self._guard(started, path, method="POST"):
            return err
        payload, _raw = self._parse_json_body()
        if payload is None:
            self._log("POST", path, 400, started, error="invalid_json")
            return self._error(400, "invalid_json", "Request body must be JSON.")
        try:
            ticket = self._get_ticket(ticket_id)
            ticket.check_access("write")
            name = (payload.get("name") or "").strip()
            content_b64 = payload.get("content_base64") or payload.get("datas")
            mimetype = payload.get("mimetype") or "application/octet-stream"
            if not name or not content_b64:
                return self._error(400, "bad_request", "name and content_base64 are required.")
            if not any(mimetype.startswith(prefix) for prefix in ALLOWED_MIME_PREFIXES):
                return self._error(400, "unsupported_media", f"MIME type not allowed: {mimetype}")
            try:
                raw = base64.b64decode(content_b64)
            except Exception:
                return self._error(400, "bad_request", "content_base64 is invalid.")
            max_bytes = int(
                request.env["ir.config_parameter"]
                .sudo()
                .get_param("helpdesk_api.max_attachment_bytes", str(MAX_ATTACHMENT_BYTES))
            )
            if len(raw) > max_bytes:
                return self._error(
                    400,
                    "payload_too_large",
                    f"Attachment exceeds {max_bytes} bytes.",
                )
            attachment = request.env["ir.attachment"].create(
                {
                    "name": name,
                    "datas": base64.b64encode(raw),
                    "res_model": "helpdesk.ticket",
                    "res_id": ticket.id,
                    "mimetype": mimetype,
                }
            )
            ticket.message_post(
                body=request.env._("Attachment uploaded via API: %s", name),
                attachment_ids=[attachment.id],
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )
            body = {
                "ok": True,
                "data": {
                    "id": attachment.id,
                    "name": attachment.name,
                    "mimetype": attachment.mimetype,
                    "file_size": attachment.file_size,
                },
            }
            self._log("POST", path, 201, started)
            return self._json(body, status=201)
        except MissingError:
            self._log("POST", path, 404, started, error="not_found")
            return self._error(404, "not_found", "Ticket not found.")
        except AccessError:
            self._log("POST", path, 403, started, error="forbidden")
            return self._error(403, "forbidden", "Access denied.")
        except Exception as exc:  # noqa: BLE001
            _logger.exception("ticket_attachments_create failed")
            self._log("POST", path, 500, started, error=str(exc))
            return self._error(500, "server_error", "Unexpected server error.")

    # ------------------------------------------------------------------ meta
    @http.route(
        "/api/v1/helpdesk/meta",
        type="http",
        auth="bearer",
        methods=["GET"],
        csrf=False,
        save_session=False,
        readonly=True,
    )
    def meta(self, **kwargs):
        started = time.monotonic()
        path = "/api/v1/helpdesk/meta"
        if err := self._guard(started, path):
            return err
        Stage = request.env["helpdesk.ticket.stage"]
        Team = request.env["helpdesk.team"]
        payload = {
            "ok": True,
            "data": {
                "version": "v1",
                "stages": [
                    {
                        "id": s.id,
                        "name": s.name,
                        "state_category": s.state_category,
                        "sequence": s.sequence,
                    }
                    for s in Stage.search([], order="sequence, id")
                ],
                "teams": [{"id": t.id, "name": t.name} for t in Team.search([], order="name")],
            },
        }
        self._log("GET", path, 200, started)
        return self._json(payload)
