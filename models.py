"""
models.py — SQLAlchemy ORM models for Admin Portal.

Tables
------
admin          — portal administrator accounts
opportunity    — opportunities created by an admin
password_reset — short-lived tokens for forgot-password flow
"""

from __future__ import annotations

import secrets
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


# ══════════════════════════════════════════════════════════════════════ #
#  Admin                                                                 #
# ══════════════════════════════════════════════════════════════════════ #

class Admin(UserMixin, db.Model):
    """Represents a portal administrator."""

    __tablename__ = "admin"

    id           = db.Column(db.Integer, primary_key=True)
    full_name    = db.Column(db.String(120), nullable=False)
    email        = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at   = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    opportunities  = db.relationship(
        "Opportunity", back_populates="admin", cascade="all, delete-orphan", lazy="dynamic"
    )
    password_resets = db.relationship(
        "PasswordReset", back_populates="admin", cascade="all, delete-orphan"
    )

    # ------------------------------------------------------------------ #
    #  Password helpers                                                    #
    # ------------------------------------------------------------------ #

    def set_password(self, plain_password: str) -> None:
        """Hash *plain_password* and store it.  Never stores the raw value."""
        self.password_hash = generate_password_hash(plain_password)

    def verify_password(self, plain_password: str) -> bool:
        """Return True if *plain_password* matches the stored hash."""
        return check_password_hash(self.password_hash, plain_password)

    # ------------------------------------------------------------------ #
    #  Serialisation                                                       #
    # ------------------------------------------------------------------ #

    def to_dict(self) -> dict:
        return {
            "id":         self.id,
            "full_name":  self.full_name,
            "email":      self.email,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Admin id={self.id} email={self.email!r}>"


# ══════════════════════════════════════════════════════════════════════ #
#  Opportunity                                                           #
# ══════════════════════════════════════════════════════════════════════ #

class Opportunity(db.Model):
    """An opportunity posted by an admin."""

    __tablename__ = "opportunity"

    id                  = db.Column(db.Integer, primary_key=True)
    admin_id            = db.Column(db.Integer, db.ForeignKey("admin.id"), nullable=False, index=True)

    # Core fields (match the frontend form ids: oppName, oppDuration, …)
    name                = db.Column(db.String(200), nullable=False)
    duration            = db.Column(db.String(100), nullable=False)
    start_date          = db.Column(db.String(50),  nullable=False)   # stored as ISO string
    description         = db.Column(db.Text,        nullable=False)
    skills              = db.Column(db.Text,        nullable=False)   # comma-separated
    category            = db.Column(db.String(100), nullable=False)
    future_opportunities = db.Column(db.Text,       nullable=True, default="")
    max_applicants      = db.Column(db.Integer,     nullable=True, default=0)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    admin = db.relationship("Admin", back_populates="opportunities")

    # ------------------------------------------------------------------ #
    #  Serialisation                                                       #
    # ------------------------------------------------------------------ #

    def to_dict(self) -> dict:
        return {
            "id":                   self.id,
            "admin_id":             self.admin_id,
            "name":                 self.name,
            "duration":             self.duration,
            "start_date":           self.start_date,
            "description":          self.description,
            "skills":               [s.strip() for s in self.skills.split(",") if s.strip()],
            "category":             self.category,
            "future_opportunities": self.future_opportunities,
            "max_applicants":       self.max_applicants,
            "created_at":           self.created_at.isoformat() if self.created_at else None,
            "updated_at":           self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Opportunity id={self.id} name={self.name!r}>"


# ══════════════════════════════════════════════════════════════════════ #
#  PasswordReset                                                         #
# ══════════════════════════════════════════════════════════════════════ #

class PasswordReset(db.Model):
    """Short-lived token used by the forgot-password flow."""

    __tablename__ = "password_reset"

    id         = db.Column(db.Integer, primary_key=True)
    admin_id   = db.Column(db.Integer, db.ForeignKey("admin.id"), nullable=False)
    token      = db.Column(db.String(128), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used       = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    admin = db.relationship("Admin", back_populates="password_resets")

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def generate_token() -> str:
        """Return a URL-safe 64-byte hex token."""
        return secrets.token_urlsafe(64)

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at.replace(tzinfo=timezone.utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<PasswordReset admin_id={self.admin_id} used={self.used}>"
