"""Persistent staff identity, authentication, and administration storage."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import string
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st
from frontend.core.permissions import can_perform_action, can_access_page

ROLES = ("Loan Officer", "Credit Analyst", "Loan Manager", "Risk Management Officer", "Customer Service Officer")
ADMIN = "System Administrator"
ADMIN_INITIALIZED_ACTION = "Initial administrator created"
DB_PATH = Path(__file__).resolve().parents[2] / "data" / "staff_accounts.sqlite3"

AUTH_FORM_STATE_KEYS = (
    "login_identifier", "login_password",
    "remember_me",
    "register_name", "register_staff_id", "register_email", "register_password", "register_confirm",
    "reset_identifier", "reset_redeem_identifier", "reset_token", "reset_new_password", "reset_confirm_password",
    "setup_name", "setup_id", "setup_email", "setup_password", "setup_confirm",
    "profile_edit_full_name", "profile_edit_phone", "profile_current_password", "profile_new_password", "profile_confirm_password",
)


@contextmanager
def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _staff_identity_exists(db, staff_id: str, email: str, exclude_id: int | None = None) -> bool:
    query = "SELECT 1 FROM staff WHERE (lower(staff_id)=lower(?) OR lower(email)=lower(?))"
    parameters: tuple = (staff_id, email)
    if exclude_id is not None:
        query += " AND id<>?"
        parameters += (exclude_id,)
    return db.execute(query, parameters).fetchone() is not None


def _record_admin_activity(db, actor, action, staff_id, detail, timestamp=None):
    actor_row = db.execute("SELECT full_name FROM staff WHERE staff_id=?", (actor,)).fetchone()
    actor_name = actor_row["full_name"] if actor_row else actor
    db.execute(
        "INSERT INTO admin_activity(timestamp,actor,actor_name,action,staff_id,detail) VALUES(?,?,?,?,?,?)",
        (timestamp or _now(), actor, actor_name, action, staff_id, detail),
    )


def _hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def _valid(password: str, stored: str) -> bool:
    try:
        salt_hex, _ = stored.split(":", 1)
        return hmac.compare_digest(_hash(password, bytes.fromhex(salt_hex)), stored)
    except (ValueError, TypeError):
        return False


def _password_policy():
    """Return enforced password requirements; configuration cannot weaken the baseline."""
    minimum = 10
    try:
        with _connect() as db:
            row = db.execute("SELECT config_value FROM system_configuration WHERE config_key='password_min_length'").fetchone()
        if row:
            try:
                configured = json.loads(row["config_value"])
            except (json.JSONDecodeError, TypeError):
                configured = row["config_value"]
            minimum = max(minimum, min(int(configured), 64))
    except (sqlite3.Error, ValueError, TypeError):
        pass
    return minimum


def password_meets_policy(password: str) -> bool:
    return (len(password) >= _password_policy()
            and any(c.islower() for c in password)
            and any(c.isupper() for c in password)
            and any(c.isdigit() for c in password))


def clear_auth_form_state() -> None:
    """Clear transient identity and credential inputs from the Streamlit session."""
    import streamlit as st

    for key in AUTH_FORM_STATE_KEYS:
        st.session_state.pop(key, None)


def logout() -> None:
    """End the current login session without touching persistent application data."""
    import streamlit as st

    clear_auth_form_state()
    for key in (
        "authenticated", "staff_user", "staff_role", "selected_app_id",
        "admin_navigation_section", "profile_editing", "profile_active_tab", "reset_token",
        "auth_notice", "admin_setup_notice", "must_change_password",
    ):
        st.session_state.pop(key, None)
    st.session_state["auth_view"] = "login"


def init_db():
    with _connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS staff (
            id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, staff_id TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, role TEXT,
            status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            must_change_password INTEGER NOT NULL DEFAULT 0,
            last_login_at TEXT, password_changed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS admin_activity (
            id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, actor TEXT NOT NULL,
            actor_name TEXT NOT NULL DEFAULT '', action TEXT NOT NULL,
            staff_id TEXT, detail TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS password_reset_requests (
            id INTEGER PRIMARY KEY, staff_id TEXT NOT NULL, requested_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
        );
        CREATE TABLE IF NOT EXISTS staff_activity (
            id INTEGER PRIMARY KEY, staff_id TEXT NOT NULL, timestamp TEXT NOT NULL,
            action TEXT NOT NULL, feature TEXT NOT NULL, description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Completed'
        );
        CREATE TABLE IF NOT EXISTS staff_preferences (
            staff_id TEXT PRIMARY KEY REFERENCES staff(staff_id),
            preferences_json TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS system_configuration (
            config_key TEXT PRIMARY KEY,
            config_value TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            updated_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS system_health_checks (
            service TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            checked_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS organization_assets (
            asset_key TEXT PRIMARY KEY,
            content BLOB NOT NULL,
            mime_type TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            updated_by TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id INTEGER PRIMARY KEY,
            staff_id TEXT NOT NULL,
            request_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used_at TEXT
        );
        CREATE TABLE IF NOT EXISTS support_requests (
            id INTEGER PRIMARY KEY,
            staff_id TEXT NOT NULL,
            submitted_at TEXT NOT NULL,
            subject TEXT NOT NULL,
            details TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open'
        );
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(staff)")}
        migrations = {
            "must_change_password": "INTEGER NOT NULL DEFAULT 0",
            "last_login_at": "TEXT",
            "password_changed_at": "TEXT",
            "phone": "TEXT",
            "department": "TEXT",
            "job_title": "TEXT",
            "branch": "TEXT",
            "approved_at": "TEXT",
            "approved_by": "TEXT",
            "role_assigned_at": "TEXT",
            "role_assigned_by": "TEXT",
            "archived_at": "TEXT",
            "archived_by": "TEXT",
        }
        for name, definition in migrations.items():
            if name not in columns:
                db.execute(f"ALTER TABLE staff ADD COLUMN {name} {definition}")
        duplicate_staff_ids = db.execute(
            "SELECT 1 FROM staff GROUP BY lower(staff_id) HAVING COUNT(*)>1 LIMIT 1"
        ).fetchone()
        if not duplicate_staff_ids:
            db.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS staff_staff_id_casefold_uq ON staff(lower(staff_id))"
            )
        activity_columns = {row[1] for row in db.execute("PRAGMA table_info(admin_activity)")}
        if "actor_name" not in activity_columns:
            db.execute("ALTER TABLE admin_activity ADD COLUMN actor_name TEXT NOT NULL DEFAULT ''")
        db.execute(
            "UPDATE admin_activity SET actor_name=COALESCE("
            "(SELECT full_name FROM staff WHERE staff.staff_id=admin_activity.actor), actor) "
            "WHERE actor_name=''"
        )
        # Migrate deployments that already had an administrator before the
        # persistent initialization marker was recorded.
        existing_admin = db.execute("SELECT staff_id FROM staff WHERE role=? LIMIT 1", (ADMIN,)).fetchone()
        marker = db.execute("SELECT 1 FROM admin_activity WHERE action=? LIMIT 1", (ADMIN_INITIALIZED_ACTION,)).fetchone()
        if existing_admin and not marker:
            _record_admin_activity(
                db, existing_admin["staff_id"], ADMIN_INITIALIZED_ACTION,
                existing_admin["staff_id"],
                "Initialization marker migrated from existing administrator account",
            )


def has_admin() -> bool:
    init_db()
    with _connect() as db:
        marker = db.execute("SELECT 1 FROM admin_activity WHERE action=? LIMIT 1", (ADMIN_INITIALIZED_ACTION,)).fetchone()
        administrator = db.execute("SELECT 1 FROM staff WHERE role=? LIMIT 1", (ADMIN,)).fetchone()
        return marker is not None or administrator is not None


def is_registration_enabled() -> bool:
    init_db()
    with _connect() as db:
        row = db.execute("SELECT config_value FROM system_configuration WHERE config_key='registration_enabled'").fetchone()
    if not row:
        return True
    try:
        return bool(json.loads(row["config_value"]))
    except (json.JSONDecodeError, TypeError):
        return row["config_value"].lower() != "false"


def register(full_name: str, staff_id: str, email: str, password: str):
    init_db()
    with _connect() as db:
        registration = db.execute("SELECT config_value FROM system_configuration WHERE config_key='registration_enabled'").fetchone()
    if registration and registration["config_value"].lower() == "false":
        return False, "Staff registration is currently closed. Contact the System Administrator."
    if not password_meets_policy(password):
        return False, f"Use at least {_password_policy()} characters with uppercase, lowercase, and a number."
    if not full_name.strip() or len(full_name.strip()) > 120 or not staff_id.strip() or len(staff_id.strip()) > 60:
        return False, "Enter a valid Full Name and Staff ID."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        return False, "Enter a valid work email address."
    try:
        with _connect() as db:
            if _staff_identity_exists(db, staff_id.strip(), email.strip().lower()):
                return False, "That Staff ID or work email is already registered."
            db.execute("INSERT INTO staff(full_name,staff_id,email,password_hash,role,status,created_at,updated_at,password_changed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                       (full_name.strip(), staff_id.strip(), email.strip().lower(), _hash(password), None, "Pending", _now(), _now(), _now()))
        return True, "Registration submitted. Await administrator approval."
    except sqlite3.IntegrityError:
        return False, "That Staff ID or work email is already registered."


def create_first_admin(full_name: str, staff_id: str, email: str, password: str):
    init_db()
    if not password_meets_policy(password):
        return False, f"Use at least {_password_policy()} characters with uppercase, lowercase, and a number."
    if not full_name.strip() or len(full_name.strip()) > 120 or not staff_id.strip() or len(staff_id.strip()) > 60:
        return False, "Enter a valid Full Name and Staff ID."
    try:
        with _connect() as db:
            db.execute("BEGIN IMMEDIATE")
            marker = db.execute("SELECT 1 FROM admin_activity WHERE action=? LIMIT 1", (ADMIN_INITIALIZED_ACTION,)).fetchone()
            if marker or db.execute("SELECT 1 FROM staff WHERE role=? LIMIT 1", (ADMIN,)).fetchone():
                return False, "Initial administrator setup is already complete."
            if _staff_identity_exists(db, staff_id.strip(), email.strip().lower()):
                return False, "That Staff ID or work email is already registered."
            db.execute("INSERT INTO staff(full_name,staff_id,email,password_hash,role,status,created_at,updated_at,password_changed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                       (full_name.strip(), staff_id.strip(), email.strip().lower(), _hash(password), ADMIN, "Active", _now(), _now(), _now()))
            _record_admin_activity(db, staff_id, ADMIN_INITIALIZED_ACTION, staff_id, "First-time setup")
        return True, "System Administrator account created."
    except sqlite3.IntegrityError:
        return False, "That Staff ID or work email is already registered."


def authenticate(identifier: str, password: str):
    init_db()
    with _connect() as db:
        row = db.execute("SELECT * FROM staff WHERE lower(staff_id)=lower(?) OR lower(email)=lower(?)", (identifier.strip(), identifier.strip())).fetchone()
    if not row or not _valid(password, row["password_hash"]): return None, "Invalid Staff ID/email or password."
    if row["status"] == "Pending": return None, "Your account is awaiting administrator approval."
    if row["status"] == "Rejected": return None, "Your registration was not approved. Please contact the administrator."
    if row["status"] == "Suspended": return None, "Your account is currently suspended. Please contact the administrator."
    if row["status"] != "Active": return None, "This account is unavailable. Please contact the administrator."
    if not row["role"]: return None, "Your account has no assigned role. Contact your administrator."
    timestamp = _now()
    with _connect() as db:
        db.execute("UPDATE staff SET last_login_at=? WHERE id=?", (timestamp, row["id"]))
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)",
                   (row["staff_id"], timestamp, "Signed in", "Authentication", "Successful sign-in", "Completed"))
    return {"id": row["id"], "name": row["full_name"], "staff_id": row["staff_id"], "email": row["email"], "role": row["role"], "must_change_password": bool(row["must_change_password"])}, None


def get_current_staff_profile():
    """Return profile data for the active authenticated identity only."""
    if not st.session_state.get("authenticated"):
        raise PermissionError("Sign in to view your profile.")
    identity = st.session_state.get("staff_user") or {}
    staff_id = identity.get("staff_id")
    if not staff_id:
        raise PermissionError("The authenticated staff identity is missing.")
    with _connect() as db:
        row = db.execute("SELECT id,full_name,staff_id,email,role,status,created_at,updated_at,last_login_at,password_changed_at,must_change_password,phone,department,job_title,branch,approved_at,approved_by,role_assigned_at,role_assigned_by,archived_at,archived_by FROM staff WHERE staff_id=?", (staff_id,)).fetchone()
    if not row or row["status"] != "Active" or not row["role"]:
        raise PermissionError("This staff account is not active.")
    if not can_access_page(row["role"], "my-profile"):
        raise PermissionError("You do not have permission to access this profile.")
    return dict(row)


def update_current_staff_profile(full_name: str, phone: str | None = None):
    """Update the signed-in user's permitted name and contact fields with audit history."""
    name = full_name.strip()
    if not name or len(name) > 120:
        return False, "Enter a name between 1 and 120 characters."
    profile = get_current_staff_profile()
    if not can_perform_action(profile["role"], "profile.update_self"):
        return False, "You do not have permission to update this profile."
    phone_value = (phone if phone is not None else profile.get("phone") or "").strip()
    if len(phone_value) > 40:
        return False, "Phone number must be 40 characters or fewer."
    if name == profile["full_name"] and phone_value == (profile.get("phone") or ""):
        return False, "No profile changes were made."
    timestamp = _now()
    with _connect() as db:
        result = db.execute("UPDATE staff SET full_name=?,phone=?,updated_at=? WHERE staff_id=? AND status='Active'", (name, phone_value or None, timestamp, profile["staff_id"]))
        if result.rowcount != 1:
            return False, "This account is no longer active."
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)",
                   (profile["staff_id"], timestamp, "Profile updated", "My Profile", f"Name: {profile['full_name']} -> {name}; phone: {profile.get('phone') or 'Not set'} -> {phone_value or 'Not set'}", "Completed"))
    import streamlit as st
    st.session_state.staff_user["name"] = name
    return True, "Profile updated successfully."


