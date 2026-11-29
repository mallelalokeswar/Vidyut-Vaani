"""
VidyuthVaani Flask Application Factory (Firebase-backed).
"""
import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from app.firebase_client import init_firebase

jwt = JWTManager()


def create_app(config_name: str = "development") -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)

    from app.config import config_map

    cfg = config_map.get(config_name, config_map["development"])
    app.config.from_object(cfg)

    # Initialize Firebase Admin SDK (skipped in TESTING mode)
    init_firebase(app)

    # Initialize JWT and CORS
    jwt.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": "*"}}, supports_credentials=True)

    # Register JWT token-revocation check
    from app.services.auth_service import AuthService

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        return AuthService.is_token_revoked(jwt_header, jwt_payload)

    # ------------------------------------------------------------------ #
    #  Root route — API overview + health check for Vercel uptime probes  #
    # ------------------------------------------------------------------ #
    @app.route("/", methods=["GET"])
    def root():
        return jsonify({
            "service": "VidyuthVaani API",
            "status": "online",
            "firebase_project": app.config.get("FIREBASE_PROJECT_ID", "vidyut-vaani-app-2026"),
            "endpoints": {
                "health":   "/api/health/",
                "auth":     "/api/auth/",
                "citizen":  "/api/citizen/",
                "operator": "/api/operator/",
                "admin":    "/api/admin/",
            },
        }), 200

    # ------------------------------------------------------------------ #
    #  Debug route — shows what PATH_INFO Vercel passes to Flask          #
    #  Safe to leave: it exposes no secrets and is useful for diagnosis   #
    # ------------------------------------------------------------------ #
    @app.route("/api/debug", methods=["GET"])
    def debug_path():
        return jsonify({
            "path_info":        request.environ.get("PATH_INFO"),
            "script_name":      request.environ.get("SCRIPT_NAME"),
            "request_uri":      request.environ.get("REQUEST_URI"),
            "x_forwarded_uri":  request.headers.get("X-Forwarded-Uri"),
            "x_matched_path":   request.headers.get("X-Matched-Path"),
            "x_original_url":   request.headers.get("X-Original-Url"),
            "flask_path":       request.path,
            "flask_url":        request.url,
        }), 200

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.citizen import citizen_bp
    from app.routes.admin import admin_bp
    from app.routes.operator import operator_bp
    from app.routes.health import health_bp

    app.register_blueprint(health_bp,   url_prefix="/api/health")
    app.register_blueprint(auth_bp,     url_prefix="/api/auth")
    app.register_blueprint(citizen_bp,  url_prefix="/api/citizen")
    app.register_blueprint(admin_bp,    url_prefix="/api/admin")
    app.register_blueprint(operator_bp, url_prefix="/api/operator")

    # JWT error handlers
    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({"error": "Invalid token", "message": str(error)}), 401

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_data):
        return jsonify({"error": "Token expired", "message": "Please log in again."}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify({"error": "Unauthorized", "message": "Authentication token required."}), 401

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_data):
        return jsonify({"error": "Token revoked", "message": "Token has been revoked."}), 401

    # Global exception handler — returns JSON instead of Vercel's HTML 500 page
    @app.errorhandler(Exception)
    def handle_exception(e):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return jsonify({"error": e.name, "message": e.description}), e.code
        return jsonify({
            "error":   "Server Error",
            "message": str(e),
            "type":    type(e).__name__,
        }), 500

    return app
