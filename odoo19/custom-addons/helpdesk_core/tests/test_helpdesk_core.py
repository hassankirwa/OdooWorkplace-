from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("helpdesk_core")
class TestHelpdeskCore(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a = cls.env.company
        cls.company_b = cls.env["res.company"].create({"name": "Helpdesk Company B"})

        cls.team_a = cls.env["helpdesk.team"].create(
            {"name": "Support A", "company_id": cls.company_a.id}
        )
        cls.team_b = cls.env["helpdesk.team"].with_company(cls.company_b).create(
            {"name": "Support B", "company_id": cls.company_b.id}
        )
        cls.category_a = cls.env["helpdesk.category"].create(
            {"name": "Category A", "company_id": cls.company_a.id}
        )
        cls.category_b = cls.env["helpdesk.category"].with_company(
            cls.company_b
        ).create({"name": "Category B", "company_id": cls.company_b.id})
        cls.partner_a = cls.env["res.partner"].create({"name": "Customer A"})
        cls.partner_b = cls.env["res.partner"].create({"name": "Customer B"})

        cls.agent_a = new_test_user(
            cls.env,
            login="helpdesk-agent-a",
            groups="support_helpdesk_ticket.group_helpdesk_agent",
            company_id=cls.company_a.id,
        )
        cls.team_a.member_ids = cls.agent_a
        cls.internal_user = new_test_user(
            cls.env,
            login="ordinary-internal",
            groups="base.group_user",
            company_id=cls.company_a.id,
        )
        cls.portal_a = new_test_user(
            cls.env,
            login="portal-a@example.com",
            groups="base.group_portal",
            company_id=cls.company_a.id,
            partner_id=cls.partner_a.id,
        )

        cls.ticket_a = cls.env["helpdesk.ticket"].create(
            {
                "name": "Ticket A",
                "partner_id": cls.partner_a.id,
                "team_id": cls.team_a.id,
                "category_id": cls.category_a.id,
                "company_id": cls.company_a.id,
            }
        )
        cls.ticket_b = (
            cls.env["helpdesk.ticket"]
            .with_company(cls.company_b)
            .create(
                {
                    "name": "Ticket B",
                    "partner_id": cls.partner_b.id,
                    "team_id": cls.team_b.id,
                    "category_id": cls.category_b.id,
                    "company_id": cls.company_b.id,
                }
            )
        )

    def test_stage_and_legacy_state_stay_synchronized(self):
        self.assertEqual(self.ticket_a.stage_id.legacy_state, "new")
        waiting = self.env.ref("helpdesk_core.stage_waiting_customer")
        self.ticket_a.write({"stage_id": waiting.id})
        self.assertEqual(self.ticket_a.state, "in_progress")
        self.assertEqual(self.ticket_a.stage_id, waiting)

        self.ticket_a.action_resolve()
        self.assertEqual(self.ticket_a.state, "resolved")
        self.assertTrue(self.ticket_a.stage_id.is_resolved)

    def test_stage_company_scope_is_enforced(self):
        other_stage = self.env["helpdesk.ticket.stage"].with_company(
            self.company_b
        ).create(
            {
                "name": "Company B Stage",
                "legacy_state": "in_progress",
                "company_id": self.company_b.id,
            }
        )
        with self.assertRaises(ValidationError):
            self.ticket_a.write({"stage_id": other_stage.id})

    def test_waiting_stage_pauses_and_resumes_sla(self):
        waiting = self.env.ref("helpdesk_core.stage_waiting_customer")
        in_progress = self.env.ref("helpdesk_core.stage_in_progress")
        original_deadline = fields.Datetime.now() + timedelta(hours=4)
        self.ticket_a.write({"sla_resolution_deadline": original_deadline})
        self.ticket_a.write({"stage_id": waiting.id})
        self.assertTrue(self.ticket_a.sla_paused_at)
        self.assertEqual(self.ticket_a.sla_resolution_status, "paused")

        simulated_pause = fields.Datetime.now() - timedelta(hours=1)
        self.ticket_a.with_context(
            helpdesk_skip_sla_pause=True,
            helpdesk_skip_stage_sync=True,
        ).write({"sla_paused_at": simulated_pause})
        self.ticket_a.write({"stage_id": in_progress.id})
        self.assertFalse(self.ticket_a.sla_paused_at)
        self.assertGreaterEqual(self.ticket_a.sla_paused_seconds, 3599)
        self.assertGreater(
            self.ticket_a.sla_resolution_deadline,
            original_deadline + timedelta(minutes=59),
        )

    def test_company_record_rule_isolation(self):
        visible = self.env["helpdesk.ticket"].with_user(self.agent_a).search([])
        self.assertIn(self.ticket_a, visible)
        self.assertNotIn(self.ticket_b, visible)

    def test_ordinary_internal_user_has_no_ticket_acl(self):
        with self.assertRaises(AccessError):
            self.env["helpdesk.ticket"].with_user(self.internal_user).search([])

    def test_portal_user_only_sees_own_ticket(self):
        ticket_model = self.env["helpdesk.ticket"].with_user(self.portal_a)
        visible = ticket_model.search(ticket_model._portal_domain())
        self.assertEqual(visible, self.ticket_a)

    def test_portal_delegate_sees_commercial_partner_tickets(self):
        company_partner = self.env["res.partner"].create(
            {"name": "Customer Group", "is_company": True}
        )
        delegate_partner = self.env["res.partner"].create(
            {
                "name": "Delegate",
                "parent_id": company_partner.id,
                "helpdesk_company_ticket_access": True,
            }
        )
        contact_partner = self.env["res.partner"].create(
            {"name": "Contact", "parent_id": company_partner.id}
        )
        delegate = new_test_user(
            self.env,
            login="portal-delegate@example.com",
            groups="base.group_portal",
            company_id=self.company_a.id,
            partner_id=delegate_partner.id,
        )
        delegated_ticket = self.env["helpdesk.ticket"].create(
            {
                "name": "Delegated Ticket",
                "partner_id": contact_partner.id,
                "team_id": self.team_a.id,
                "category_id": self.category_a.id,
                "company_id": self.company_a.id,
            }
        )
        ticket_model = self.env["helpdesk.ticket"].with_user(delegate)
        visible = ticket_model.search(ticket_model._portal_domain())
        self.assertIn(delegated_ticket, visible)
        self.assertNotIn(self.ticket_b, visible)

    def test_legacy_message_is_bridged_to_chatter(self):
        legacy = self.env["helpdesk.ticket.message"].create(
            {
                "ticket_id": self.ticket_a.id,
                "message_type": "team",
                "message": "Private legacy note",
            }
        )
        self.assertTrue(legacy.mail_message_id)
        self.assertEqual(legacy.mail_message_id.model, "helpdesk.ticket")
        self.assertEqual(legacy.mail_message_id.res_id, self.ticket_a.id)
        self.assertEqual(legacy.mail_message_id.subtype_id, self.env.ref("mail.mt_note"))

    def test_stage_write_skips_vendor_transition_matrix(self):
        """Kanban/statusbar stage jumps must not hit vendor state ValidationError."""
        resolved = self.env.ref("helpdesk_core.stage_resolved")
        # new -> resolved is illegal in the vendor matrix; stage-driven write must work.
        self.ticket_a.write({"stage_id": resolved.id})
        self.assertEqual(self.ticket_a.state, "resolved")
        self.assertEqual(self.ticket_a.stage_id, resolved)

    def test_assign_wizard_limits_to_team_members(self):
        outsider = new_test_user(
            self.env,
            login="helpdesk-outsider",
            groups="support_helpdesk_ticket.group_helpdesk_agent",
            company_id=self.company_a.id,
        )
        wizard = (
            self.env["helpdesk.ticket.assign.wizard"]
            .with_user(self.agent_a)
            .create(
                {
                    "ticket_id": self.ticket_a.id,
                    "user_id": self.agent_a.id,
                }
            )
        )
        self.assertIn(self.agent_a, wizard.assignable_user_ids)
        self.assertNotIn(outsider, wizard.assignable_user_ids)
        wizard.action_assign()
        self.assertEqual(self.ticket_a.user_id, self.agent_a)
        self.assertIn(self.ticket_a.state, ("assigned", "new", "in_progress"))
