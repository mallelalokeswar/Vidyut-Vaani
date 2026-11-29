"""
Vercel serverless entrypoint for the VidyuthVaani Flask application.
"""
import os
import sys
from urllib.parse import parse_qs, urlencode

_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from app import create_app  # noqa: E402

_flask_app = create_app(os.getenv("FLASK_ENV", "production"))


def app(environ, start_response):
    # Optional debug inspector
    qs = environ.get("QUERY_STRING", "")
    if "inspect_env" in qs:
        import json
        headers = {k: v for k, v in environ.items() if isinstance(v, (str, int, float, bool))}
        body = json.dumps(headers, indent=2).encode("utf-8")
        start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
        return [body]

    # Vercel provides the original requested URL in x-matched-path or other proxy headers
    target_path = None
    for key in (
        "HTTP_X_MATCHED_PATH",
        "HTTP_X_VERCEL_MATCHED_PATH",
        "HTTP_X_ORIGINAL_URL",
        "HTTP_X_FORWARDED_URI",
        "HTTP_X_REWRITE_URL",
        "RAW_URI",
        "REQUEST_URI",
    ):
        raw = environ.get(key)
        if raw:
            path_only = raw.split("?")[0]
            if path_only and path_only.rstrip("/") not in ("/api/index", "/api/index.py"):
                target_path = "/" + path_only.lstrip("/")
                break

    # Also check if rewrite passed __path__ in query string
    if not target_path and "__path__=" in qs:
        parsed = parse_qs(qs, keep_blank_values=True)
        paths = parsed.pop("__path__", None)
        if paths and paths[0]:
            target_path = "/" + paths[0].lstrip("/")
            environ["QUERY_STRING"] = urlencode(parsed, doseq=True)

    if target_path:
        environ["PATH_INFO"] = target_path
    elif environ.get("PATH_INFO", "").rstrip("/") in ("/api/index", "/api/index.py"):
        environ["PATH_INFO"] = "/"

    return _flask_app.wsgi_app(environ, start_response)
