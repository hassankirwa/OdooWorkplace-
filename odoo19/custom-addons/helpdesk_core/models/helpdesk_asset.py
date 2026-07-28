from odoo import api, fields, models
from odoo.exceptions import ValidationError


ASSET_CATEGORIES = [
    ("cctv", "CCTV Camera"),
    ("nvr", "NVR / DVR"),
    ("network_switch", "Network Switch"),
    ("router", "Router / Firewall"),
    ("access_point", "Wi-Fi Access Point"),
    ("server", "Server"),
    ("printer", "Printer"),
    ("ups", "UPS / Backup Power"),
    ("access_control", "Access-Control Terminal"),
    ("software", "Software Installation"),
    ("other", "Other"),
]


class HelpdeskAsset(models.Model):
    _name = "helpdesk.asset"
    _description = "Supported Asset"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "partner_id, site_id, name"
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
    site_id = fields.Many2one(
        "helpdesk.site",
        string="Site",
        index=True,
        tracking=True,
        check_company=True,
        domain="[('partner_id', '=', partner_id)]",
        ondelete="restrict",
    )
    asset_category = fields.Selection(ASSET_CATEGORIES, required=True, default="other", tracking=True)
    product_model = fields.Char(string="Product / Model")
    serial_number = fields.Char(index=True, tracking=True)
    vendor_name = fields.Char(string="Vendor")
    installation_date = fields.Date(tracking=True)
    warranty_expiry = fields.Date(tracking=True)
    warranty_status = fields.Selection(
        [
            ("unknown", "Unknown"),
            ("active", "Under Warranty"),
            ("expired", "Expired"),
        ],
        compute="_compute_warranty_status",
        store=True,
    )
    configuration_notes = fields.Html()
    access_notes = fields.Text(
        string="Sensitive Access Notes",
        help="Internal credentials or access notes. Not shown on the portal.",
    )
    ticket_ids = fields.One2many("helpdesk.ticket", "asset_id", string="Tickets")
    ticket_count = fields.Integer(compute="_compute_ticket_count")

    @api.depends("warranty_expiry")
    def _compute_warranty_status(self):
        today = fields.Date.context_today(self)
        for asset in self:
            if not asset.warranty_expiry:
                asset.warranty_status = "unknown"
            elif asset.warranty_expiry >= today:
                asset.warranty_status = "active"
            else:
                asset.warranty_status = "expired"

    @api.depends("ticket_ids")
    def _compute_ticket_count(self):
        for asset in self:
            asset.ticket_count = len(asset.ticket_ids)

    @api.onchange("site_id")
    def _onchange_site_id(self):
        if self.site_id:
            self.partner_id = self.site_id.partner_id
            self.company_id = self.site_id.company_id

    @api.constrains("site_id", "partner_id")
    def _check_site_partner(self):
        for asset in self:
            if asset.site_id and asset.site_id.partner_id != asset.partner_id:
                raise ValidationError(
                    self.env._("The asset site must belong to the same customer.")
                )

    def action_view_tickets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Tickets"),
            "res_model": "helpdesk.ticket",
            "view_mode": "list,form",
            "domain": [("asset_id", "=", self.id)],
            "context": {
                "default_asset_id": self.id,
                "default_site_id": self.site_id.id,
                "default_partner_id": self.partner_id.id,
            },
        }
