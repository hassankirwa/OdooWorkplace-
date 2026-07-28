import base64
import json

from odoo import http
from odoo.exceptions import AccessError, MissingError
from odoo.http import content_disposition, request
from odoo.addons.portal.controllers.portal import pager as portal_pager
from odoo.addons.support_helpdesk_ticket.controllers.portal_controller import (
    HelpdeskPortalController as VendorHelpdeskPortalController,
)
from odoo.addons.support_helpdesk_ticket.controllers.public_controller import (
    HelpdeskPublicController as VendorHelpdeskPublicController,
)


ALLOWED_ATTACHMENT_TYPES = {
    "application/pdf",
    "image/gif",
    "image/jpeg",
    "image/png",
    "text/csv",
    "text/plain",
}
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024


class HelpdeskPublicController(VendorHelpdeskPublicController):
    @http.route(auth="public")
    def public_create_ticket(self, **post):
        """Retire broken vendor page; TechServe website owns the public form."""
        return request.redirect("/support/report")

    @http.route(auth="public")
    def public_ticket_confirm(self, ticket=None, **kw):
        if ticket:
            return request.redirect(f"/support/confirm?ticket={ticket}")
        return request.redirect("/support/report")

class HelpdeskPortalController(VendorHelpdeskPortalController):
    def _helpdesk_ticket_domain(self):
        return request.env["helpdesk.ticket"]._portal_domain()

    def _helpdesk_safe_layout_values(self, values=None):
        """Portal layout without website still needs frontend_languages."""
        values = dict(values or {})
        values.setdefault("frontend_languages", {})
        values.setdefault("languages", [])
        return values

    def _helpdesk_public_messages(self, ticket):
        """Customer-visible chatter only — never internal notes."""
        note = request.env.ref("mail.mt_note", raise_if_not_found=False)
        # Ticket access already verified; elevate only to resolve author names
        # (e.g. OdooBot / internal partners portal users cannot read).
        messages = ticket.sudo().message_ids.filtered(
            lambda message: message.message_type != "notification"
            and (not note or message.subtype_id != note)
        )
        return messages.sorted("date")

    def _helpdesk_portal_message_rows(self, ticket):
        rows = []
        for message in self._helpdesk_public_messages(ticket):
            author = message.author_id
            rows.append(
                {
                    "id": message.id,
                    "author_name": author.name if author else request.env._("System"),
                    "date": message.date,
                    "body": message.body,
                }
            )
        return rows

    def _helpdesk_labels(self):
        return {
            "state_labels": dict(
                request.env["helpdesk.ticket"]._fields["state"].selection
            ),
            "priority_labels": dict(
                request.env["helpdesk.ticket"]._fields["priority"].selection
            ),
            "channel_labels": {
                "email": "Email",
                "web": "Web Portal",
                "phone": "Phone",
                "social_media": "Social Media",
            },
        }

    def _ticket_get_page_view_values(self, ticket, access_token, **kwargs):
        values = {
            "page_name": "ticket",
            "ticket": ticket,
            "object": ticket,
            "portal_messages": self._helpdesk_portal_message_rows(ticket),
            **self._helpdesk_labels(),
        }
        if access_token:
            values["access_token"] = access_token
            values["token"] = access_token
        return self._helpdesk_safe_layout_values(values)

    def _prepare_portal_layout_values(self):
        values = super()._prepare_portal_layout_values()
        values["ticket_count"] = request.env["helpdesk.ticket"].search_count(
            self._helpdesk_ticket_domain()
        )
        return self._helpdesk_safe_layout_values(values)

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "ticket_count" in counters:
            values["ticket_count"] = request.env["helpdesk.ticket"].search_count(
                self._helpdesk_ticket_domain()
            )
        return values

    @http.route(
        ["/my/tickets", "/my/tickets/page/<int:page>"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_my_tickets(
        self,
        page=1,
        sortby=None,
        filterby=None,
        search=None,
        search_in="all",
        **kw,
    ):
        ticket_model = request.env["helpdesk.ticket"]
        domain = self._helpdesk_ticket_domain()
        sortings = {
            "date": {"label": "Newest", "order": "create_date desc"},
            "name": {"label": "Subject", "order": "name"},
            "state": {"label": "Status", "order": "state"},
            "priority": {"label": "Priority", "order": "priority desc"},
        }
        filters = {
            "all": {"label": "All", "domain": []},
            "open": {
                "label": "Open",
                "domain": [("state", "in", ["new", "assigned", "in_progress"])],
            },
            "resolved": {"label": "Resolved", "domain": [("state", "=", "resolved")]},
            "closed": {"label": "Closed", "domain": [("state", "=", "closed")]},
        }
        inputs = {
            "all": {"input": "all", "label": "Search in All"},
            "ticket": {"input": "ticket", "label": "Search in Ticket Number"},
            "subject": {"input": "subject", "label": "Search in Subject"},
            "content": {"input": "content", "label": "Search in Description"},
        }
        sortby = sortby if sortby in sortings else "date"
        filterby = filterby if filterby in filters else "all"
        search_in = search_in if search_in in inputs else "all"
        domain += filters[filterby]["domain"]
        if search:
            search_domain = []
            if search_in in ("ticket", "all"):
                search_domain.append(("ticket_number", "ilike", search))
            if search_in in ("subject", "all"):
                search_domain.append(("name", "ilike", search))
            if search_in in ("content", "all"):
                search_domain.append(("description", "ilike", search))
            domain += ["|"] * (len(search_domain) - 1) + search_domain

        count = ticket_model.search_count(domain)
        pager = portal_pager(
            url="/my/tickets",
            url_args={
                "sortby": sortby,
                "filterby": filterby,
                "search_in": search_in,
                "search": search,
            },
            total=count,
            page=page,
            step=self._items_per_page,
        )
        values = self._prepare_portal_layout_values()
        values.update(
            {
                "tickets": ticket_model.search(
                    domain,
                    order=sortings[sortby]["order"],
                    limit=self._items_per_page,
                    offset=pager["offset"],
                ),
                "page_name": "tickets",
                "pager": pager,
                "searchbar_sortings": sortings,
                "searchbar_filters": filters,
                "searchbar_inputs": inputs,
                "sortby": sortby,
                "filterby": filterby,
                "search_in": search_in,
                "search": search,
                "default_url": "/my/tickets",
                **self._helpdesk_labels(),
            }
        )
        return request.render("helpdesk_core.portal_my_tickets_techserve", values)

    def _get_accessible_ticket(self, ticket_id):
        ticket = request.env["helpdesk.ticket"].browse(ticket_id).exists()
        if not ticket:
            raise MissingError(request.env._("Ticket not found."))
        ticket.check_access("read")
        return ticket

    def _create_attachments(self, ticket, files):
        attachment_ids = []
        Attachment = request.env["ir.attachment"]
        for uploaded in files:
            if not uploaded.filename:
                continue
            content = uploaded.read(MAX_ATTACHMENT_BYTES + 1)
            mimetype = uploaded.mimetype or "application/octet-stream"
            if len(content) > MAX_ATTACHMENT_BYTES or mimetype not in ALLOWED_ATTACHMENT_TYPES:
                continue
            attachment = Attachment.sudo().create(
                {
                    "name": uploaded.filename,
                    "datas": base64.b64encode(content),
                    "mimetype": mimetype,
                    "res_model": "helpdesk.ticket",
                    "res_id": ticket.id,
                }
            )
            attachment_ids.append(attachment.id)
        return attachment_ids

    @http.route(
        ["/my/tickets/<int:ticket_id>"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_ticket_page(self, ticket_id=None, access_token=None, **kw):
        try:
            ticket = self._get_accessible_ticket(ticket_id)
        except (AccessError, MissingError):
            return request.redirect("/my")
        values = self._prepare_portal_layout_values()
        values.update(self._ticket_get_page_view_values(ticket, access_token, **kw))
        return request.render("helpdesk_core.portal_ticket_page_techserve", values)

    @http.route(["/my/tickets/new"], type="http", auth="user", website=True)
    def portal_create_ticket(self, **kw):
        values = self._prepare_portal_layout_values()
        # Portal ACLs do not grant category/type read; elevate only for form labels.
        values.update(
            {
                "page_name": "create_ticket",
                "categories": request.env["helpdesk.category"]
                .sudo()
                .search([("active", "=", True)]),
                "ticket_types": request.env["helpdesk.ticket.type"]
                .sudo()
                .search([("active", "=", True)]),
                "error": kw.get("error"),
                **self._helpdesk_labels(),
            }
        )
        return request.render("helpdesk_core.portal_create_ticket_techserve", values)

    @http.route(
        ["/my/tickets/create"],
        type="http",
        auth="user",
        website=True,
        methods=["POST"],
        csrf=True,
    )
    def portal_create_ticket_submit(self, **kw):
        partner = request.env.user.partner_id
        allowed_fields = {
            "name",
            "description",
            "category_id",
            "ticket_type_id",
            "priority",
            "phone_number",
        }
        values = {
            key: value
            for key, value in kw.items()
            if key in allowed_fields and value not in (None, "")
        }
        if not values.get("name") or not values.get("description"):
            return request.redirect("/my/tickets/new?error=required")
        for relational_field, model_name in (
            ("category_id", "helpdesk.category"),
            ("ticket_type_id", "helpdesk.ticket.type"),
        ):
            if values.get(relational_field):
                try:
                    record_id = int(values[relational_field])
                except (TypeError, ValueError):
                    values.pop(relational_field, None)
                    continue
                exists = (
                    request.env[model_name]
                    .sudo()
                    .search_count([("id", "=", record_id), ("active", "=", True)])
                )
                if exists:
                    values[relational_field] = record_id
                else:
                    values.pop(relational_field, None)
        if values.get("priority") not in (None, "0", "1", "2", "3"):
            values.pop("priority", None)
        values.update(
            {
                "partner_id": partner.id,
                "company_id": request.env.company.id,
                "channel": "web",
                "state": "new",
            }
        )
        # Create defaults may assign helpdesk.team; portal lacks team ACL.
        # Elevate only after partner/company are forced to the signed-in customer.
        ticket = request.env["helpdesk.ticket"].sudo().create(values)
        files = request.httprequest.files.getlist("attachment")
        self._create_attachments(ticket, files)
        return request.redirect(f"/my/tickets/{ticket.id}")

    @http.route(
        ["/my/tickets/<int:ticket_id>/comment"],
        type="http",
        auth="user",
        website=True,
        methods=["POST"],
        csrf=True,
    )
    def portal_ticket_comment(self, ticket_id=None, access_token=None, **kw):
        try:
            ticket = self._get_accessible_ticket(ticket_id)
        except (AccessError, MissingError):
            return request.redirect("/my")
        comment = (kw.get("comment") or "").strip()
        if comment:
            attachment_ids = self._create_attachments(
                ticket, request.httprequest.files.getlist("attachment")
            )
            ticket.message_post(
                body=comment,
                message_type="comment",
                subtype_xmlid="mail.mt_comment",
                attachment_ids=attachment_ids,
                author_id=request.env.user.partner_id.id,
            )
        return request.redirect(f"/my/tickets/{ticket.id}")

    @http.route(["/my/tickets/dashboard"], type="http", auth="user", website=True)
    def portal_ticket_dashboard(self, **kw):
        # Retire broken vendor dashboard QWeb; send customers to the ticket list.
        return request.redirect("/my/tickets")

    @http.route(["/my/tickets/privacy"], type="http", auth="user", website=True)
    def portal_ticket_privacy(self, **kw):
        values = self._prepare_portal_layout_values()
        partner = request.env.user.partner_id
        ticket_count = request.env["helpdesk.ticket"].search_count(
            self._helpdesk_ticket_domain()
        )
        values.update(
            {
                "page_name": "ticket_privacy",
                "ticket_count": ticket_count,
                "partner_name": partner.name,
                "partner_email": partner.email or "",
                "status": kw.get("status"),
            }
        )
        return request.render("helpdesk_core.portal_ticket_privacy_techserve", values)

    @http.route(
        ["/my/tickets/privacy/export"],
        type="http",
        auth="user",
        website=True,
        methods=["GET"],
        csrf=False,
    )
    def portal_ticket_privacy_export(self, **kw):
        """Export only tickets the portal user may see; strip internal notes."""
        partner = request.env.user.partner_id
        # Own partner fields only — elevate narrowly for consistent export JSON.
        partner_sudo = partner.sudo()
        tickets = request.env["helpdesk.ticket"].search(self._helpdesk_ticket_domain())

        export_payload = {
            "partner": {
                "id": partner_sudo.id,
                "name": partner_sudo.name,
                "email": partner_sudo.email or False,
                "phone": partner_sudo.phone or False,
            },
            "tickets": [],
        }
        for ticket in tickets:
            public_messages = self._helpdesk_public_messages(ticket)
            public_attachment_ids = public_messages.mapped("attachment_ids").ids
            attachments = request.env["ir.attachment"].sudo().browse(public_attachment_ids)
            export_payload["tickets"].append(
                {
                    "id": ticket.id,
                    "ticket_number": ticket.ticket_number,
                    "name": ticket.name,
                    "description": ticket.description,
                    "state": ticket.state,
                    "create_date": str(ticket.create_date) if ticket.create_date else False,
                    "messages": [
                        {
                            "id": msg.id,
                            "date": str(msg.date) if msg.date else False,
                            "author": msg.author_id.name if msg.author_id else False,
                            "body": msg.body,
                            "message_type": msg.message_type,
                            "subtype": msg.subtype_id.name if msg.subtype_id else False,
                        }
                        for msg in public_messages
                    ],
                    "attachments": [
                        {
                            "id": att.id,
                            "name": att.name,
                            "mimetype": att.mimetype,
                            "file_size": att.file_size,
                        }
                        for att in attachments
                    ],
                }
            )

        data = json.dumps(export_payload, ensure_ascii=False, indent=2, default=str)
        filename = "helpdesk_data_partner_%s.json" % partner.id
        return request.make_response(
            data,
            headers=[
                ("Content-Type", "application/json; charset=utf-8"),
                ("Content-Disposition", content_disposition(filename)),
            ],
        )

    @http.route(
        ["/my/tickets/privacy/delete"],
        type="http",
        auth="user",
        website=True,
        methods=["POST"],
        csrf=True,
    )
    def portal_ticket_privacy_delete(self, **kw):
        partner = request.env.user.partner_id
        if hasattr(partner, "_helpdesk_anonymize_personal_data"):
            partner._helpdesk_anonymize_personal_data()
        return request.redirect("/my/tickets/privacy?status=deleted")
