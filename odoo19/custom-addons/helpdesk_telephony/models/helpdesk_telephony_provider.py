import hashlib
import hmac
import logging

from odoo import api, fields, models
from odoo.exceptions import ValidationError


_logger = logging.getLogger(__name__)


class HelpdeskTelephonyProvider(models.Model):
    _name = "helpdesk.telephony.provider"
    _description = "Helpdesk Telephony Provider"
    _order = "name"
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(
        required=True,
        index=True,
        help="URL slug used in /helpdesk/telephony/webhook/<code>",
    )
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    provider_type = fields.Selection(
        [
            ("generic", "Generic HMAC"),
            ("twilio", "Twilio-style"),
            ("africas_talking", "Africa's Talking-style"),
        ],
        default="generic",
        required=True,
    )
    webhook_secret = fields.Char(
        required=True,
        help="Shared secret used to verify inbound webhook signatures.",
    )
    signature_header = fields.Char(
        default="X-Helpdesk-Signature",
        help="HTTP header carrying the HMAC hex digest.",
    )
    click_to_call_url = fields.Char(
        help="URL template for click-to-call. Use {phone} and {ticket}. "
        "Leave empty to use tel:{phone}.",
    )
    auto_link_open_ticket = fields.Boolean(
        default=True,
        help="Automatically link inbound calls to an open ticket for the matched partner.",
    )
    note = fields.Text()

    _sql_constraints = [
        (
            "code_company_uniq",
            "unique(code, company_id)",
            "Provider code must be unique per company.",
        )
    ]

    @api.constrains("code")
    def _check_code(self):
        for provider in self:
            if not provider.code or not provider.code.replace("_", "").replace("-", "").isalnum():
                raise ValidationError(
                    self.env._("Provider code may only contain letters, digits, - and _.")
                )

    def _verify_signature(self, raw_body, headers):
        self.ensure_one()
        header_name = (self.signature_header or "X-Helpdesk-Signature").lower()
        provided = ""
        for key, value in (headers or {}).items():
            if key.lower() == header_name:
                provided = (value or "").strip()
                break
        if not provided:
            return False
        digest = hmac.new(
            (self.webhook_secret or "").encode("utf-8"),
            raw_body or b"",
            hashlib.sha256,
        ).hexdigest()
        # Accept either bare hex or sha256=<hex>
        candidates = {provided.lower(), provided.lower().removeprefix("sha256=")}
        return any(hmac.compare_digest(digest, candidate) for candidate in candidates)

    def _build_click_to_call_url(self, phone, ticket=False):
        self.ensure_one()
        phone = phone or ""
        if self.click_to_call_url:
            return self.click_to_call_url.format(
                phone=phone,
                ticket=ticket.ticket_number if ticket else "",
            )
        return f"tel:{phone}"
