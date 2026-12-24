"""Validated inventory business operations."""
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

from crevatec_inventory.database.schema import initialize_database
from crevatec_inventory.models import Product, StockMovement
from crevatec_inventory.repositories.product_repository import ProductRepository


class InventoryError(Exception):
    """Base exception for expected inventory errors."""


class ValidationError(InventoryError):
    """Raised when supplied product or stock data is invalid."""


class ProductNotFoundError(InventoryError):
    """Raised when a requested product does not exist."""


class InsufficientStockError(InventoryError):
    """Raised when a stock reduction exceeds available quantity."""


class DuplicateSKUError(InventoryError):
    """Raised when a SKU already exists."""


class ProductHasMovementsError(InventoryError):
    """Raised when a product with an audit trail is requested for deletion."""


def _money(value, field_name: str) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError(f"{field_name} must be a valid monetary amount.")
    if not amount.is_finite() or amount < 0:
        raise ValidationError(f"{field_name} must be a finite, non-negative amount.")
    return amount


def _non_negative_integer(value, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"{field_name} must be a non-negative whole number.")
    return value


class InventoryService:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        initialize_database(connection)
        self.repository = ProductRepository(connection)

    @staticmethod
    def _timestamp() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def add_product(self, sku: str, name: str, quantity: int = 0,
                    unit_cost=0, selling_price=0, reorder_level: int = 0,
                    description: str = "") -> Product:
        sku = str(sku).strip().upper()
        name = str(name).strip()
        description = str(description).strip()
        if not sku:
            raise ValidationError("SKU is required.")
        if not name:
            raise ValidationError("Product name is required.")
        quantity = _non_negative_integer(quantity, "Quantity")
        reorder_level = _non_negative_integer(reorder_level, "Reorder level")
        cost = _money(unit_cost, "Unit cost")
        price = _money(selling_price, "Selling price")
        if self.repository.get_by_sku(sku):
            raise DuplicateSKUError(f"SKU '{sku}' already exists.")

        timestamp = self._timestamp()
        try:
            with self.connection:
                product = self.repository.create(
                    sku=sku, name=name, description=description,
                    quantity=quantity, unit_cost=cost, selling_price=price,
                    reorder_level=reorder_level, timestamp=timestamp
                )
                if quantity > 0:
                    self.repository.add_movement(
                        product.id, "OPENING", quantity, quantity,
                        "Opening stock", timestamp
                    )
            return product
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise DuplicateSKUError(f"SKU '{sku}' already exists.") from exc
            raise

    def get_product(self, product_id: int) -> Product:
        product = self.repository.get_by_id(product_id)
        if product is None:
            raise ProductNotFoundError(f"Product ID {product_id} was not found.")
        return product

    def get_product_by_sku(self, sku: str) -> Optional[Product]:
        return self.repository.get_by_sku(str(sku).strip())

    def list_products(self) -> list[Product]:
        return self.repository.list_all()

    def search_products(self, term: str) -> list[Product]:
        term = str(term).strip()
        if not term:
            raise ValidationError("Enter a name or SKU to search.")
        return self.repository.search(term)

    def update_product(self, product_id: int, *, sku=None, name=None,
                       description=None, unit_cost=None, selling_price=None,
                       reorder_level=None) -> Product:
        current = self.get_product(product_id)
        new_sku = current.sku if sku is None else str(sku).strip().upper()
        new_name = current.name if name is None else str(name).strip()
        new_description = current.description if description is None else str(description).strip()
        if not new_sku:
            raise ValidationError("SKU is required.")
        if not new_name:
            raise ValidationError("Product name is required.")
        duplicate = self.repository.get_by_sku(new_sku)
        if duplicate and duplicate.id != product_id:
            raise DuplicateSKUError(f"SKU '{new_sku}' already exists.")
        cost = current.unit_cost if unit_cost is None else _money(unit_cost, "Unit cost")
        price = current.selling_price if selling_price is None else _money(selling_price, "Selling price")
        reorder = current.reorder_level if reorder_level is None else _non_negative_integer(reorder_level, "Reorder level")
        try:
            with self.connection:
                return self.repository.update_details(
                    product_id, sku=new_sku, name=new_name,
                    description=new_description, unit_cost=cost,
                    selling_price=price, reorder_level=reorder,
                    timestamp=self._timestamp()
                )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper():
                raise DuplicateSKUError(f"SKU '{new_sku}' already exists.") from exc
            raise

    def delete_product(self, product_id: int) -> None:
        self.get_product(product_id)
        if self.repository.movement_count(product_id):
            raise ProductHasMovementsError(
                "This product has stock movement history and cannot be deleted."
            )
        with self.connection:
            self.repository.delete(product_id)

    def adjust_stock(self, product_id: int, quantity_change: int,
                     reason: str) -> tuple[Product, StockMovement]:
        if isinstance(quantity_change, bool) or not isinstance(quantity_change, int):
            raise ValidationError("Stock change must be a whole number.")
        if quantity_change == 0:
            raise ValidationError("Stock change cannot be zero.")
        reason = str(reason).strip()
        if not reason:
            raise ValidationError("A reason is required for every stock movement.")

        timestamp = self._timestamp()
        with self.connection:
            product = self.repository.get_by_id(product_id)
            if product is None:
                raise ProductNotFoundError(f"Product ID {product_id} was not found.")
            new_quantity = product.quantity + quantity_change
            if new_quantity < 0:
                raise InsufficientStockError(
                    f"Cannot remove {-quantity_change} units; only {product.quantity} are available."
                )
            movement_type = "IN" if quantity_change > 0 else "OUT"
            updated = self.repository.update_quantity(product_id, new_quantity, timestamp)
            movement = self.repository.add_movement(
                product_id, movement_type, quantity_change,
                new_quantity, reason, timestamp
            )
        return updated, movement

    def movement_history(self, product_id: int) -> list[StockMovement]:
        self.get_product(product_id)
        return self.repository.movement_history(product_id)

    def low_stock_products(self) -> list[Product]:
        return [p for p in self.list_products() if p.is_low_stock]

    def inventory_cost_value(self) -> Decimal:
        return sum((p.inventory_cost_value for p in self.list_products()), start=Decimal("0.00")).quantize(Decimal("0.01"))

    def potential_sales_value(self) -> Decimal:
        return sum((p.potential_sales_value for p in self.list_products()), start=Decimal("0.00")).quantize(Decimal("0.01"))
