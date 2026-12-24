"""Inventory domain models."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    id: int
    sku: str
    name: str
    description: str
    quantity: int
    unit_cost: Decimal
    selling_price: Decimal
    reorder_level: int
    created_at: datetime
    updated_at: datetime
    category_id: int | None = None
    warehouse_id: int | None = None

    @property
    def inventory_cost_value(self) -> Decimal:
        return self.unit_cost * self.quantity

    @property
    def potential_sales_value(self) -> Decimal:
        return self.selling_price * self.quantity

    @property
    def is_low_stock(self) -> bool:
        return self.quantity <= self.reorder_level


@dataclass(frozen=True)
class StockMovement:
    id: int
    product_id: int
    movement_type: str
    quantity_change: int
    quantity_after: int
    reason: str
    created_at: datetime
