# """
# app.py — Flask application factory and entry point for Admin Portal.

# Usage
# -----
#   # Development
#   python app.py

#   # Production (gunicorn example)
#   gunicorn "app:create_app('production')" --bind 0.0.0.0:8000 --workers 4
# """

# from __future__ import annotations

# import os

# from flask import Flask, jsonify
# from flask_cors import CORS

# from config import config_map
# from extensions import db, login_manager
# from models import Admin  # noqa: F401 — ensure model is registered with SQLAlchemy


# # ══════════════════════════════════════════════════════════════════════ #
# #  Application Factory                                                   #
# # ══════════════════════════════════════════════════════════════════════ #

# def create_app(env_name: str | None = None) -> Flask:
#     """
#     Create and configure the Flask application.

#     Parameters
#     ----------
#     env_name : str, optional
#         One of 'development', 'testing', 'production'.
#         Falls back to the ``FLASK_ENV`` environment variable or 'default'.
#     """
#     app = Flask(__name__)

#     # ── Configuration ──────────────────────────────────────────────── #
#     env_name = env_name or os.environ.get("FLASK_ENV", "default")
#     cfg      = config_map.get(env_name, config_map["default"])
#     app.config.from_object(cfg)

#     # ── Extensions ─────────────────────────────────────────────────── #
#     db.init_app(app)
#     login_manager.init_app(app)

#     # ── CORS ───────────────────────────────────────────────────────── #
#     # Allow the frontend (served from Live Server / file:///) to hit the API
#     CORS(
#         app,
#         resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
#         supports_credentials=True,   # required for session cookies
#     )

#     # ── Flask-Login ────────────────────────────────────────────────── #
#     login_manager.login_view      = None   # we return JSON 401, not a redirect
#     login_manager.login_message   = None
#     login_manager.session_protection = "strong"

#     @login_manager.user_loader
#     def load_user(user_id: str):
#         return db.session.get(Admin, int(user_id))

#     @login_manager.unauthorized_handler
#     def unauthorized():
#         return jsonify({"status": "error", "message": "Authentication required"}), 401

#     # ── Blueprints ─────────────────────────────────────────────────── #
#     from routes import auth_bp, opp_bp          # local import avoids circular deps
#     app.register_blueprint(auth_bp)
#     app.register_blueprint(opp_bp)

#     # ── Global error handlers ──────────────────────────────────────── #
#     @app.errorhandler(404)
#     def not_found(e):
#         return jsonify({"status": "error", "message": "Resource not found"}), 404

#     @app.errorhandler(405)
#     def method_not_allowed(e):
#         return jsonify({"status": "error", "message": "Method not allowed"}), 405

#     @app.errorhandler(500)
#     def internal_error(e):
#         db.session.rollback()
#         return jsonify({"status": "error", "message": "An internal server error occurred"}), 500

#     # ── Health-check ──────────────────────────────────────────────── #
#     @app.route("/api/health", methods=["GET"])
#     def health():
#         return jsonify({"status": "success", "data": {"healthy": True, "env": env_name}})

#     # ── Database bootstrap ─────────────────────────────────────────── #
#     with app.app_context():
#         db.create_all()
#         _seed_demo_admin(app)

#     return app

#     print(app.url_map)
# # ══════════════════════════════════════════════════════════════════════ #
# #  Optional demo seed  (development only)                               #
# # ══════════════════════════════════════════════════════════════════════ #

# def _seed_demo_admin(app: Flask) -> None:
#     """
#     Insert a demo admin if the table is empty.
#     Only runs when FLASK_ENV == 'development'.
#     """
#     if app.config.get("TESTING") or os.environ.get("FLASK_ENV") == "production":
#         return

#     if Admin.query.first():
#         return  # already seeded

#     from models import Admin as _Admin   # avoidcircular at module level
#     demo = _Admin(full_name="Demo Admin", email="admin@demo.com")
#     demo.set_password("Admin123!")
#     db.session.add(demo)
#     db.session.commit()
#     print("\n[SEED] Demo admin created → email: admin@demo.com | password: Admin123!\n")


# # ══════════════════════════════════════════════════════════════════════ #
# #  Entry point                                                           #
# # ══════════════════════════════════════════════════════════════════════ #

# if __name__ == "__main__":
#     flask_app = create_app(os.environ.get("FLASK_ENV", "development"))
#     flask_app.run(
#         host  = os.environ.get("HOST", "0.0.0.0"),
#         port  = int(os.environ.get("PORT", 5000)),
#         debug = flask_app.config.get("DEBUG", False),
#     )


##!!!!!!!!!!!!!!!!

"""
app.py — Flask application factory and entry point for Admin Portal
"""

from __future__ import annotations
import os

from flask import Flask, jsonify
from flask_cors import CORS

from config import config_map
from extensions import db, login_manager
from models import Admin


# =========================================================
# Application Factory
# =========================================================
def create_app(env_name: str | None = None) -> Flask:
    app = Flask(__name__)

    # ---------- Config ----------
    env_name = env_name or os.environ.get("FLASK_ENV", "development")
    cfg = config_map.get(env_name, config_map["default"])
    app.config.from_object(cfg)

    # ---------- Extensions ----------
    db.init_app(app)
    login_manager.init_app(app)

    # ---------- CORS ----------
    CORS(
        app,
        resources={r"/api/*": {"origins": "*"}},
        supports_credentials=True,
    )

    # ---------- Flask-Login ----------
    login_manager.login_view = None
    login_manager.login_message = None

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(Admin, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify({
            "status": "error",
            "message": "Authentication required"
        }), 401

    # ---------- Blueprints ----------
    from routes import auth_bp, opp_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(opp_bp)

    # ---------- Health Check ----------
    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "success",
            "message": "API is running 🚀"
        })

    # ---------- Error Handlers ----------
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({
            "status": "error",
            "message": "Resource not found"
        }), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({
            "status": "error",
            "message": "Method not allowed"
        }), 405

    @app.errorhandler(500)
    def internal_error(e):
        db.session.rollback()
        return jsonify({
            "status": "error",
            "message": "Internal server error"
        }), 500

    # ---------- DB Init ----------
    with app.app_context():
        db.create_all()

    # ✅ IMPORTANT: print routes
    print("\n📌 Available Routes:\n", app.url_map, "\n")

    return app


# =========================================================
# Run App
# =========================================================
if __name__ == "__main__":
    app = create_app()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )