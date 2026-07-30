from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class HelpdeskTicketStageChangeWizard(models.TransientModel):
    _name = "helpdesk.ticket.stage.change.wizard"
    _description = "Change Helpdesk Ticket Stage"

    ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Ticket",
        required=True,
        ondelete="cascade",
    )
    current_stage_id = fields.Many2one(
        related="ticket_id.stage_id",
        string="Current Stage",
        readonly=True,
    )
    stage_id = fields.Many2one(
        "helpdesk.ticket.stage",
        string="New Stage",
        required=True,
        domain="[('company_id', 'in', [False, company_id]), '|', ('team_ids', '=', False), ('team_ids', 'in', [team_id])]",
    )
    company_id = fields.Many2one(related="ticket_id.company_id", readonly=True)
    team_id = fields.Many2one(related="ticket_id.team_id", readonly=True)
    note = fields.Text(
        string="Note",
        help="Optional note posted on the ticket and included in notifications.",
    )
    send_notification = fields.Boolean(
        string="Send Email Notification to Customer",
        default=True,
        help="Email the customer about this stage change.",
    )
    notify_team = fields.Boolean(
        string="Notify Team Members",
        default=False,
        help="Notify the ticket team about this stage change.",
    )

    @api.onchange("ticket_id")
    def _onchange_ticket_id(self):
        if self.ticket_id and self.ticket_id.stage_id:
            # Default to current stage so the user must pick a different one.
            self.stage_id = False

    def action_change_stage(self):
        self.ensure_one()
        ticket = self.ticket_id
        if not ticket:
            raise UserError(self.env._("No ticket selected."))
        if not self.stage_id:
            raise ValidationError(self.env._("Select a new stage."))
        if self.stage_id == ticket.stage_id:
            raise ValidationError(
                self.env._("New stage must be different from the current stage.")
            )

        old_state = ticket.state
        old_stage_name = ticket.stage_id.display_name if ticket.stage_id else ""
        ticket.write({"stage_id": self.stage_id.id})
        new_state = ticket.state

        if self.note:
            ticket.message_post(body=self.note, message_type="comment")

        History = self.env["helpdesk.ticket.status.history"]
        if old_state != new_state:
            History.create(
                {
                    "ticket_id": ticket.id,
                    "old_state": old_state,
                    "new_state": new_state,
                    "user_id": self.env.user.id,
                    "note": self.note
                    or self.env._("Stage: %(old)s -> %(new)s")
                    % {
                        "old": old_stage_name or old_state,
                        "new": self.stage_id.display_name,
                    },
                    "reason": "manual",
                }
            )

        if self.send_notification and hasattr(
            ticket, "_send_status_change_notification"
        ):
            ticket._send_status_change_notification(
                old_state=old_state,
                new_state=new_state,
                note=self.note,
            )

        if (
            self.notify_team
            and ticket.team_id
            and hasattr(ticket, "_notify_team_status_change")
        ):
            ticket._notify_team_status_change(
                old_state=old_state,
                new_state=new_state,
                note=self.note,
            )

        return {"type": "ir.actions.act_window_close"}
