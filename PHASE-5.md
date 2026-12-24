# Phase 5 — Advanced Business Features

**Project:** Crevatec Smart Inventory  
**Slogan:** Creating Value Through Tech Synergies.  
**Developer:** Olakunle Sunday Olalekan, Head of Operations, Crevatec.

## What Phase 5 adds

Phase 5 extends the Phase 4 inventory and analytics foundation with transactional business workflows:

- Customer and supplier records.
- Product categories and warehouse/location records, assignable to products.
- Draft sales with customer, line items, prices and discounts.
- Sale completion that validates stock, deducts inventory and records stock-out movements in one database transaction.
- Draft purchase orders and purchase receipt that increases inventory and records stock-in movements.
- Revenue, discounts, cost of goods sold, gross profit and received-purchase value reporting.
- Reorder recommendations based on each product's configured reorder level.
- Sales report export in CSV, XLSX and PDF formats.
- User records with ADMIN, MANAGER and STAFF roles, PBKDF2-SHA256 password hashing and credential verification.

## Important accounting rules

- Draft sales and draft purchases do not change inventory or financial totals.
- Only completed sales contribute to recorded sales revenue.
- Only received purchases contribute to received-purchase value.
- Gross profit is calculated as completed sales revenue after discounts minus cost of goods sold, using the unit-cost snapshot stored on each sale line.
- Stock-out movements are not automatically treated as sales. A stock movement only becomes a sale when a sales transaction is completed.
- The purchase value shown is a record of received purchase orders; it is not automatically a full accounts-payable balance.
- This is an operational inventory/business report, not a complete accounting ledger or tax-compliant accounting package.

## API reference

Interactive API documentation is available at `/docs` when the application is running.

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/api/categories` | List/create categories |
| GET/POST | `/api/warehouses` | List/create warehouse locations |
| GET/POST | `/api/suppliers` | List/create suppliers |
| GET/POST | `/api/customers` | List/create customers |
| POST/GET | `/api/sales` | Create draft sale / list sales |
| GET | `/api/sales/{id}` | Retrieve sale and line items |
| POST | `/api/sales/{id}/complete` | Validate stock and complete sale |
| POST/GET | `/api/purchases` | Create draft purchase / list purchases |
| GET | `/api/purchases/{id}` | Retrieve purchase and line items |
| POST | `/api/purchases/{id}/receive` | Receive purchase into stock |
| GET | `/api/financial-summary` | Revenue, COGS, gross profit and received purchase value |
| GET | `/api/reorder-recommendations` | Products requiring replenishment |
| GET | `/api/reports/sales.csv` | Download sales CSV |
| GET | `/api/reports/sales.xlsx` | Download sales Excel workbook |
| GET | `/api/reports/sales.pdf` | Download sales PDF |
| POST | `/api/users` | Create user and role record |
| POST | `/api/auth/login` | Verify username and password |

Product create/update requests can include `category_id` and `warehouse_id`.

## Example API workflow

1. Create a product using `POST /api/products`.
2. Optionally create a customer using `POST /api/customers`.
3. Create a draft sale using `POST /api/sales` with one or more product IDs and quantities.
4. Complete it using `POST /api/sales/{id}/complete`. The operation fails without changing stock if any line has insufficient stock.
5. Review financial figures at `GET /api/financial-summary`.
6. Create a supplier and draft purchase, then receive it through `POST /api/purchases/{id}/receive`.

## Run locally

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-dev.txt
$env:PYTHONPATH = "src;."
uvicorn webapp.main:app --reload
```

Open `http://127.0.0.1:8000` for the browser dashboard and `http://127.0.0.1:8000/docs` for the API explorer.

Run the complete test suite:

```powershell
$env:PYTHONPATH = "src;."
python -m unittest discover -s tests -v
```

## Security and completion boundaries

User accounts store password hashes using PBKDF2-HMAC-SHA256 and expose credential verification. The current login endpoint is a verification prototype: it does not issue a session or bearer token, and role-based authorization is not yet enforced across business endpoints. Do not deploy this build as a multi-user production system until Phase 6 adds authenticated sessions/tokens, role-permission enforcement, rate limiting, secure configuration, audit review and security tests.

The current UI remains the Phase 4 dashboard. Phase 5 business workflows are accessible through the API and interactive `/docs` interface; a fully integrated sales/purchases/customer/supplier UI is a remaining presentation task before portfolio publication.

## License and attribution

The repository includes the Apache License 2.0 as the intended public-project licence. Confirm Crevatec's applicable intellectual-property ownership/assignment arrangements and all third-party rights before public release. The licence and attribution should be reviewed before publication.
