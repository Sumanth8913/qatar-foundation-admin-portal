"""
config.py — Application configuration for Admin Portal
Supports Development, Testing, and Production environments.
"""

import os
from datetime import timedelta


class BaseConfig:
    """Shared settings across all environments."""

    # ------------------------------------------------------------------ #
    #  Security                                                            #
    # ------------------------------------------------------------------ #
    SECRET_KEY: str = os.environ.get("SECRET_KEY", "dev-secret-key-CHANGE-IN-PRODUCTION-!@#$")
    PASSWORD_RESET_TOKEN_EXPIRY: int = 3600  # seconds (1 hour)

    # ------------------------------------------------------------------ #
    #  Database                                                            #
    # ------------------------------------------------------------------ #
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False

    # ------------------------------------------------------------------ #
    #  Session / Remember-Me                                               #
    # ------------------------------------------------------------------ #
    PERMANENT_SESSION_LIFETIME: timedelta = timedelta(days=7)
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"

    # ------------------------------------------------------------------ #
    #  CORS — allowed origins (comma-separated in env var)                 #
    # ------------------------------------------------------------------ #
    CORS_ORIGINS: list[str] = os.environ.get("CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500").split(",")


class DevelopmentConfig(BaseConfig):
    """Local development — SQLite, debug on."""

    DEBUG: bool = True
    SQLALCHEMY_DATABASE_URI: str = os.environ.get(
        "DATABASE_URL",
        "sqlite:///admin_portal_dev.db",
    )
    SESSION_COOKIE_SECURE: bool = False  # HTTP is fine locally


class TestingConfig(BaseConfig):
    """In-memory SQLite for unit tests."""

    TESTING: bool = True
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
    WTF_CSRF_ENABLED: bool = False
    SESSION_COOKIE_SECURE: bool = False


class ProductionConfig(BaseConfig):
    """Production — Postgres recommended, HTTPS required."""

    DEBUG: bool = False
    SQLALCHEMY_DATABASE_URI: str = os.environ.get(
        "DATABASE_URL",
        "sqlite:///admin_portal_prod.db",  # fallback — replace with Postgres in prod
    )
    SESSION_COOKIE_SECURE: bool = True  # HTTPS only


# ------------------------------------------------------------------ #
#  Registry used by create_app()                                      #
# ------------------------------------------------------------------ #
config_map: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
