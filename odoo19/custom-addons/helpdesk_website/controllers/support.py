import base64
import re
import time

from odoo import http
from odoo.http import request
from odoo.tools import config

from odoo.addons.helpdesk_core.controllers.portal import (
    ALLOWED_ATTACHMENT_TYPES,
    MAX_ATTACHMENT_BYTES,
)


EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
RATE_LIMIT_SECONDS = 60


class TechServeSupportController(http.Controller):
    def _rate_limited(self):
        if config.get("test_enable") or config.get("test_file"):
            return False
        now = time.time()
        last = request.session.get("techserve_report_ts")
        if last and (now - float(last)) < RATE_LIMIT_SECONDS:
            return True
        request.session["techserve_report_ts"] = str(now)
        return False

    def _safe_categories(self):
        return request.env["helpdesk.category"].sudo().search([("active", "=", True)])

    def _create_guest_attachments(self, ticket, files):
        Attachment = request.env["ir.attachment"].sudo()
        for uploaded in files:
            if not uploaded.filename:
                continue
            content = uploaded.read(MAX_ATTACHMENT_BYTES + 1)
            mimetype = uploaded.mimetype or "application/octet-stream"
            if len(content) > MAX_ATTACHMENT_BYTES or mimetype not in ALLOWED_ATTACHMENT_TYPES:
                continue
            Attachment.create(
                {
                    "name": uploaded.filename,
                    "datas": base64.b64encode(content),
                    "mimetype": mimetype,
                    "res_model": "helpdesk.ticket",
                    "res_id": ticket.id,
                }
            )

    @http.route(["/support"], type="http", auth="public", website=True, sitemap=True)
    def support_center(self, **kw):
        return request.render(
            "helpdesk_website.support_center",
            {
                "page_name": "support_center",
            },
        )

    @http.route(
        ["/support/report"],
        type="http",
        auth="public",
        website=True,
        methods=["GET", "POST"],
        csrf=True,
        sitemap=True,
    )
    def support_report(self, **post):
        """Authenticated → portal create path; guests → hardened public create."""
        user = request.env.user
        if not user._is_public() and request.httprequest.method == "GET":
            return request.redirect("/my/tickets/new")

        error = {}
        if request.httprequest.method == "POST":
            # Honeypot — bots fill hidden "company_url"
            if post.get("company_url"):
                return request.redirect("/support/confirm?ticket=QUEUED")

            if self._rate_limited():
                error["rate"] = "Please wait a minute before submitting another request."

            if not user._is_public():
                # Logged-in customers use the portal create endpoint instead.
                return request.redirect("/my/tickets/new")

            required = {
                "name": "Subject",
                "description": "Description",
                "customer_name": "Your name",
                "customer_email": "Email",
            }
            for field, label in required.items():
                if not (post.get(field) or "").strip():
                    error[field] = "%s is required" % label

            email = (post.get("customer_email") or "").strip().lower()
            if email and not EMAIL_RE.match(email):
                error["customer_email"] = "Enter a valid email address."

            priority = post.get("priority") or "1"
            if priority not in ("0", "1", "2", "3"):
                priority = "1"

            if not error:
                Partner = request.env["res.partner"].sudo()
                partner = Partner.search([("email", "=ilike", email)], limit=1)
                if not partner:
                    partner = Partner.create(
                        {
                            "name": (post.get("customer_name") or "").strip(),
                            "email": email,
                            "phone": (post.get("customer_phone") or "").strip() or False,
                            "company_type": "person",
                        }
                    )

                ticket_vals = {
                    "name": (post.get("name") or "").strip(),
                    "description": (post.get("description") or "").strip(),
                    "partner_id": partner.id,
                    "company_id": request.env.company.id,
                    "channel": "web",
                    "state": "new",
                    "priority": priority,
                }
                if post.get("category_id"):
                    try:
                        ticket_vals["category_id"] = int(post["category_id"])
                    except (TypeError, ValueError):
                        pass

                # Public create: elevate only after validation; never accept partner_id from POST.
                ticket = request.env["helpdesk.ticket"].sudo().create(ticket_vals)
                self._create_guest_attachments(
                    ticket, request.httprequest.files.getlist("attachment")
                )
                return request.redirect(
                    "/support/confirm?ticket=%s" % (ticket.ticket_number or ticket.id)
                )

        return request.render(
            "helpdesk_website.support_report",
            {
                "page_name": "support_report",
                "error": error,
                "categories": self._safe_categories(),
                "post": post,
                "is_public": user._is_public(),
            },
        )

    @http.route(["/support/confirm"], type="http", auth="public", website=True, sitemap=False)
    def support_confirm(self, ticket=None, **kw):
        return request.render(
            "helpdesk_website.support_confirm",
            {
                "page_name": "support_confirm",
                "ticket_number": ticket or "",
            },
        )
