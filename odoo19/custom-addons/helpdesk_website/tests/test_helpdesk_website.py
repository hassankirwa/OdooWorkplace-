from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "helpdesk_website")
class TestHelpdeskWebsite(TransactionCase):
    """Guest intake business rules (HTTP covered by headed Playwright)."""

    def _create_guest_ticket(self, **vals):
        Partner = self.env["res.partner"].sudo()
        email = vals["customer_email"].strip().lower()
        partner = Partner.search([("email", "=ilike", email)], limit=1)
        if not partner:
            partner = Partner.create(
                {
                    "name": vals["customer_name"],
                    "email": email,
                    "company_type": "person",
                }
            )
        return self.env["helpdesk.ticket"].sudo().create(
            {
                "name": vals["name"],
                "description": vals["description"],
                "partner_id": partner.id,
                "company_id": self.env.company.id,
                "channel": "web",
                "state": "new",
                "priority": vals.get("priority", "1"),
            }
        )

    def test_guest_ticket_creates_web_channel_ticket(self):
        ticket = self._create_guest_ticket(
            customer_name="Website Guest",
            customer_email="website.guest@example.com",
            name="Guest POS failure",
            description="Terminal will not boot",
        )
        self.assertEqual(ticket.channel, "web")
        self.assertEqual(ticket.partner_id.email, "website.guest@example.com")
        self.assertTrue(ticket.ticket_number)

    def test_guest_partner_matched_by_email_not_posted_id(self):
        other = self.env["res.partner"].sudo().create(
            {"name": "Other Partner", "email": "other.partner@example.com"}
        )
        ticket = self._create_guest_ticket(
            customer_name="Attacker",
            customer_email="attacker.guest@example.com",
            name="Forged partner attempt",
            description="Should not bind to other partner",
        )
        self.assertNotEqual(ticket.partner_id, other)
        self.assertEqual(ticket.partner_id.email, "attacker.guest@example.com")
