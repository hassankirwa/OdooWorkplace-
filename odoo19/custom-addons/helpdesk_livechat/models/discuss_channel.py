from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import html2plaintext


class DiscussChannel(models.Model):
    _inherit = "discuss.channel"

    helpdesk_ticket_id = fields.Many2one(
        "helpdesk.ticket",
        string="Helpdesk Ticket",
        index=True,
        copy=False,
        ondelete="set null",
    )
    helpdesk_ticket_count = fields.Integer(compute="_compute_helpdesk_ticket_count")
    livechat_source_url = fields.Char(
        string="Source Page URL",
        help="Optional page URL captured when the chat started.",
    )

    def _compute_helpdesk_ticket_count(self):
        for channel in self:
            channel.helpdesk_ticket_count = 1 if channel.helpdesk_ticket_id else 0

    def action_view_helpdesk_ticket(self):
        self.ensure_one()
        if not self.helpdesk_ticket_id:
            raise UserError(self.env._("This chat is not linked to a helpdesk ticket yet."))
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Helpdesk Ticket"),
            "res_model": "helpdesk.ticket",
            "res_id": self.helpdesk_ticket_id.id,
            "view_mode": "form",
        }

    def action_create_helpdesk_ticket(self):
        self.ensure_one()
        if self.channel_type != "livechat":
            raise UserError(self.env._("Only live chat sessions can be converted to tickets."))
        if self.helpdesk_ticket_id:
            return self.action_view_helpdesk_ticket()
        ticket = self._convert_visitor_to_helpdesk_ticket()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Helpdesk Ticket"),
            "res_model": "helpdesk.ticket",
            "res_id": ticket.id,
            "view_mode": "form",
        }

    def execute_command_ticket(self, **kwargs):
        """Chat command: /ticket Optional subject"""
        key = kwargs.get("body") or ""
        command = "/ticket"
        if key.strip() == command:
            msg = _(
                "Create a helpdesk ticket with: "
                "%(pre_start)s%(command)s %(i_start)sticket subject%(i_end)s%(pre_end)s",
                command=command,
                pre_start=Markup("<pre>"),
                pre_end=Markup("</pre>"),
                i_start=Markup("<i>"),
                i_end=Markup("</i>"),
            )
        else:
            subject = html2plaintext(key[len(command) :]).strip() or False
            ticket = self._convert_visitor_to_helpdesk_ticket(subject=subject)
            msg = _("Created helpdesk ticket: %s", ticket._get_html_link())
        self.env.user._bus_send_transient_message(self, msg)

    def _livechat_customer_partners(self):
        """Share partners on the channel excluding the current operator."""
        self.ensure_one()
        operator = self.livechat_operator_id
        customers = self.env["res.partner"]
        for partner in self.with_context(active_test=False).channel_partner_ids.filtered(
            lambda p: p != operator and p.partner_share
        ):
            if partner.is_public:
                return self.env["res.partner"]
            customers |= partner
        return customers

    def _convert_visitor_to_helpdesk_ticket(self, subject=False):
        self.ensure_one()
        if self.helpdesk_ticket_id:
            return self.helpdesk_ticket_id

        customers = self._livechat_customer_partners()
        partner = customers[:1]
        operator_user = False
        if self.livechat_operator_id:
            operator_user = self.livechat_operator_id.user_ids[:1]

        channel = self.env["helpdesk.channel"].search([("code", "=", "chat")], limit=1)
        team = self.env["helpdesk.team"].search([], limit=1)
        category = self.env["helpdesk.category"].search([], limit=1)
        if not team or not category:
            raise ValidationError(
                self.env._("Configure at least one helpdesk team and category before converting chats.")
            )

        transcript = self._get_channel_history()
        source_bits = []
        if self.livechat_source_url:
            source_bits.append(self.env._("Source page: %s", self.livechat_source_url))
        if self.livechat_channel_id:
            source_bits.append(
                self.env._("Live chat channel: %s", self.livechat_channel_id.display_name)
            )
        description = transcript
        if source_bits:
            description = Markup("%s<br/><hr/>%s") % (
                Markup("<p>%s</p>") % Markup("<br/>").join(source_bits),
                transcript or "",
            )

        ticket_name = subject or self.name or self.env._("Live chat session #%s", self.id)
        # Avoid ticket form default_state pollution if called from UI with context.
        ticket = (
            self.env["helpdesk.ticket"]
            .with_context(default_state=False, default_name=False)
            .create(
                {
                    "name": ticket_name[:200],
                    "partner_id": partner.id if partner else False,
                    "partner_name": partner.name if partner else self.env._("Live Chat Visitor"),
                    "user_id": operator_user.id if operator_user else False,
                    "team_id": team.id,
                    "category_id": category.id,
                    "channel_id": channel.id if channel else False,
                    "channel": "chat",
                    "description": description,
                    "livechat_channel_id": self.id,
                    "company_id": self.env.company.id,
                }
            )
        )
        self.helpdesk_ticket_id = ticket.id
        self.message_post(
            body=_("Helpdesk ticket %s created from this live chat.", ticket._get_html_link()),
            message_type="notification",
            subtype_xmlid="mail.mt_note",
        )
        return ticket
