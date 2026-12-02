"""Persistent per-account preferences and administrator-owned system configuration."""
from __future__ import annotations

import json
import re
import sqlite3
from io import BytesIO

import streamlit as st
from PIL import Image, UnidentifiedImageError

from frontend import config
from frontend.core import auth
from frontend.core.permissions import ADMIN, can_perform_action, get_current_staff


PREFERENCE_DEFAULTS = {
    "theme": "Light",
    "language": "English",
    "notifications": {"system_announcements": True, "account_security": True},
}

ROLE_NOTIFICATION_CATEGORIES = {
    "System Administrator": ("new_registrations", "staff_account_security", "administrative_alerts", "maintenance_notices"),
    "Loan Officer": ("application_assignments", "returned_applications", "missing_documents", "sensitive_change_updates"),
    "Credit Analyst": ("assessment_assignments", "assessment_requests", "additional_information", "assessment_reviews"),
    "Loan Manager": ("decision_queue", "sensitive_change_reviews", "pending_disbursement", "overdue_escalations"),
    "Risk Management Officer": ("high_risk_alerts", "default_indicators", "portfolio_risk_alerts", "risk_followups"),
    "Customer Service Officer": ("customer_inquiries", "followup_reminders", "document_updates", "application_status_changes"),
}


SYSTEM_DEFAULTS = {
    "organization_name": "",
    "organization_address": "",
    "organization_phone": "",
    "organization_email": "",
    "organization_website": "",
    "system_display_name": config.PROJECT_TITLE,
    "short_description": config.PROJECT_DESCRIPTION,
    "full_description": config.PROJECT_DESCRIPTION,
    "release_notes": "",
    "registration_enabled": True,
    "password_min_length": 10,
    "announcement_enabled": False,
    "announcement_message": "",
}

SYSTEM_CONFIG_PERMISSION = "admin.configure_system"


def get_preferences(staff_id: str | None = None) -> dict:
    user = get_current_staff()
    owner = staff_id or (user or {}).get("staff_id")
    if not user or owner != user.get("staff_id"):
        raise PermissionError("You may view only your own personal settings.")
    profile = auth.get_current_staff_profile()
    if profile["staff_id"] != owner:
        raise PermissionError("You may view only your own personal settings.")
    auth.init_db()
    with auth._connect() as db:
        row = db.execute("SELECT preferences_json FROM staff_preferences WHERE staff_id=?", (owner,)).fetchone()
    try:
        saved = json.loads(row["preferences_json"]) if row else {}
    except (json.JSONDecodeError, TypeError):
        saved = {}
    notifications = {**PREFERENCE_DEFAULTS["notifications"], **saved.get("notifications", {})}
    notifications.update({key: bool(notifications.get(key, True)) for key in ROLE_NOTIFICATION_CATEGORIES.get(profile["role"], ())})
    return {**PREFERENCE_DEFAULTS, **saved, "notifications": notifications}


def save_preferences(values: dict) -> tuple[bool, str]:
    user = get_current_staff()
    if not user or not can_perform_action(user["role"], "settings.update_personal"):
        return False, "Only an authenticated staff member can update personal settings."
    try:
        profile = auth.get_current_staff_profile()
    except PermissionError:
        return False, "Only an active staff member can update personal settings."
    if profile["staff_id"] != user["staff_id"]:
        return False, "You may update only your own personal settings."
    theme = values.get("theme", "Light")
    language = values.get("language", "English")
    if theme not in {"Light", "Dark"} or language != "English":
        return False, "Select a supported appearance and language preference."
    valid_categories = set(ROLE_NOTIFICATION_CATEGORIES.get(profile["role"], ())) | set(PREFERENCE_DEFAULTS["notifications"])
    incoming = values.get("notifications", {})
    if set(incoming) - valid_categories or any(not isinstance(value, bool) for value in incoming.values()):
        return False, "One or more notification preferences are invalid."
    current = get_preferences()
    saved = {"theme": theme, "language": language,
             "notifications": {**current["notifications"], **incoming}}
    timestamp = auth._now()
    with auth._connect() as db:
        db.execute("INSERT INTO staff_preferences(staff_id,preferences_json,updated_at) VALUES(?,?,?) "
                   "ON CONFLICT(staff_id) DO UPDATE SET preferences_json=excluded.preferences_json,updated_at=excluded.updated_at",
                   (user["staff_id"], json.dumps(saved, sort_keys=True), timestamp))
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)",
                   (user["staff_id"], timestamp, "Personal settings updated", "Settings", "Saved appearance and in-app notification preferences", "Completed"))
    return True, "Your personal settings were saved."


