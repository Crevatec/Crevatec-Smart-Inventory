# Architecture — Crevatec Smart Inventory

## Phase 3 system overview

The application separates domain logic, persistence and HTTP presentation. FastAPI routes call the existing inventory service rather than duplicating business rules.

```text
Browser (HTML / CSS / JavaScript)
          | HTTP / JSON
          v
FastAPI application (webapp/)
          | InventoryService
          v
Domain models and validation (src/crevatec_inventory/)
          | ProductRepository
          v
SQLite database
```

## Layers

- `models`: immutable `Product` and `StockMovement` domain objects.
- `database`: SQLite connection management and schema initialization.
- `repositories`: parameterized SQL and row-to-model mapping.
- `services`: business rules, validation, stock operations, product updates and valuation.
- `webapp`: FastAPI routes, request validation and static dashboard assets.
- `tests`: `unittest` domain tests and HTTP integration tests.

## Data integrity

- SKUs are unique, case-insensitively.
- Quantities and reorder levels cannot be negative.
- Money is stored as integer cents in SQLite and exposed as `Decimal`.
- Stock changes and movement records are written in one database transaction.
- A stock reduction that would create negative inventory is rejected.
- Every stock adjustment requires a reason.
- Product quantity is not editable through the metadata update route.
- Products with movement history cannot be deleted, preserving the audit trail.

## API lifecycle

Each request obtains a SQLite connection through a FastAPI dependency and closes it after the request. The database path can be configured with `CREVATEC_INVENTORY_DB`; otherwise the application uses `data/inventory.db`.

## Current limitations

Authentication, authorization, multi-user account separation, production-grade concurrent-write handling, supplier management, purchase orders, sales invoices, archival, cloud synchronization and predictive analytics are not included in Phase 3.
