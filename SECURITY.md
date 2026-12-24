# Security Notes — Crevatec Smart Inventory

## Implemented controls

- PBKDF2-HMAC-SHA256 password hashes with per-user random salts (310,000 iterations).
- HMAC-SHA256 signed bearer tokens with one-hour expiry.
- Server-side session records; logout deletes the session and account deactivation is checked on every request.
- ADMIN, MANAGER and STAFF authorization. STAFF is read-only; MANAGER can operate business workflows but cannot administer accounts; ADMIN has full access.
- One-time first-administrator bootstrap; later account creation requires an administrator token.
- Login attempt throttling (10 failed attempts per client IP in a rolling five-minute window, per application process).
- Strict Pydantic request models, field bounds, extra-field rejection and nonzero stock adjustments.
- Explicit CORS origins, allowed-host configuration, and browser security headers including CSP, frame protection and content-type protection.
- SQLite foreign-key enforcement and transactional stock/order operations.

## Required before a public production launch

1. Set a unique, high-entropy `CREVATEC_SECRET_KEY` (at least 32 random bytes) in the hosting provider's secret manager. Never commit `.env` or production secrets.
2. Configure `CREVATEC_ALLOWED_HOSTS` with the exact production hostname(s), and `CREVATEC_CORS_ORIGINS` with exact trusted browser origins.
3. Enforce HTTPS at the reverse proxy/hosting platform.
4. Restrict access to database and backup files; keep them outside the public web root.
5. Schedule encrypted off-host backups and test restore procedures.
6. Use a managed database instead of SQLite for multi-instance or high-concurrency production use.
7. Replace the in-process login throttle with a shared rate limiter (e.g. Redis/WAF) for multi-worker or multi-instance deployment.
8. Arrange an independent security review, dependency scanning and penetration test before handling real customer or payment data.
9. Review privacy notices, retention, access requests and applicable Nigerian data-protection obligations before collecting personal data.

## Known boundaries

- Access tokens are held in browser `sessionStorage` for the current tab session. A production-grade deployment should consider an HttpOnly, Secure, SameSite cookie/BFF pattern and corresponding CSRF protections.
- The login throttle is process-local and resets on restart; it is a protective baseline, not an enterprise-grade distributed control.
- There is no MFA, password reset workflow, invitation workflow or administrative audit UI yet.
- Payment processing, tax compliance, accounting ledger, and multi-warehouse stock transfers are outside this release.
- The public `/docs` API explorer is enabled. Disable it or protect it before a high-risk production launch if operational policy requires it.