def get_current_staff_activity(limit: int = 100):
    profile = get_current_staff_profile()
    with _connect() as db:
        rows = db.execute("SELECT timestamp,action,feature,description,status FROM staff_activity WHERE staff_id=? ORDER BY id DESC LIMIT ?",
                          (profile["staff_id"], max(1, min(int(limit), 500)))).fetchall()
        activity_rows = [dict(row) for row in rows]
        if profile["role"] == ADMIN:
            admin_rows = db.execute("SELECT timestamp,action,detail FROM admin_activity WHERE actor=? ORDER BY id DESC LIMIT ?",
                                    (profile["staff_id"], max(1, min(int(limit), 500)))).fetchall()
            activity_rows.extend({
                "timestamp": row["timestamp"],
                "action": row["action"],
                "feature": "Staff Administration",
                "description": row["detail"],
                "status": "Completed",
            } for row in admin_rows)
    return sorted(activity_rows, key=lambda item: item["timestamp"], reverse=True)[:limit]


def change_current_staff_password(current_password: str, new_password: str):
    """Verify the current credential and update only the authenticated user's hash."""
    profile = get_current_staff_profile()
    if not can_perform_action(profile["role"], "profile.change_own_password"):
        return False, "You do not have permission to change this password."
    if not password_meets_policy(new_password):
        return False, f"Use at least {_password_policy()} characters with uppercase, lowercase, and a number."
    with _connect() as db:
        row = db.execute("SELECT password_hash FROM staff WHERE staff_id=?", (profile["staff_id"],)).fetchone()
    if not row or not _valid(current_password, row["password_hash"]):
        return False, "Current password is incorrect."
    if _valid(new_password, row["password_hash"]):
        return False, "Choose a password different from your current password."
    timestamp = _now()
    with _connect() as db:
        result = db.execute("UPDATE staff SET password_hash=?,password_changed_at=?,updated_at=?,must_change_password=0 WHERE staff_id=? AND status='Active'",
                   (_hash(new_password), timestamp, timestamp, profile["staff_id"]))
        if result.rowcount != 1:
            return False, "This account is no longer active."
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)",
                   (profile["staff_id"], timestamp, "Password changed", "Account Security", "Changed account password", "Completed"))
    import streamlit as st
    st.session_state.staff_user["must_change_password"] = False
    return True, "Password changed successfully."


