from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "helpdesk_knowledge")
class TestHelpdeskKnowledge(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.category = cls.env["helpdesk.category"].create({"name": "CCTV KB"})
        cls.ticket_type = cls.env["helpdesk.ticket.type"].search([], limit=1)
        if not cls.ticket_type:
            cls.ticket_type = cls.env["helpdesk.ticket.type"].create(
                {"name": "Incident KB"}
            )
        cls.article = cls.env["helpdesk.knowledge.article"].create(
            {
                "name": "CCTV offline checklist",
                "content": "<p>Power cycle NVR and camera.</p>",
                "category_id": cls.category.id,
                "state": "published",
                "ticket_type_ids": [(6, 0, cls.ticket_type.ids)],
                "next_review_date": fields.Date.context_today(cls.env.user)
                + timedelta(days=30),
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "CCTV offline at Westlands",
                "category_id": cls.category.id,
                "ticket_type_id": cls.ticket_type.id,
            }
        )

    def test_suggestions_match_ticket_type_and_category(self):
        suggested = self.env["helpdesk.knowledge.article"].search_suggested_for_ticket(
            self.ticket
        )
        self.assertIn(self.article, suggested)
        self.assertIn(self.article, self.ticket.suggested_article_ids)

    def test_expired_articles_are_hidden_from_suggestions(self):
        self.article.write(
            {
                "expiry_date": fields.Date.context_today(self.env.user)
                - timedelta(days=1),
                "review_state": "expired",
            }
        )
        suggested = self.env["helpdesk.knowledge.article"].search_suggested_for_ticket(
            self.ticket
        )
        self.assertNotIn(self.article, suggested)

    def test_cron_marks_review_due_and_expired(self):
        today = fields.Date.context_today(self.env.user)
        due_article = self.env["helpdesk.knowledge.article"].create(
            {
                "name": "Due review",
                "content": "<p>x</p>",
                "state": "published",
                "next_review_date": today - timedelta(days=1),
            }
        )
        expired_article = self.env["helpdesk.knowledge.article"].create(
            {
                "name": "Expired article",
                "content": "<p>x</p>",
                "state": "published",
                "expiry_date": today - timedelta(days=1),
            }
        )
        self.env["helpdesk.knowledge.article"]._cron_review_lifecycle()
        self.assertEqual(due_article.review_state, "due")
        self.assertEqual(expired_article.review_state, "expired")

    def test_attach_suggested_articles_links_ticket(self):
        self.ticket.action_attach_suggested_articles()
        self.assertIn(self.article, self.ticket.knowledge_article_ids)

    def test_create_article_defaults_include_ticket_type(self):
        action = self.ticket.action_create_article_from_ticket()
        self.assertEqual(
            action["context"]["default_ticket_type_ids"],
            [(6, 0, self.ticket_type.ids)],
        )
