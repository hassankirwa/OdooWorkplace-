from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "helpdesk_ai")
class TestHelpdeskAi(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.provider = cls.env["helpdesk.ai.provider"].create(
            {
                "name": "Test Mock AI",
                "code": "test_mock",
                "provider_type": "mock",
                "company_id": cls.env.company.id,
            }
        )
        cls.partner = cls.env["res.partner"].create({"name": "AI Customer"})
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "CCTV camera offline at Westlands",
                "partner_id": cls.partner.id,
                "description": "<p>NVR channel 3 is offline</p>",
                "company_id": cls.env.company.id,
            }
        )

    def test_ask_ai_creates_pending_suggestions(self):
        action = self.ticket.action_ask_ai_assist()
        self.assertEqual(action["res_model"], "helpdesk.ai.suggestion")
        request = self.ticket.ai_request_ids[:1]
        self.assertEqual(request.state, "done")
        self.assertTrue(self.ticket.ai_suggestion_ids)
        self.assertTrue(self.ticket.ai_pending_suggestion_count)

    def test_priority_apply_requires_human_action(self):
        self.ticket.action_ask_ai_assist()
        suggestion = self.ticket.ai_suggestion_ids.filtered(
            lambda s: s.suggestion_type == "priority"
        )[:1]
        self.assertTrue(suggestion)
        self.assertEqual(suggestion.state, "pending")
        old_priority = self.ticket.priority
        # Creating suggestions must not mutate ticket priority.
        self.assertEqual(self.ticket.priority, old_priority)
        suggestion.action_approve_and_apply()
        self.assertEqual(suggestion.state, "applied")
        self.assertEqual(self.ticket.priority, "2")

    def test_response_draft_inserts_internal_note_only(self):
        self.ticket.action_ask_ai_reply_draft()
        draft = self.ticket.ai_suggestion_ids.filtered(
            lambda s: s.suggestion_type == "response_draft"
        )[:1]
        self.assertTrue(draft)
        before = len(self.ticket.message_ids)
        draft.action_insert_draft_as_note()
        self.assertEqual(draft.state, "applied")
        self.assertGreater(len(self.ticket.message_ids), before)
        note = self.env.ref("mail.mt_note")
        latest = self.ticket.message_ids.sorted("id")[-1]
        self.assertEqual(latest.subtype_id, note)
        self.assertIn("AI draft", latest.body or "")

    def test_reject_blocks_apply(self):
        self.ticket.action_ask_ai_assist()
        suggestion = self.ticket.ai_suggestion_ids.filtered(
            lambda s: s.suggestion_type == "summary"
        )[:1]
        suggestion.action_reject()
        with self.assertRaises(UserError):
            suggestion.action_approve_and_apply()

    def test_no_provider_raises(self):
        self.provider.active = False
        self.env["helpdesk.ai.provider"].search([]).write({"active": False})
        with self.assertRaises(UserError):
            self.ticket.action_ask_ai_assist()