def accounts(status=None):
    init_db()
    with _connect() as db:
        selected = "id,full_name,staff_id,email,role,status,created_at,updated_at,last_login_at,password_changed_at,must_change_password,phone,department,job_title,branch,approved_at,approved_by,role_assigned_at,role_assigned_by,archived_at,archived_by"
        if status: rows = db.execute(f"SELECT {selected} FROM staff WHERE status=? ORDER BY created_at DESC", (status,)).fetchall()
        else: rows = db.execute(f"SELECT {selected} FROM staff ORDER BY created_at DESC").fetchall()
    return [dict(x) for x in rows]


def _temporary_password() -> str:
    length = max(32, _password_policy())
    characters = [
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.digits),
    ]
    alphabet = string.ascii_letters + string.digits
    characters.extend(secrets.choice(alphabet) for _ in range(length - len(characters)))
    secrets.SystemRandom().shuffle(characters)
    return "".join(characters)


def _is_active_administrator(actor: str) -> bool:
    """Resolve privileged account actions against the persisted active admin."""
    if not actor:
        return False
    signed_in = st.session_state.get("staff_user") or {}
    if (
        not st.session_state.get("authenticated")
        or signed_in.get("staff_id") != actor
        or signed_in.get("role") != ADMIN
    ):
        return False
    if not can_perform_action(ADMIN, "admin.manage_staff"):
        return False
    init_db()
    with _connect() as db:
        row = db.execute("SELECT role,status FROM staff WHERE staff_id=?", (actor,)).fetchone()
    return bool(row and row["role"] == ADMIN and row["status"] == "Active")


