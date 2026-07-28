from markupsafe import Markup

from odoo import api, fields, models


class HelpdeskTicketMessage(models.Model):
    _inherit = "helpdesk.ticket.message"

    company_id = fields.Many2one(
        related="ticket_id.company_id",
        store=True,
        index=True,
    )
    mail_message_id = fields.Many2one(
        "mail.message",
        readonly=True,
        copy=False,
        ondelete="set null",
        help="Canonical chatter message created from this legacy message.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        # The vendor override is still single-create style and its decorator
        # receives batched values on Odoo 19. The only vendor behavior is the
        # same default already declared on ``date``, so bypass that override.
        records = models.Model.create(self, vals_list)
        if self.env.context.get("helpdesk_skip_chatter_bridge"):
            return records
        for record in records.filtered(lambda message: not message.mail_message_id):
            subtype = self.env.ref(
                "mail.mt_note"
                if record.message_type == "team"
                else "mail.mt_comment",
                raise_if_not_found=False,
            )
            mail_message = record.ticket_id.with_context(
                mail_create_nosubscribe=True
            ).message_post(
                body=Markup("<p>%s</p>") % record.message,
                message_type="comment",
                subtype_id=subtype.id if subtype else False,
                attachment_ids=record.attachment_ids.ids,
                author_id=record.user_id.partner_id.id,
            )
            record.with_context(helpdesk_skip_chatter_bridge=True).write(
                {"mail_message_id": mail_message.id}
            )
        return records
