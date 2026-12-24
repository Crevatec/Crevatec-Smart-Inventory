"""Database operations for products and stock movements."""
import sqlite3
from datetime import datetime
from decimal import Decimal
from typing import Optional

from crevatec_inventory.models import Product, StockMovement


def money_to_cents(amount: Decimal) -> int:
    return int((amount * 100).quantize(Decimal("1")))


def cents_to_money(cents: int) -> Decimal:
    return (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"))


class ProductRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    @staticmethod
    def _to_product(row: sqlite3.Row) -> Product:
        return Product(
            id=row["id"], sku=row["sku"], name=row["name"],
            description=row["description"], quantity=row["quantity"],
            unit_cost=cents_to_money(row["unit_cost_cents"]),
            selling_price=cents_to_money(row["selling_price_cents"]),
            reorder_level=row["reorder_level"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            category_id=row["category_id"] if "category_id" in row.keys() else None,
            warehouse_id=row["warehouse_id"] if "warehouse_id" in row.keys() else None,
        )

    def create(self, *, sku: str, name: str, description: str, quantity: int,
               unit_cost: Decimal, selling_price: Decimal, reorder_level: int,
               timestamp: str) -> Product:
        cursor = self.connection.execute(
            """INSERT INTO products
            (sku, name, description, quantity, unit_cost_cents,
             selling_price_cents, reorder_level, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (sku, name, description, quantity, money_to_cents(unit_cost),
             money_to_cents(selling_price), reorder_level, timestamp, timestamp)
        )
        return self.get_by_id(cursor.lastrowid)

    def get_by_id(self, product_id: int) -> Optional[Product]:
        row = self.connection.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
        return self._to_product(row) if row else None

    def get_by_sku(self, sku: str) -> Optional[Product]:
        row = self.connection.execute(
            "SELECT * FROM products WHERE sku = ? COLLATE NOCASE", (sku,)
        ).fetchone()
        return self._to_product(row) if row else None

    def list_all(self) -> list[Product]:
        rows = self.connection.execute(
            "SELECT * FROM products ORDER BY name COLLATE NOCASE, id"
        ).fetchall()
        return [self._to_product(row) for row in rows]

    def search(self, term: str) -> list[Product]:
        pattern = f"%{term}%"
        rows = self.connection.execute(
            """SELECT * FROM products
            WHERE name LIKE ? OR sku LIKE ?
            ORDER BY name COLLATE NOCASE""", (pattern, pattern)
        ).fetchall()
        return [self._to_product(row) for row in rows]

    def update_quantity(self, product_id: int, quantity: int,
                        timestamp: str) -> Product:
        self.connection.execute(
            "UPDATE products SET quantity = ?, updated_at = ? WHERE id = ?",
            (quantity, timestamp, product_id)
        )
        return self.get_by_id(product_id)

    def update_details(self, product_id: int, *, sku: str, name: str,
                       description: str, unit_cost: Decimal,
                       selling_price: Decimal, reorder_level: int,
                       timestamp: str) -> Product:
        self.connection.execute(
            """UPDATE products SET sku = ?, name = ?, description = ?,
            unit_cost_cents = ?, selling_price_cents = ?, reorder_level = ?,
            updated_at = ? WHERE id = ?""",
            (sku, name, description, money_to_cents(unit_cost),
             money_to_cents(selling_price), reorder_level, timestamp, product_id)
        )
        return self.get_by_id(product_id)

    def delete(self, product_id: int) -> None:
        self.connection.execute("DELETE FROM products WHERE id = ?", (product_id,))

    def movement_count(self, product_id: int) -> int:
        row = self.connection.execute(
            "SELECT COUNT(*) AS total FROM stock_movements WHERE product_id = ?",
            (product_id,)
        ).fetchone()
        return int(row["total"])

    def add_movement(self, product_id: int, movement_type: str,
                     quantity_change: int, quantity_after: int,
                     reason: str, timestamp: str) -> StockMovement:
        cursor = self.connection.execute(
            """INSERT INTO stock_movements
            (product_id, movement_type, quantity_change, quantity_after,
             reason, created_at) VALUES (?, ?, ?, ?, ?, ?)""",
            (product_id, movement_type, quantity_change, quantity_after,
             reason, timestamp)
        )
        row = self.connection.execute(
            "SELECT * FROM stock_movements WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return self._to_movement(row)

    @staticmethod
    def _to_movement(row: sqlite3.Row) -> StockMovement:
        return StockMovement(
            id=row["id"], product_id=row["product_id"],
            movement_type=row["movement_type"],
            quantity_change=row["quantity_change"],
            quantity_after=row["quantity_after"], reason=row["reason"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def movement_history(self, product_id: int) -> list[StockMovement]:
        rows = self.connection.execute(
            """SELECT * FROM stock_movements WHERE product_id = ?
            ORDER BY id DESC""", (product_id,)
        ).fetchall()
        return [self._to_movement(row) for row in rows]
