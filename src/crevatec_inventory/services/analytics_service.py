"""Inventory activity analytics built from recorded stock movements.

Stock-out activity is an operational proxy, not verified sales revenue.
"""
from datetime import datetime, timedelta, timezone
import sqlite3


class InventoryAnalytics:
    ALLOWED_PERIODS = {7, 30, 90, 365}

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def report(self, days: int = 30) -> dict:
        if days not in self.ALLOWED_PERIODS:
            raise ValueError("Period must be one of: 7, 30, 90, or 365 days.")

        now = datetime.now(timezone.utc)
        start = (now - timedelta(days=days - 1)).date().isoformat()
        end = now.date().isoformat()

        totals = self.connection.execute(
            """SELECT
                COALESCE(SUM(CASE WHEN movement_type = 'IN' THEN quantity_change ELSE 0 END), 0) AS inbound_units,
                COALESCE(SUM(CASE WHEN movement_type = 'OUT' THEN -quantity_change ELSE 0 END), 0) AS outbound_units,
                COUNT(*) AS movement_count
            FROM stock_movements
            WHERE substr(created_at, 1, 10) BETWEEN ? AND ?
              AND movement_type IN ('IN', 'OUT')""", (start, end)
        ).fetchone()

        daily_rows = self.connection.execute(
            """SELECT substr(created_at, 1, 10) AS day,
                COALESCE(SUM(CASE WHEN movement_type = 'IN' THEN quantity_change ELSE 0 END), 0) AS inbound_units,
                COALESCE(SUM(CASE WHEN movement_type = 'OUT' THEN -quantity_change ELSE 0 END), 0) AS outbound_units
            FROM stock_movements
            WHERE substr(created_at, 1, 10) BETWEEN ? AND ?
              AND movement_type IN ('IN', 'OUT')
            GROUP BY substr(created_at, 1, 10) ORDER BY day""", (start, end)
        ).fetchall()
        daily = {row['day']: {"inbound_units": int(row['inbound_units']), "outbound_units": int(row['outbound_units'])} for row in daily_rows}
        trend = []
        for offset in range(days):
            day = (now.date() - timedelta(days=days - 1 - offset)).isoformat()
            values = daily.get(day, {"inbound_units": 0, "outbound_units": 0})
            trend.append({"date": day, **values})

        top_rows = self.connection.execute(
            """SELECT p.id AS product_id, p.sku, p.name,
                SUM(-m.quantity_change) AS outbound_units, COUNT(m.id) AS outbound_movements
            FROM stock_movements m JOIN products p ON p.id = m.product_id
            WHERE m.movement_type = 'OUT'
              AND substr(m.created_at, 1, 10) BETWEEN ? AND ?
            GROUP BY p.id, p.sku, p.name
            ORDER BY outbound_units DESC, p.name COLLATE NOCASE LIMIT 5""", (start, end)
        ).fetchall()

        low_stock = self.connection.execute(
            """SELECT id, sku, name, quantity, reorder_level
            FROM products WHERE quantity <= reorder_level
            ORDER BY quantity ASC, name COLLATE NOCASE LIMIT 10"""
        ).fetchall()

        inactive = self.connection.execute(
            """SELECT p.id, p.sku, p.name, p.quantity, MAX(m.created_at) AS last_movement
            FROM products p LEFT JOIN stock_movements m ON m.product_id = p.id
            GROUP BY p.id, p.sku, p.name, p.quantity
            HAVING last_movement IS NULL OR substr(last_movement, 1, 10) < ?
            ORDER BY last_movement ASC LIMIT 10""",
            ((now - timedelta(days=30)).date().isoformat(),)
        ).fetchall()

        return {
            "period_days": days, "period_start": start, "period_end": end,
            "inbound_units": int(totals['inbound_units']),
            "outbound_units": int(totals['outbound_units']),
            "net_movement_units": int(totals['inbound_units']) - int(totals['outbound_units']),
            "movement_count": int(totals['movement_count']),
            "daily_activity": trend,
            "top_outbound_products": [dict(row) for row in top_rows],
            "low_stock_products": [dict(row) for row in low_stock],
            "inactive_products": [dict(row) for row in inactive],
            "definitions": {
                "outbound_units": "Units removed through recorded OUT stock movements; this is not confirmed sales volume.",
                "inbound_units": "Units added through recorded IN stock movements; opening stock is excluded.",
                "inactive_products": "Products with no stock movement in the last 30 days, or no recorded movement.",
            },
        }
