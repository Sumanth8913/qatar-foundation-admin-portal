"""
routes.py — All Flask Blueprint routes for Admin Portal.

Blueprints
----------
auth_bp   → /api/auth/*   (signup, login, logout, forgot-password, me)
opp_bp    → /api/opportunities/*  (full CRUD, login-required)

Response envelope
-----------------
Success → {"status": "success", "data": <payload>}
Error   → {"status": "error",   "message": "<human-readable reason>"}
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required, login_user, logout_user

from extensions import db
from models import Admin, Opportunity, PasswordReset

# ─────────────────────────────────────────────────────────────────────── #
#  Helpers                                                                 #
# ─────────────────────────────────────────────────────────────────────── #

_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def success(data=None, status_code: int = 200):
    """Wrap *data* in the standard success envelope."""
    return jsonify({"status": "success", "data": data}), status_code


def error(message: str, status_code: int = 400):
    """Wrap *message* in the standard error envelope."""
    return jsonify({"status": "error", "message": message}), status_code


def json_required(f):
    """Decorator — abort with 415 if the request Content-Type is not JSON."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not request.is_json:
            return error("Content-Type must be application/json", 415)
        return f(*args, **kwargs)
    return decorated


def ownership_required(opportunity: Opportunity):
    """Return an error response if *opportunity* doesn't belong to the current user."""
    if opportunity.admin_id != current_user.id:
        return error("You do not have permission to access this resource", 403)
    return None


# ══════════════════════════════════════════════════════════════════════ #
#  Auth Blueprint  /api/auth                                             #
# ══════════════════════════════════════════════════════════════════════ #

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


# ── POST /api/auth/signup ──────────────────────────────────────────── #

@auth_bp.route("/signup", methods=["POST"])
@json_required
def signup():
    """
    Register a new admin account.

    Request JSON
    ------------
    {
        "full_name":        "Jane Doe",
        "email":            "jane@example.com",
        "password":         "Secret123!",
        "confirm_password": "Secret123!"
    }
    """
    data = request.get_json()

    full_name        = (data.get("full_name")        or "").strip()
    email            = (data.get("email")            or "").strip().lower()
    password         = (data.get("password")         or "").strip()
    confirm_password = (data.get("confirm_password") or "").strip()

    # ── Validate ────────────────────────────────────────────────────── #
    if not full_name:
        return error("Full name is required")
    if not email:
        return error("Email is required")
    if not _EMAIL_RE.match(email):
        return error("Please enter a valid email address")
    if not password:
        return error("Password is required")
    if len(password) < 8:
        return error("Password must be at least 8 characters long")
    if password != confirm_password:
        return error("Passwords do not match")

    if Admin.query.filter_by(email=email).first():
        return error("An account with this email already exists")

    # ── Persist ─────────────────────────────────────────────────────── #
    admin = Admin(full_name=full_name, email=email)
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()

    return success(
        {"message": "Account created successfully. You can now log in.", "admin": admin.to_dict()},
        201,
    )


# ── POST /api/auth/login ───────────────────────────────────────────── #

@auth_bp.route("/login", methods=["POST"])
@json_required
def login():
    """
    Authenticate an admin and start a session.

    Request JSON
    ------------
    {
        "email":       "jane@example.com",
        "password":    "Secret123!",
        "remember_me": true          // optional, defaults to false
    }
    """
    data = request.get_json()

    email       = (data.get("email")    or "").strip().lower()
    password    = (data.get("password") or "").strip()
    remember_me = bool(data.get("remember_me", False))

    # Generic message prevents user-enumeration attacks
    _bad_creds = "Invalid email or password"

    if not email or not password:
        return error(_bad_creds, 401)

    admin = Admin.query.filter_by(email=email).first()
    if not admin or not admin.verify_password(password):
        return error(_bad_creds, 401)

    login_user(admin, remember=remember_me)
    return success({"message": "Login successful", "admin": admin.to_dict()})


