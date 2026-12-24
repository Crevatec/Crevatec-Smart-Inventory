"""Request validation schemas for the inventory API."""
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProductCreate(StrictModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)
    quantity: int = Field(default=0, ge=0)
    unit_cost: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    selling_price: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    reorder_level: int = Field(default=0, ge=0)
    category_id: int | None = Field(default=None, gt=0)
    warehouse_id: int | None = Field(default=None, gt=0)


class ProductUpdate(StrictModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    unit_cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    selling_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    reorder_level: int | None = Field(default=None, ge=0)
    category_id: int | None = Field(default=None, gt=0)
    warehouse_id: int | None = Field(default=None, gt=0)


class StockAdjustment(StrictModel):
    quantity_change: int
    reason: str = Field(min_length=1, max_length=300)

    @field_validator("quantity_change")
    @classmethod
    def quantity_must_be_nonzero(cls, value):
        if value == 0:
            raise ValueError("quantity_change must not be zero")
        return value


class ProductResponse(StrictModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    name: str
    description: str
    quantity: int
    unit_cost: str
    selling_price: str
    reorder_level: int
    inventory_cost_value: str
    potential_sales_value: str
    is_low_stock: bool
    created_at: str
    updated_at: str

class ContactCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=40)
    address: str = Field(default="", max_length=500)

class CategoryCreate(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)

class WarehouseCreate(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    location: str = Field(default="", max_length=250)

class OrderItem(StrictModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    unit_cost: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)

class SaleCreate(StrictModel):
    customer_id: int | None = Field(default=None, gt=0)
    discount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2)
    items: list[OrderItem] = Field(min_length=1)

class PurchaseCreate(StrictModel):
    supplier_id: int | None = Field(default=None, gt=0)
    items: list[OrderItem] = Field(min_length=1)

class UserCreate(StrictModel):
    username: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=12, max_length=256)
    role: str = Field(default="STAFF", pattern="^(ADMIN|MANAGER|STAFF)$")


class LoginRequest(StrictModel):
    username: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=1, max_length=256)
