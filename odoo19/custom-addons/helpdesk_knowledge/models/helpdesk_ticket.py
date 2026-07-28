from datetime import timedelta

from odoo import api, fields, models


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"

    suggested_article_ids = fields.Many2many(
        "helpdesk.knowledge.article",
        string="Suggested Articles",
        compute="_compute_suggested_article_ids",
    )

    def _compute_suggested_article_ids(self):
        Article = self.env["helpdesk.knowledge.article"]
        for ticket in self:
            ticket.suggested_article_ids = Article.search_suggested_for_ticket(ticket)

    def action_create_article_from_ticket(self):
        """Enrich vendor Create Article with type targeting defaults."""
        self.ensure_one()
        action = super().action_create_article_from_ticket()
        context = dict(action.get("context") or {})
        if self.ticket_type_id:
            context["default_ticket_type_ids"] = [(6, 0, self.ticket_type_id.ids)]
        if "aftersales_product_id" in self._fields and self.aftersales_product_id:
            context["default_product_ids"] = [(6, 0, self.aftersales_product_id.ids)]
        context["default_next_review_date"] = fields.Date.context_today(self) + timedelta(
            days=90
        )
        action["context"] = context
        return action

    def action_link_suggested_article(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Suggested Articles"),
            "res_model": "helpdesk.knowledge.article",
            "view_mode": "list,form",
            "domain": [("id", "in", self.suggested_article_ids.ids)],
            "context": {"create": False},
        }

    def action_attach_suggested_articles(self):
        """Link all current suggestions onto the ticket."""
        self.ensure_one()
        if self.suggested_article_ids:
            self.knowledge_article_ids = [
                (4, article.id) for article in self.suggested_article_ids
            ]
        return True
