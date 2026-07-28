from datetime import timedelta
from base64 import b64encode

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestHelpdeskFieldService(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.group_ids |= cls.env.ref(
            "support_helpdesk_ticket.group_helpdesk_manager"
        )
        cls.partner = cls.env["res.partner"].create(
            {"name": "Field Customer", "street": "1 Service Road", "city": "Nairobi"}
        )
        cls.project = cls.env["project.project"].create(
            {
                "name": "Field Service",
                "allow_timesheets": True,
                "company_id": cls.env.company.id,
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "On-site diagnosis",
                "partner_id": cls.partner.id,
                "project_id": cls.project.id,
            }
        )
        cls.start = fields.Datetime.now() + timedelta(days=1)

    def _create_visit(self, **values):
        values.setdefault("ticket_id", self.ticket.id)
        values.setdefault("project_id", self.project.id)
        values.setdefault("technician_id", self.env.user.id)
        values.setdefault("scheduled_start", self.start)
        values.setdefault("scheduled_end", self.start + timedelta(hours=2))
        return self.env["helpdesk.field.visit"].create(values)

    def test_visit_creates_canonical_project_task(self):
        visit = self._create_visit()
        self.assertTrue(visit.task_id)
        self.assertEqual(visit.task_id.helpdesk_ticket_id, self.ticket)
        self.assertEqual(visit.task_id.helpdesk_field_visit_id, visit)
        self.assertIn(self.env.user, visit.task_id.user_ids)
        self.assertEqual(visit.street, self.partner.street)

    def test_schedule_must_be_chronological(self):
        with self.assertRaises(ValidationError):
            self._create_visit(scheduled_end=self.start - timedelta(hours=1))

    def test_controlled_visit_milestones_and_completion(self):
        visit = self._create_visit(signature_required=False)
        with self.assertRaises(UserError):
            visit.action_start_travel()
        visit.action_schedule()
        visit.action_dispatch()
        visit.action_start_travel()
        visit.action_arrive()
        visit.action_start_work()
        with self.assertRaises(UserError):
            visit.action_complete()
        visit.completion_report = "<p>Service completed.</p>"
        visit.action_complete()
        self.assertEqual(visit.state, "done")
        self.assertTrue(visit.completed_at)
        self.assertEqual(visit.task_id.state, "1_done")

    def test_signature_is_required_when_configured(self):
        visit = self._create_visit()
        visit.action_schedule()
        visit.action_dispatch()
        visit.action_start_travel()
        visit.action_arrive()
        visit.action_start_work()
        visit.completion_report = "<p>Completed.</p>"
        with self.assertRaises(UserError):
            visit.action_complete()
        visit.write(
            {
                "signed_by": "Customer",
                "customer_signature": b64encode(b"field-signature"),
            }
        )
        visit.action_complete()
        self.assertTrue(visit.signed_at)

    def test_ticket_and_visit_company_must_match(self):
        other_company = self.env["res.company"].create({"name": "Other Field Company"})
        with self.assertRaises(UserError):
            self._create_visit(company_id=other_company.id)
