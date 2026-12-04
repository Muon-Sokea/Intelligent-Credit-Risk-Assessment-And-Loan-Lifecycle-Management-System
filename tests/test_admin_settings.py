"""Persistent account administration, settings, configuration, and reset tests."""
import sqlite3
import sys
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from frontend.core import auth, permissions, settings_store


class _SessionState(dict):
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


def _install_identity(monkeypatch, role, staff_id):
    state = _SessionState({"authenticated": True, "staff_role": role,
                           "staff_user": {"role": role, "staff_id": staff_id, "name": staff_id}})
    fake_streamlit = SimpleNamespace(session_state=state)
    monkeypatch.setattr(auth, "st", fake_streamlit)
    monkeypatch.setattr(permissions, "st", fake_streamlit)
    return state


def _accounts(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    assert auth.create_first_admin("Admin One", "ADMIN-1", "admin@example.test", "AdminSecure123")[0]
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    assert auth.register("Staff One", "STAFF-1", "staff@example.test", "StaffSecure123")[0]
    assert auth.register("Staff Two", "STAFF-2", "staff2@example.test", "StaffSecure123")[0]
    staff = {row["staff_id"]: row for row in auth.accounts()}
    assert auth.approve(staff["STAFF-1"]["id"], "Loan Officer", "ADMIN-1", "Approved for testing")
    assert auth.approve(staff["STAFF-2"]["id"], "Credit Analyst", "ADMIN-1", "Approved for testing")
    return staff


def test_admin_staff_edit_archive_reactivate_and_audit(monkeypatch, tmp_path):
    staff = _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    target = staff["STAFF-1"]
    ok, _ = auth.update_staff_profile(target["id"], {
        "full_name": "Updated Staff", "email": "updated@example.test", "phone": "+855 12 555 555",
        "department": "Credit Operations", "job_title": "Loan Officer", "branch": "Phnom Penh",
    }, "ADMIN-1", "Corrected staff directory data")
    assert ok
    current = next(row for row in auth.accounts() if row["staff_id"] == "STAFF-1")
    assert current["email"] == "updated@example.test" and current["department"] == "Credit Operations"
    assert not auth.update_staff_profile(target["id"], {"email": "staff2@example.test"}, "ADMIN-1", "Duplicate email") [0]
    assert auth.set_status(target["id"], "Archived", "ADMIN-1", "Staff member left the organization")
    assert auth.authenticate("STAFF-1", "StaffSecure123")[0] is None
    assert auth.set_status(target["id"], "Active", "ADMIN-1", "Account restored after review")
    assert auth.authenticate("STAFF-1", "StaffSecure123")[0]["staff_id"] == "STAFF-1"
    assert not auth.set_status(staff["ADMIN-1"]["id"], "Suspended", "ADMIN-1", "Should be blocked")
    events = auth.activity()
    assert any(row["action"] == "Staff profile updated" for row in events)
    assert any(row["action"] == "Account archived" for row in events)
    assert any(row["action"] == "Account active" for row in events)


def test_admin_mutations_require_the_authenticated_admin(monkeypatch, tmp_path):
    staff = _accounts(monkeypatch, tmp_path)
    target = staff["STAFF-1"]
    unauthenticated = SimpleNamespace(session_state={"authenticated": False})
    monkeypatch.setattr(auth, "st", unauthenticated)
    monkeypatch.setattr(permissions, "st", unauthenticated)
    assert not auth.set_status(target["id"], "Suspended", "ADMIN-1", "Unauthorized attempt")
    assert not settings_store.save_system_configuration(
        {"organization_name": "Unauthorized"}, "ADMIN-1", "Unauthorized attempt"
    )[0]
    assert next(item for item in auth.accounts() if item["staff_id"] == "STAFF-1")["status"] == "Active"

    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    assert auth.set_status(target["id"], "Suspended", "ADMIN-1", "Approved status change")


def test_admin_can_create_a_role_limited_account_with_one_time_password(monkeypatch, tmp_path):
    _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    ok, message, temporary_password = auth.create_staff_account(
        "New Analyst", "STAFF-NEW", "new-analyst@example.test", "Credit Analyst",
        "ADMIN-1", "Approved hiring request", department="Credit", job_title="Analyst",
    )
    assert ok, message
    assert auth.password_meets_policy(temporary_password)
    account = next(item for item in auth.accounts() if item["staff_id"] == "STAFF-NEW")
    assert account["status"] == "Active"
    assert account["role"] == "Credit Analyst"
    assert account["must_change_password"] == 1
    assert auth.authenticate("STAFF-NEW", temporary_password)[0]["must_change_password"]
    with sqlite3.connect(auth.DB_PATH) as db:
        stored_hash = db.execute(
            "SELECT password_hash FROM staff WHERE staff_id='STAFF-NEW'"
        ).fetchone()[0]
    assert temporary_password not in stored_hash
    event = next(item for item in auth.activity() if item["staff_id"] == "STAFF-NEW")
    assert event["actor_name"] == "Admin One"
    assert temporary_password not in event["detail"]
    assert not auth.create_staff_account(
        "Duplicate", "staff-new", "duplicate@example.test", "Loan Officer",
        "ADMIN-1", "Duplicate ID",
    )[0]
    _install_identity(monkeypatch, "Loan Manager", "STAFF-1")
    assert not auth.create_staff_account(
        "Unauthorized", "STAFF-NO", "no@example.test", "Loan Officer",
        "ADMIN-1", "Should fail",
    )[0]


def test_permanent_delete_is_limited_to_unused_accounts_and_keeps_audit(monkeypatch, tmp_path):
    _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    assert auth.register("Unused Pending", "STAFF-DELETE", "delete@example.test", "StaffSecure123")[0]
    target = next(item for item in auth.accounts() if item["staff_id"] == "STAFF-DELETE")
    assert not auth.permanently_delete_staff_account(
        target["id"], "ADMIN-1", "wrong", "Remove unused registration"
    )[0]
    deleted, message = auth.permanently_delete_staff_account(
        target["id"], "ADMIN-1", "STAFF-DELETE", "Applicant withdrew registration"
    )
    assert deleted, message
    assert not any(item["staff_id"] == "STAFF-DELETE" for item in auth.accounts())
    deletion_event = next(
        item for item in auth.activity() if item["action"] == "Staff account permanently deleted"
    )
    assert deletion_event["staff_id"] == "STAFF-DELETE"
    assert deletion_event["actor_name"] == "Admin One"

    assert auth.register("Referenced Pending", "STAFF-REF", "ref@example.test", "StaffSecure123")[0]
    referenced = next(item for item in auth.accounts() if item["staff_id"] == "STAFF-REF")
    with auth._connect() as db:
        db.execute(
            "INSERT INTO staff_activity(staff_id,timestamp,action,feature,description) VALUES(?,?,?,?,?)",
            ("STAFF-REF", auth._now(), "Sign-in", "Authentication", "Historical event"),
        )
    allowed, reason = auth.permanently_delete_staff_account(
        referenced["id"], "ADMIN-1", "STAFF-REF", "Attempt to remove history"
    )
    assert not allowed and "activity" in reason
    assert any(item["staff_id"] == "STAFF-REF" for item in auth.accounts())


def test_personal_preferences_are_saved_per_staff_and_global_config_is_admin_only(monkeypatch, tmp_path):
    staff = _accounts(monkeypatch, tmp_path)
    state = _install_identity(monkeypatch, "Loan Officer", "STAFF-1")
    ok, message = settings_store.save_preferences({
        "theme": "Dark", "language": "English",
        "notifications": {"system_announcements": False, "application_assignments": False},
    })
    assert ok, message
    assert settings_store.get_preferences()["theme"] == "Dark"
    with sqlite3.connect(auth.DB_PATH) as db:
        stored = db.execute("SELECT preferences_json FROM staff_preferences WHERE staff_id='STAFF-1'").fetchone()
        assert stored and '"theme": "Dark"' in stored[0]
    _install_identity(monkeypatch, "Credit Analyst", "STAFF-2")
    assert settings_store.get_preferences()["theme"] == "Light"
    assert not settings_store.save_system_configuration({"organization_name": "Example Bank"}, "ADMIN-1", "Test change")[0]

    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    ok, message = settings_store.save_system_configuration({
        "organization_name": "Example Bank", "registration_enabled": False,
        "password_min_length": 12, "release_notes": "Initial release\nSettings improvements",
    }, "ADMIN-1", "Configure organization and access settings")
    assert ok, message
    saved = settings_store.get_system_configuration()
    assert saved["organization_name"] == "Example Bank" and saved["registration_enabled"] is False
    assert saved["release_notes"] == "Initial release\nSettings improvements"
    assert not settings_store.save_system_configuration(
        {"release_notes": "x" * 2001}, "ADMIN-1", "Invalid release notes"
    )[0]
    assert not settings_store.save_system_configuration(
        {"password_min_length": 9}, "ADMIN-1", "Reject weak password policy"
    )[0]
    assert not settings_store.save_system_configuration(
        {"password_min_length": 33}, "ADMIN-1", "Reject unsupported password policy"
    )[0]
    assert not settings_store.save_system_configuration(
        {"announcement_enabled": True}, "ADMIN-1", "Reject empty announcement"
    )[0]
    assert settings_store.get_system_configuration()["release_notes"] == "Initial release\nSettings improvements"
    assert not auth.register("New Staff", "STAFF-3", "new@example.test", "StrongPass123")[0]
    ok, _ = settings_store.save_system_configuration({"registration_enabled": True}, "ADMIN-1", "Reopen test registration")
    assert ok
    assert not auth.register("Weak Password", "STAFF-4", "weak@example.test", "ShortPass1")[0]
    ok, msg = auth.register("New Staff", "STAFF-3", "new@example.test", "StrongPass1234")
    assert ok and "submitted" in msg
    assert any(row["action"] == "System configuration updated" for row in auth.activity())


def test_system_health_reports_only_verified_or_unknown_statuses(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    health = settings_store.system_health()
    assert health["Application"].startswith("Unknown")
    assert health["Database"] == "Connected"
    assert health["Staff ID integrity"] == "Case-insensitive uniqueness enforced"
    assert health["Last successful database health check (UTC)"] != "Not available"
    assert health["ML service"].startswith(("Unknown", "Not configured"))
    assert health["Data service"].startswith(("Configured", "Not configured"))


def test_organization_logo_is_validated_persisted_audited_and_admin_only(monkeypatch, tmp_path):
    _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    image = BytesIO()
    Image.new("RGB", (8, 8), color=(20, 50, 90)).save(image, format="PNG")
    image_bytes = image.getvalue()
    ok, message = settings_store.save_organization_logo(
        image_bytes, "image/png", "ADMIN-1", "Set official organization logo"
    )
    assert ok, message
    assert settings_store.get_organization_logo()["content"] == image_bytes

    _install_identity(monkeypatch, "Loan Officer", "STAFF-1")
    assert not settings_store.save_organization_logo(
        image_bytes, "image/png", "ADMIN-1", "Unauthorized update"
    )[0]
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    assert not settings_store.save_organization_logo(
        b"not an image", "image/png", "ADMIN-1", "Invalid upload"
    )[0]
    assert settings_store.save_organization_logo(
        None, None, "ADMIN-1", "Remove outdated logo"
    )[0]
    assert settings_store.get_organization_logo() is None
    event = next(item for item in auth.activity() if item["action"] == "Organization logo updated")
    assert event["actor_name"] == "Admin One"


def test_archived_staff_cannot_read_or_save_personal_preferences(monkeypatch, tmp_path):
    staff = _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    assert auth.set_status(staff["STAFF-1"]["id"], "Archived", "ADMIN-1", "Access no longer required")

    _install_identity(monkeypatch, "Loan Officer", "STAFF-1")
    with pytest.raises(PermissionError):
        settings_store.get_preferences()
    assert not settings_store.save_preferences({
        "theme": "Dark", "language": "English", "notifications": {},
    })[0]


def test_password_change_is_authenticated_self_service(monkeypatch, tmp_path):
    _accounts(monkeypatch, tmp_path)
    fake = SimpleNamespace(session_state=_SessionState({
        "authenticated": True,
        "staff_role": "Loan Officer",
        "staff_user": {"role": "Loan Officer", "staff_id": "STAFF-1", "name": "Staff One"},
    }))
    monkeypatch.setattr(auth, "st", fake)
    monkeypatch.setattr(permissions, "st", fake)
    monkeypatch.setitem(sys.modules, "streamlit", fake)
    ok, _ = auth.change_current_staff_password("StaffSecure123", "UpdatedStaff123")
    assert ok
    assert auth.authenticate("STAFF-1", "StaffSecure123")[0] is None
    assert auth.authenticate("STAFF-1", "UpdatedStaff123")[0]["staff_id"] == "STAFF-1"
    assert auth.change_current_staff_password("StaffSecure123", "AnotherSecure123")[0] is False


def test_support_reports_are_persistent_and_admin_only(monkeypatch, tmp_path):
    _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, "Loan Officer", "STAFF-1")
    auth.submit_support_request("STAFF-1", "Settings question", "The appearance selection needs clarification.")
    with pytest.raises(PermissionError):
        auth.get_support_requests("ADMIN-1")
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    items = auth.get_support_requests("ADMIN-1")
    assert len(items) == 1 and items[0]["subject"] == "Settings question"
    assert auth.update_support_request_status(items[0]["id"], "In Review", "ADMIN-1", "Reviewing report")
    assert auth.get_support_requests("ADMIN-1")[0]["status"] == "In Review"


def test_reset_token_is_hashed_single_use_and_does_not_replace_password_until_redeemed(monkeypatch, tmp_path):
    staff = _accounts(monkeypatch, tmp_path)
    _install_identity(monkeypatch, auth.ADMIN, "ADMIN-1")
    assert "does not send email" in auth.request_password_reset("STAFF-1")
    request = next(item for item in auth.reset_requests() if item["staff_id"] == "STAFF-1")
    token = auth.initiate_password_reset(request["id"], "ADMIN-1")
    assert token and auth.authenticate("STAFF-1", "StaffSecure123")[0]
    assert auth.authenticate("STAFF-1", token)[0] is None
    with sqlite3.connect(auth.DB_PATH) as db:
        stored_hash = db.execute("SELECT token_hash FROM password_reset_tokens WHERE staff_id='STAFF-1'").fetchone()[0]
        assert stored_hash != token and len(stored_hash) == 64
    ok, _ = auth.redeem_password_reset("STAFF-1", token, "NewSecure1234")
    assert ok
    assert auth.authenticate("STAFF-1", "NewSecure1234")[0]
    assert not auth.redeem_password_reset("STAFF-1", token, "AnotherSecure123")[0]
    assert any(row["action"] == "Password reset initiated" for row in auth.activity())
