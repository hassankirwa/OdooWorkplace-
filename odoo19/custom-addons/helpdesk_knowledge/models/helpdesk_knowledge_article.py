from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HelpdeskKnowledgeArticle(models.Model):
    _inherit = "helpdesk.knowledge.article"

    review_state = fields.Selection(
        [
            ("current", "Current"),
            ("due", "Review Due"),
            ("expired", "Expired"),
        ],
        default="current",
        required=True,
        tracking=True,
        index=True,
    )
    next_review_date = fields.Date(tracking=True)
    expiry_date = fields.Date(tracking=True)
    ticket_type_ids = fields.Many2many(
        "helpdesk.ticket.type",
        "helpdesk_knowledge_article_ticket_type_rel",
        "article_id",
        "ticket_type_id",
        string="Ticket Types",
    )
    product_ids = fields.Many2many(
        "product.product",
        "helpdesk_knowledge_article_product_rel",
        "article_id",
        "product_id",
        string="Related Products",
    )
    internal_only = fields.Boolean(
        help="Hide this article from the customer Help Center / portal.",
    )

    @api.constrains("next_review_date", "expiry_date")
    def _check_review_dates(self):
        for article in self:
            if (
                article.next_review_date
                and article.expiry_date
                and article.expiry_date < article.next_review_date
            ):
                raise ValidationError(
                    self.env._("Expiry date cannot precede the next review date.")
                )

    def action_mark_reviewed(self):
        today = fields.Date.context_today(self)
        for article in self:
            vals = {"review_state": "current"}
            if article.next_review_date and article.next_review_date <= today:
                vals["next_review_date"] = today + timedelta(days=90)
            article.write(vals)
            article.action_increment_version()

    @api.model
    def _cron_review_lifecycle(self):
        today = fields.Date.context_today(self)
        expired = self.search(
            [
                ("state", "=", "published"),
                ("expiry_date", "!=", False),
                ("expiry_date", "<", today),
                ("review_state", "!=", "expired"),
            ]
        )
        if expired:
            expired.write({"review_state": "expired"})
        due = self.search(
            [
                ("state", "=", "published"),
                ("review_state", "=", "current"),
                ("next_review_date", "!=", False),
                ("next_review_date", "<=", today),
                "|",
                ("expiry_date", "=", False),
                ("expiry_date", ">=", today),
            ]
        )
        if due:
            due.write({"review_state": "due"})
        return True

    @api.model
    def _search_portal_domain(self):
        today = fields.Date.context_today(self)
        return [
            ("state", "=", "published"),
            ("internal_only", "=", False),
            ("review_state", "!=", "expired"),
            "|",
            ("expiry_date", "=", False),
            ("expiry_date", ">=", today),
        ]

    @api.model
    def search_suggested_for_ticket(self, ticket, limit=5):
        """Suggest published, non-expired articles matching type/category/product."""
        if not ticket:
            return self.browse()
        domain = self._search_portal_domain() + [("internal_only", "in", [False, True])]
        # Agents see internal articles too.
        domain = [
            ("state", "=", "published"),
            ("review_state", "!=", "expired"),
            "|",
            ("expiry_date", "=", False),
            ("expiry_date", ">=", fields.Date.context_today(self)),
        ]
        type_domain = []
        if ticket.ticket_type_id:
            type_domain = [
                "|",
                ("ticket_type_ids", "=", False),
                ("ticket_type_ids", "in", ticket.ticket_type_id.ids),
            ]
        category_domain = []
        if ticket.category_id:
            category_domain = [
                "|",
                ("category_id", "=", False),
                ("category_id", "=", ticket.category_id.id),
            ]
        product = False
        if "aftersales_product_id" in ticket._fields and ticket.aftersales_product_id:
            product = ticket.aftersales_product_id
        product_domain = []
        if product:
            product_domain = [
                "|",
                ("product_ids", "=", False),
                ("product_ids", "in", product.ids),
            ]
        full_domain = domain
        for extra in (type_domain, category_domain, product_domain):
            if extra:
                full_domain = full_domain + extra
        articles = self.search(full_domain, limit=limit, order="view_count desc, id desc")
        if not articles and ticket.name:
            articles = self.search(
                domain + [("name", "ilike", ticket.name.split()[0])],
                limit=limit,
            )
        return articles