def create_staff_account(
    full_name: str,
    staff_id: str,
    email: str,
    role: str,
    actor: str,
    reason: str,
    phone: str = "",
    department: str = "",
    job_title: str = "",
    branch: str = "",
):
    """Create an active banking-role account with a one-time password handoff."""
    if not _is_active_administrator(actor) or not can_perform_action(ADMIN, "admin.create_staff_account"):
        return False, "Only an active System Administrator can create staff accounts.", None
    name, identifier, address = full_name.strip(), staff_id.strip(), email.strip().lower()
    optional_fields = {
        "phone": phone.strip(),
        "department": department.strip(),
        "job_title": job_title.strip(),
        "branch": branch.strip(),
    }
    if not name or len(name) > 120 or not identifier or len(identifier) > 60:
        return False, "Enter a Full Name and Staff ID within the allowed lengths.", None
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address):
        return False, "Enter a valid work email address.", None
    if role not in ROLES:
        return False, "Select one of the approved banking staff roles.", None
    if not reason or not reason.strip():
        return False, "Enter a reason for creating this staff account.", None
    if len(optional_fields["phone"]) > 40 or any(
        len(value) > 160 for key, value in optional_fields.items() if key != "phone"
    ):
        return False, "Contact and employment details exceed the allowed lengths.", None

    timestamp = _now()
    temporary_password = _temporary_password()
    try:
        with _connect() as db:
            if _staff_identity_exists(db, identifier, address):
                return False, "That Staff ID or work email is already registered.", None
            db.execute(
                "INSERT INTO staff(full_name,staff_id,email,password_hash,role,status,created_at,updated_at,"
                "must_change_password,password_changed_at,phone,department,job_title,branch,approved_at,"
                "approved_by,role_assigned_at,role_assigned_by) "
                "VALUES(?,?,?,?,?,'Active',?,?,1,NULL,?,?,?,?,?,?,?,?)",
                (
                    name, identifier, address, _hash(temporary_password), role, timestamp,
                    timestamp, optional_fields["phone"] or None, optional_fields["department"] or None,
                    optional_fields["job_title"] or None, optional_fields["branch"] or None,
                    timestamp, actor, timestamp, actor,
                ),
            )
            detail = json.dumps({
                "role": role,
                "status": "Active",
                "must_change_password": True,
                "reason": reason.strip(),
            }, sort_keys=True)
            _record_admin_activity(db, actor, "Staff account created", identifier, detail, timestamp)
    except sqlite3.IntegrityError:
        return False, "That Staff ID or work email is already registered.", None
    return (
        True,
        "Staff account created. Share the one-time temporary password through an approved private channel; it must be changed at first sign-in.",
        temporary_password,
    )


