"""Transactional business workflows for Crevatec Smart Inventory Phase 5.

Money is stored as integer cents. Draft orders do not affect stock. Completing a
sale deducts stock; receiving a purchase adds stock. Revenue and gross profit
are calculated only from completed sales and their recorded cost snapshots.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from crevatec_inventory.services.inventory_service import (
    InsufficientStockError, ProductNotFoundError, ValidationError,
)

BUSINESS_SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
 description TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS warehouses (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
 location TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suppliers (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sales (
 id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER,
 status TEXT NOT NULL CHECK(status IN ('DRAFT','COMPLETED')) DEFAULT 'DRAFT',
 subtotal_cents INTEGER NOT NULL DEFAULT 0, discount_cents INTEGER NOT NULL DEFAULT 0,
 total_cents INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, completed_at TEXT,
 FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS sale_items (
 id INTEGER PRIMARY KEY AUTOINCREMENT, sale_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
 sku_snapshot TEXT NOT NULL, product_name_snapshot TEXT NOT NULL,
 quantity INTEGER NOT NULL CHECK(quantity > 0), unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents >= 0),
 unit_cost_cents INTEGER NOT NULL CHECK(unit_cost_cents >= 0), line_total_cents INTEGER NOT NULL,
 FOREIGN KEY(sale_id) REFERENCES sales(id) ON DELETE CASCADE,
 FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS purchases (
 id INTEGER PRIMARY KEY AUTOINCREMENT, supplier_id INTEGER,
 status TEXT NOT NULL CHECK(status IN ('DRAFT','RECEIVED')) DEFAULT 'DRAFT',
 total_cents INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, received_at TEXT,
 FOREIGN KEY(supplier_id) REFERENCES suppliers(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS purchase_items (
 id INTEGER PRIMARY KEY AUTOINCREMENT, purchase_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
 sku_snapshot TEXT NOT NULL, product_name_snapshot TEXT NOT NULL,
 quantity INTEGER NOT NULL CHECK(quantity > 0), unit_cost_cents INTEGER NOT NULL CHECK(unit_cost_cents >= 0),
 line_total_cents INTEGER NOT NULL,
 FOREIGN KEY(purchase_id) REFERENCES purchases(id) ON DELETE CASCADE,
 FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS app_users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('ADMIN','MANAGER','STAFF')),
 active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sales_status_date ON sales(status, completed_at);
CREATE INDEX IF NOT EXISTS idx_purchases_status_date ON purchases(status, received_at);
CREATE TABLE IF NOT EXISTS auth_sessions (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
 token_hash TEXT NOT NULL UNIQUE, expires_at TEXT NOT NULL, created_at TEXT NOT NULL,
 FOREIGN KEY(user_id) REFERENCES app_users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_auth_sessions_token ON auth_sessions(token_hash);

"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _cents(value, field="Amount") -> int:
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(f"{field} must be a valid monetary amount.")
    if not amount.is_finite() or amount < 0:
        raise ValidationError(f"{field} must be non-negative.")
    return int(amount * 100)


def _money(cents: int) -> str:
    return str((Decimal(cents) / 100).quantize(Decimal("0.01")))


class BusinessService:
    def __init__(self, connection: sqlite3.Connection):
        self.db = connection
        self.db.executescript(BUSINESS_SCHEMA)
        columns = {row["name"] for row in self.db.execute("PRAGMA table_info(products)")}
        if "category_id" not in columns:
            self.db.execute("ALTER TABLE products ADD COLUMN category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL")
        if "warehouse_id" not in columns:
            self.db.execute("ALTER TABLE products ADD COLUMN warehouse_id INTEGER REFERENCES warehouses(id) ON DELETE SET NULL")
        self.db.commit()

    def _record(self, table: str, name: str, fields: dict):
        allowed = {
            "categories": ("name", "description"), "warehouses": ("name", "location"),
            "suppliers": ("name", "email", "phone", "address"),
            "customers": ("name", "email", "phone", "address"),
        }
        if table not in allowed:
            raise ValidationError("Unsupported record type.")
        clean = {k: str(fields.get(k, "") or "").strip() for k in allowed[table]}
        if not clean["name"]:
            raise ValidationError("Name is required.")
        cols = list(clean)
        try:
            with self.db:
                cur = self.db.execute(
                    f"INSERT INTO {table} ({','.join(cols)}, created_at) VALUES ({','.join('?' for _ in cols)}, ?)",
                    [clean[c] for c in cols] + [_now()],
                )
            return dict(self.db.execute(f"SELECT * FROM {table} WHERE id=?", (cur.lastrowid,)).fetchone())
        except sqlite3.IntegrityError as exc:
            raise ValidationError(f"A {name} with that name already exists.") from exc

    def create_category(self, **fields): return self._record("categories", "category", fields)
    def create_warehouse(self, **fields): return self._record("warehouses", "warehouse", fields)
    def create_supplier(self, **fields): return self._record("suppliers", "supplier", fields)
    def create_customer(self, **fields): return self._record("customers", "customer", fields)

    def list_records(self, table: str):
        if table not in {"categories", "warehouses", "suppliers", "customers"}:
            raise ValidationError("Unsupported record type.")
        return [dict(r) for r in self.db.execute(f"SELECT * FROM {table} ORDER BY name COLLATE NOCASE")]


    def classify_product(self, product_id: int, category_id=None, warehouse_id=None):
        self._product(product_id)
        if category_id is not None and not self.db.execute("SELECT 1 FROM categories WHERE id=?", (category_id,)).fetchone():
            raise ValidationError("Category was not found.")
        if warehouse_id is not None and not self.db.execute("SELECT 1 FROM warehouses WHERE id=?", (warehouse_id,)).fetchone():
            raise ValidationError("Warehouse was not found.")
        with self.db:
            self.db.execute("UPDATE products SET category_id=?, warehouse_id=? WHERE id=?", (category_id, warehouse_id, product_id))
        return dict(self.db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone())

    def _product(self, product_id):
        row = self.db.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise ProductNotFoundError(f"Product ID {product_id} was not found.")
        return row

    def create_sale(self, items: list[dict], customer_id=None, discount=0):
        if not items:
            raise ValidationError("A sale must contain at least one item.")
        discount_cents = _cents(discount, "Discount")
        prepared, subtotal = [], 0
        for item in items:
            qty = item.get("quantity")
            if isinstance(qty, bool) or not isinstance(qty, int) or qty <= 0:
                raise ValidationError("Sale quantities must be positive whole numbers.")
            product = self._product(int(item["product_id"]))
            price = _cents(item.get("unit_price", Decimal(product["selling_price_cents"]) / 100), "Unit price")
            line = qty * price
            subtotal += line
            prepared.append((product, qty, price, line))
        if discount_cents > subtotal:
            raise ValidationError("Discount cannot exceed the sale subtotal.")
        if customer_id is not None and not self.db.execute("SELECT 1 FROM customers WHERE id=?", (customer_id,)).fetchone():
            raise ValidationError("Customer was not found.")
        timestamp = _now()
        with self.db:
            cur = self.db.execute("INSERT INTO sales(customer_id,subtotal_cents,discount_cents,total_cents,created_at) VALUES(?,?,?,?,?)",
                                  (customer_id, subtotal, discount_cents, subtotal-discount_cents, timestamp))
            sale_id = cur.lastrowid
            for p, qty, price, line in prepared:
                self.db.execute("INSERT INTO sale_items(sale_id,product_id,sku_snapshot,product_name_snapshot,quantity,unit_price_cents,unit_cost_cents,line_total_cents) VALUES(?,?,?,?,?,?,?,?)",
                    (sale_id,p["id"],p["sku"],p["name"],qty,price,p["unit_cost_cents"],line))
        return self.get_sale(sale_id)

    def get_sale(self, sale_id: int):
        sale = self.db.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
        if not sale: raise ValidationError("Sale was not found.")
        result = dict(sale)
        result.update({k: _money(result[k]) for k in ("subtotal_cents", "discount_cents", "total_cents")})
        result["items"] = []
        for r in self.db.execute("SELECT * FROM sale_items WHERE sale_id=?", (sale_id,)):
            item = dict(r)
            for k in ("unit_price_cents", "unit_cost_cents", "line_total_cents"): item[k.removesuffix("_cents")] = _money(item.pop(k))
            result["items"].append(item)
        return result

    def complete_sale(self, sale_id: int):
        sale = self.db.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
        if not sale: raise ValidationError("Sale was not found.")
        if sale["status"] != "DRAFT": raise ValidationError("Only draft sales can be completed.")
        items = self.db.execute("SELECT * FROM sale_items WHERE sale_id=?", (sale_id,)).fetchall()
        timestamp = _now()
        with self.db:
            needed = {}
            for item in items:
                needed[item["product_id"]] = needed.get(item["product_id"], 0) + item["quantity"]
            for product_id, quantity in needed.items():
                product = self._product(product_id)
                if product["quantity"] < quantity:
                    raise InsufficientStockError(f"Insufficient stock for {product['name']}: {product['quantity']} available, {quantity} required.")
            for item in items:
                product = self._product(item["product_id"])
                after = product["quantity"] - item["quantity"]
                self.db.execute("UPDATE products SET quantity=?,updated_at=? WHERE id=?", (after,timestamp,product["id"]))
                self.db.execute("INSERT INTO stock_movements(product_id,movement_type,quantity_change,quantity_after,reason,created_at) VALUES(?,?,?,?,?,?)",
                    (product["id"],"OUT",-item["quantity"],after,f"Sale #{sale_id}",timestamp))
            self.db.execute("UPDATE sales SET status='COMPLETED',completed_at=? WHERE id=?", (timestamp,sale_id))
        return self.get_sale(sale_id)

    def create_purchase(self, items: list[dict], supplier_id=None):
        if not items: raise ValidationError("A purchase must contain at least one item.")
        if supplier_id is not None and not self.db.execute("SELECT 1 FROM suppliers WHERE id=?", (supplier_id,)).fetchone():
            raise ValidationError("Supplier was not found.")
        prepared=[]; total=0
        for item in items:
            qty=item.get("quantity")
            if isinstance(qty,bool) or not isinstance(qty,int) or qty<=0: raise ValidationError("Purchase quantities must be positive whole numbers.")
            p=self._product(int(item["product_id"]))
            cost=_cents(item.get("unit_cost",Decimal(p["unit_cost_cents"])/100),"Unit cost")
            line=qty*cost; total+=line; prepared.append((p,qty,cost,line))
        with self.db:
            cur=self.db.execute("INSERT INTO purchases(supplier_id,total_cents,created_at) VALUES(?,?,?)",(supplier_id,total,_now()))
            purchase_id=cur.lastrowid
            for p,qty,cost,line in prepared:
                self.db.execute("INSERT INTO purchase_items(purchase_id,product_id,sku_snapshot,product_name_snapshot,quantity,unit_cost_cents,line_total_cents) VALUES(?,?,?,?,?,?,?)",
                    (purchase_id,p["id"],p["sku"],p["name"],qty,cost,line))
        return self.get_purchase(purchase_id)

    def get_purchase(self, purchase_id):
        p=self.db.execute("SELECT * FROM purchases WHERE id=?",(purchase_id,)).fetchone()
        if not p: raise ValidationError("Purchase was not found.")
        result=dict(p); result["total"]=_money(result.pop("total_cents")); result["items"]=[]
        for r in self.db.execute("SELECT * FROM purchase_items WHERE purchase_id=?",(purchase_id,)):
            item=dict(r)
            for k in ("unit_cost_cents","line_total_cents"): item[k.removesuffix("_cents")]=_money(item.pop(k))
            result["items"].append(item)
        return result

    def receive_purchase(self, purchase_id):
        purchase=self.db.execute("SELECT * FROM purchases WHERE id=?",(purchase_id,)).fetchone()
        if not purchase: raise ValidationError("Purchase was not found.")
        if purchase["status"]!="DRAFT": raise ValidationError("Only draft purchases can be received.")
        items=self.db.execute("SELECT * FROM purchase_items WHERE purchase_id=?",(purchase_id,)).fetchall(); timestamp=_now()
        with self.db:
            for item in items:
                p=self._product(item["product_id"]); after=p["quantity"]+item["quantity"]
                average=(p["quantity"]*p["unit_cost_cents"]+item["quantity"]*item["unit_cost_cents"]+after//2)//after
                self.db.execute("UPDATE products SET quantity=?,unit_cost_cents=?,updated_at=? WHERE id=?",(after,average,timestamp,p["id"]))
                self.db.execute("INSERT INTO stock_movements(product_id,movement_type,quantity_change,quantity_after,reason,created_at) VALUES(?,?,?,?,?,?)",
                    (p["id"],"IN",item["quantity"],after,f"Purchase #{purchase_id}",timestamp))
            self.db.execute("UPDATE purchases SET status='RECEIVED',received_at=? WHERE id=?",(timestamp,purchase_id))
        return self.get_purchase(purchase_id)

    def list_sales(self): return [self.get_sale(r[0]) for r in self.db.execute("SELECT id FROM sales ORDER BY id DESC")]
    def list_purchases(self): return [self.get_purchase(r[0]) for r in self.db.execute("SELECT id FROM purchases ORDER BY id DESC")]

    def financial_summary(self):
        row=self.db.execute("SELECT COALESCE(SUM(total_cents),0) revenue, COALESCE(SUM(discount_cents),0) discounts FROM sales WHERE status='COMPLETED'").fetchone()
        cost=self.db.execute("SELECT COALESCE(SUM(quantity*unit_cost_cents),0) FROM sale_items WHERE sale_id IN (SELECT id FROM sales WHERE status='COMPLETED')").fetchone()[0]
        purchases=self.db.execute("SELECT COALESCE(SUM(total_cents),0) FROM purchases WHERE status='RECEIVED'").fetchone()[0]
        return {"completed_sales_revenue":_money(row["revenue"]),"discounts":_money(row["discounts"]),"cost_of_goods_sold":_money(cost),"gross_profit":_money(row["revenue"]-cost),"received_purchase_value":_money(purchases)}

    def reorder_recommendations(self):
        return [dict(r) for r in self.db.execute("SELECT id,sku,name,quantity,reorder_level,MAX(reorder_level*2-quantity,1) AS suggested_order_quantity FROM products WHERE quantity<=reorder_level ORDER BY quantity ASC,name")]

    def sales_csv(self) -> str:
        output=io.StringIO(); writer=csv.writer(output)
        writer.writerow(["Sale ID","Status","Created At","Completed At","Subtotal","Discount","Total","Customer ID"])
        for s in self.list_sales(): writer.writerow([s["id"],s["status"],s["created_at"],s["completed_at"],s["subtotal_cents"],s["discount_cents"],s["total_cents"],s["customer_id"]])
        return output.getvalue()

    @staticmethod
    def _password_hash(password: str) -> str:
        if len(password)<12: raise ValidationError("Passwords must contain at least 12 characters.")
        salt=secrets.token_bytes(16); digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,310000)
        return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"

    def user_count(self) -> int:
        return int(self.db.execute("SELECT COUNT(*) FROM app_users").fetchone()[0])

    def create_initial_admin(self, username: str, password: str):
        """Atomically create the sole first-run administrator under a write lock."""
        username = str(username).strip()
        if not username:
            raise ValidationError("Username is required.")
        encoded = self._password_hash(password)
        try:
            self.db.execute("BEGIN IMMEDIATE")
            if self.user_count() != 0:
                self.db.rollback()
                raise ValidationError("Initial administrator setup has already been completed.")
            cur = self.db.execute(
                "INSERT INTO app_users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                (username, encoded, "ADMIN", _now()),
            )
            self.db.commit()
            return {"id": cur.lastrowid, "username": username, "role": "ADMIN", "active": True}
        except sqlite3.IntegrityError as exc:
            self.db.rollback()
            raise ValidationError("Username already exists or administrator setup is already complete.") from exc
        except Exception:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def create_user(self, username: str, password: str, role: str="STAFF"):
        username=str(username).strip(); role=str(role).upper()
        if not username: raise ValidationError("Username is required.")
        if role not in {"ADMIN","MANAGER","STAFF"}: raise ValidationError("Role must be ADMIN, MANAGER or STAFF.")
        encoded=self._password_hash(password)
        try:
            with self.db:
                cur=self.db.execute("INSERT INTO app_users(username,password_hash,role,created_at) VALUES(?,?,?,?)",(username,encoded,role,_now()))
            return {"id":cur.lastrowid,"username":username,"role":role,"active":True}
        except sqlite3.IntegrityError as exc: raise ValidationError("Username already exists.") from exc

    def authenticate(self, username: str, password: str):
        user=self.db.execute("SELECT * FROM app_users WHERE username=? COLLATE NOCASE AND active=1",(username,)).fetchone()
        if not user: return None
        try:
            _,iterations,salt_hex,digest_hex=user["password_hash"].split("$")
            candidate=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt_hex),int(iterations)).hex()
            if hmac.compare_digest(candidate,digest_hex): return {"id":user["id"],"username":user["username"],"role":user["role"]}
        except (ValueError,TypeError): pass
        return None
