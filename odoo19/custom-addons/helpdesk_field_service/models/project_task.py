from odoo import fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    helpdesk_field_visit_id = fields.Many2one(
        "helpdesk.field.visit",
        string="Field Visit",
        index=True,
        copy=False,
        ondelete="set null",
        check_company=True,
    )

    def action_view_helpdesk_field_visit(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Field Visit"),
            "res_model": "helpdesk.field.visit",
            "res_id": self.helpdesk_field_visit_id.id,
            "view_mode": "form",
        }
