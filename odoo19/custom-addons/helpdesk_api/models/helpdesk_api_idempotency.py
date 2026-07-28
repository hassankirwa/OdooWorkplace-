import json

from odoo import api, fields, models


class HelpdeskApiIdempotency(models.Model):
    _name = "helpdesk.api.idempotency"
    _description = "Helpdesk API Idempotency Key"
    _order = "create_date desc"

    key = fields.Char(required=True, index=True)
    user_id = fields.Many2one("res.users", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    method = fields.Char(required=True)
    path = fields.Char(required=True)
    request_hash = fields.Char(help="Optional hash of request body for conflict detection.")
    response_status = fields.Integer(required=True)
    response_body = fields.Text(required=True)
    resource_model = fields.Char()
    resource_id = fields.Integer()

    _user_key_uniq = models.Constraint(
        "unique(user_id, key)",
        "Idempotency keys must be unique per API user.",
    )

    @api.model
    def _get_cached(self, key):
        if not key:
            return self.browse()
        return self.search(
            [("user_id", "=", self.env.uid), ("key", "=", key)],
            limit=1,
        )

    @api.model
    def _store(self, key, method, path, status, payload, request_hash=None, record=None):
        if not key:
            return self.browse()
        existing = self._get_cached(key)
        vals = {
            "key": key,
            "user_id": self.env.uid,
            "company_id": self.env.company.id,
            "method": method,
            "path": path,
            "request_hash": request_hash,
            "response_status": status,
            "response_body": json.dumps(payload, default=str),
            "resource_model": record._name if record else False,
            "resource_id": record.id if record else False,
        }
        if existing:
            existing.write(vals)
            return existing
        return self.create(vals)

    def get_response_payload(self):
        self.ensure_one()
        return json.loads(self.response_body or "{}")
