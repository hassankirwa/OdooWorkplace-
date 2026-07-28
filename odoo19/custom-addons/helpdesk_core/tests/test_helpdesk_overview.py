from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "helpdesk_core", "helpdesk_overview")
class TestHelpdeskOverview(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Overview Customer"})
        cls.open_stage = cls.env["helpdesk.ticket.stage"].search(
            [
                ("state_category", "not in", ("resolved", "closed", "cancelled")),
                ("company_id", "in", [False, cls.env.company.id]),
            ],
            limit=1,
        )
        cls.waiting_stage = cls.env["helpdesk.ticket.stage"].search(
            [
                ("state_category", "=", "waiting"),
                ("company_id", "in", [False, cls.env.company.id]),
            ],
            limit=1,
        )
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {
                "name": "Overview CCTV offline",
                "partner_id": cls.partner.id,
                "company_id": cls.env.company.id,
                "stage_id": cls.open_stage.id if cls.open_stage else False,
                "user_id": False,
                "sla_resolution_deadline": fields.Datetime.now() + timedelta(hours=4),
            }
        )

    def test_overview_payload_shape(self):
        data = self.env["helpdesk.ticket"].get_overview_dashboard()
        self.assertIn("kpis", data)
        keys = {item["key"] for item in data["kpis"]}
        self.assertTrue(
            {"open", "my_work", "unassigned", "due_today", "waiting", "sla_at_risk", "sla_breached"}
            <= keys
        )
        for kpi in data["kpis"]:
            self.assertIn("count", kpi)
            self.assertIn("domain", kpi)
            self.assertIsInstance(kpi["domain"], list)
        self.assertIn("stage_distribution", data)
        self.assertIn("team_workload", data)
        self.assertIn("trend", data)
        self.assertEqual(len(data["trend"]), 7)
        self.assertIn("work_queue", data)

    def test_overview_counts_include_open_unassigned(self):
        data = self.env["helpdesk.ticket"].get_overview_dashboard()
        by_key = {item["key"]: item for item in data["kpis"]}
        self.assertGreaterEqual(by_key["open"]["count"], 1)
        self.assertGreaterEqual(by_key["unassigned"]["count"], 1)
        open_ids = self.env["helpdesk.ticket"].search(by_key["open"]["domain"]).ids
        self.assertIn(self.ticket.id, open_ids)

    def test_overview_drilldown_action(self):
        action = self.env["helpdesk.ticket"].action_open_overview_tickets(
            "Open",
            [("id", "=", self.ticket.id)],
        )
        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertEqual(action["res_model"], "helpdesk.ticket")
        self.assertEqual(action["domain"], [("id", "=", self.ticket.id)])