def get_system_configuration() -> dict:
    """Read non-secret global presentation and policy settings for public About display."""
    auth.init_db()
    result = dict(SYSTEM_DEFAULTS)
    with auth._connect() as db:
        rows = db.execute("SELECT config_key,config_value FROM system_configuration").fetchall()
    for row in rows:
        if row["config_key"] in result:
            try:
                result[row["config_key"]] = json.loads(row["config_value"])
            except (json.JSONDecodeError, TypeError):
                result[row["config_key"]] = row["config_value"]
    return result


def save_system_configuration(values: dict, actor: str, reason: str) -> tuple[bool, str]:
    if not auth._is_active_administrator(actor) or not can_perform_action(ADMIN, SYSTEM_CONFIG_PERMISSION):
        return False, "Only an active System Administrator can update global configuration."
    if not reason or not reason.strip():
        return False, "Enter a reason for the system configuration change."
    allowed = set(SYSTEM_DEFAULTS)
    if not values or set(values) - allowed:
        return False, "One or more requested system settings cannot be changed here."
    cleaned = dict(values)
    for key in ("organization_name", "organization_address", "organization_phone", "organization_email", "organization_website", "system_display_name", "short_description", "full_description", "announcement_message"):
        if key in cleaned:
            cleaned[key] = str(cleaned[key]).strip()
            if len(cleaned[key]) > 1000:
                return False, f"{key.replace('_', ' ').title()} must be 1000 characters or fewer."
    if "release_notes" in cleaned:
        cleaned["release_notes"] = str(cleaned["release_notes"]).strip()
        if len(cleaned["release_notes"]) > 2000:
            return False, "Release notes must be 2000 characters or fewer."
    for key in ("organization_email",):
        if cleaned.get(key) and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned[key]):
            return False, "Enter a valid organization email address."
    if "system_display_name" in cleaned and not cleaned["system_display_name"]:
        return False, "System display name cannot be empty."
    if "organization_website" in cleaned and cleaned["organization_website"] and not re.fullmatch(r"https?://[^\s]+", cleaned["organization_website"], re.I):
        return False, "Website must begin with http:// or https://."
    if "password_min_length" in cleaned:
        minimum = cleaned["password_min_length"]
        if isinstance(minimum, bool) or not isinstance(minimum, int):
            return False, "Password minimum length must be a whole number between 10 and 32."
        if not 10 <= minimum <= 32:
            return False, "Password minimum length must be between 10 and 32."
    for key in ("registration_enabled", "announcement_enabled"):
        if key in cleaned and not isinstance(cleaned[key], bool):
            return False, f"{key.replace('_', ' ').title()} must be enabled or disabled."
    current = get_system_configuration()
    announcement_enabled = cleaned.get("announcement_enabled", current["announcement_enabled"])
    announcement_message = cleaned.get("announcement_message", current["announcement_message"])
    if announcement_enabled and not str(announcement_message).strip():
        return False, "Enter an announcement before enabling the system announcement."
    changes = {key: {"old": current[key], "new": value} for key, value in cleaned.items() if current.get(key) != value}
    if not changes:
        return False, "No system configuration changes were made."
    timestamp = auth._now()
    with auth._connect() as db:
        for key, value in cleaned.items():
            db.execute("INSERT INTO system_configuration(config_key,config_value,updated_at,updated_by) VALUES(?,?,?,?) "
                       "ON CONFLICT(config_key) DO UPDATE SET config_value=excluded.config_value,updated_at=excluded.updated_at,updated_by=excluded.updated_by",
                       (key, json.dumps(value, ensure_ascii=False), timestamp, actor))
        detail = json.dumps({"changes": changes, "reason": reason.strip()}, ensure_ascii=False, sort_keys=True)
        auth._record_admin_activity(
            db, actor, "System configuration updated", actor, detail, timestamp
        )
    return True, "System configuration saved and recorded."


def get_organization_logo() -> dict | None:
    auth.init_db()
    with auth._connect() as db:
        row = db.execute(
            "SELECT content,mime_type,updated_at FROM organization_assets WHERE asset_key='logo'"
        ).fetchone()
    if not row:
        return None
    return {
        "content": bytes(row["content"]),
        "mime_type": row["mime_type"],
        "updated_at": row["updated_at"],
    }


