from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestHelpdeskAfterSales(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "After-Sales Customer"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "Supported Device",
                "type": "consu",
                "is_storable": True,
                "list_price": 100.0,
            }
        )
        cls.order = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": cls.product.id,
                            "product_uom_qty": 3.0,
                            "price_unit": 100.0,
                        }
                    )
                ],
            }
        )
        cls.sale_line = cls.order.order_line
        cls.sale_line.qty_delivered = 2.0
        cls.ticket = cls.env["helpdesk.ticket"].create(
            {"name": "Device return", "partner_id": cls.partner.id}
        )

    def test_asset_warranty_status(self):
        today = fields.Date.context_today(self.env.user)
        asset = self.env["helpdesk.customer.asset"].create(
            {
                "name": "Device SN-001",
                "partner_id": self.partner.id,
                "product_id": self.product.id,
                "warranty_start": today - timedelta(days=30),
                "warranty_end": today + timedelta(days=335),
            }
        )
        self.ticket.customer_asset_id = asset
        self.assertEqual(asset.warranty_status, "active")
        self.assertEqual(self.ticket.product_id, self.product)

    def test_return_cannot_exceed_delivered_quantity(self):
        with self.assertRaises(ValidationError):
            self.env["helpdesk.return.request"].create(
                {
                    "ticket_id": self.ticket.id,
                    "sale_order_id": self.order.id,
                    "reason": "Not suitable",
                    "line_ids": [
                        Command.create(
                            {
                                "sale_order_line_id": self.sale_line.id,
                                "quantity": 3.0,
                            }
                        )
                    ],
                }
            )

    def test_previous_active_return_reduces_available_quantity(self):
        first = self.env["helpdesk.return.request"].create(
            {
                "ticket_id": self.ticket.id,
                "sale_order_id": self.order.id,
                "reason": "First unit failed",
                "line_ids": [
                    Command.create(
                        {
                            "sale_order_line_id": self.sale_line.id,
                            "quantity": 1.0,
                        }
                    )
                ],
            }
        )
        first.action_submit()
        with self.assertRaises(ValidationError):
            self.env["helpdesk.return.request"].create(
                {
                    "ticket_id": self.ticket.id,
                    "sale_order_id": self.order.id,
                    "reason": "Too many requested",
                    "line_ids": [
                        Command.create(
                            {
                                "sale_order_line_id": self.sale_line.id,
                                "quantity": 2.0,
                            }
                        )
                    ],
                }
            )
