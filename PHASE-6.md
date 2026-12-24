# Phase 6 — Testing and Security Hardening

**Release:** Crevatec Smart Inventory 6.0 security baseline  
**Slogan:** Creating Value Through Tech Synergies.  
**Developer:** Olakunle Sunday Olalekan, Head of Operations, Crevatec.

## Implemented

- HMAC-SHA256 signed bearer tokens with one-hour expiry.
- Server-side session records and immediate logout revocation.
- Authentication enforcement on protected API routes in the production ASGI application.
- One-time initial administrator setup; later account creation requires an ADMIN token.
- ADMIN, MANAGER and STAFF access tiers. STAFF is read-only; MANAGER can run operational workflows but cannot administer users; ADMIN has full access.
- PBKDF2-HMAC-SHA256 password hashing using 310,000 iterations and unique random salts.
- Per-process login attempt throttle: 10 failed attempts per IP in a rolling five-minute window.
- Strict request schemas, field bounds, whitespace trimming, rejection of unknown request fields and nonzero stock adjustments.
- Explicit CORS origin and trusted-host configuration.
- Security response headers and a restrictive same-origin Content Security Policy for authenticated production mode.
- Dedicated security regression tests for anonymous access, login, bearer access, logout revocation, staff read-only restrictions and one-time bootstrap.
- `pytest.ini` ensures source-package imports work when tests are run from the project root.

## Verification

Run:

```bash
pytest -q
```

Phase 6 verification at packaging time: **47 tests passed**.

## Security boundaries

This is a hardened portfolio/demo baseline, not a certification or a substitute for an independent penetration test. The login throttle is process-local, tokens are held in browser `sessionStorage`, MFA/password reset are not included, and `/docs` remains available. Review [SECURITY.md](SECURITY.md) before public deployment.
