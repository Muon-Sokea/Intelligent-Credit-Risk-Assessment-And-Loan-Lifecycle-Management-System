"""Streamlit UI smoke coverage for shared authentication screens."""
from pathlib import Path
import sqlite3
from types import SimpleNamespace
import xml.etree.ElementTree as ET

from streamlit.testing.v1 import AppTest

from frontend.core import auth, permissions, settings_store
from frontend.components.branding import BRAND_LOGO_SVG, _load_brand_logo_data_uri
from frontend.core.state import STAFF_ROLES

APP = Path(__file__).resolve().parents[1] / "frontend" / "app.py"


def _admin_call(monkeypatch, staff_id, callback, *args):
    state = {
        "authenticated": True,
        "staff_role": auth.ADMIN,
        "staff_user": {"role": auth.ADMIN, "staff_id": staff_id},
    }
    fake_streamlit = SimpleNamespace(session_state=state)
    with monkeypatch.context() as patch:
        patch.setattr(auth, "st", fake_streamlit)
        patch.setattr(permissions, "st", fake_streamlit)
        return callback(*args)


def _staff_events(staff_id):
    with sqlite3.connect(auth.DB_PATH) as db:
        return db.execute("SELECT action FROM staff_activity WHERE staff_id=?", (staff_id,)).fetchall()


def test_shared_brand_logo_is_valid_svg_asset():
    assert BRAND_LOGO_SVG.is_file()
    root = ET.parse(BRAND_LOGO_SVG).getroot()
    assert root.attrib.get("viewBox") == "0 0 64 64"
    assert root.find("{http://www.w3.org/2000/svg}title").text == "FinGuard AI"
    assert _load_brand_logo_data_uri().startswith("data:image/svg+xml;base64,")


