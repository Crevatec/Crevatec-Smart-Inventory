"""HTTP routes for the inventory dashboard and API."""
from decimal import Decimal
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse

from crevatec_inventory.database.connection import connect
from crevatec_inventory.services.inventory_service import (
    DuplicateSKUError, InsufficientStockError, InventoryError,
    InventoryService, ProductHasMovementsError, ProductNotFoundError,
    ValidationError,
)
from webapp.schemas import (ProductCreate, ProductUpdate, StockAdjustment, ContactCreate, CategoryCreate, WarehouseCreate, SaleCreate, PurchaseCreate, UserCreate, LoginRequest)
from crevatec_inventory.services.business_service import BusinessService
from crevatec_inventory.services.analytics_service import InventoryAnalytics
from webapp.security import issue_token, token_hash
from datetime import datetime, timezone

router = APIRouter()


def get_business(request: Request):
    connection = connect(request.app.state.database_path)
    try:
        InventoryService(connection)  # Ensure the core products and movements schema exists first.
        yield BusinessService(connection)
    finally:
        connection.close()


def get_service(request: Request):
    connection = connect(request.app.state.database_path)
    try:
        yield InventoryService(connection)
    finally:
        connection.close()


def product_data(product):
    return {
        "id": product.id, "sku": product.sku, "name": product.name,
        "description": product.description, "quantity": product.quantity,
        "unit_cost": str(product.unit_cost), "selling_price": str(product.selling_price),
        "reorder_level": product.reorder_level,
        "category_id": product.category_id, "warehouse_id": product.warehouse_id,
        "inventory_cost_value": str(product.inventory_cost_value),
        "potential_sales_value": str(product.potential_sales_value),
        "is_low_stock": product.is_low_stock,
        "created_at": product.created_at.isoformat(),
        "updated_at": product.updated_at.isoformat(),
    }


def movement_data(movement):
    return {
        "id": movement.id, "product_id": movement.product_id,
        "movement_type": movement.movement_type,
        "quantity_change": movement.quantity_change,
        "quantity_after": movement.quantity_after,
        "reason": movement.reason, "created_at": movement.created_at.isoformat(),
    }


async def inventory_error_handler(request: Request, exc: InventoryError):
    if isinstance(exc, ProductNotFoundError):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, (DuplicateSKUError, InsufficientStockError, ProductHasMovementsError)):
        code = status.HTTP_409_CONFLICT
    elif isinstance(exc, ValidationError):
        code = status.HTTP_422_UNPROCESSABLE_ENTITY
    else:
        code = status.HTTP_400_BAD_REQUEST
    return JSONResponse(status_code=code, content={"detail": str(exc)})


@router.get("/health")
def health():
    return {"status": "ok", "application": "Crevatec Smart Inventory", "version": "7.0.0"}


@router.get("/api/dashboard")
def dashboard(service: InventoryService = Depends(get_service)):
    products = service.list_products()
    low_stock = service.low_stock_products()
    return {
        "total_products": len(products),
        "total_units": sum(p.quantity for p in products),
        "low_stock_count": len(low_stock),
        "inventory_cost_value": str(service.inventory_cost_value()),
        "potential_sales_value": str(service.potential_sales_value()),
        "low_stock_products": [product_data(p) for p in low_stock],
    }




