import unittest
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from webapp.main import create_app
from crevatec_inventory.database.connection import connect
from crevatec_inventory.services.inventory_service import InventoryService
from crevatec_inventory.services.analytics_service import InventoryAnalytics


class InventoryAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.connection = connect(":memory:")
        self.service = InventoryService(self.connection)

    def tearDown(self):
        self.connection.close()

    def test_report_counts_inbound_and_outbound_but_not_opening_stock(self):
        product = self.service.add_product("ANA-1", "Analytics item", quantity=10)
        self.service.adjust_stock(product.id, 5, "Supplier delivery")
        self.service.adjust_stock(product.id, -3, "Damaged goods")
        report = InventoryAnalytics(self.connection).report(30)
        self.assertEqual(report["inbound_units"], 5)
        self.assertEqual(report["outbound_units"], 3)
        self.assertEqual(report["net_movement_units"], 2)
        self.assertEqual(report["movement_count"], 2)

    def test_top_outbound_products_ranked_by_units(self):
        a = self.service.add_product("ANA-A", "Alpha", quantity=20)
        b = self.service.add_product("ANA-B", "Beta", quantity=20)
        self.service.adjust_stock(a.id, -2, "Issue")
        self.service.adjust_stock(b.id, -5, "Issue")
        report = InventoryAnalytics(self.connection).report(7)
        self.assertEqual(report["top_outbound_products"][0]["name"], "Beta")

    def test_period_is_validated(self):
        with self.assertRaises(ValueError):
            InventoryAnalytics(self.connection).report(14)

    def test_daily_series_has_requested_number_of_days(self):
        report = InventoryAnalytics(self.connection).report(7)
        self.assertEqual(len(report["daily_activity"]), 7)

    def test_inactive_products_are_reported(self):
        self.service.add_product("ANA-I", "Inactive item", quantity=0)
        report = InventoryAnalytics(self.connection).report(30)
        self.assertEqual(report["inactive_products"][0]["name"], "Inactive item")


class AnalyticsApiTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(f"{self.temp.name}/analytics.db"))

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_analytics_endpoint(self):
        response = self.client.get("/api/analytics?days=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["daily_activity"]), 7)

    def test_invalid_period_returns_422(self):
        response = self.client.get("/api/analytics?days=14")
        self.assertEqual(response.status_code, 422)