def record(actor, action, staff_id, detail=""):
    with _connect() as db:
        _record_admin_activity(db, actor, action, staff_id, detail)


def permanently_delete_staff_account(account_id: int, actor: str, confirmation: str, reason: str):
    """Delete only an unused pending/rejected account with no retained history."""
    if not _is_active_administrator(actor) or not can_perform_action(ADMIN, "admin.delete_staff_account"):
        return False, "Only an active System Administrator can remove staff accounts."
    if not reason or not reason.strip():
        return False, "Enter a reason for permanent deletion."
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        target = db.execute(
            "SELECT staff_id,full_name,role,status FROM staff WHERE id=?",
            (account_id,),
        ).fetchone()
        if not target:
            return False, "The staff account no longer exists."
        if target["role"] == ADMIN:
            return False, "System Administrator accounts cannot be permanently deleted here."
        if target["status"] not in {"Pending", "Rejected"}:
            return False, "Only unused Pending or Rejected accounts can be deleted; archive other accounts."
        if confirmation.strip() != target["staff_id"]:
            return False, "Type the exact Staff ID to confirm permanent deletion."

        references = (
            ("staff activity", "SELECT 1 FROM staff_activity WHERE staff_id=? LIMIT 1", (target["staff_id"],)),
            ("personal preferences", "SELECT 1 FROM staff_preferences WHERE staff_id=? LIMIT 1", (target["staff_id"],)),
            ("password reset history", "SELECT 1 FROM password_reset_requests WHERE staff_id=? LIMIT 1", (target["staff_id"],)),
            ("password reset tokens", "SELECT 1 FROM password_reset_tokens WHERE staff_id=? LIMIT 1", (target["staff_id"],)),
            ("support history", "SELECT 1 FROM support_requests WHERE staff_id=? LIMIT 1", (target["staff_id"],)),
            (
                "administrative audit history",
                "SELECT 1 FROM admin_activity WHERE staff_id=? OR actor=? LIMIT 1",
                (target["staff_id"], target["staff_id"]),
            ),
            (
                "staff approval or assignment history",
                "SELECT 1 FROM staff WHERE approved_by=? OR role_assigned_by=? OR archived_by=? LIMIT 1",
                (target["staff_id"], target["staff_id"], target["staff_id"]),
            ),
        )
        for label, query, parameters in references:
            if db.execute(query, parameters).fetchone():
                return False, f"Permanent deletion is blocked because {label} references this account. Archive it instead."

        db.execute("DELETE FROM staff WHERE id=?", (account_id,))
        detail = json.dumps({
            "full_name": target["full_name"],
            "previous_status": target["status"],
            "reason": reason.strip(),
            "retained_audit_record": True,
        }, ensure_ascii=False, sort_keys=True)
        _record_admin_activity(db, actor, "Staff account permanently deleted", target["staff_id"], detail)
    return True, "Unused account deleted. The administrative audit entry was retained."