def save_organization_logo(
    image_bytes: bytes | None,
    mime_type: str | None,
    actor: str,
    reason: str,
) -> tuple[bool, str]:
    if not auth._is_active_administrator(actor) or not can_perform_action(ADMIN, SYSTEM_CONFIG_PERMISSION):
        return False, "Only an active System Administrator can update the organization logo."
    if not reason or not reason.strip():
        return False, "Enter a reason for changing the organization logo."

    image_format = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}
    if image_bytes is not None:
        if not isinstance(image_bytes, bytes) or not image_bytes or len(image_bytes) > 1_000_000:
            return False, "Upload a non-empty image no larger than 1 MB."
        expected_format = image_format.get(mime_type or "")
        if not expected_format:
            return False, "Use a PNG, JPEG, or WebP organization logo."
        try:
            with Image.open(BytesIO(image_bytes)) as image:
                if image.format != expected_format:
                    return False, "The uploaded file content does not match its image type."
                if image.width > 4096 or image.height > 4096 or image.width * image.height > 16_000_000:
                    return False, "Organization logo dimensions must not exceed 4096 by 4096 pixels."
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            return False, "The uploaded organization logo is not a valid supported image."

    timestamp = auth._now()
    with auth._connect() as db:
        existing = db.execute(
            "SELECT 1 FROM organization_assets WHERE asset_key='logo'"
        ).fetchone()
        if image_bytes is None:
            if not existing:
                return False, "No organization logo is currently configured."
            db.execute("DELETE FROM organization_assets WHERE asset_key='logo'")
            old_value, new_value = "Configured", "Not configured"
        else:
            db.execute(
                "INSERT INTO organization_assets(asset_key,content,mime_type,updated_at,updated_by) "
                "VALUES('logo',?,?,?,?) ON CONFLICT(asset_key) DO UPDATE SET "
                "content=excluded.content,mime_type=excluded.mime_type,"
                "updated_at=excluded.updated_at,updated_by=excluded.updated_by",
                (image_bytes, mime_type, timestamp, actor),
            )
            old_value, new_value = ("Configured" if existing else "Not configured"), "Configured"
        detail = json.dumps({
            "changes": {"organization_logo": {"old": old_value, "new": new_value}},
            "reason": reason.strip(),
        }, sort_keys=True)
        auth._record_admin_activity(
            db, actor, "Organization logo updated", actor, detail, timestamp
        )
    return True, "Organization logo updated and recorded."


def system_health() -> dict[str, str]:
    from frontend.services.ml_bridge import MODEL_PATH
    from ml.config import RAW_DATA_PATH

    result = {
        "Application": "Unknown (no independent application health probe is configured)",
        "Database": "Unavailable",
        "Staff ID integrity": "Unknown",
        "ML service": "Not configured",
        "Data service": "Not configured",
        "Last successful database health check (UTC)": "Not available",
    }
    try:
        auth.init_db()
        with auth._connect() as db:
            db.execute("SELECT 1").fetchone()
            duplicate_ids = db.execute(
                "SELECT COUNT(*) AS duplicate_groups FROM ("
                "SELECT lower(staff_id) FROM staff GROUP BY lower(staff_id) HAVING COUNT(*)>1)"
            ).fetchone()["duplicate_groups"]
            checked_at = auth._now()
            db.execute(
                "INSERT INTO system_health_checks(service,status,checked_at) VALUES('Database','Connected',?) "
                "ON CONFLICT(service) DO UPDATE SET status=excluded.status,checked_at=excluded.checked_at",
                (checked_at,),
            )
            latest = db.execute(
                "SELECT checked_at FROM system_health_checks WHERE service='Database'"
            ).fetchone()
        result["Database"] = "Connected"
        result["Staff ID integrity"] = (
            "Review required (case-insensitive duplicates exist)"
            if duplicate_ids else "Case-insensitive uniqueness enforced"
        )
        result["Last successful database health check (UTC)"] = latest["checked_at"] if latest else checked_at
    except sqlite3.Error:
        result["Database"] = "Unavailable (database connection check failed)"
    result["ML service"] = (
        "Unknown (model artifact is present; inference was not tested)"
        if MODEL_PATH.is_file() else "Not configured (model artifact is missing)"
    )
    result["Data service"] = (
        "Configured (source dataset is present; loading was not tested)"
        if RAW_DATA_PATH.is_file() else "Not configured (source dataset is missing)"
    )
    return result


def apply_personal_appearance() -> None:
    """Apply the saved color mode to the shared Streamlit canvas for this session."""
    user = get_current_staff()
    if not user:
        return
    if get_preferences()["theme"] != "Dark":
        return
    st.html("""
    <style>
      :root { --background-color:#0B1625; --secondary-background-color:#132239; --text-color:#E2E8F0; }
      [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stMainBlockContainer"] { background:#0B1625 !important; color:#E2E8F0 !important; }
      [data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
      [data-testid="stMarkdownContainer"] li, [data-testid="stWidgetLabel"] p,
      [data-testid="stCaptionContainer"] { color:#D7E1EE; }
      [data-testid="stDataFrame"], [data-testid="stTable"] { filter:brightness(.86); }
      [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
      [data-testid="stSelectbox"] [data-baseweb="select"] > div { background:#15243A; color:#E2E8F0; }
      [data-testid="stSidebar"] { background:#0F2342 !important; }
    </style>
    """)
