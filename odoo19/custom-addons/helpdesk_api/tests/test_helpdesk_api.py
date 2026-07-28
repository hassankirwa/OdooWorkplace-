import base64
import json
from datetime import datetime, timedelta
from unittest import mock

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "helpdesk_api")
class TestHelpdeskApi(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.api_user = cls.env["res.users"].create(
            {
                "name": "API Tester",
                "login": "helpdesk.api.tester",
                "email": "helpdesk.api.tester@example.com",
                "group_ids": [
                    (
                        6,
                        0,
                        [
                            cls.env.ref("base.group_user").id,
                            cls.env.ref("helpdesk_core.group_helpdesk_api").id,
                        ],
                    )
                ],
            }
        )
        cls.api_key = (
            cls.env["res.users.apikeys"]
            .with_user(cls.api_user)
            .sudo()
            ._generate(None, "helpdesk api test", False)
        )
        cls.partner = cls.env["res.partner"].create(
            {
                "name": "API Customer",
                "email": "api.customer@example.com",
                "phone": "+254700111222",
            }
        )

    def _headers(self, idempotency_key=None):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _api(self, method, path, payload=None, idempotency_key=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        return self.url_open(
            path,
            data=data,
            method=method,
            headers=self._headers(idempotency_key),
        )

    def test_bearer_required(self):
        response = self.url_open("/api/v1/helpdesk/tickets", method="GET")
        self.assertIn(response.status_code, (401, 403))

    def test_create_list_get_patch_ticket(self):
        create = self._api(
            "POST",
            "/api/v1/helpdesk/tickets",
            {
                "name": "API created CCTV issue",
                "partner_id": self.partner.id,
                "description": "<p>NVR offline</p>",
                "external_reference": "EXT-API-001",
            },
        )
        self.assertEqual(create.status_code, 201, create.text)
        created = create.json()["data"]
        ticket_id = created["id"]
        self.assertEqual(created["external_reference"], "EXT-API-001")

        listing = self._api(
            "GET",
            f"/api/v1/helpdesk/tickets?external_reference=EXT-API-001&page_size=10",
        )
        self.assertEqual(listing.status_code, 200, listing.text)
        self.assertGreaterEqual(listing.json()["total"], 1)

        detail = self._api("GET", f"/api/v1/helpdesk/tickets/{ticket_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["data"]["id"], ticket_id)

        patched = self._api(
            "PATCH",
            f"/api/v1/helpdesk/tickets/{ticket_id}",
            {"priority": "2", "name": "API created CCTV issue (updated)"},
        )
        self.assertEqual(patched.status_code, 200, patched.text)
        self.assertEqual(patched.json()["data"]["name"], "API created CCTV issue (updated)")

    def test_idempotent_create(self):
        payload = {
            "name": "Idempotent ticket",
            "partner_id": self.partner.id,
            "external_reference": "EXT-IDEM-1",
        }
        first = self._api(
            "POST", "/api/v1/helpdesk/tickets", payload, idempotency_key="idem-1"
        )
        second = self._api(
            "POST", "/api/v1/helpdesk/tickets", payload, idempotency_key="idem-1"
        )
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(first.json()["data"]["id"], second.json()["data"]["id"])
        self.assertEqual(second.headers.get("Idempotent-Replay"), "true")
        tickets = self.env["helpdesk.ticket"].search(
            [("external_reference", "=", "EXT-IDEM-1")]
        )
        self.assertEqual(len(tickets), 1)

    def test_messages_exclude_internal_notes_by_default(self):
        ticket = self.env["helpdesk.ticket"].create(
            {"name": "Message API ticket", "partner_id": self.partner.id}
        )
        ticket.message_post(body="Public reply", message_type="comment", subtype_xmlid="mail.mt_comment")
        ticket.message_post(body="Secret note", message_type="comment", subtype_xmlid="mail.mt_note")
        response = self._api("GET", f"/api/v1/helpdesk/tickets/{ticket.id}/messages")
        self.assertEqual(response.status_code, 200, response.text)
        bodies = " ".join(item["body"] or "" for item in response.json()["data"])
        self.assertIn("Public reply", bodies)
        self.assertNotIn("Secret note", bodies)

    def test_attachment_rejected_when_too_large(self):
        ticket = self.env["helpdesk.ticket"].create(
            {"name": "Attach API ticket", "partner_id": self.partner.id}
        )
        self.env["ir.config_parameter"].sudo().set_param(
            "helpdesk_api.max_attachment_bytes", "10"
        )
        huge = base64.b64encode(b"0123456789abcdef").decode()
        response = self._api(
            "POST",
            f"/api/v1/helpdesk/tickets/{ticket.id}/attachments",
            {"name": "too-big.txt", "content_base64": huge, "mimetype": "text/plain"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "payload_too_large")

    def test_webhook_delivery_on_create(self):
        webhook = self.env["helpdesk.api.webhook"].create(
            {
                "name": "Test Hook",
                "url": "https://example.invalid/hook",
                "secret": "hook-secret",
                "company_id": self.env.company.id,
            }
        )
        with mock.patch("urllib.request.urlopen") as urlopen:
            mock_resp = mock.MagicMock()
            mock_resp.getcode.return_value = 200
            mock_resp.read.return_value = b'{"ok":true}'
            mock_resp.__enter__.return_value = mock_resp
            mock_resp.__exit__.return_value = False
            urlopen.return_value = mock_resp
            ticket = self.env["helpdesk.ticket"].create(
                {"name": "Webhook ticket", "partner_id": self.partner.id}
            )
        delivery = self.env["helpdesk.api.webhook.delivery"].search(
            [("webhook_id", "=", webhook.id), ("event", "=", "ticket.created")],
            limit=1,
        )
        self.assertTrue(delivery)
        self.assertEqual(delivery.state, "success")
        self.assertIn(str(ticket.id), delivery.payload)