def set_status(account_id, status, actor, reason=""):
    if not _is_active_administrator(actor) or not can_perform_action(ADMIN, "admin.manage_account_status"): return False
    if status not in {"Active", "Suspended", "Archived"} or not reason.strip(): return False
    with _connect() as db:
        row = db.execute("SELECT staff_id,role,status FROM staff WHERE id=?", (account_id,)).fetchone()
        eligible_previous = {"Active", "Suspended", "Archived"}
        allowed_transition = (
            row and row["status"] in eligible_previous and row["status"] != status
            and (status != "Suspended" or row["status"] == "Active")
            and (status != "Archived" or row["status"] in {"Active", "Suspended"})
            and (status != "Active" or row["status"] in {"Suspended", "Archived"})
        )
        if not row or row["role"] == ADMIN or not allowed_transition: return False
        timestamp = _now()
        if status == "Archived":
            db.execute("UPDATE staff SET status=?,archived_at=?,archived_by=?,updated_at=? WHERE id=?", (status, timestamp, actor, timestamp, account_id))
        else:
            db.execute("UPDATE staff SET status=?,archived_at=NULL,archived_by=NULL,updated_at=? WHERE id=?", (status, timestamp, account_id))
        detail = f"{row['status']} -> {status}; reason: {reason.strip()}"
        _record_admin_activity(db, actor, f"Account {status.lower()}", row["staff_id"], detail)
    return True


def update_staff_profile(account_id: int, fields: dict, actor: str, reason: str):
    """Admin-only edit for allowed staff directory fields; Staff ID is immutable."""
    if not _is_active_administrator(actor) or not can_perform_action(ADMIN, "admin.edit_staff_profile"):
        return False, "Only an active System Administrator can edit staff records."
    if not reason or not reason.strip():
        return False, "Enter a reason for this staff profile change."
    allowed = {"full_name", "email", "phone", "department", "job_title", "branch"}
    if not fields or set(fields) - allowed:
        return False, "The requested staff fields cannot be edited."
    values = {key: (str(value).strip() if value is not None else "") for key, value in fields.items()}
    if "email" in values:
        values["email"] = values["email"].lower()
    if "full_name" in values and not 1 <= len(values["full_name"]) <= 120:
        return False, "Full Name must contain 1 to 120 characters."
    if "email" in values and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", values["email"]):
        return False, "Enter a valid work email address."
    if any(len(value) > 160 for value in values.values()):
        return False, "Staff profile fields must contain 160 characters or fewer."
    if len(values.get("phone", "")) > 40:
        return False, "Phone number must contain 40 characters or fewer."
    with _connect() as db:
        current = db.execute("SELECT staff_id,full_name,email,phone,department,job_title,branch FROM staff WHERE id=?", (account_id,)).fetchone()
        if not current:
            return False, "The staff account no longer exists."
        if "email" in values:
            duplicate = db.execute("SELECT 1 FROM staff WHERE lower(email)=lower(?) AND id<>?", (values["email"], account_id)).fetchone()
            if duplicate:
                return False, "That work email is already assigned to another account."
        changes = {key: {"old": current[key] or "", "new": value} for key, value in values.items() if (current[key] or "") != value}
        if not changes:
            return False, "No profile changes were made."
        timestamp = _now()
        assignments = ",".join(f"{key}=?" for key in values)
        db.execute(f"UPDATE staff SET {assignments},updated_at=? WHERE id=?", (*values.values(), timestamp, account_id))
        detail = json.dumps({"changes": changes, "reason": reason.strip()}, ensure_ascii=False, sort_keys=True)
        _record_admin_activity(db, actor, "Staff profile updated", current["staff_id"], detail, timestamp)
    return True, "Staff profile updated and audited."


def approve(account_id, role, actor, reason=""):
    if role not in ROLES or not reason.strip() or not _is_active_administrator(actor): return False
    with _connect() as db:
        row = db.execute("SELECT staff_id FROM staff WHERE id=? AND status='Pending'", (account_id,)).fetchone()
        if not row: return False
        timestamp = _now()
        db.execute("UPDATE staff SET role=?,status='Active',approved_at=?,approved_by=?,role_assigned_at=?,role_assigned_by=?,updated_at=? WHERE id=?", (role, timestamp, actor, timestamp, actor, timestamp, account_id))
        _record_admin_activity(db, actor, "Registration approved", row["staff_id"], f"Pending / no role -> Active / {role}; reason: {reason.strip()}", timestamp)
    return True


