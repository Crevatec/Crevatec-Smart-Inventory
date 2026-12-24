"""cPanel/Passenger WSGI entry point for supported Python application hosting."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / "src"))
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("CREVATEC_AUTH_REQUIRED", "true")

from a2wsgi import ASGIMiddleware
from webapp.main import app as asgi_app

application = ASGIMiddleware(asgi_app)
