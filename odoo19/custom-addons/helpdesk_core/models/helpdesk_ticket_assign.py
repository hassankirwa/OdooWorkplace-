from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class HelpdeskTicketAssignWizard(models.TransientModel):
    _name = "helpdesk.ticket.assign.wizard"
    _description = "Assign Helpdesk Ticket"

    ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Ticket",
        required=True,
        ondelete="cascade",
    )
    team_id = fields.Many2one(
        related="ticket_id.team_id",
        string="Team",
        readonly=True,
    )
    current_user_id = fields.Many2one(
        related="ticket_id.user_id",
        string="Currently Assigned",
        readonly=True,
    )
    assignable_user_ids = fields.Many2many(
        "res.users",
        string="Assignable Users",
        compute="_compute_assignable_user_ids",
    )
    user_id = fields.Many2one(
        "res.users",
        string="Assign To",
        required=True,
        domain="[('id', 'in', assignable_user_ids)]",
    )
    note = fields.Char(
        string="Note",
        help="Optional note posted on the ticket after assignment.",
    )

    @api.depends("ticket_id", "ticket_id.team_id", "ticket_id.team_id.member_ids")
    def _compute_assignable_user_ids(self):
        HelpdeskUser = self.env.ref(
            "support_helpdesk_ticket.group_helpdesk_user",
            raise_if_not_found=False,
        )
        fallback = (
            HelpdeskUser.all_user_ids.filtered("active")
            if HelpdeskUser
            else self.env["res.users"]
        )
        for wizard in self:
            ticket = wizard.ticket_id
            if ticket and ticket.team_id and ticket.team_id.member_ids:
                wizard.assignable_user_ids = ticket.team_id.member_ids.filtered("active")
            else:
                wizard.assignable_user_ids = fallback

    @api.onchange("ticket_id")
    def _onchange_ticket_id(self):
        if self.ticket_id and self.ticket_id.user_id in self.assignable_user_ids:
            self.user_id = self.ticket_id.user_id
        elif self.env.user in self.assignable_user_ids:
            self.user_id = self.env.user
        else:
            self.user_id = False

    def action_assign(self):
        self.ensure_one()
        ticket = self.ticket_id
        if not ticket:
            raise UserError(self.env._("No ticket selected."))
        if self.user_id not in self.assignable_user_ids:
            raise ValidationError(
                self.env._("The selected user cannot be assigned to this ticket.")
            )

        values = {
            "user_id": self.user_id.id,
            "assigned_date": fields.Datetime.now(),
        }
        if ticket.state in ("new", "draft"):
            stage = ticket._find_stage_for_state(
                "assigned",
                company_id=ticket.company_id.id,
                team_id=ticket.team_id.id,
            )
            if stage:
                values["stage_id"] = stage.id
            else:
                values["state"] = "assigned"

        ticket.write(values)
        if self.note:
            ticket.message_post(body=self.note, message_type="comment")
        return {"type": "ir.actions.act_window_close"}
