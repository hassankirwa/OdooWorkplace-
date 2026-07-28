from odoo import fields, models


def _company_field():
    return fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="restrict",
    )


class HelpdeskTeam(models.Model):
    _inherit = "helpdesk.team"
    _check_company_auto = True

    company_id = _company_field()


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


class HelpdeskCategory(models.Model):
    _inherit = "helpdesk.category"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskTag(models.Model):
    _inherit = "helpdesk.tag"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskTicketType(models.Model):
    _inherit = "helpdesk.ticket.type"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskChannel(models.Model):
    _inherit = "helpdesk.channel"
    _check_company_auto = True

    company_id = _company_field()


class HelpdeskWorkflowRule(models.Model):
    _inherit = "helpdesk.workflow.rule"
    _check_company_auto = True

    company_id = _company_field()
