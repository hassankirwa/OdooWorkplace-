from odoo import fields, models


class HelpdeskCategory(models.Model):
    _inherit = "helpdesk.category"

    code = fields.Char(index=True, help="Stable technical code for routing and demo data.")
    parent_id = fields.Many2one(
        "helpdesk.category",
        string="Parent Service",
        index=True,
        ondelete="restrict",
    )
    child_ids = fields.One2many("helpdesk.category", "parent_id", string="Subcategories")
