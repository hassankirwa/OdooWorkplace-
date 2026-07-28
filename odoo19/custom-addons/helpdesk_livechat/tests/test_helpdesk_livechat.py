from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "helpdesk_livechat")
class TestHelpdeskLivechat(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.operator = cls.env["res.users"].create(
            {
                "name": "Livechat Operator",
                "login": "livechat_operator_hd",
                "email": "livechat.operator@example.com",
                "group_ids": [
                    Command.link(cls.env.ref("base.group_user").id),
                    Command.link(cls.env.ref("im_livechat.im_livechat_group_user").id),
                    Command.link(
                        cls.env.ref("support_helpdesk_ticket.group_helpdesk_user").id
                    ),
                ],
            }
        )
        cls.visitor = cls.env["res.partner"].create(
            {
                "name": "Chat Visitor",
                "email": "visitor@example.com",
            }
        )
        cls.livechat_channel = cls.env["im_livechat.channel"].create(
            {
                "name": "TechServe Website Chat",
                "user_ids": [Command.set([cls.operator.id])],
            }
        )
        cls.channel = cls.env["discuss.channel"].create(
            {
                "name": "Visitor about CCTV",
                "channel_type": "livechat",
                "livechat_channel_id": cls.livechat_channel.id,
                "livechat_operator_id": cls.operator.partner_id.id,
                "livechat_source_url": "https://techserve.example/support",
                "channel_member_ids": [
                    Command.create({"partner_id": cls.operator.partner_id.id}),
                    Command.create({"partner_id": cls.visitor.id}),
                ],
            }
        )
        cls.channel.message_post(body="How can I help?", message_type="comment")
        cls.channel.message_post(
            body="Our cameras are offline",
            message_type="comment",
            author_id=cls.visitor.id,
        )

    def test_convert_livechat_to_ticket(self):
        ticket = self.channel.action_create_helpdesk_ticket()
        self.assertEqual(ticket["res_model"], "helpdesk.ticket")
        ticket_rec = self.env["helpdesk.ticket"].browse(ticket["res_id"])
        self.assertEqual(self.channel.helpdesk_ticket_id, ticket_rec)
        self.assertEqual(ticket_rec.livechat_channel_id, self.channel)
        self.assertEqual(ticket_rec.partner_id, self.visitor)
        self.assertEqual(ticket_rec.user_id, self.operator)
        self.assertIn("cameras are offline", ticket_rec.description or "")
        self.assertIn("techserve.example", ticket_rec.description or "")
        self.assertEqual(ticket_rec.channel, "chat")

    def test_convert_is_idempotent(self):
        first = self.channel._convert_visitor_to_helpdesk_ticket(subject="First")
        second = self.channel._convert_visitor_to_helpdesk_ticket(subject="Second")
        self.assertEqual(first, second)
        self.assertEqual(first.name, "First")

    def test_ticket_command_creates_ticket(self):
        self.channel.with_user(self.operator).execute_command_ticket(
            body="/ticket NVR reboot needed"
        )
        self.assertTrue(self.channel.helpdesk_ticket_id)
        self.assertEqual(self.channel.helpdesk_ticket_id.name, "NVR reboot needed")

    def test_non_livechat_cannot_convert(self):
        channel = self.env["discuss.channel"].create(
            {
                "name": "Internal",
                "channel_type": "channel",
            }
        )
        with self.assertRaises(UserError):
            channel.action_create_helpdesk_ticket()
