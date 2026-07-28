from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_helpdesk_core import TestHelpdeskCore


@tagged("post_install", "-at_install", "helpdesk_core", "helpdesk_hardening")
class TestHelpdeskHardening(TestHelpdeskCore):
    def test_portal_cannot_read_other_customer_ticket(self):
        with self.assertRaises(AccessError):
            self.ticket_b.with_user(self.portal_a).check_access("read")

    def test_portal_cannot_read_team_legacy_messages(self):
        team_msg = self.env["helpdesk.ticket.message"].create(
            {
                "ticket_id": self.ticket_a.id,
                "message_type": "team",
                "message": "Internal legacy note for agents only",
            }
        )
        visible = (
            self.env["helpdesk.ticket.message"]
            .with_user(self.portal_a)
            .search([("id", "=", team_msg.id)])
        )
        self.assertFalse(visible)

    def test_portal_can_read_customer_legacy_messages_on_own_ticket(self):
        customer_msg = self.env["helpdesk.ticket.message"].create(
            {
                "ticket_id": self.ticket_a.id,
                "message_type": "customer",
                "message": "Customer visible reply",
            }
        )
        visible = (
            self.env["helpdesk.ticket.message"]
            .with_user(self.portal_a)
            .search([("id", "=", customer_msg.id)])
        )
        self.assertEqual(visible, customer_msg)

    def test_portal_delegate_flag_readable_without_manager_group(self):
        company_partner = self.env["res.partner"].create(
            {"name": "Hardening Co", "is_company": True}
        )
        delegate_partner = self.env["res.partner"].create(
            {
                "name": "Hardening Delegate",
                "parent_id": company_partner.id,
                "helpdesk_company_ticket_access": True,
            }
        )
        value = (
            self.env["res.partner"]
            .with_user(self.portal_a)
            .browse(delegate_partner.id)
            .helpdesk_company_ticket_access
        )
        self.assertTrue(value)

    def test_public_message_helper_excludes_internal_notes(self):
        self.ticket_a.message_post(
            body="SECRET_INTERNAL_NOTE_XYZ",
            message_type="comment",
            subtype_xmlid="mail.mt_note",
        )
        self.ticket_a.message_post(
            body="PUBLIC_CUSTOMER_REPLY_ABC",
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
        )
        note = self.env.ref("mail.mt_note")
        public = self.ticket_a.message_ids.filtered(
            lambda message: message.message_type != "notification"
            and message.subtype_id != note
        )
        bodies = " ".join(public.mapped("body"))
        self.assertIn("PUBLIC_CUSTOMER_REPLY_ABC", bodies)
        self.assertNotIn("SECRET_INTERNAL_NOTE_XYZ", bodies)

    def test_site_company_isolation(self):
        site_a = self.env["helpdesk.site"].create(
            {
                "name": "Site A",
                "partner_id": self.partner_a.id,
                "company_id": self.company_a.id,
            }
        )
        site_b = self.env["helpdesk.site"].with_company(self.company_b).create(
            {
                "name": "Site B",
                "partner_id": self.partner_b.id,
                "company_id": self.company_b.id,
            }
        )
        visible = self.env["helpdesk.site"].with_user(self.agent_a).search([])
        self.assertIn(site_a, visible)
        self.assertNotIn(site_b, visible)

    def test_techserve_configure_sla_no_import_error(self):
        self.assertTrue(self.env["helpdesk.ticket"]._techserve_configure_sla())
