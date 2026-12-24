"""HTTP-level tests for the Phase 3 FastAPI application."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from webapp.main import create_app


class InventoryApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database = Path(self.temp_dir.name) / "api-tests.db"
        self.client = TestClient(create_app(database))

    def tearDown(self):
        self.client.close()
        self.temp_dir.cleanup()

    def create_product(self, quantity=8):
        response = self.client.post("/api/products", json={
            "sku": "API-001", "name": "Test product", "quantity": quantity,
            "unit_cost": "10.00", "selling_price": "15.00", "reorder_level": 2,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_create_and_list_products(self):
        product = self.create_product()
        response = self.client.get("/api/products")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["id"], product["id"])

    def test_stock_adjustment_updates_quantity_and_history(self):
        product = self.create_product()
        pid = product["id"]
        response = self.client.post(f"/api/products/{pid}/stock", json={
            "quantity_change": -3, "reason": "Damaged goods",
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["product"]["quantity"], 5)
        self.assertEqual(len(self.client.get(f"/api/products/{pid}/movements").json()), 2)

    def test_insufficient_stock_returns_conflict(self):
        product = self.create_product(quantity=2)
        response = self.client.post(f"/api/products/{product['id']}/stock", json={
            "quantity_change": -5, "reason": "Test",
        })
        self.assertEqual(response.status_code, 409)

    def test_update_does_not_change_quantity(self):
        product = self.create_product()
        response = self.client.put(f"/api/products/{product['id']}", json={"name": "Updated"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Updated")
        self.assertEqual(response.json()["quantity"], 8)

    def test_delete_is_blocked_when_movement_history_exists(self):
        product = self.create_product()
        response = self.client.delete(f"/api/products/{product['id']}")
        self.assertEqual(response.status_code, 409)

    def test_phase5_sales_purchase_and_financial_endpoints(self):
        product = self.create_product(quantity=10)
        sale = self.client.post("/api/sales", json={"items": [{"product_id": product["id"], "quantity": 2}]})
        self.assertEqual(sale.status_code, 201, sale.text)
        self.assertEqual(sale.json()["status"], "DRAFT")
        complete = self.client.post(f"/api/sales/{sale.json()['id']}/complete")
        self.assertEqual(complete.status_code, 200, complete.text)
        self.assertEqual(self.client.get("/api/products").json()[0]["quantity"], 8)
        summary = self.client.get("/api/financial-summary").json()
        self.assertEqual(summary["completed_sales_revenue"], "30.00")
        supplier = self.client.post("/api/suppliers", json={"name": "Supplier One"})
        purchase = self.client.post("/api/purchases", json={"supplier_id": supplier.json()["id"], "items": [{"product_id": product["id"], "quantity": 3, "unit_cost": "8.00"}]})
        self.assertEqual(purchase.status_code, 201, purchase.text)
        received = self.client.post(f"/api/purchases/{purchase.json()['id']}/receive")
        self.assertEqual(received.status_code, 200, received.text)
        self.assertEqual(self.client.get("/api/products").json()[0]["quantity"], 11)

    def test_category_and_warehouse_can_be_assigned_to_product(self):
        category = self.client.post("/api/categories", json={"name": "Electronics"}).json()
        warehouse = self.client.post("/api/warehouses", json={"name": "Main", "location": "Lagos"}).json()
        product = self.client.post("/api/products", json={"sku": "CAT-1", "name": "Categorised", "category_id": category["id"], "warehouse_id": warehouse["id"]})
        self.assertEqual(product.status_code, 201, product.text)
        self.assertEqual(product.json()["category_id"], category["id"])
        self.assertEqual(product.json()["warehouse_id"], warehouse["id"])

    def test_initial_admin_bootstrap_is_one_time(self):
        first = self.client.post("/api/users", json={"username": "owner", "password": "long-secure-password", "role": "STAFF"})
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(first.json()["role"], "ADMIN")
        second = self.client.post("/api/users", json={"username": "another", "password": "long-secure-password", "role": "STAFF"})
        self.assertEqual(second.status_code, 403)

    def test_sales_report_exports(self):
        csv_response = self.client.get("/api/reports/sales.csv")
        xlsx_response = self.client.get("/api/reports/sales.xlsx")
        pdf_response = self.client.get("/api/reports/sales.pdf")
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("text/csv", csv_response.headers["content-type"])
        self.assertEqual(xlsx_response.status_code, 200)
        self.assertEqual(pdf_response.status_code, 200)
        self.assertTrue(xlsx_response.content.startswith(b"PK"))
        self.assertTrue(pdf_response.content.startswith(b"%PDF"))

    def test_dashboard_summary(self):
        self.create_product(quantity=2)
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_products"], 1)
        self.assertEqual(response.json()["low_stock_count"], 1)


if __name__ == "__main__":
    unittest.main()
