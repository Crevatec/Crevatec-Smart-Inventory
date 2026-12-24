"""Signed bearer-token security for the Crevatec Smart Inventory API.

Tokens are HMAC-SHA256 signed and backed by server-side session records so that
logout and account deactivation take effect immediately.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone

from fastapi import HTTPException, Request


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def token_secret(override: str | None = None) -> bytes:
    value = override or os.getenv("CREVATEC_SECRET_KEY") or "development-only-change-this-secret-before-deployment"
    return value.encode("utf-8")


def issue_token(user: dict, secret: str | None = None, lifetime_seconds: int = 3600) -> tuple[str, str, int]:
    now = int(time.time())
    jti = secrets.token_urlsafe(24)
    payload = {"sub": int(user["id"]), "username": user["username"], "role": user["role"], "iat": now, "exp": now + lifetime_seconds, "jti": jti}
    encoded = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    signature = _b64(hmac.new(token_secret(secret), encoded.encode(), hashlib.sha256).digest())
    token = f"{encoded}.{signature}"
    return token, hashlib.sha256(token.encode()).hexdigest(), payload["exp"]


def verify_token(token: str, secret: str | None = None) -> dict | None:
    try:
        encoded, supplied_signature = token.split(".", 1)
        expected = _b64(hmac.new(token_secret(secret), encoded.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(supplied_signature, expected):
            return None
        payload = json.loads(_unb64(encoded))
        if int(payload["exp"]) <= int(time.time()) or int(payload["sub"]) <= 0:
            return None
        return payload
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def authenticate_request(request: Request, call_next, secret: str | None = None):
    """ASGI middleware helper; public endpoints are explicitly allow-listed."""
    path = request.url.path
    if (path in {"/", "/health", "/api/auth/login", "/api/auth/setup-status", "/docs", "/redoc", "/openapi.json"}
            or path.startswith("/static/")):
        return await call_next(request)

    if path == "/api/users" and request.method == "POST":
        # One-time bootstrap is allowed only while no user exists.
        from crevatec_inventory.database.connection import connect
        from crevatec_inventory.services.business_service import BusinessService
        from crevatec_inventory.services.inventory_service import InventoryService
        db = connect(request.app.state.database_path)
        try:
            InventoryService(db)
            service = BusinessService(db)
            if service.user_count() == 0:
                return await call_next(request)
        finally:
            db.close()

    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return _unauthorized()
    token = auth[7:].strip()
    claims = verify_token(token, secret)
    if not claims:
        return _unauthorized()

    from crevatec_inventory.database.connection import connect
    from crevatec_inventory.services.business_service import BusinessService
    from crevatec_inventory.services.inventory_service import InventoryService
    db = connect(request.app.state.database_path)
    try:
        InventoryService(db)
        BusinessService(db)
        row = db.execute(
            "SELECT s.user_id, u.username, u.role, u.active FROM auth_sessions s "
            "JOIN app_users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?",
            (token_hash(token), datetime.now(timezone.utc).isoformat(timespec="seconds")),
        ).fetchone()
        if not row or not row["active"] or int(row["user_id"]) != int(claims["sub"]):
            return _unauthorized()
        role = row["role"]
        request.state.user = {"id": row["user_id"], "username": row["username"], "role": role}
        if not _allowed(role, request.method, path):
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=403, content={"detail": "Your account role does not permit this operation."})
    finally:
        db.close()
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def _allowed(role: str, method: str, path: str) -> bool:
    if role == "ADMIN":
        return True
    if path.startswith("/api/users"):
        return False
    if role == "MANAGER":
        return True
    # Staff are read-only. The logout endpoint is the sole write exception.
    return method in {"GET", "HEAD", "OPTIONS"} or path == "/api/auth/logout"


def _unauthorized():
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=401, content={"detail": "Authentication required or session expired."}, headers={"WWW-Authenticate": "Bearer"})
