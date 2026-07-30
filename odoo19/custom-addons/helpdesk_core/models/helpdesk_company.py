from odoo import api, fields, models


def _company_field():
    return fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )


def _safe_ticket_counts(records, domain_field):
    """Avoid vendor NewId search crashes while creating related records."""
    Ticket = records.env["helpdesk.ticket"]
    for record in records:
        if not isinstance(record.id, int):
            record.ticket_count = 0
            record.open_ticket_count = 0
            continue
        tickets = Ticket.search([(domain_field, "=", record.id)])
        record.ticket_count = len(tickets)
        record.open_ticket_count = len(
            tickets.filtered(lambda t: t.state not in ["closed", "cancelled"])
        )


class HelpdeskTeam(models.Model):
    _inherit = "helpdesk.team"
    _check_company_auto = True

    company_id = _company_field()

    @api.depends("member_ids")
    def _compute_ticket_count(self):
        _safe_ticket_counts(self, "team_id")


class HelpdeskSlaPolicy(models.Model):
    _inherit = "helpdesk.sla.policy"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskKnowledgeArticle(models.Model):
    _inherit = "helpdesk.knowledge.article"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskCallLog(models.Model):
    _inherit = "helpdesk.call.log"
    _check_company_auto = True

    company_id = _company_field()

    @api.onchange("phone_number")
    def _onchange_phone_number(self):
        """Vendor searches res.partner.mobile; Odoo 19 Community has no mobile field."""
        if not self.phone_number:
            return
        Partner = self.env["res.partner"]
        domain = [("phone", "=", self.phone_number)]
        if "mobile" in Partner._fields:
            domain = ["|", ("phone", "=", self.phone_number), ("mobile", "=", self.phone_number)]
        partner = Partner.search(domain, limit=1)
        if partner:
            self.partner_id = partner
            self.contact_name = partner.name


class HelpdeskCategory(models.Model):
    _inherit = "helpdesk.category"
    _check_company_auto = True

    company_id = _company_field()

    @api.depends("name")
    def _compute_ticket_count(self):
        _safe_ticket_counts(self, "category_id")


class HelpdeskTag(models.Model):
    _inherit = "helpdesk.tag"
    _check_company_auto = True

    company_id = _company_field()

    @api.depends("name")
    def _compute_ticket_count(self):
        """Vendor searches tag_ids with NewId on create → psycopg2 can't adapt."""
        Ticket = self.env["helpdesk.ticket"]
        for tag in self:
            if not isinstance(tag.id, int):
                tag.ticket_count = 0
                tag.open_ticket_count = 0
                continue
            tickets = Ticket.search([("tag_ids", "in", [tag.id])])
            tag.ticket_count = len(tickets)
            tag.open_ticket_count = len(
                tickets.filtered(lambda t: t.state not in ["closed", "cancelled"])
            )


class HelpdeskTicketType(models.Model):
    _inherit = "helpdesk.ticket.type"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskChannel(models.Model):
    _inherit = "helpdesk.channel"
    _check_company_auto = True

    company_id = _company_field()

    @api.depends("name")
    def _compute_ticket_count(self):
        Ticket = self.env["helpdesk.ticket"]
        for channel in self:
            if not isinstance(channel.id, int):
                channel.ticket_count = 0
                channel.open_ticket_count = 0
                continue
            domain = [("channel_id", "=", channel.id)]
            channel.ticket_count = Ticket.search_count(domain)
            channel.open_ticket_count = Ticket.search_count(
                domain + [("state", "not in", ["closed", "cancelled"])]
            )


class HelpdeskWorkflowRule(models.Model):
    _inherit = "helpdesk.workflow.rule"
    _check_company_auto = True

    company_id = _company_field()
