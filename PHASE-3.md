# Phase 3 — Professional Web Application

**Crevatec Smart Inventory** evolves the Phase 2 Python/SQLite inventory engine into a browser-based application.

**Slogan:** Creating Value Through Tech Synergies.  
**Developer:** Olakunle Sunday Olalekan, Head of Operations, Crevatec.

## Phase 3 capabilities

- FastAPI REST API with interactive OpenAPI documentation.
- Responsive browser dashboard for desktop, tablet and mobile.
- Product registration, listing, search and detail retrieval.
- Product metadata editing while keeping quantity changes in the stock ledger.
- Stock-in and stock-out operations with required reasons.
- Stock movement history and low-stock watchlist.
- Inventory summary and inventory cost valuation.
- Validation and consistent error responses.
- Product deletion is blocked once stock movement history exists, preserving the audit trail.

## Architecture

The web application reuses the Phase 2 domain model, SQLite schema, repository and `InventoryService`. FastAPI routes do not contain inventory business rules; they delegate to the service layer.

```text
webapp/
├── main.py                 # FastAPI app factory and dashboard entry point
├── routes.py               # REST endpoints and dependency lifecycle
├── schemas.py              # Request validation
└── static/
    ├── index.html          # Dashboard structure
    ├── styles.css          # Responsive interface
    └── app.js              # Browser interactions
src/crevatec_inventory/    # Reused Phase 2 domain and persistence layers
```

## Requirements

- Python 3.10 or newer.
- pip.

## Windows PowerShell setup

Run from the project root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
$env:PYTHONPATH = "src;."
uvicorn webapp.main:app --reload
```

Open `http://127.0.0.1:8000` for the dashboard and `http://127.0.0.1:8000/docs` for the API documentation.

The default database is `data/inventory.db`. To select another path before starting the server:

```powershell
$env:CREVATEC_INVENTORY_DB = "data/demo-inventory.db"
```

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/dashboard` | Inventory summary and low-stock list |
| GET | `/api/products` | List products; optional `?q=` search |
| POST | `/api/products` | Register a product |
| GET | `/api/products/{id}` | Retrieve a product |
| PUT | `/api/products/{id}` | Update product details |
| DELETE | `/api/products/{id}` | Delete only when no movement history exists |
| POST | `/api/products/{id}/stock` | Record a stock adjustment |
| GET | `/api/products/{id}/movements` | Read stock movement history |

## Example API payloads

Create a product:

```json
{
  "sku": "KB-001",
  "name": "USB Keyboard",
  "description": "Wired USB keyboard",
  "quantity": 12,
  "unit_cost": "8500.00",
  "selling_price": "12000.00",
  "reorder_level": 3
}
```

Record a stock reduction:

```json
{
  "quantity_change": -2,
  "reason": "Damaged units"
}
```

## Run tests

```powershell
$env:PYTHONPATH = "src;."
python -m unittest discover -s tests -v
```

## Important design decisions and limitations

- Monetary values are represented as decimal strings in API responses to avoid floating-point ambiguity.
- The existing service writes stock changes and movement records within a database transaction.
- Product quantity is not directly editable through the product update endpoint; use the stock adjustment endpoint so the audit trail remains complete.
- Products with movement history cannot be deleted. A future phase may introduce archival/deactivation instead.
- This phase does not yet implement authentication, role-based permissions, multi-user concurrency strategy, cloud deployment, supplier/purchase workflows, sales invoices or forecasting.
- The dashboard displays NGN as its presentation currency. The stored monetary values remain currency-neutral; no foreign-exchange conversion is performed.

## Project identity and licensing

Copyright and licensing should be finalized against Crevatec's applicable intellectual-property ownership and assignment arrangements before public release. The project retains the Apache License 2.0 file supplied with Phase 2; confirm rights and notices before publishing.