def change_role(account_id, role, actor, reason=""):
    if role not in ROLES or not reason.strip() or not _is_active_administrator(actor): return False
    with _connect() as db:
        row = db.execute("SELECT staff_id,role,status FROM staff WHERE id=?", (account_id,)).fetchone()
        if not row or row["role"] == ADMIN or row["status"] not in {"Active", "Suspended"}: return False
        timestamp = _now()
        db.execute("UPDATE staff SET role=?,role_assigned_at=?,role_assigned_by=?,updated_at=? WHERE id=?", (role, timestamp, actor, timestamp, account_id))
        _record_admin_activity(db, actor, "Role changed", row["staff_id"], f"{row['role'] or 'Unassigned'} -> {role}; reason: {reason.strip()}", timestamp)
    return True


def reject(account_id, actor, reason=""):
    if not reason.strip() or not _is_active_administrator(actor): return False
    with _connect() as db:
        row = db.execute("SELECT staff_id FROM staff WHERE id=? AND status='Pending'", (account_id,)).fetchone()
        if not row: return False
        db.execute("UPDATE staff SET status='Rejected',updated_at=? WHERE id=?", (_now(), account_id))
        _record_admin_activity(db, actor, "Registration rejected", row["staff_id"], f"Pending -> Rejected; reason: {reason.strip()}")
    return True


def activity(limit=300):
    with _connect() as db:
        rows = [dict(r) for r in db.execute("SELECT id,timestamp,actor,actor_name,action,staff_id,detail FROM admin_activity ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    for row in rows:
        old_value, new_value, reason = "", "", ""
        try:
            structured = json.loads(row["detail"])
        except (json.JSONDecodeError, TypeError):
            structured = None
        if isinstance(structured, dict):
            changes = structured.get("changes", {})
            if changes:
                old_value = json.dumps({key: value.get("old") for key, value in changes.items()}, ensure_ascii=False)
                new_value = json.dumps({key: value.get("new") for key, value in changes.items()}, ensure_ascii=False)
            reason = structured.get("reason", "")
        else:
            detail = row.get("detail") or ""
            if "; reason: " in detail:
                detail, reason = detail.split("; reason: ", 1)
            if " -> " in detail:
                old_value, new_value = detail.split(" -> ", 1)
        row.update(previous_value=old_value, new_value=new_value, reason=reason)
    return rows


def request_password_reset(identifier: str):
    init_db()
    with _connect() as db:
        row = db.execute("SELECT staff_id FROM staff WHERE (lower(staff_id)=lower(?) OR lower(email)=lower(?)) AND status='Active'", (identifier.strip(), identifier.strip())).fetchone()
        if row:
            open_request = db.execute("SELECT 1 FROM password_reset_requests WHERE staff_id=? AND status='Pending'", (row["staff_id"],)).fetchone()
            if not open_request:
                db.execute("INSERT INTO password_reset_requests(staff_id,requested_at) VALUES(?,?)", (row["staff_id"], _now()))
    return "If the account exists, a reset request has been recorded for administrator-assisted identity verification. This application does not send email."


def reset_requests():
    with _connect() as db:
        return [dict(r) for r in db.execute("SELECT r.id,r.staff_id,r.requested_at,r.status,s.full_name,s.email FROM password_reset_requests r JOIN staff s ON s.staff_id=r.staff_id WHERE r.status='Pending' ORDER BY r.id").fetchall()]


def initiate_password_reset(request_id: int, actor: str):
    if not _is_active_administrator(actor) or not can_perform_action(ADMIN, "admin.initiate_password_reset"): return None
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    timestamp = datetime.now(timezone.utc)
    created_at = timestamp.isoformat(timespec="seconds")
    expires_at = (timestamp + timedelta(hours=1)).isoformat(timespec="seconds")
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT r.staff_id,s.status FROM password_reset_requests r JOIN staff s ON s.staff_id=r.staff_id WHERE r.id=? AND r.status='Pending'", (request_id,)).fetchone()
        if not row: return None
        if row["status"] != "Active": return None
        db.execute("UPDATE password_reset_tokens SET used_at=? WHERE staff_id=? AND used_at IS NULL", (created_at, row["staff_id"]))
        db.execute("INSERT INTO password_reset_tokens(staff_id,request_id,token_hash,created_at,expires_at) VALUES(?,?,?,?,?)", (row["staff_id"], request_id, token_hash, created_at, expires_at))
        db.execute("UPDATE password_reset_requests SET status='Issued' WHERE id=?", (request_id,))
        _record_admin_activity(
            db, actor, "Password reset initiated", row["staff_id"],
            "Single-use reset token created; expires in one hour; deliver through verified private channel; no email integration",
            created_at,
        )
    return token


def redeem_password_reset(identifier: str, token: str, new_password: str):
    """Redeem a one-time, expiring administrator-assisted token without temporary passwords."""
    if not identifier.strip() or not token.strip():
        return False, "Enter your Staff ID or work email and reset code."
    if not password_meets_policy(new_password):
        return False, f"Use at least {_password_policy()} characters with uppercase, lowercase, and a number."
    token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
    timestamp = _now()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT t.id,t.staff_id,t.request_id,s.status FROM password_reset_tokens t "
            "JOIN staff s ON s.staff_id=t.staff_id JOIN password_reset_requests r ON r.id=t.request_id "
            "WHERE t.token_hash=? AND t.used_at IS NULL AND t.expires_at>? AND r.status='Issued' "
            "AND (lower(s.staff_id)=lower(?) OR lower(s.email)=lower(?))",
            (token_hash, timestamp, identifier.strip(), identifier.strip()),
        ).fetchone()
        if not row or row["status"] != "Active":
            return False, "The reset code is invalid, expired, or unavailable. Request a new reset if needed."
        db.execute("UPDATE staff SET password_hash=?,password_changed_at=?,updated_at=?,must_change_password=0 WHERE staff_id=?", (_hash(new_password), timestamp, timestamp, row["staff_id"]))
        db.execute("UPDATE password_reset_tokens SET used_at=? WHERE id=?", (timestamp, row["id"]))
        db.execute("UPDATE password_reset_requests SET status='Completed' WHERE id=?", (row["request_id"],))
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)", (row["staff_id"], timestamp, "Password reset completed", "Account Security", "Completed one-time administrator-assisted password reset", "Completed"))
        _record_admin_activity(
            db, row["staff_id"], "Password reset completed", row["staff_id"],
            "Staff member redeemed a single-use administrator-assisted reset token",
            timestamp,
        )
    return True, "Password reset successfully. You can now sign in with your new password."


