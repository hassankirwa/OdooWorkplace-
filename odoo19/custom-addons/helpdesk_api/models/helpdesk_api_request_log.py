from datetime import timedelta

from odoo import api, fields, models


class HelpdeskApiRequestLog(models.Model):
    _name = "helpdesk.api.request.log"
    _description = "Helpdesk API Request Log"
    _order = "create_date desc, id desc"

    user_id = fields.Many2one("res.users", index=True, ondelete="set null")
    company_id = fields.Many2one("res.company", index=True)
    method = fields.Char(required=True)
    path = fields.Char(required=True, index=True)
    status_code = fields.Integer(required=True)
    duration_ms = fields.Float()
    ip_address = fields.Char()
    idempotency_key = fields.Char(index=True)
    error = fields.Char()

    @api.model
    def _log(self, method, path, status_code, duration_ms=0.0, idempotency_key=False, error=False):
        ip = False
        try:
            from odoo.http import request

            if request:
                ip = request.httprequest.environ.get("REMOTE_ADDR")
        except Exception:
            ip = False
        return self.sudo().create(
            {
                "user_id": self.env.uid or False,
                "company_id": self.env.company.id if self.env.company else False,
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_ms": duration_ms,
                "ip_address": ip,
                "idempotency_key": idempotency_key,
                "error": error,
            }
        )

    @api.model
    def _count_recent(self, user, seconds=60):
        since = fields.Datetime.now() - timedelta(seconds=seconds)
        return self.sudo().search_count(
            [
                ("user_id", "=", user.id),
                ("create_date", ">=", since),
            ]
        )