@router.get("/api/analytics")
def analytics(days: int = 30, service: InventoryService = Depends(get_service)):
    """Return operational inventory analytics for an allowed reporting period."""
    try:
        return InventoryAnalytics(service.connection).report(days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/products")
def list_products(q: str | None = None, service: InventoryService = Depends(get_service)):
    products = service.search_products(q) if q and q.strip() else service.list_products()
    return [product_data(p) for p in products]


@router.post("/api/products", status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, service: InventoryService = Depends(get_service), business: BusinessService = Depends(get_business)):
    data = payload.model_dump()
    category_id, warehouse_id = data.pop("category_id"), data.pop("warehouse_id")
    product = service.add_product(**data)
    if category_id is not None or warehouse_id is not None:
        business.classify_product(product.id, category_id, warehouse_id)
        product = service.get_product(product.id)
    return product_data(product)


@router.get("/api/products/{product_id}")
def get_product(product_id: int, service: InventoryService = Depends(get_service)):
    return product_data(service.get_product(product_id))


@router.put("/api/products/{product_id}")
def update_product(product_id: int, payload: ProductUpdate, service: InventoryService = Depends(get_service), business: BusinessService = Depends(get_business)):
    data = payload.model_dump(exclude_unset=True)
    category_id = data.pop("category_id", None)
    warehouse_id = data.pop("warehouse_id", None)
    product = service.update_product(product_id, **data)
    if "category_id" in payload.model_fields_set or "warehouse_id" in payload.model_fields_set:
        business.classify_product(product_id, category_id, warehouse_id)
        product = service.get_product(product_id)
    return product_data(product)


@router.delete("/api/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, service: InventoryService = Depends(get_service)):
    service.delete_product(product_id)
    return None


@router.post("/api/products/{product_id}/stock")
def adjust_stock(product_id: int, payload: StockAdjustment, service: InventoryService = Depends(get_service)):
    product, movement = service.adjust_stock(product_id, payload.quantity_change, payload.reason)
    return {"product": product_data(product), "movement": movement_data(movement)}


@router.get("/api/products/{product_id}/movements")
def movement_history(product_id: int, service: InventoryService = Depends(get_service)):
    return [movement_data(m) for m in service.movement_history(product_id)]

# Phase 5: transaction-based business operations.
from fastapi.responses import PlainTextResponse


@router.post("/api/categories", status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, service: BusinessService = Depends(get_business)):
    return service.create_category(**payload.model_dump())

@router.get("/api/categories")
def list_categories(service: BusinessService = Depends(get_business)):
    return service.list_records("categories")

@router.post("/api/warehouses", status_code=status.HTTP_201_CREATED)
def create_warehouse(payload: WarehouseCreate, service: BusinessService = Depends(get_business)):
    return service.create_warehouse(**payload.model_dump())

@router.get("/api/warehouses")
def list_warehouses(service: BusinessService = Depends(get_business)):
    return service.list_records("warehouses")

@router.post("/api/suppliers", status_code=status.HTTP_201_CREATED)
def create_supplier(payload: ContactCreate, service: BusinessService = Depends(get_business)):
    return service.create_supplier(**payload.model_dump())

@router.get("/api/suppliers")
def list_suppliers(service: BusinessService = Depends(get_business)):
    return service.list_records("suppliers")

@router.post("/api/customers", status_code=status.HTTP_201_CREATED)
def create_customer(payload: ContactCreate, service: BusinessService = Depends(get_business)):
    return service.create_customer(**payload.model_dump())

@router.get("/api/customers")
def list_customers(service: BusinessService = Depends(get_business)):
    return service.list_records("customers")

@router.post("/api/sales", status_code=status.HTTP_201_CREATED)
def create_sale(payload: SaleCreate, service: BusinessService = Depends(get_business)):
    return service.create_sale([item.model_dump(exclude_none=True) for item in payload.items], payload.customer_id, payload.discount)

@router.get("/api/sales")
def list_sales(service: BusinessService = Depends(get_business)):
    return service.list_sales()

@router.get("/api/sales/{sale_id}")
def get_sale(sale_id: int, service: BusinessService = Depends(get_business)):
    return service.get_sale(sale_id)

@router.post("/api/sales/{sale_id}/complete")
def complete_sale(sale_id: int, service: BusinessService = Depends(get_business)):
    return service.complete_sale(sale_id)

@router.post("/api/purchases", status_code=status.HTTP_201_CREATED)
def create_purchase(payload: PurchaseCreate, service: BusinessService = Depends(get_business)):
    return service.create_purchase([item.model_dump(exclude_none=True) for item in payload.items], payload.supplier_id)

@router.get("/api/purchases")
def list_purchases(service: BusinessService = Depends(get_business)):
    return service.list_purchases()

@router.get("/api/purchases/{purchase_id}")
def get_purchase(purchase_id: int, service: BusinessService = Depends(get_business)):
    return service.get_purchase(purchase_id)

@router.post("/api/purchases/{purchase_id}/receive")
def receive_purchase(purchase_id: int, service: BusinessService = Depends(get_business)):
    return service.receive_purchase(purchase_id)

@router.get("/api/financial-summary")
def financial_summary(service: BusinessService = Depends(get_business)):
    return service.financial_summary()

@router.get("/api/reorder-recommendations")
def reorder_recommendations(service: BusinessService = Depends(get_business)):
    return service.reorder_recommendations()

@router.get("/api/reports/sales.csv", response_class=PlainTextResponse)
def export_sales_csv(service: BusinessService = Depends(get_business)):
    return PlainTextResponse(service.sales_csv(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=crevatec-sales-report.csv"})

@router.get("/api/auth/setup-status")
def setup_status(service: BusinessService = Depends(get_business)):
    return {"setup_required": service.user_count() == 0}


@router.post("/api/users", status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, request: Request, service: BusinessService = Depends(get_business)):
    current_user = getattr(request.state, "user", None)
    if service.user_count() == 0:
        # Atomic database write lock prevents simultaneous first-run registrations.
        return service.create_initial_admin(payload.username, payload.password)
    if not current_user or current_user.get("role") != "ADMIN":
        raise HTTPException(status_code=403, detail="Only an administrator can create additional accounts.")
    return service.create_user(**payload.model_dump())


@router.post("/api/auth/login")
def login(payload: LoginRequest, request: Request, service: BusinessService = Depends(get_business)):
    now = __import__("time").time()
    attempts = request.app.state.login_attempts
    ip = request.client.host if request.client else "unknown"
    history = [stamp for stamp in attempts.get(ip, []) if now - stamp < 300]
    if len(history) >= 10:
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again in five minutes.")
    user = service.authenticate(payload.username, payload.password)
    if not user:
        history.append(now)
        attempts[ip] = history
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    attempts.pop(ip, None)
    token, digest, expires = issue_token(user, request.app.state.secret_key)
    expiry = datetime.fromtimestamp(expires, timezone.utc).isoformat(timespec="seconds")
    with service.db:
        service.db.execute(
            "INSERT INTO auth_sessions(user_id,token_hash,expires_at,created_at) VALUES(?,?,?,?)",
            (user["id"], digest, expiry, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
    return {"access_token": token, "token_type": "bearer", "expires_at": expiry, "user": user}


@router.get("/api/auth/me")
def auth_me(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


@router.post("/api/auth/logout")
def logout(request: Request):
    auth = request.headers.get("authorization", "")
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if token:
        connection = connect(request.app.state.database_path)
        try:
            with connection:
                connection.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(token),))
        finally:
            connection.close()
    return {"logged_out": True}


@router.get("/api/reports/sales.xlsx")
def export_sales_excel(service: BusinessService = Depends(get_business)):
    from io import BytesIO
    from openpyxl import Workbook
    from fastapi.responses import StreamingResponse
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sales"
    sheet.append(["Sale ID", "Status", "Created At", "Completed At", "Subtotal", "Discount", "Total", "Customer ID"])
    for sale in service.list_sales():
        sheet.append([sale["id"], sale["status"], sale["created_at"], sale["completed_at"], sale["subtotal_cents"], sale["discount_cents"], sale["total_cents"], sale["customer_id"]])
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return StreamingResponse(output, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=crevatec-sales-report.xlsx"})


@router.get("/api/reports/sales.pdf")
def export_sales_pdf(service: BusinessService = Depends(get_business)):
    from io import BytesIO
    from fastapi.responses import StreamingResponse
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=landscape(A4))
    rows = [["Sale ID", "Status", "Created", "Completed", "Subtotal", "Discount", "Total"]]
    for sale in service.list_sales():
        rows.append([str(sale["id"]), sale["status"], sale["created_at"][:10], (sale["completed_at"] or "")[:10], sale["subtotal_cents"], sale["discount_cents"], sale["total_cents"]])
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#14213d")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), 0.4, colors.grey), ("PADDING", (0,0), (-1,-1), 7)]))
    styles = getSampleStyleSheet()
    doc.build([Paragraph("Crevatec Smart Inventory — Sales Report", styles["Title"]), Spacer(1, 14), table])
    output.seek(0)
    return StreamingResponse(output, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=crevatec-sales-report.pdf"})
