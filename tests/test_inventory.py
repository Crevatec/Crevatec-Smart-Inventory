"""Automated tests for the foundational inventory engine."""
import sqlite3
import unittest
from decimal import Decimal

from crevatec_inventory.services.inventory_service import (
    DuplicateSKUError, InsufficientStockError, InventoryService,
    ProductNotFoundError, ValidationError
)


class InventoryServiceTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.service = InventoryService(self.connection)

    def tearDown(self):
        self.connection.close()

    def create_sample(self, quantity=10):
        return self.service.add_product(
            "SKU-001", "Keyboard", quantity, "12.50", "20.00", 3,
            "USB keyboard"
        )

    def test_add_product_persists_product(self):
        product = self.create_sample()
        found = self.service.get_product(product.id)
        self.assertEqual(found.name, "Keyboard")
        self.assertEqual(found.quantity, 10)
        self.assertEqual(found.unit_cost, Decimal("12.50"))

    def test_duplicate_sku_is_rejected_case_insensitively(self):
        self.create_sample()
        with self.assertRaises(DuplicateSKUError):
            self.service.add_product("sku-001", "Another product")

    def test_blank_product_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.add_product("SKU-002", "  ")

    def test_negative_quantity_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.add_product("SKU-002", "Mouse", quantity=-1)

    def test_negative_price_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.add_product("SKU-002", "Mouse", unit_cost="-1")

    def test_stock_increases_and_history_is_recorded(self):
        product = self.create_sample()
        updated, movement = self.service.adjust_stock(product.id, 5, "Purchase")
        self.assertEqual(updated.quantity, 15)
        self.assertEqual(movement.quantity_change, 5)
        self.assertEqual(len(self.service.movement_history(product.id)), 2)

    def test_stock_reduction_is_recorded(self):
        product = self.create_sample()
        updated, movement = self.service.adjust_stock(product.id, -4, "Sale")
        self.assertEqual(updated.quantity, 6)
        self.assertEqual(movement.movement_type, "OUT")

    def test_negative_stock_is_prevented(self):
        product = self.create_sample()
        with self.assertRaises(InsufficientStockError):
            self.service.adjust_stock(product.id, -11, "Invalid sale")
        self.assertEqual(self.service.get_product(product.id).quantity, 10)

    def test_reason_is_required(self):
        product = self.create_sample()
        with self.assertRaises(ValidationError):
            self.service.adjust_stock(product.id, 1, " ")

    def test_inventory_valuation(self):
        self.create_sample()
        self.assertEqual(
            self.service.inventory_cost_value(), Decimal("125.00")
        )
        self.assertEqual(
            self.service.potential_sales_value(), Decimal("200.00")
        )

    def test_low_stock_detection(self):
        self.create_sample(quantity=2)
        self.assertEqual(len(self.service.low_stock_products()), 1)

    def test_missing_product_raises_error(self):
        with self.assertRaises(ProductNotFoundError):
            self.service.get_product(999)

    def test_update_product_details_without_changing_quantity(self):
        product = self.create_sample()
        updated = self.service.update_product(product.id, name="Mechanical Keyboard", selling_price="25.00")
        self.assertEqual(updated.name, "Mechanical Keyboard")
        self.assertEqual(updated.quantity, 10)
        self.assertEqual(updated.selling_price, Decimal("25.00"))

    def test_update_rejects_duplicate_sku(self):
        first = self.create_sample()
        self.service.add_product("SKU-002", "Mouse")
        with self.assertRaises(DuplicateSKUError):
            self.service.update_product(first.id, sku="SKU-002")

    def test_product_with_movement_history_cannot_be_deleted(self):
        from crevatec_inventory.services.inventory_service import ProductHasMovementsError
        product = self.create_sample()
        with self.assertRaises(ProductHasMovementsError):
            self.service.delete_product(product.id)

    def test_product_without_movement_history_can_be_deleted(self):
        product = self.service.add_product("SKU-003", "Cable")
        self.service.delete_product(product.id)
        with self.assertRaises(ProductNotFoundError):
            self.service.get_product(product.id)


if __name__ == "__main__":
    unittest.main()
