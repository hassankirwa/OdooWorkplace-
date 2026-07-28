from odoo import api, models


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    def _api_v1_serialize(self):
        self.ensure_one()
        return {
            "id": self.id,
            "ticket_number": self.ticket_number,
            "name": self.name,
            "description": self.description or False,
            "external_reference": self.external_reference or False,
            "priority": self.priority,
            "impact": self.impact if "impact" in self._fields else False,
            "urgency": self.urgency if "urgency" in self._fields else False,
            "state": self.state,
            "stage": {
                "id": self.stage_id.id,
                "name": self.stage_id.name,
                "state_category": self.stage_id.state_category,
            }
            if self.stage_id
            else None,
            "partner": {
                "id": self.partner_id.id,
                "name": self.partner_id.name,
                "email": self.partner_id.email,
                "phone": self.partner_id.phone,
            }
            if self.partner_id
            else None,
            "partner_name": self.partner_name or False,
            "partner_email": self.partner_email or False,
            "partner_phone": self.partner_phone or False,
            "team": {"id": self.team_id.id, "name": self.team_id.name} if self.team_id else None,
            "user": {"id": self.user_id.id, "name": self.user_id.name} if self.user_id else None,
            "category": {
                "id": self.category_id.id,
                "name": self.category_id.name,
            }
            if self.category_id
            else None,
            "ticket_type": {
                "id": self.ticket_type_id.id,
                "name": self.ticket_type_id.name,
            }
            if self.ticket_type_id
            else None,
            "channel": {
                "id": self.channel_id.id,
                "code": self.channel_id.code,
                "name": self.channel_id.name,
            }
            if self.channel_id
            else None,
            "company_id": self.company_id.id,
            "create_date": fields_dt(self.create_date),
            "write_date": fields_dt(self.write_date),
            "sla_response_status": self.sla_response_status
            if "sla_response_status" in self._fields
            else False,
            "sla_resolution_status": self.sla_resolution_status
            if "sla_resolution_status" in self._fields
            else False,
        }

    @api.model_create_multi
    def create(self, vals_list):
        tickets = super().create(vals_list)
        if self.env.context.get("helpdesk_api_skip_webhook"):
            return tickets
        Webhook = self.env["helpdesk.api.webhook"]
        for ticket in tickets:
            Webhook._notify_event("ticket.created", ticket)
        return tickets

    def write(self, vals):
        old_stages = {ticket.id: ticket.stage_id.id for ticket in self}
        result = super().write(vals)
        if self.env.context.get("helpdesk_api_skip_webhook"):
            return result
        Webhook = self.env["helpdesk.api.webhook"]
        for ticket in self:
            if "stage_id" in vals and old_stages.get(ticket.id) != ticket.stage_id.id:
                Webhook._notify_event(
                    "ticket.stage_changed",
                    ticket,
                    extra={"previous_stage_id": old_stages.get(ticket.id)},
                )
            elif any(
                field in vals
                for field in (
                    "name",
                    "description",
                    "priority",
                    "user_id",
                    "team_id",
                    "partner_id",
                    "external_reference",
                )
            ):
                Webhook._notify_event("ticket.updated", ticket)
        return result


def fields_dt(value):
    return value.isoformat(sep=" ") if value else False
