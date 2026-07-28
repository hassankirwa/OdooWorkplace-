from odoo import api, fields, models


class HelpdeskSite(models.Model):
    _name = "helpdesk.site"
    _description = "Customer Site"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "partner_id, name"
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        index=True,
        tracking=True,
        domain="[('parent_id', '=', False)]",
        ondelete="restrict",
    )
    street = fields.Char()
    street2 = fields.Char()
    city = fields.Char()
    state_id = fields.Many2one("res.country.state")
    zip = fields.Char()
    country_id = fields.Many2one("res.country", default=lambda self: self.env.ref("base.ke", raise_if_not_found=False))
    partner_latitude = fields.Float(string="GPS Latitude", digits=(10, 7))
    partner_longitude = fields.Float(string="GPS Longitude", digits=(10, 7))
    contact_partner_id = fields.Many2one(
        "res.partner",
        string="Main Contact",
        domain="[('id', 'child_of', partner_id)]",
    )
    opening_hours = fields.Char(help="e.g. Mon–Fri 08:00–17:00")
    access_instructions = fields.Text()
    security_instructions = fields.Text()
    team_id = fields.Many2one(
        "helpdesk.team",
        string="Assigned Service Team",
        check_company=True,
    )
    travel_zone = fields.Selection(
        [
            ("nairobi", "Nairobi"),
            ("regional", "Regional"),
            ("remote", "Remote / Special"),
        ],
        string="Travel Zone",
        default="nairobi",
    )
    asset_ids = fields.One2many("helpdesk.asset", "site_id", string="Supported Assets")
    asset_count = fields.Integer(compute="_compute_asset_count")
    ticket_ids = fields.One2many("helpdesk.ticket", "site_id", string="Tickets")
    ticket_count = fields.Integer(compute="_compute_ticket_count")
    notes = fields.Html()

    @api.depends("asset_ids")
    def _compute_asset_count(self):
        for site in self:
            site.asset_count = len(site.asset_ids)

    @api.depends("ticket_ids")
    def _compute_ticket_count(self):
        for site in self:
            site.ticket_count = len(site.ticket_ids)

    def action_view_assets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Assets"),
            "res_model": "helpdesk.asset",
            "view_mode": "list,form",
            "domain": [("site_id", "=", self.id)],
            "context": {
                "default_site_id": self.id,
                "default_partner_id": self.partner_id.id,
                "default_company_id": self.company_id.id,
            },
        }

    def action_view_tickets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Tickets"),
            "res_model": "helpdesk.ticket",
            "view_mode": "list,form",
            "domain": [("site_id", "=", self.id)],
            "context": {
                "default_site_id": self.id,
                "default_partner_id": self.partner_id.id,
                "default_company_id": self.company_id.id,
            },
        }
