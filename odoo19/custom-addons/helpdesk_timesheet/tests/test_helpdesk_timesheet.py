from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("helpdesk_timesheet")
class TestHelpdeskTimesheet(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create(
            {"name": "Timesheet Customer", "is_company": True}
        )
        cls.project = cls.env["project.project"].create(
            {
                "name": "Support Project",
                "partner_id": cls.partner.id,
                "allow_timesheets": True,
            }
        )
        cls.team = cls.env["helpdesk.team"].create({"name": "Timesheet Team"})
        cls.category = cls.env["helpdesk.category"].create(
            {"name": "Timesheet Category"}
        )
        cls.entitlement = cls.env["helpdesk.support.entitlement"].create(
            {
                "name": "10 Hour Support Pack",
                "partner_id": cls.partner.id,
                "project_id": cls.project.id,
                "start_date": fields.Date.context_today(cls.env.user),
                "end_date": fields.Date.context_today(cls.env.user)
                + timedelta(days=30),
                "prepaid_hours": 10,
                "state": "active",
            }
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Billable support",
                "partner_id": cls.partner.id,
                "team_id": cls.team.id,
                "category_id": cls.category.id,
                "entitlement_id": cls.entitlement.id,
                "project_id": cls.project.id,
                "billable": True,
            }
        )
        cls.employee = cls.env["hr.employee"].create(
            {"name": "Support Agent", "user_id": cls.env.user.id}
        )

    def test_task_and_timesheet_are_canonical(self):
        self.ticket.action_create_task()
        self.assertTrue(self.ticket.task_id)
        self.assertEqual(self.ticket.task_id.helpdesk_ticket_id, self.ticket)
        line = self.env["account.analytic.line"].create(
            {
                "name": "Diagnosis",
                "employee_id": self.employee.id,
                "project_id": self.project.id,
                "task_id": self.ticket.task_id.id,
                "unit_amount": 2.5,
                "helpdesk_ticket_id": self.ticket.id,
                "helpdesk_billable": True,
            }
        )
        self.assertEqual(line.helpdesk_ticket_id, self.ticket)
        self.assertEqual(self.ticket.timesheet_hours, 2.5)
        self.assertEqual(self.entitlement.remaining_hours, 7.5)

    def test_prepaid_balance_cannot_silently_go_negative(self):
        self.ticket.action_create_task()
        with self.assertRaises(ValidationError):
            self.env["account.analytic.line"].create(
                {
                    "name": "Excess work",
                    "employee_id": self.employee.id,
                    "project_id": self.project.id,
                    "task_id": self.ticket.task_id.id,
                    "unit_amount": 11,
                    "helpdesk_ticket_id": self.ticket.id,
                    "helpdesk_billable": True,
                }
            )

    def test_timer_creates_timesheet(self):
        self.ticket.action_create_task()
        timer = self.ticket.action_start_timer()
        timer.started_at = fields.Datetime.now() - timedelta(hours=1)
        line = timer.action_stop()
        self.assertEqual(timer.state, "stopped")
        self.assertEqual(line.helpdesk_ticket_id, self.ticket)
        self.assertGreaterEqual(line.unit_amount, 0.99)
