"""
Vercel serverless entrypoint for the VidyuthVaani Flask application.
"""
import os
import sys

# Ensure backend root is in sys.path when invoked in Vercel serverless functions
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app import create_app

app = create_app(os.getenv("FLASK_ENV", "production"))
