import os
import tempfile
import unittest

from crevatec_inventory.database.connection import connect
from crevatec_inventory.services.inventory_service import InventoryService, InsufficientStockError, ValidationError
from crevatec_inventory.services.business_service import BusinessService


class BusinessWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = connect(os.path.join(self.temp.name, "test.db"))
        self.inventory = InventoryService(self.db)
        self.business = BusinessService(self.db)
        self.product = self.inventory.add_product("SKU-1", "Test item", 10, "5.00", "12.50", 2)

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def test_draft_sale_does_not_change_stock_or_revenue(self):
        sale = self.business.create_sale([{"product_id": self.product.id, "quantity": 2}])
        self.assertEqual(sale["status"], "DRAFT")
        self.assertEqual(self.inventory.get_product(self.product.id).quantity, 10)
        self.assertEqual(self.business.financial_summary()["completed_sales_revenue"], "0.00")

    def test_completed_sale_updates_stock_and_profit_from_snapshots(self):
        sale = self.business.create_sale([{"product_id": self.product.id, "quantity": 2}], discount="1.00")
        completed = self.business.complete_sale(sale["id"])
        self.assertEqual(completed["status"], "COMPLETED")
        self.assertEqual(self.inventory.get_product(self.product.id).quantity, 8)
        summary = self.business.financial_summary()
        self.assertEqual(summary["completed_sales_revenue"], "24.00")
        self.assertEqual(summary["cost_of_goods_sold"], "10.00")
        self.assertEqual(summary["gross_profit"], "14.00")

    def test_sale_completion_is_atomic_when_stock_is_insufficient(self):
        sale = self.business.create_sale([{"product_id": self.product.id, "quantity": 100}])
        with self.assertRaises(InsufficientStockError):
            self.business.complete_sale(sale["id"])
        self.assertEqual(self.inventory.get_product(self.product.id).quantity, 10)
        self.assertEqual(self.business.get_sale(sale["id"])["status"], "DRAFT")

    def test_purchase_receipt_adds_stock_and_movement(self):
        supplier = self.business.create_supplier(name="Supplier Ltd")
        purchase = self.business.create_purchase([{"product_id": self.product.id, "quantity": 5, "unit_cost": "4.00"}], supplier["id"])
        self.assertEqual(self.inventory.get_product(self.product.id).quantity, 10)
        received = self.business.receive_purchase(purchase["id"])
        self.assertEqual(received["status"], "RECEIVED")
        self.assertEqual(self.inventory.get_product(self.product.id).quantity, 15)
        self.assertEqual(self.business.financial_summary()["received_purchase_value"], "20.00")

    def test_customer_supplier_category_and_warehouse_records(self):
        self.assertEqual(self.business.create_customer(name="Customer") ["name"], "Customer")
        self.assertEqual(self.business.create_category(name="Food")["name"], "Food")
        self.assertEqual(self.business.create_warehouse(name="Main", location="Lagos")["location"], "Lagos")

    def test_reorder_recommendations(self):
        self.inventory.adjust_stock(self.product.id, -9, "Test usage")
        recommendations = self.business.reorder_recommendations()
        self.assertEqual(recommendations[0]["id"], self.product.id)
        self.assertEqual(recommendations[0]["suggested_order_quantity"], 3)

    def test_user_password_hash_and_authentication(self):
        user = self.business.create_user("manager", "correct-horse-battery", "MANAGER")
        self.assertEqual(user["role"], "MANAGER")
        self.assertIsNotNone(self.business.authenticate("manager", "correct-horse-battery"))
        self.assertIsNone(self.business.authenticate("manager", "wrong-password"))

    def test_short_password_rejected(self):
        with self.assertRaises(ValidationError):
            self.business.create_user("short", "tiny", "STAFF")


if __name__ == "__main__":
    unittest.main()
