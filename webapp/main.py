"""FastAPI application entry point."""
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from webapp.security import authenticate_request

from webapp.routes import inventory_error_handler, router
from crevatec_inventory.services.inventory_service import InventoryError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = PROJECT_ROOT / "data" / "inventory.db"


def create_app(database_path=None, auth_required: bool = False, secret_key: str | None = None) -> FastAPI:
    app = FastAPI(
        title="Crevatec Smart Inventory API",
        description="Inventory, sales, purchasing and operational business intelligence for Crevatec.",
        version="7.0.0",
        docs_url="/docs", redoc_url="/redoc",
    )
    app.state.database_path = str(database_path or os.getenv("CREVATEC_INVENTORY_DB", DEFAULT_DATABASE))
    app.state.auth_required = auth_required
    app.state.secret_key = secret_key
    app.state.login_attempts = {}
    allowed_origins = [item.strip() for item in os.getenv("CREVATEC_CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",") if item.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=False, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])
    allowed_hosts = [item.strip() for item in os.getenv("CREVATEC_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if item.strip()]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    @app.middleware("http")
    async def security_middleware(request, call_next):
        if not request.app.state.auth_required:
            response = await call_next(request)
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
            response.headers.setdefault("X-Frame-Options", "DENY")
            return response
        response = await authenticate_request(request, call_next, request.app.state.secret_key)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        if request.url.path not in {"/docs", "/redoc"}:
            response.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
        return response
    app.include_router(router)
    app.add_exception_handler(InventoryError, inventory_error_handler)
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    return app


app = create_app(auth_required=os.getenv("CREVATEC_AUTH_REQUIRED", "true").lower() not in {"0", "false", "no"})
