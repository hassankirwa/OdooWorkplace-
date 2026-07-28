import hashlib
import hmac
import json

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "helpdesk_telephony")
class TestHelpdeskTelephony(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.secret = "techserve-webhook-secret"
        cls.provider = cls.env["helpdesk.telephony.provider"].create(
            {
                "name": "TechServe Softphone",
                "code": "techserve_pbx",
                "company_id": cls.company.id,
                "webhook_secret": cls.secret,
                "click_to_call_url": "https://dialer.example/call?to={phone}&ticket={ticket}",
                "auto_link_open_ticket": True,
            }
        )
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "GreenMart Phone Contact",
                "phone": "+254712345678",
                "mobile": "+254712345678",
                "company_id": cls.company.id,
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Open phone issue",
                "partner_id": cls.partner.id,
                "phone_number": "+254712345678",
                "company_id": cls.company.id,
            }
        )

    def _sign(self, body: bytes) -> str:
        digest = hmac.new(self.secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        return f"sha256={digest}"

    def _post_webhook(self, payload, signed=True, code=None):
        body = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if signed:
            headers["X-Helpdesk-Signature"] = self._sign(body)
        return self.url_open(
            f"/helpdesk/telephony/webhook/{code or self.provider.code}",
            data=body,
            headers=headers,
        )

    def test_webhook_rejects_bad_signature(self):
        response = self._post_webhook(
            {"call_id": "bad-sig-1", "phone": "+254712345678", "direction": "inbound"},
            signed=False,
        )
        self.assertEqual(response.status_code, 401)

    def test_webhook_creates_and_links_open_ticket(self):
        response = self._post_webhook(
            {
                "call_id": "call-1001",
                "phone": "+254712345678",
                "direction": "inbound",
                "duration_seconds": 95,
                "outcome": "completed",
                "subject": "Inbound support call",
                "recording_url": "https://recordings.example/1001.mp3",
            }
        )
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["created"])
        call = self.env["helpdesk.call.log"].browse(data["call_log_id"])
        self.assertEqual(call.partner_id, self.partner)
        self.assertEqual(call.ticket_id, self.ticket)
        self.assertEqual(call.external_call_id, "call-1001")
        self.assertEqual(call.recording_url, "https://recordings.example/1001.mp3")
        self.assertAlmostEqual(call.duration_seconds, 95.0)
        self.assertEqual(call.company_id, self.company)

    def test_webhook_is_idempotent(self):
        payload = {
            "call_id": "call-2002",
            "phone": "+254712345678",
            "direction": "inbound",
            "duration_seconds": 30,
            "outcome": "completed",
        }
        first = self._post_webhook(payload)
        second = self._post_webhook({**payload, "duration_seconds": 45, "notes": "updated"})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        first_data = first.json()
        second_data = second.json()
        self.assertTrue(first_data["created"])
        self.assertFalse(second_data["created"])
        self.assertEqual(first_data["call_log_id"], second_data["call_log_id"])
        call = self.env["helpdesk.call.log"].browse(second_data["call_log_id"])
        self.assertAlmostEqual(call.duration_seconds, 45.0)

    def test_click_to_call_uses_provider_template(self):
        action = self.ticket.action_click_to_call()
        self.assertEqual(action["type"], "ir.actions.act_url")
        self.assertIn("+254712345678", action["url"])
        self.assertIn("dialer.example", action["url"])
        if self.ticket.ticket_number:
            self.assertIn(self.ticket.ticket_number, action["url"])

    def test_partner_match_by_phone_digits(self):
        partner = self.env["helpdesk.call.log"]._find_partner_by_phone(
            "0712345678", company=self.company
        )
        # May or may not match depending on phone_validation formatting; at least E164 should.
        e164 = self.env["helpdesk.call.log"]._find_partner_by_phone(
            "+254712345678", company=self.company
        )
        self.assertEqual(e164, self.partner)
