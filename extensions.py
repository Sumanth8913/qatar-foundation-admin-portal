"""
extensions.py — Instantiate Flask extensions here to avoid circular imports.

Import from this module everywhere else instead of creating new instances.
"""

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

db           = SQLAlchemy()
login_manager = LoginManager()
