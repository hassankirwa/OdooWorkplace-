from odoo import api, fields, models


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    field_visit_ids = fields.One2many(
        "helpdesk.field.visit", "ticket_id", string="Field Visits"
    )
    field_visit_count = fields.Integer(compute="_compute_field_visit_count")

    @api.depends("field_visit_ids")
    def _compute_field_visit_count(self):
        for ticket in self:
            ticket.field_visit_count = len(ticket.field_visit_ids)

    def action_view_field_visits(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "helpdesk_field_service.action_helpdesk_field_visit"
        )
        action["domain"] = [("ticket_id", "=", self.id)]
        action["context"] = {
            "default_ticket_id": self.id,
            "default_partner_id": self.partner_id.id,
            "default_project_id": self.project_id.id,
        }
        return action

    def action_create_field_visit(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("New Field Visit"),
            "res_model": "helpdesk.field.visit",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_ticket_id": self.id,
                "default_project_id": self.project_id.id,
            },
        }
