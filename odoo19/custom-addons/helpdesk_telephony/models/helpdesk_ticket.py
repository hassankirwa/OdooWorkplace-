from odoo import fields, models
from odoo.exceptions import UserError


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    def action_click_to_call(self):
        self.ensure_one()
        phone = self.phone_number or self.partner_phone or (
            self.partner_id.phone or self.partner_id.mobile if self.partner_id else False
        )
        if not phone:
            raise UserError(
                self.env._("Set a customer phone number before using click-to-call.")
            )
        provider = self.env["helpdesk.telephony.provider"].search(
            [("company_id", "in", [False, self.company_id.id]), ("active", "=", True)],
            limit=1,
        )
        url = (
            provider._build_click_to_call_url(phone, self)
            if provider
            else f"tel:{phone}"
        )
        return {
            "type": "ir.actions.act_url",
            "url": url,
            "target": "new",
        }

    def action_view_call_logs(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "support_helpdesk_ticket.action_helpdesk_call_log"
        )
        action["domain"] = [("ticket_id", "=", self.id)]
        action["context"] = {
            "default_ticket_id": self.id,
            "default_partner_id": self.partner_id.id,
            "default_phone_number": self.phone_number or self.partner_phone or False,
        }
        return action
