"""
Vercel serverless entrypoint for the VidyuthVaani Flask application.

Vercel's rewrite rule  /(.*) -> /api/index  now sets the WSGI PATH_INFO to
the *destination* path (/api/index) instead of the original request path.
_restore_original_path() undoes this so Flask route-matching works correctly.
"""
import os
import sys

# Ensure the backend package root is importable when Vercel runs from api/
_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from app import create_app  # noqa: E402

_flask_app = create_app(os.getenv("FLASK_ENV", "production"))


def _restore_original_path(environ: dict) -> None:
    """
    When Vercel's internal rewrite overrides PATH_INFO with '/api/index',
    recover the real request path from standard proxy / CDN headers.
    Falls back to '/' so at least the root health-check works.
    """
    path_info = environ.get("PATH_INFO", "/")
    if path_info.rstrip("/") not in ("/api/index", "/api/index.py"):
        return  # Path is already correct — nothing to do

    _HEADERS = (
        "HTTP_X_FORWARDED_URI",   # most common CDN / reverse-proxy
        "HTTP_X_ORIGINAL_URL",    # IIS / Azure Front Door
        "HTTP_X_REWRITE_URL",     # IIS URL rewrite
        "HTTP_X_REAL_URI",        # Nginx variant
    )
    for header in _HEADERS:
        value = (environ.get(header) or "").split("?")[0]
        if value and value.rstrip("/") not in ("/api/index", "/api/index.py"):
            environ["PATH_INFO"] = value
            return

    # Last resort — treat every unknown path as root
    environ["PATH_INFO"] = "/"


def app(environ, start_response):
    """WSGI entrypoint: fix Vercel PATH_INFO then delegate to Flask."""
    _restore_original_path(environ)
    return _flask_app.wsgi_app(environ, start_response)
