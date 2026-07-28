from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HelpdeskTicketTimer(models.Model):
    _name = "helpdesk.ticket.timer"
    _description = "Helpdesk Ticket Timer"
    _order = "started_at desc, id desc"
    _check_company_auto = True

    ticket_id = fields.Many2one(
        "helpdesk.ticket",
        required=True,
        ondelete="cascade",
        check_company=True,
        index=True,
    )
    company_id = fields.Many2one(
        related="ticket_id.company_id",
        store=True,
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        required=True,
        default=lambda self: self.env.user,
        index=True,
    )
    started_at = fields.Datetime(required=True, default=fields.Datetime.now)
    stopped_at = fields.Datetime(readonly=True)
    duration_hours = fields.Float(readonly=True)
    state = fields.Selection(
        [("running", "Running"), ("stopped", "Stopped")],
        required=True,
        default="running",
        index=True,
    )
    timesheet_id = fields.Many2one(
        "account.analytic.line",
        readonly=True,
        ondelete="set null",
    )

    @api.constrains("ticket_id", "user_id", "state")
    def _check_single_running_timer(self):
        for timer in self.filtered(lambda item: item.state == "running"):
            duplicate = self.search_count(
                [
                    ("id", "!=", timer.id),
                    ("ticket_id", "=", timer.ticket_id.id),
                    ("user_id", "=", timer.user_id.id),
                    ("state", "=", "running"),
                ]
            )
            if duplicate:
                raise ValidationError(
                    self.env._("You already have a running timer on this ticket.")
                )

    def action_stop(self):
        self.ensure_one()
        if self.state != "running":
            return self.timesheet_id
        employee = self.user_id.employee_id
        if not employee:
            raise ValidationError(
                self.env._("The timer user must be linked to an employee.")
            )
        stopped_at = fields.Datetime.now()
        duration = max(
            (stopped_at - self.started_at).total_seconds() / 3600.0,
            1.0 / 60.0,
        )
        ticket = self.ticket_id
        timesheet = self.env["account.analytic.line"].create(
            {
                "name": self.env._("Helpdesk timer: %s", ticket.display_name),
                "date": fields.Date.context_today(self),
                "employee_id": employee.id,
                "project_id": ticket.project_id.id,
                "task_id": ticket.task_id.id,
                "unit_amount": duration,
                "helpdesk_ticket_id": ticket.id,
                "helpdesk_billable": ticket.billable,
                "so_line": ticket.sale_order_line_id.id,
            }
        )
        self.write(
            {
                "state": "stopped",
                "stopped_at": stopped_at,
                "duration_hours": duration,
                "timesheet_id": timesheet.id,
            }
        )
        return timesheet
