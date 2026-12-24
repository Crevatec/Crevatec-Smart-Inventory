import tempfile
import unittest
from pathlib import Path
from threading import Thread

from crevatec_inventory.database.connection import connect
from crevatec_inventory.services.business_service import BusinessService
from crevatec_inventory.services.inventory_service import InsufficientStockError, InventoryService


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.db = connect(Path(self.folder.name) / "t.db")
        self.inventory = InventoryService(self.db)
        self.business = BusinessService(self.db)
        self.product = self.inventory.add_product(sku="A", name="Helmet", quantity=5, unit_cost="100", selling_price="150")

    def tearDown(self):
        self.db.close()
        self.folder.cleanup()

    def test_connection_usable_from_another_thread(self):
        errors = []

        def query():
            try:
                self.db.execute("SELECT 1").fetchone()
            except Exception as exc:
                errors.append(exc)

        thread = Thread(target=query)
        thread.start()
        thread.join()
        self.assertEqual(errors, [])

    def test_repeated_sale_lines_cannot_oversell(self):
        line = {"product_id": self.product.id, "quantity": 3}
        sale = self.business.create_sale([line, dict(line)])
        with self.assertRaises(InsufficientStockError):
            self.business.complete_sale(sale["id"])
        self.assertEqual(self.inventory.get_product(self.product.id).quantity, 5)

    def test_purchase_uses_weighted_average_cost(self):
        purchase = self.business.create_purchase([{"product_id": self.product.id, "quantity": 5, "unit_cost": "200"}])
        self.business.receive_purchase(purchase["id"])
        self.assertEqual(str(self.inventory.get_product(self.product.id).unit_cost), "150.00")


if __name__ == "__main__":
    unittest.main()
