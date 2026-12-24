# Phase 5 architecture notes

`BusinessService` extends the existing inventory service without replacing its product repository or movement audit trail.

- `sales` and `sale_items` preserve sale headers and line-level price/cost snapshots.
- `purchases` and `purchase_items` preserve supplier purchase orders and receiving records.
- Draft transactions are inert. Completion/receipt performs stock mutation and movement insertion in the same SQLite transaction.
- Product categories and warehouses are optional foreign-key references on products; existing databases receive additive columns when the business service initializes.
- Monetary values are stored as integer cents to avoid binary floating-point currency arithmetic.
- Financial summaries aggregate only completed sales and received purchases. Cost of goods sold uses immutable sale-line unit-cost snapshots.
- User password hashes use PBKDF2-HMAC-SHA256 with per-user random salts. Authentication/authorization lifecycle is not production complete; Phase 6 must add token/session issuance and route-level role enforcement.