# ── POST /api/auth/logout ──────────────────────────────────────────── #

@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """End the current admin session."""
    logout_user()
    return success({"message": "Logged out successfully"})


# ── GET /api/auth/me ───────────────────────────────────────────────── #

@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    """Return the currently authenticated admin's profile."""
    return success(current_user.to_dict())


# ── POST /api/auth/forgot-password ────────────────────────────────── #

@auth_bp.route("/forgot-password", methods=["POST"])
@json_required
def forgot_password():
    """
    Initiate a password-reset flow.

    Always returns a success message to prevent email enumeration.
    If the email exists, a signed token is generated (expires in 1 hour)
    and the reset link is printed to the console / server log.

    Request JSON
    ------------
    { "email": "jane@example.com" }
    """
    data  = request.get_json()
    email = (data.get("email") or "").strip().lower()

    if not email or not _EMAIL_RE.match(email):
        return error("Please provide a valid email address")

    admin = Admin.query.filter_by(email=email).first()
    if admin:
        token      = PasswordReset.generate_token()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

        reset = PasswordReset(admin_id=admin.id, token=token, expires_at=expires_at)
        db.session.add(reset)
        db.session.commit()

        # In production swap this console log for your email-sending service
        reset_url = f"http://localhost:5000/api/auth/reset-password/{token}"
        print(f"\n[PASSWORD RESET] Admin: {email} | Link (expires 1 h): {reset_url}\n")

    # Always return the same response regardless of whether the email exists
    return success({"message": "If that email is registered, you will receive a reset link shortly."})


# ── POST /api/auth/reset-password/<token> ─────────────────────────── #

@auth_bp.route("/reset-password/<token>", methods=["POST"])
@json_required
def reset_password(token: str):
    """
    Complete a password reset using a valid token.

    Request JSON
    ------------
    {
        "password":         "NewSecret123!",
        "confirm_password": "NewSecret123!"
    }
    """
    data             = request.get_json()
    password         = (data.get("password")         or "").strip()
    confirm_password = (data.get("confirm_password") or "").strip()

    if not password or len(password) < 8:
        return error("Password must be at least 8 characters long")
    if password != confirm_password:
        return error("Passwords do not match")

    record = PasswordReset.query.filter_by(token=token, used=False).first()
    if not record or record.is_expired():
        return error("This reset link is invalid or has expired", 400)

    record.admin.set_password(password)
    record.used = True
    db.session.commit()

    return success({"message": "Password updated successfully. You can now log in."})


# ══════════════════════════════════════════════════════════════════════ #
#  Opportunities Blueprint  /api/opportunities                           #
# ══════════════════════════════════════════════════════════════════════ #

opp_bp = Blueprint("opportunities", __name__, url_prefix="/api/opportunities")

# Required fields for create / update
_REQUIRED_FIELDS = ("name", "duration", "start_date", "description", "skills", "category")


def _validate_opportunity_payload(data: dict) -> str | None:
    """Return an error string if any required field is missing, else None."""
    for field in _REQUIRED_FIELDS:
        if not data.get(field):
            return f"'{field}' is a required field"
    return None


# ── GET /api/opportunities ─────────────────────────────────────────── #