def test_staff_account_switch_loads_new_role_and_navigation(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    auth.create_first_admin("Setup Admin", "ADMIN-SWITCH", "admin-switch@example.test", "SecurePass123")
    accounts = {}
    for role, staff_id in (("Loan Officer", "SWITCH-LOAN"), ("Credit Analyst", "SWITCH-CREDIT")):
        assert auth.register(role, staff_id, f"{staff_id.lower()}@example.test", "SecurePass123")[0]
        account = next(item for item in auth.accounts() if item["staff_id"] == staff_id)
        assert _admin_call(monkeypatch, "ADMIN-SWITCH", auth.approve, account["id"], role, "ADMIN-SWITCH", "Role assigned for workflow test")
        accounts[role] = (staff_id, f"{staff_id.lower()}@example.test")

    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.text_input(key="login_identifier").set_value(accounts["Loan Officer"][0])
    app.text_input(key="login_password").set_value("SecurePass123")
    app.form_submit_button(key="login_submit").click().run()
    assert not app.exception
    assert app.session_state["staff_user"]["role"] == "Loan Officer"
    loan_links = {item.label for item in app.sidebar.page_link}
    assert loan_links == {"Dashboard", "Loan applications", "Debt analysis", "My Profile", "Settings", "Help & Support"}

    app.sidebar.button(key="sidebar_logout").click().run()
    assert not app.exception
    assert not app.session_state.get("authenticated", False)
    assert "staff_user" not in app.session_state
    app.text_input(key="login_identifier").set_value(accounts["Credit Analyst"][1])
    app.text_input(key="login_password").set_value("SecurePass123")
    app.form_submit_button(key="login_submit").click().run()
    assert not app.exception
    assert app.session_state["staff_user"]["role"] == "Credit Analyst"
    credit_links = {item.label for item in app.sidebar.page_link}
    assert credit_links == {"Dashboard", "Loan applications", "Credit assessment", "Debt analysis", "Banking analytics", "My Profile", "Settings", "Help & Support"}
    assert "login_password" not in app.session_state


def test_active_session_refreshes_role_after_administrator_reassignment(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    auth.create_first_admin("Setup Admin", "ADMIN-REFRESH", "admin-refresh@example.test", "SecurePass123")
    assert auth.register("Analyst", "ROLE-REFRESH", "role-refresh@example.test", "SecurePass123")[0]
    account = next(item for item in auth.accounts() if item["staff_id"] == "ROLE-REFRESH")
    assert _admin_call(monkeypatch, "ADMIN-REFRESH", auth.approve, account["id"], "Credit Analyst", "ADMIN-REFRESH", "Approved for role-refresh test")

    app = AppTest.from_file(str(APP), default_timeout=15).run()
    app.text_input(key="login_identifier").set_value("ROLE-REFRESH")
    app.text_input(key="login_password").set_value("SecurePass123")
    app.form_submit_button(key="login_submit").click().run()
    app.switch_page("app_pages/credit_assessment.py").run()
    assert not app.exception
    assert _admin_call(monkeypatch, "ADMIN-REFRESH", auth.change_role, account["id"], "Loan Officer", "ADMIN-REFRESH", "Role updated while user was signed in")

    app.run()
    assert not app.exception
    assert app.session_state["staff_user"]["role"] == "Loan Officer"
    assert {item.label for item in app.sidebar.page_link} == {
        "Dashboard", "Loan applications", "Debt analysis", "My Profile", "Settings", "Help & Support"
    }


def test_admin_directory_creates_a_staff_account_with_first_login_change(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    assert auth.create_first_admin("Directory Admin", "ADMIN-DIR", "admin-dir@example.test", "SecurePass123")[0]
    app = AppTest.from_file(str(APP), default_timeout=15)
    app.session_state["authenticated"] = True
    app.session_state["staff_role"] = auth.ADMIN
    app.session_state["staff_user"] = {
        "id": 1, "name": "Directory Admin", "staff_id": "ADMIN-DIR",
        "email": "admin-dir@example.test", "role": auth.ADMIN,
    }
    app.run()
    app.sidebar.button(key="admin_nav_staff_accounts").click().run()
    assert not app.exception
    app.text_input(key="admin_add_full_name").set_value("New Directory Staff")
    app.text_input(key="admin_add_staff_id").set_value("STAFF-DIR")
    app.text_input(key="admin_add_email").set_value("staff-dir@example.test")
    app.selectbox(key="admin_add_role").set_value("Loan Officer")
    app.text_input(key="admin_add_reason").set_value("Approved staffing request")
    app.checkbox(key="admin_add_confirmed").check()
    app.form_submit_button(key="admin_create_staff_submit").click().run()
    assert not app.exception
    account = next(item for item in auth.accounts() if item["staff_id"] == "STAFF-DIR")
    assert account["role"] == "Loan Officer" and account["must_change_password"] == 1
    assert app.code
    assert any("one-time temporary password" in item.value.lower() for item in app.warning)


def test_first_admin_setup_registration_and_pending_login(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")

    setup = AppTest.from_file(str(APP), default_timeout=15).run()
    assert not setup.exception
    assert any("Initial Administrator Setup" in item.value for item in setup.markdown)
    assert not any(button.key == "login_submit" for button in setup.form_submit_button)
    assert not setup.expander
    assert setup.text_input(key="setup_password").proto.type == 1  # Native Streamlit password visibility control is enabled.
    setup.text_input(key="setup_name").set_value("Setup Admin")
    setup.text_input(key="setup_id").set_value("ADMIN-UI")
    setup.text_input(key="setup_email").set_value("admin-ui@example.test")
    setup.text_input(key="setup_password").set_value("SecurePass123")
    setup.text_input(key="setup_confirm").set_value("SecurePass123")
    setup.button(key="setup_submit").click().run()
    assert not setup.exception
    assert setup.session_state["staff_user"]["role"] == auth.ADMIN
    assert any("created successfully" in item.value for item in setup.success)
    stored_admin = next(item for item in auth.accounts() if item["staff_id"] == "ADMIN-UI")
    assert stored_admin["status"] == "Active" and stored_admin["role"] == auth.ADMIN
    assert auth.has_admin()
    assert "FinGuard AI" in setup.sidebar.html[0].value
    setup.button(key="admin_nav_my_profile").click().run()
    assert not setup.exception
    assert any("Personal information" in item.value for item in setup.subheader)
    setup.sidebar.button(key="sidebar_logout").click().run()
    assert not setup.exception
    assert not setup.session_state.get("authenticated", False)
    assert "staff_user" not in setup.session_state
    assert "setup_password" not in setup.session_state
    assert any(button.key == "login_submit" for button in setup.form_submit_button)
    setup.text_input(key="login_identifier").set_value("ADMIN-UI")
    setup.text_input(key="login_password").set_value("SecurePass123")
    setup.form_submit_button(key="login_submit").click().run()
    assert not setup.exception
    assert setup.session_state["staff_user"]["role"] == auth.ADMIN
    assert any(button.key == "admin_nav_overview" for button in setup.sidebar.button)
    setup.sidebar.button(key="admin_nav_settings").click().run()
    assert not setup.exception and any(item.value == "Settings" for item in setup.title)
    setup.radio(key="personal_settings_section").set_value("About FinGuard AI").run()
    assert not setup.exception and any(item.value == "About FinGuard AI" for item in setup.title)
    setup.radio(key="personal_settings_section").set_value("Help & Support").run()
    assert not setup.exception and any(item.value == "Help & Support" for item in setup.title)
    setup.sidebar.button(key="admin_nav_system_configuration").click().run()
    assert not setup.exception and any(item.value == "System Configuration" for item in setup.title)
    setup.radio(key="system_config_section").set_value("System Information").run()
    assert not setup.exception
    setup.text_area(key="release_notes_0").set_value("Unconfirmed release notes")
    setup.text_input(key="release_notes_reason_0").set_value("Prepare release information")
    setup.form_submit_button(key="save_release_notes").click().run()
    assert not setup.exception and any("Confirm the release notes changes" in item.value for item in setup.error)
    assert settings_store.get_system_configuration()["release_notes"] == ""
    setup.form_submit_button(key="cancel_release_notes").click().run()
    assert not setup.exception and setup.text_area(key="release_notes_1").value == ""
    setup.text_area(key="release_notes_1").set_value("First release notes")
    setup.text_input(key="release_notes_reason_1").set_value("Publish release information")
    setup.checkbox(key="release_notes_confirm_1").set_value(True)
    setup.form_submit_button(key="save_release_notes").click().run()
    assert not setup.exception
    assert settings_store.get_system_configuration()["release_notes"] == "First release notes"
    setup.sidebar.button(key="admin_nav_overview").click().run()
    assert not setup.exception
    setup.session_state["handoff_messages"] = [{
        "id": "HO-ADMIN-1", "timestamp": "2026-12-02 00:00 UTC",
        "from_role": "Loan officer", "to_role": auth.ADMIN,
        "application_id": "FG-2026-0101", "subject": "Admin inbox test",
        "message": "Please review this internal staff handoff.",
        "target_page": "app_pages/dashboard.py", "target_slug": "dashboard", "read": False,
    }]
    assert any(button.key == "role_inbox_btn" for button in setup.sidebar.button)
    setup.sidebar.button(key="role_inbox_btn").click().run()
    assert not setup.exception
    assert any("Admin inbox test" in item.value for item in setup.markdown)
    setup.sidebar.button(key="sidebar_logout").click().run()
    assert not setup.exception
    assert not setup.session_state.get("authenticated", False)
    assert any(button.key == "register_link" for button in setup.button)

    reopened = AppTest.from_file(str(APP), default_timeout=15).run()
    assert not reopened.exception
    assert any(button.key == "login_submit" for button in reopened.form_submit_button)
    assert not any(button.key == "setup_link" for button in reopened.button)
    assert any(button.key == "register_link" for button in reopened.button)
    reopened.form_submit_button(key="forgot_password_link").click().run()
    assert not reopened.exception and any("Request Password Reset" in item.value for item in reopened.markdown)
    assert any(button.key == "reset_password_submit" for button in reopened.form_submit_button)
    assert reopened.button(key="reset_back").label == "Back to Login"
    reopened.button(key="reset_back").click().run()
    assert not reopened.exception and any(button.key == "login_submit" for button in reopened.form_submit_button)
    assert not any("Request Password Reset" in item.value for item in reopened.markdown)

    direct_setup = AppTest.from_file(str(APP), default_timeout=15)
    direct_setup.session_state["auth_view"] = "setup"
    direct_setup.run()
    assert not direct_setup.exception
    assert any(button.key == "login_submit" for button in direct_setup.form_submit_button)
    assert not any(item.label == "Administrator Staff ID" for item in direct_setup.text_input)

    registration = AppTest.from_file(str(APP), default_timeout=15).run()
    registration.button(key="register_link").click().run()
    assert not registration.exception
    assert registration.button(key="register_back").label == "Back to Login"
    registration.button(key="register_back").click().run()
    assert not registration.exception and any(button.key == "login_submit" for button in registration.form_submit_button)
    registration.button(key="register_link").click().run()
    assert not registration.exception
    registration.text_input(key="register_name").set_value("New Employee")
    registration.text_input(key="register_staff_id").set_value("STAFF-UI")
    registration.text_input(key="register_email").set_value("staff-ui@example.test")
    registration.text_input(key="register_password").set_value("SecurePass123")
    registration.text_input(key="register_confirm").set_value("SecurePass123")
    registration.button(key="register_submit").click().run()
    assert not registration.exception
    account = next(item for item in auth.accounts() if item["staff_id"] == "STAFF-UI")
    assert account["status"] == "Pending" and account["role"] is None
    registration.text_input(key="login_identifier").set_value("STAFF-UI")
    registration.text_input(key="login_password").set_value("SecurePass123")
    registration.form_submit_button(key="login_submit").click().run()
    assert not registration.exception
    assert any("awaiting administrator approval" in item.value for item in registration.error)

    admin_review = AppTest.from_file(str(APP), default_timeout=15).run()
    admin_review.text_input(key="login_identifier").set_value("ADMIN-UI")
    admin_review.text_input(key="login_password").set_value("SecurePass123")
    admin_review.form_submit_button(key="login_submit").click().run()
    assert not admin_review.exception
    assert admin_review.session_state["staff_user"]["role"] == auth.ADMIN
    admin_review.sidebar.button(key="admin_nav_pending_registrations").click().run()
    admin_review.selectbox(key=f"approve_role_{account['id']}").set_value("Loan Manager")
    admin_review.text_input(key=f"approve_reason_{account['id']}").set_value("Registration information reviewed and approved.")
    admin_review.button(key=f"approve_{account['id']}").click().run()
    assert not admin_review.exception
    approved = next(item for item in auth.accounts() if item["staff_id"] == "STAFF-UI")
    assert approved["status"] == "Active" and approved["role"] == "Loan Manager"
    assert any(item["action"] == "Registration approved" for item in auth.activity())
    registration.form_submit_button(key="login_submit").click().run()
    assert not registration.exception
    assert registration.session_state.get("authenticated") is True
    assert "login_password" not in registration.session_state
    staff_user = registration.session_state["staff_user"]
    banking = AppTest.from_file(str(APP), default_timeout=15)
    banking.session_state["authenticated"] = True
    banking.session_state["staff_user"] = staff_user
    banking.run()
    assert not banking.exception
    banking.switch_page("app_pages/profile.py").run()
    assert not banking.exception
    assert any("Personal information" in item.value for item in banking.subheader)
    assert any("New Employee" in item.value for item in banking.markdown)
    assert ("Signed in",) in _staff_events("STAFF-UI")

    banking.button(key="profile_edit_toggle").click().run()
    banking.text_input(key="profile_edit_full_name").set_value("Discarded Name")
    next(button for button in banking.form_submit_button if button.label == "Cancel").click().run()
    assert next(item for item in auth.accounts() if item["staff_id"] == "STAFF-UI")["full_name"] == "New Employee"
    banking.button(key="profile_edit_toggle").click().run()
    banking.text_input(key="profile_edit_full_name").set_value("Updated Employee")
    next(button for button in banking.form_submit_button if button.label == "Save Changes").click().run()
    assert not banking.exception
    assert next(item for item in auth.accounts() if item["staff_id"] == "STAFF-UI")["full_name"] == "Updated Employee"

    banking.switch_page("app_pages/settings.py").run()
    assert not banking.exception
    assert any(item.value == "Settings" for item in banking.title)
    next(item for item in banking.text_input if item.label == "Phone Number").set_value("+855 12 555 018")
    next(button for button in banking.form_submit_button if button.label == "Save Account Settings").click().run()
    assert not banking.exception
    assert next(item for item in auth.accounts() if item["staff_id"] == "STAFF-UI")["phone"] == "+855 12 555 018"
    assert ("Profile updated",) in _staff_events("STAFF-UI")

    banking.sidebar.button(key="sidebar_logout").click().run()
    assert not banking.exception
    assert not banking.session_state.get("authenticated", False)
    assert "staff_user" not in banking.session_state
    assert any(button.key == "login_submit" for button in banking.form_submit_button)
    assert any(button.key == "register_link" for button in banking.button)

    for index, role in enumerate(auth.ROLES, start=1):
        staff_id = f"STAFF-ROLE-{index}"
        auth.register(f"Profile {role}", staff_id, f"{staff_id.lower()}@example.test", "SecurePass123")
        role_account = next(item for item in auth.accounts() if item["staff_id"] == staff_id)
        assert _admin_call(monkeypatch, "ADMIN-UI", auth.approve, role_account["id"], role, "ADMIN-UI", "Role access test")
        role_app = AppTest.from_file(str(APP), default_timeout=15).run()
        login_identifier = staff_id if index % 2 else f"{staff_id.lower()}@example.test"
        role_app.text_input(key="login_identifier").set_value(login_identifier)
        role_app.text_input(key="login_password").set_value("SecurePass123")
        role_app.form_submit_button(key="login_submit").click().run()
        assert not role_app.exception
        assert role_app.session_state["staff_user"]["role"] == role
        assert "login_password" not in role_app.session_state
        role_user = role_app.session_state["staff_user"]
        assert "FinGuard AI" in role_app.sidebar.html[0].value
        assert any(role_user["name"] in item.value for item in role_app.sidebar.html)
        page_titles = {
            "dashboard": "Dashboard",
            "loan-applications": "Loan applications",
            "credit-assessment": "Credit assessment",
            "debt-analysis": "Debt analysis",
            "loan-management": "Loan management",
            "risk-monitoring": "Risk monitoring",
            "banking-analytics": "Banking analytics",
            "my-profile": "My Profile",
            "settings": "Settings",
            "about-finguard": "About FinGuard AI",
            "help-support": "Help & Support",
        }
        registered = {item["page_name"] for item in role_app._registered_pages.values()}
        role_definition = next(data for name, data in STAFF_ROLES.items() if name.lower() == role.lower())
        assert registered == {page_titles[page] for page in role_definition["pages"]}
        sidebar_links = {item.label for item in role_app.sidebar.page_link}
        assert sidebar_links == {page_titles[page] for page in role_definition["pages"]}
        page_files = {
            "dashboard": "dashboard.py",
            "loan-applications": "loan_applications.py",
            "credit-assessment": "credit_assessment.py",
            "debt-analysis": "debt_analysis.py",
            "loan-management": "loan_management.py",
            "risk-monitoring": "risk_monitoring.py",
            "banking-analytics": "banking_analytics.py",
            "my-profile": "profile.py",
            "settings": "settings.py",
            "about-finguard": "about.py",
            "help-support": "help_support.py",
        }
        for page in role_definition["pages"]:
            role_app.switch_page(f"app_pages/{page_files[page]}").run()
            assert not role_app.exception, f"{role} could not open {page}"
        role_app.session_state["personal_settings_section"] = "Security"
        role_app.switch_page("app_pages/settings.py").run()
        assert any(item.label == "Current Password" for item in role_app.text_input), f"{role} could not open Settings security controls"
        assert any("Recent sign-in activity" in item.value for item in role_app.markdown), f"{role} cannot view recent sign-in activity"
        role_app.switch_page("app_pages/profile.py").run()
        assert not role_app.exception
        assert any(role in item.value for item in role_app.markdown)
        role_app.sidebar.button(key="sidebar_logout").click().run()
        assert not role_app.exception
        assert not role_app.session_state.get("authenticated", False)
        assert "staff_user" not in role_app.session_state
        if index == 1:
            role_app.switch_page("app_pages/profile.py").run()
            assert not role_app.exception
            assert not role_app.session_state.get("authenticated", False)
            assert any(button.key == "login_submit" for button in role_app.form_submit_button)