def submit_support_request(staff_id: str, subject: str, details: str):
    """Persist a user issue report for review in the administrator activity workspace."""
    from frontend.core.permissions import get_current_staff
    user = get_current_staff()
    if not user or user["staff_id"] != staff_id or not can_perform_action(user["role"], "support.submit"):
        raise PermissionError("Sign in to submit a support report for your account.")
    subject, details = subject.strip(), details.strip()
    if not subject or len(subject) > 120 or not details or len(details) > 2000:
        raise ValueError("Enter a subject and details within the displayed length limits.")
    with _connect() as db:
        db.execute("INSERT INTO support_requests(staff_id,submitted_at,subject,details) VALUES(?,?,?,?)", (staff_id, _now(), subject, details))
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)", (staff_id, _now(), "Support report submitted", "Help & Support", subject, "Completed"))


def get_support_requests(actor: str):
    if not _is_active_administrator(actor) or not can_perform_action(ADMIN, "support.review"):
        raise PermissionError("Only an active System Administrator can review support reports.")
    with _connect() as db:
        rows = db.execute("SELECT r.id,r.staff_id,s.full_name,r.submitted_at,r.subject,r.details,r.status FROM support_requests r JOIN staff s ON s.staff_id=r.staff_id ORDER BY r.id DESC LIMIT 500").fetchall()
    return [dict(row) for row in rows]


def update_support_request_status(request_id: int, status: str, actor: str, reason: str):
    if status not in {"In Review", "Resolved"} or not reason.strip() or not _is_active_administrator(actor) or not can_perform_action(ADMIN, "support.review"):
        return False
    with _connect() as db:
        row = db.execute("SELECT staff_id,status FROM support_requests WHERE id=?", (request_id,)).fetchone()
        if not row or row["status"] == "Resolved":
            return False
        db.execute("UPDATE support_requests SET status=? WHERE id=?", (status, request_id))
        _record_admin_activity(
            db, actor, "Support report status changed", row["staff_id"],
            f"{row['status']} -> {status}; reason: {reason.strip()}",
        )
    return True


def change_password(staff_id: str, password: str):
    try:
        profile = get_current_staff_profile()
    except PermissionError:
        return False, "Sign in before changing a password."
    if profile["staff_id"] != staff_id:
        return False, "You can change only your own password."
    if not can_perform_action(profile["role"], "profile.change_own_password"):
        return False, "You do not have permission to change this password."
    if not password_meets_policy(password):
        return False, f"Use at least {_password_policy()} characters with uppercase, lowercase, and a number."
    with _connect() as db:
        timestamp = _now()
        db.execute("UPDATE staff SET password_hash=?,password_changed_at=?,updated_at=?,must_change_password=0 WHERE staff_id=? AND status='Active'", (_hash(password), timestamp, timestamp, staff_id))
        db.execute("INSERT INTO staff_activity(staff_id,timestamp,action,feature,description,status) VALUES(?,?,?,?,?,?)",
                   (staff_id, timestamp, "Password changed", "Account Security", "Changed temporary password", "Completed"))
    return True, "Password changed successfully."