@opp_bp.route("", methods=["GET"])
@login_required
def list_opportunities():
    """
    Return all opportunities owned by the current admin.

    Optional query params
    ---------------------
    category  — filter by category string (case-insensitive)
    page      — page number (default 1)
    per_page  — items per page (default 20, max 100)
    """
    category = request.args.get("category", "").strip()
    page     = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(1, int(request.args.get("per_page", 20))))

    query = Opportunity.query.filter_by(admin_id=current_user.id)
    if category:
        query = query.filter(Opportunity.category.ilike(f"%{category}%"))

    pagination   = query.order_by(Opportunity.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    opportunities = [o.to_dict() for o in pagination.items]

    return success({
        "opportunities": opportunities,
        "total":         pagination.total,
        "page":          pagination.page,
        "pages":         pagination.pages,
        "per_page":      pagination.per_page,
    })


# ── POST /api/opportunities ────────────────────────────────────────── #

@opp_bp.route("", methods=["POST"])
@login_required
@json_required
def create_opportunity():
    """
    Create a new opportunity linked to the current admin.

    Request JSON
    ------------
    {
        "name":                "Summer Internship 2025",
        "duration":            "3 months",
        "start_date":          "2025-06-01",
        "description":         "An exciting opportunity to …",
        "skills":              "Python, Data Analysis, Communication",
        "category":            "Internship",
        "future_opportunities": "Full-time offer possible",
        "max_applicants":      50
    }
    """
    data = request.get_json()

    err = _validate_opportunity_payload(data)
    if err:
        return error(err)

    skills_raw = data.get("skills", "")
    if isinstance(skills_raw, list):
        skills_str = ", ".join(s.strip() for s in skills_raw if s.strip())
    else:
        skills_str = skills_raw.strip()

    opp = Opportunity(
        admin_id             = current_user.id,
        name                 = data["name"].strip(),
        duration             = data["duration"].strip(),
        start_date           = data["start_date"].strip(),
        description          = data["description"].strip(),
        skills               = skills_str,
        category             = data["category"].strip(),
        future_opportunities = (data.get("future_opportunities") or "").strip(),
        max_applicants       = int(data.get("max_applicants") or 0),
    )
    db.session.add(opp)
    db.session.commit()

    return success({"message": "Opportunity created successfully", "opportunity": opp.to_dict()}, 201)


# ── GET /api/opportunities/<id> ────────────────────────────────────── #

@opp_bp.route("/<int:opp_id>", methods=["GET"])
@login_required
def get_opportunity(opp_id: int):
    """Return full details of a single opportunity (must be owned by caller)."""
    opp = db.get_or_404(Opportunity, opp_id)

    guard = ownership_required(opp)
    if guard:
        return guard

    return success({"opportunity": opp.to_dict()})


# ── PUT /api/opportunities/<id> ────────────────────────────────────── #

@opp_bp.route("/<int:opp_id>", methods=["PUT"])
@login_required
@json_required
def update_opportunity(opp_id: int):
    """
    Update an existing opportunity (full or partial update).

    Accepts the same JSON shape as POST.  Only provided fields are updated.
    """
    opp = db.get_or_404(Opportunity, opp_id)

    guard = ownership_required(opp)
    if guard:
        return guard

    data = request.get_json()

    # Apply only the fields that were sent
    if "name" in data:
        opp.name = data["name"].strip()
    if "duration" in data:
        opp.duration = data["duration"].strip()
    if "start_date" in data:
        opp.start_date = data["start_date"].strip()
    if "description" in data:
        opp.description = data["description"].strip()
    if "skills" in data:
        raw = data["skills"]
        opp.skills = ", ".join(s.strip() for s in raw if s.strip()) if isinstance(raw, list) else raw.strip()
    if "category" in data:
        opp.category = data["category"].strip()
    if "future_opportunities" in data:
        opp.future_opportunities = (data["future_opportunities"] or "").strip()
    if "max_applicants" in data:
        opp.max_applicants = int(data.get("max_applicants") or 0)

    db.session.commit()
    return success({"message": "Opportunity updated successfully", "opportunity": opp.to_dict()})


# ── DELETE /api/opportunities/<id> ─────────────────────────────────── #

@opp_bp.route("/<int:opp_id>", methods=["DELETE"])
@login_required
def delete_opportunity(opp_id: int):
    """Permanently delete an opportunity (must be owned by caller)."""
    opp = db.get_or_404(Opportunity, opp_id)

    guard = ownership_required(opp)
    if guard:
        return guard

    db.session.delete(opp)
    db.session.commit()
    return success({"message": "Opportunity deleted successfully"})
