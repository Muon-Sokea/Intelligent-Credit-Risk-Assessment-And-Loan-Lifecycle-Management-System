"""FinGuard AI authenticated Streamlit application entry point."""
from __future__ import annotations

import sys
from pathlib import Path

# Add the project root directory to Python's module search path
PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import re
import streamlit as st

from frontend.core import auth
from frontend.core.state import STAFF_ROLES, init_session_state
from frontend.core.permissions import pages_for_role
from frontend.components.assistive_network import render_assistive_touch
from frontend.components.branding import (
    render_admin_khmer_theme,
    render_auth_branding,
    render_page_banner,
    render_sidebar_brand,
)
from frontend.components.handoff import render_role_inbox
from frontend.components.profile import render_profile_page
from frontend.components.sidebar import render_admin_navigation, render_sidebar_account, render_staff_navigation

st.set_page_config(page_title="FinGuard AI", page_icon=":material/account_balance:", layout="wide", initial_sidebar_state="expanded")
auth.init_db()
if st.session_state.pop("_clear_auth_form_state_on_next_run", False):
    auth.clear_auth_form_state()


def _password_rules(password: str) -> bool:
    return auth.password_meets_policy(password)


def _render_auth_styles():
    st.html("""
    <style>
      .stApp:has(.st-key-auth-layout) { background:#F4F7FB; }
      .stApp:has(.st-key-auth-layout) header[data-testid="stHeader"] { background:transparent; }
      .stApp:has(.st-key-auth-layout) section[data-testid="stMain"] > div { padding:0 1.25rem 1.5rem; }
      .stApp:has(.st-key-auth-layout) [data-testid="stSidebar"] { display:none; }
      .stApp:has(.st-key-auth-layout) [data-testid="stMainBlockContainer"] { max-width:100%; padding-top:.25rem; }
      .st-key-auth-layout { min-height:calc(100vh - 1.75rem); display:flex; align-items:center; justify-content:center; }
      .st-key-auth-layout > div[data-testid="stVerticalBlock"] { width:100%; align-items:center; gap:.65rem; }
      .st-key-auth-brand { width:min(100%,480px); text-align:center; margin:0 auto .2rem; }
      .st-key-auth-card { width:min(100%,480px); margin:0 auto; padding:2rem 2.15rem 1.65rem; background:#fff; border:1px solid #E2E8F0; border-radius:16px; box-shadow:0 12px 34px rgba(15,35,66,.09); }
      .st-key-auth-card > div[data-testid="stVerticalBlock"] { gap:.55rem; }
      .st-key-auth-brand h1 { color:#102A50; font-size:1.55rem; letter-spacing:-.035em; margin:.45rem 0 .1rem; }
      .st-key-auth-brand p { color:#64748B; font-size:.88rem; margin:0; }
      .auth-brand-lockup img { display:block; width:58px; height:58px; margin:0 auto .55rem; }
      .st-key-auth-card h2 { color:#102A50; font-size:1.45rem; margin:0; letter-spacing:-.025em; }
      .st-key-auth-card [data-testid="stCaptionContainer"] { color:#64748B; }
      .st-key-auth-card label, .st-key-auth-card [data-testid="stMarkdownContainer"] p { color:#334155; }
      .st-key-auth-card [data-baseweb="input"] { min-height:46px; border:1px solid #CBD5E1; border-radius:8px; background:#fff; }
      .st-key-auth-card [data-baseweb="input"]:focus-within { border-color:#1B3A6B; box-shadow:0 0 0 3px rgba(27,58,107,.12); }
      .st-key-auth-card [data-baseweb="input"] input { min-height:44px; font-size:.94rem; }
      input[type="password"]::-ms-reveal, input[type="password"]::-ms-clear { display:none !important; }
      .st-key-auth-card [data-testid="InputInstructions"] { display:none !important; }
      .st-key-auth-card [data-testid="stTextInput"] label { font-size:.84rem; font-weight:600; margin-bottom:.3rem; }
      .st-key-auth-card [data-testid="stButton"] button, .st-key-auth-card [data-testid="stFormSubmitButton"] button { min-height:46px; border-radius:8px; font-weight:600; }
      .st-key-auth-card .st-key-reset_password_submit { width:calc(100% + 27.6px) !important; max-width:none !important; flex-shrink:0; margin-left:-13.8px; }
      .st-key-auth-card button[kind="primaryFormSubmit"], .st-key-auth-card button[kind="primary"] { background:#173B6C; border-color:#173B6C; color:#fff !important; }
      .st-key-auth-card button[kind="primaryFormSubmit"] *, .st-key-auth-card button[kind="primary"] * { color:#fff !important; }
      .st-key-auth-card [data-testid="stCheckbox"] label { font-size:.82rem; }
      .st-key-auth-login-actions [data-testid="stButton"] button, .st-key-auth-login-actions [data-testid="stFormSubmitButton"] button, .st-key-auth-register-link [data-testid="stButton"] button, .st-key-auth-setup-link [data-testid="stButton"] button { border:0; background:transparent; padding:.2rem .1rem; color:#1B3A6B; font-size:.82rem; min-height:32px; }
      .st-key-auth-login-actions [data-testid="stButton"] button:hover, .st-key-auth-login-actions [data-testid="stFormSubmitButton"] button:hover, .st-key-auth-register-link [data-testid="stButton"] button:hover, .st-key-auth-setup-link [data-testid="stButton"] button:hover { color:#102A50; text-decoration:underline; }
      .st-key-auth-back-to-login { align-items:center; margin-top:.3rem; }
      .st-key-auth-back-to-login [data-testid="stButton"] button { min-height:32px; border:0; border-radius:0; background:transparent; box-shadow:none; padding:.2rem .35rem; color:#1B3A6B; font-size:.86rem; font-weight:500; }
      .st-key-auth-back-to-login [data-testid="stButton"] button:hover { border:0; background:transparent; color:#102A50; text-decoration:underline; }
      .st-key-auth-back-to-login [data-testid="stButton"] button:focus-visible { outline:2px solid #1B3A6B; outline-offset:2px; }
      @media (max-width:600px) {
        .stApp:has(.st-key-auth-layout) section[data-testid="stMain"] > div { padding:0 .7rem 1rem; }
        .st-key-auth-layout { min-height:calc(100dvh - 1rem); align-items:flex-start; padding-top:5vh; }
        .st-key-auth-card { padding:1.5rem 1.15rem 1.25rem; border-radius:13px; box-shadow:0 8px 24px rgba(15,35,66,.08); }
        .st-key-auth-brand h1 { font-size:1.35rem; }
      }
    </style>
    """)


def _render_back_to_login(button_key: str) -> None:
    with st.container(key="auth-back-to-login"):
        if st.button(
            "Back to Login",
            key=button_key,
            type="tertiary",
            icon=":material/arrow_back:",
            icon_position="left",
            width="content",
        ):
            st.session_state.auth_view = "login"
            st.rerun()


def _auth_screen():
    _render_auth_styles()
    setup_available = not auth.has_admin()
    view = "setup" if setup_available else st.session_state.get("auth_view", "login")
    if setup_available:
        st.session_state.auth_view = "setup"
    if view == "setup" and not setup_available:
        st.session_state.auth_view = "login"
        st.session_state.auth_notice = "Initial administrator setup has already been completed. Sign in to continue."
        st.rerun()

    with st.container(key="auth-layout"):
        with st.container(key="auth-brand"):
            render_auth_branding()
        with st.container(key="auth-card"):
            if view == "login":
                st.markdown("## Welcome Back")
                st.caption("Sign in to access your staff workspace.")
                notice = st.session_state.pop("auth_notice", None)
                if notice: st.success(notice)
                account_notice = st.session_state.pop("auth_error_notice", None)
                if account_notice: st.error(account_notice)
                with st.form("login_form", clear_on_submit=False):
                    identifier = st.text_input(
                        "Staff ID or Work Email",
                        key="login_identifier",
                        placeholder="Enter your Staff ID or work email",
                        autocomplete="username",
                    )
                    with st.container(key="login-pass-field"):
                        password = st.text_input(
                            "Password",
                            type="password",
                            key="login_password",
                            placeholder="Enter your password",
                            autocomplete="current-password",
                        )
                    with st.container(key="auth-login-actions"):
                        left, right = st.columns(2, vertical_alignment="center")
                        left.checkbox("Remember Me", key="remember_me")
                        forgot_requested = right.form_submit_button(
                            "Forgot Password",
                            key="forgot_password_link",
                            type="tertiary",
                            width="stretch",
                        )
                    sign_in = st.form_submit_button("Sign In", type="primary", width="stretch", key="login_submit")
                if forgot_requested:
                    st.session_state.auth_view = "forgot"
                    st.rerun()
                if sign_in:
                    if not identifier.strip() or not password: st.error("Please enter your Staff ID/email and password.")
                    else:
                        user, error = auth.authenticate(identifier, password)
                        if error: st.error(error)
                        else:
                            st.session_state["_clear_auth_form_state_on_next_run"] = True
                            st.session_state.staff_user = user
                            st.session_state.staff_role = user["role"]
                            st.session_state.authenticated = True
                            st.session_state.auth_view = None
                            st.rerun()
                with st.container(key="auth-register-link"):
                    if auth.is_registration_enabled():
                        if st.button("Register for staff access", key="register_link", width="stretch"):
                            st.session_state.auth_view = "register"
                            st.rerun()
                    else:
                        st.caption("Staff registration is temporarily closed by the System Administrator.")
            elif view == "register":
                st.markdown("## Create Staff Account")
                st.caption("Submit your details for administrator approval and role assignment.")
                name = st.text_input("Full Name", key="register_name")
                staff_id = st.text_input("Staff ID", key="register_staff_id")
                email = st.text_input("Work Email", key="register_email")
                with st.container(key="register-pass-field"):
                    password = st.text_input("Password", type="password", key="register_password")
                    st.caption(f"At least {auth._password_policy()} characters, with uppercase and lowercase letters and a number.")
                with st.container(key="register-confirm-field"):
                    confirm = st.text_input("Confirm Password", type="password", key="register_confirm")
                if st.button("Create Account", type="primary", width="stretch", key="register_submit"):
                    if not all(x.strip() for x in (name, staff_id, email, password, confirm)): st.error("Complete all fields.")
                    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()): st.error("Enter a valid work email.")
                    elif not _password_rules(password): st.error(f"Use at least {auth._password_policy()} characters with uppercase, lowercase, and a number.")
                    elif password != confirm: st.error("Passwords do not match.")
                    else:
                        ok, msg = auth.register(name, staff_id, email, password)
                        if ok:
                            st.session_state["_clear_auth_form_state_on_next_run"] = True
                            st.session_state.auth_notice = "Your registration has been submitted successfully. Your account is waiting for administrator approval. You will be able to access FinGuard AI after your account has been approved and assigned a role."
                            st.session_state.auth_view = "login"
                            st.rerun()
                        else: st.error(msg)
                _render_back_to_login("register_back")

            elif view == "forgot":
                st.markdown("## Request Password Reset")
                st.caption("An administrator will verify your identity and provide a single-use reset code through an approved private channel. This application does not send email.")
                identifier = st.text_input("Staff ID or Work Email", key="reset_identifier")
                if st.button("Submit Reset Request", type="primary", width="stretch", key="reset_submit"):
                    if not identifier.strip(): st.error("Enter your Staff ID or work email.")
                    else: st.success(auth.request_password_reset(identifier))
                with st.form("redeem_password_reset", clear_on_submit=True):
                    st.markdown("#### Redeem an administrator-issued code")
                    reset_identifier = st.text_input("Staff ID or Work Email", key="reset_redeem_identifier")
                    reset_token = st.text_input("Single-use Reset Code", type="password", key="reset_token")
                    reset_password = st.text_input("New Password", type="password", key="reset_new_password")
                    reset_confirm = st.text_input("Confirm New Password", type="password", key="reset_confirm_password")
                    redeem = st.form_submit_button("Reset Password", type="primary", width="stretch", key="reset_password_submit")
                if redeem:
                    if reset_password != reset_confirm:
                        st.error("New password and confirmation do not match.")
                    else:
                        ok, message = auth.redeem_password_reset(reset_identifier, reset_token, reset_password)
                        if ok:
                            st.session_state.auth_notice = message
                            st.session_state.auth_view = "login"
                            st.rerun()
                        else:
                            st.error(message)
                _render_back_to_login("reset_back")

            elif view == "setup" and setup_available:
                st.markdown("## Initial Administrator Setup")
                st.caption("Set up the first System Administrator account to configure staff access and manage the FinGuard AI system.")
                st.info("This is a one-time initialization process. After the first administrator is created, setup is permanently disabled.")
                name = st.text_input("Full Name", key="setup_name")
                staff_id = st.text_input("Administrator Staff ID", key="setup_id")
                email = st.text_input("Work Email", key="setup_email")
                with st.container(key="admin-pass-field"):
                    pw = st.text_input("Password", type="password", key="setup_password")
                    st.caption(f"At least {auth._password_policy()} characters, with uppercase and lowercase letters and a number.")
                with st.container(key="admin-confirm-field"):
                    confirm = st.text_input("Confirm Password", type="password", key="setup_confirm")
                if st.button("Create Administrator Account", type="primary", width="stretch", key="setup_submit"):
                    if not all(x.strip() for x in (name, staff_id, email, pw, confirm)): st.error("Complete all fields.")
                    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()): st.error("Enter a valid work email.")
                    elif not _password_rules(pw): st.error(f"Use at least {auth._password_policy()} characters with uppercase, lowercase, and a number.")
                    elif pw != confirm: st.error("Passwords do not match.")
                    else:
                        ok, msg = auth.create_first_admin(name, staff_id, email, pw)
                        if ok:
                            user, _ = auth.authenticate(staff_id, pw)
                            st.session_state["_clear_auth_form_state_on_next_run"] = True
                            st.session_state.staff_user = user
                            st.session_state.staff_role = auth.ADMIN
                            st.session_state.authenticated = True
                            st.session_state.auth_view = None
                            st.session_state.admin_setup_notice = "Your System Administrator account has been created successfully."
                            st.rerun()
                        elif auth.has_admin():
                            st.session_state.auth_view = "login"
                            st.session_state.auth_notice = "Administrator setup was completed in another session. Please sign in."
                            st.rerun()
                        else: st.error(msg)

    if view == "login":
        st.caption("Administrator recovery and replacement require the organization’s authorized IT/owner process and are not available through public registration.")


def _admin_workspace(user):
    from datetime import date
    import pandas as pd
    from frontend.components.settings import render_settings_page
    from frontend.components.system_pages import render_about_page, render_help_page, render_system_configuration_page
    from frontend.core.permissions import FEATURE_ACCESS, ROLE_DESCRIPTIONS, normalize_role
    from frontend.core.settings_store import get_system_configuration

    with st.sidebar:
        render_sidebar_brand()
        section = render_admin_navigation()
        render_role_inbox(auth.ADMIN)
        render_sidebar_account(user["name"], auth.ADMIN)

    render_page_banner(
        section if section != "Overview" else "System Administration",
        "System Administrator",
        f"Signed in as {user['name']} · {user['staff_id']} · Staff Governance & System Administration",
    )
    render_admin_khmer_theme()
    setup_notice = st.session_state.pop("admin_setup_notice", None)
    if setup_notice:
        st.success(setup_notice)
    system_settings = get_system_configuration()
    if system_settings["announcement_enabled"] and system_settings["announcement_message"].strip():
        st.info(system_settings["announcement_message"])

    people = auth.accounts()
    pending = [p for p in people if p["status"] == "Pending"]
    active = [p for p in people if p["status"] == "Active"]
    suspended = [p for p in people if p["status"] == "Suspended"]
    archived = [p for p in people if p["status"] == "Archived"]

    if section == "Overview":
        st.subheader("Administration Overview", icon=":material/admin_panel_settings:")
        st.caption("Staff access, registration, and administrative activity at a glance.")
        counts = [len(people), len(active), len(pending), len(suspended), len(archived)]
        with st.grid(5, gap="medium"):
            for label, value in zip(("Staff Accounts", "Active", "Pending", "Suspended", "Archived"), counts):
                st.metric(label, value, border=True, height="stretch")
        role_counts = {role: sum(1 for person in people if person["role"] == role) for role in (*auth.ROLES, auth.ADMIN)}
        left, right = st.columns([1, 1.5], gap="medium")
        with left:
            with st.container(border=True):
                st.markdown("**Staff by role**")
                st.dataframe([{"Role": role, "Staff accounts": count} for role, count in role_counts.items()], hide_index=True, width="stretch")
        with right:
            with st.container(border=True):
                st.markdown("**Role distribution**")
                st.bar_chart(pd.DataFrame({"Role": list(role_counts), "Staff": list(role_counts.values())}).set_index("Role"), height=250)
        with st.container(border=True):
            st.markdown("**Recent administrative activity**")
            st.dataframe(auth.activity(8), hide_index=True, width="stretch")
        st.markdown("**Quick actions**")
        q1, q2, q3, q4 = st.columns(4)
        for col, label, key, destination in (
            (q1, "Staff Accounts", "quick_staff", "Staff Accounts"),
            (q2, "Pending Registrations", "quick_pending", "Pending Registrations"),
            (q3, "Manage Roles", "quick_roles", "Role Management"),
            (q4, "Administrative Activity", "quick_activity", "Administrative Activity"),
        ):
            if col.button(label, key=key, width="stretch"):
                st.session_state.admin_navigation_section = destination
                st.rerun()

    elif section == "Pending Registrations":
        st.subheader("Pending Registrations", icon=":material/person_add:")
        st.caption("Review submitted staff details, assign a banking role, and record your approval or rejection reason.")
        search = st.text_input("Search registrations", placeholder="Name, Staff ID, or email", icon=":material/search:", key="pending_search")
        results = [p for p in pending if search.lower() in f"{p['full_name']} {p['staff_id']} {p['email']}".lower()]
        if not results:
            st.info("No pending registrations match the search.")
        for p in results:
            with st.container(border=True):
                h_l, h_r = st.columns([4, 1], vertical_alignment="center")
                h_l.markdown(f"**{p['full_name']}** · `{p['staff_id']}` · {p['email']} · Registered {p['created_at'][:10]}")
                with h_r:
                    with st.container(horizontal=True, horizontal_alignment="right"):
                        st.badge("Pending", color="orange")
                role = st.selectbox("Assign role", auth.ROLES, key=f"approve_role_{p['id']}")
                reason = st.text_input("Approval / rejection reason", key=f"approve_reason_{p['id']}", placeholder="Required; recorded in Administrative Activity")
                x, y = st.columns(2)
                if x.button("Approve and Assign Role", key=f"approve_{p['id']}", type="primary"):
                    if not reason.strip(): st.error("Enter the approval reason.")
                    elif auth.approve(p["id"], role, user["staff_id"], reason): st.success("Registration approved and role assigned."); st.rerun()
                    else: st.error("The registration could not be approved. Confirm the account is still pending.")
                confirm = y.checkbox("Confirm rejection", key=f"confirm_reject_{p['id']}")
                if y.button("Reject Registration", key=f"reject_{p['id']}", disabled=not confirm):
                    if not reason.strip(): st.error("Enter the rejection reason.")
                    elif auth.reject(p["id"], user["staff_id"], reason): st.success("Registration rejected."); st.rerun()
                    else: st.error("The registration could not be rejected.")

    elif section in ("Staff Accounts", "Role Management"):
        st.subheader(section)
        if section == "Staff Accounts":
            refresh_col, _ = st.columns([1, 4])
            if refresh_col.button("Refresh Staff List", key="refresh_staff_directory"):
                st.rerun()
            with st.expander("Add Staff Account"):
                with st.form("admin_create_staff_account", clear_on_submit=True):
                    add_name = st.text_input("Full Name", max_chars=120, key="admin_add_full_name")
                    add_staff_id = st.text_input("Staff ID", max_chars=60, key="admin_add_staff_id")
                    add_email = st.text_input("Work Email", key="admin_add_email")
                    add_role = st.selectbox("Assign Role", auth.ROLES, key="admin_add_role")
                    add_phone = st.text_input("Phone Number", max_chars=40, key="admin_add_phone")
                    add_department = st.text_input("Department", max_chars=160, key="admin_add_department")
                    add_job_title = st.text_input("Position", max_chars=160, key="admin_add_job_title")
                    add_branch = st.text_input("Branch", max_chars=160, key="admin_add_branch")
                    add_reason = st.text_input("Reason for account creation", key="admin_add_reason")
                    add_confirmed = st.checkbox("Confirm creation of this staff account", key="admin_add_confirmed")
                    add_submitted = st.form_submit_button(
                        "Create Staff Account", type="primary", key="admin_create_staff_submit"
                    )
                if add_submitted:
                    if not add_confirmed:
                        st.error("Confirm the staff account creation before continuing.")
                    else:
                        created, message, temporary_password = auth.create_staff_account(
                            add_name, add_staff_id, add_email, add_role, user["staff_id"],
                            add_reason, add_phone, add_department, add_job_title, add_branch,
                        )
                        (st.success if created else st.error)(message)
                        if created:
                            st.warning("One-time temporary password. Share it only through an approved private channel; it is not stored in plaintext and must be changed at first sign-in.")
                            st.code(temporary_password)
                            people = auth.accounts()

        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
            query = c1.text_input("Search staff", placeholder="Staff ID, name, or work email", icon=":material/search:", key="directory_search")
            role_values = ["All"] + list(auth.ROLES) + [auth.ADMIN]
            role_filter = c2.selectbox("Role", role_values, key="directory_role")
            status_values = ["All", "Pending", "Active", "Rejected", "Suspended", "Archived"]
            status_filter = c3.selectbox("Account status", status_values, key="directory_status")
            departments = ["All"] + sorted({p["department"] for p in people if p.get("department")})
            department_filter = c4.selectbox("Department", departments, key="directory_department")
        shown = [p for p in people
                 if query.lower() in f"{p['full_name']} {p['staff_id']} {p['email']}".lower()
                 and (role_filter == "All" or p["role"] == role_filter)
                 and (status_filter == "All" or p["status"] == status_filter)
                 and (department_filter == "All" or p.get("department") == department_filter)]
        rows_per_page = 25
        page_count = max(1, (len(shown) + rows_per_page - 1) // rows_per_page)
        page_number = st.number_input("Directory page", min_value=1, max_value=page_count, value=1, step=1, key="directory_page")
        start_idx = (page_number - 1) * rows_per_page
        visible = shown[start_idx:start_idx + rows_per_page]
        if visible:
            table_fields = ("staff_id", "full_name", "email", "phone", "department", "role", "status", "created_at", "last_login_at")
            st.dataframe([{key: person.get(key) for key in table_fields} for person in visible], hide_index=True, width="stretch")
            choice = st.selectbox("Open staff profile", visible, format_func=lambda p: f"{p['full_name']} · {p['staff_id']} · {p['status']}", key="directory_selected")
            status_badge_color = {
                "Active": "green",
                "Pending": "orange",
                "Suspended": "red",
                "Archived": "gray",
                "Rejected": "gray",
            }.get(choice["status"], "blue")
            p_head_l, p_head_r = st.columns([3.5, 1.5], vertical_alignment="center")
            p_head_l.markdown(f"### {choice['full_name']} · `{choice['staff_id']}`")
            with p_head_r:
                with st.container(horizontal=True, horizontal_alignment="right"):
                    st.badge(choice["status"], color=status_badge_color)
                    if choice.get("role"):
                        st.badge(choice["role"], color="blue")
            detail_tabs = st.tabs(["Personal & Employment", "Role & Access", "Activity", "Account Actions"])
            with detail_tabs[0]:
                info1, info2 = st.columns(2)
                info1.markdown("\n\n".join([f"**Work email** \n{choice['email']}", f"**Phone** \n{choice.get('phone') or 'Not recorded'}", f"**Department** \n{choice.get('department') or 'Not recorded'}"]))
                info2.markdown("\n\n".join([f"**Job title** \n{choice.get('job_title') or 'Not recorded'}", f"**Branch** \n{choice.get('branch') or 'Not recorded'}", f"**Registration date** \n{choice.get('created_at') or 'Not recorded'}"]))
                with st.expander("Edit permitted staff information"):
                    with st.form(f"edit_staff_{choice['id']}"):
                        edit_name = st.text_input("Full Name", value=choice["full_name"])
                        edit_email = st.text_input("Work Email", value=choice["email"])
                        edit_phone = st.text_input("Phone Number", value=choice.get("phone") or "")
                        edit_department = st.text_input("Department", value=choice.get("department") or "")
                        edit_job = st.text_input("Job Title", value=choice.get("job_title") or "")
                        edit_branch = st.text_input("Branch", value=choice.get("branch") or "")
                        edit_reason = st.text_input("Reason for change")
                        edit_confirmed = st.checkbox("Confirm these staff information changes")
                        save_staff = st.form_submit_button("Save Staff Profile", type="primary")
                    if save_staff:
                        if not edit_confirmed:
                            st.error("Confirm the staff information changes before saving.")
                        else:
                            ok, message = auth.update_staff_profile(choice["id"], {"full_name": edit_name, "email": edit_email, "phone": edit_phone, "department": edit_department, "job_title": edit_job, "branch": edit_branch}, user["staff_id"], edit_reason)
                            (st.success if ok else st.error)(message)
                            if ok: st.rerun()
                st.caption(f"Approved: {choice.get('approved_at') or 'Not recorded'} · Approved by: {choice.get('approved_by') or 'Not recorded'} · Last login: {choice.get('last_login_at') or 'Not recorded'}")
            with detail_tabs[1]:
                st.write(f"**Assigned role:** {choice.get('role') or 'Not assigned'}")
                policy_role = normalize_role(choice.get("role"))
                st.write(f"**Role description:** {ROLE_DESCRIPTIONS.get(policy_role, 'No role assigned.')}")
                allowed_features = [feature for feature, roles in FEATURE_ACCESS.items() if policy_role in roles]
                st.write("**Authorized features:** " + (", ".join(allowed_features) or "None"))
                st.write(f"**Role assignment:** {choice.get('role_assigned_at') or 'Not recorded'} · By {choice.get('role_assigned_by') or 'Not recorded'}")
                if section == "Role Management" and choice["status"] in {"Active", "Suspended"} and choice.get("role") != auth.ADMIN:
                    current_role = choice.get("role") if choice.get("role") in auth.ROLES else auth.ROLES[0]
                    new_role = st.selectbox("New role", auth.ROLES, index=auth.ROLES.index(current_role), key=f"new_role_{choice['id']}")
                    role_reason = st.text_input("Reason for role change", key=f"role_reason_{choice['id']}")
                    confirm_role = st.checkbox(f"Confirm {current_role} → {new_role}", key=f"confirm_role_{choice['id']}")
                    if st.button("Save Role Assignment", key=f"save_role_{choice['id']}", type="primary", disabled=not confirm_role):
                        if not role_reason.strip(): st.error("Enter a role change reason.")
                        elif auth.change_role(choice["id"], new_role, user["staff_id"], role_reason): st.success("Role updated and recorded."); st.rerun()
                        else: st.error("The role could not be updated.")
            with detail_tabs[2]:
                with auth._connect() as db:
                    history = [dict(row) for row in db.execute("SELECT timestamp,actor,actor_name,action,detail FROM admin_activity WHERE staff_id=? ORDER BY id DESC LIMIT 100", (choice["staff_id"],)).fetchall()]
                    staff_events = [dict(row) for row in db.execute("SELECT timestamp,action,feature,description,status FROM staff_activity WHERE staff_id=? ORDER BY id DESC LIMIT 100", (choice["staff_id"],)).fetchall()]
                st.markdown("**Staff sign-in and feature activity**")
                st.dataframe(staff_events, hide_index=True, width="stretch")
                st.markdown("**Administrative account history**")
                st.dataframe(history, hide_index=True, width="stretch")
            with detail_tabs[3]:
                if choice.get("role") == auth.ADMIN:
                    st.info("Administrator account role and status changes are protected from this directory.")
                elif choice["status"] in {"Active", "Suspended", "Archived"}:
                    target = "Suspended" if choice["status"] == "Active" else ("Archived" if choice["status"] == "Suspended" else "Active")
                    status_reason = st.text_input("Reason for status change", key=f"status_reason_{choice['id']}")
                    confirm_status = st.checkbox(f"Confirm {choice['status']} → {target} for {choice['staff_id']}", key=f"confirm_status_{choice['id']}")
                    if st.button(f"{target} Account", key=f"account_status_{choice['id']}", disabled=not confirm_status):
                        if not status_reason.strip(): st.error("Enter a reason for this account status change.")
                        elif auth.set_status(choice["id"], target, user["staff_id"], status_reason): st.success(f"Account {target.lower()}."); st.rerun()
                        else: st.error("The account status could not be updated.")
                elif choice["status"] == "Rejected":
                    st.caption("Rejected accounts cannot be activated through this control. Re-submit registration through the authorized workflow.")
                elif choice["status"] == "Pending":
                    st.caption("Use Pending Registrations to approve and assign the account.")
                if section == "Staff Accounts" and choice.get("role") != auth.ADMIN:
                    with st.expander("Permanently Delete Unused Account"):
                        st.caption("Permanent deletion is restricted to unused Pending or Rejected accounts with no activity or historical references. Archiving is preferred for staff departures.")
                        if choice["status"] not in {"Pending", "Rejected"}:
                            st.info("This account cannot be permanently deleted. Archive it to preserve history.")
                        else:
                            with st.form(f"permanent_delete_staff_{choice['id']}"):
                                delete_confirmation = st.text_input("Type the exact Staff ID", key=f"delete_confirm_{choice['id']}")
                                delete_reason = st.text_input("Reason for permanent deletion", key=f"delete_reason_{choice['id']}")
                                delete_submitted = st.form_submit_button("Permanently Delete Account")
                            if delete_submitted:
                                deleted, delete_message = auth.permanently_delete_staff_account(
                                    choice["id"], user["staff_id"], delete_confirmation, delete_reason
                                )
                                (st.success if deleted else st.error)(delete_message)
                                if deleted:
                                    st.session_state.pop("directory_selected", None)
                                    st.rerun()
                if section == "Staff Accounts":
                    st.divider()
                    st.markdown("**Administrator-assisted password resets**")
                    reset_requests = [r for r in auth.reset_requests() if r["staff_id"] == choice["staff_id"]]
                    for req in reset_requests:
                        st.write(f"Request submitted {req['requested_at']}")
                        confirm_reset = st.checkbox("Confirm staff identity was verified", key=f"confirm_reset_{req['id']}")
                        if st.button("Create Single-use Reset Code", key=f"reset_{req['id']}", disabled=not confirm_reset):
                            token = auth.initiate_password_reset(req["id"], user["staff_id"])
                            if token:
                                st.session_state.reset_token = token
                                st.rerun()
                    if st.session_state.get("reset_token"):
                        st.warning("One-time code, valid for one hour. Share only through an approved private channel after verifying identity. No email is sent; the existing password remains unchanged until code redemption.")
                        st.code(st.session_state.pop("reset_token"))
                    if not reset_requests:
                        st.caption("No pending password reset requests for this account.")
        else:
            st.info("No staff accounts match these filters.")
        if section == "Role Management":
            st.divider()
            st.subheader("Role definitions")
            for role in (*auth.ROLES, auth.ADMIN):
                with st.expander(role):
                    st.write(ROLE_DESCRIPTIONS.get(role, ""))
                    st.write("Features: " + ", ".join(feature for feature, roles in FEATURE_ACCESS.items() if role in roles))

    elif section == "Administrative Activity":
        st.subheader("Administrative Activity — Read only", icon=":material/history:")
        admin_tab, support_tab = st.tabs(["Administrative Activity", "Support Reports"])
        with admin_tab:
            records = auth.activity()
            date_col, admin_col = st.columns(2)
            date_range = date_col.date_input("Date range", value=(date.today().replace(day=1), date.today()), key="activity_dates")
            administrators = ["All"] + sorted({r["actor_name"] for r in records})
            administrator = admin_col.selectbox("Administrator", administrators)
            action_options = ["All"] + sorted({r["action"] for r in records})
            action = st.selectbox("Action filter", action_options)
            query = st.text_input("Staff search", key="activity_search")
            start, end = date_range if isinstance(date_range, tuple) else (date_range, date_range)
            records = [r for r in records if (action == "All" or r["action"] == action) and (administrator == "All" or r["actor_name"] == administrator) and query.lower() in f"{r['staff_id']} {r['actor']} {r['actor_name']} {r['detail']}".lower() and start.isoformat() <= r["timestamp"][:10] <= end.isoformat()]
            st.dataframe(records, hide_index=True, width="stretch")
        with support_tab:
            support = auth.get_support_requests(user["staff_id"])
            if not support:
                st.info("No support reports have been submitted.")
            for request in support:
                sup_color = "green" if request["status"] == "Resolved" else "blue" if request["status"] == "In Review" else "orange"
                with st.expander(f"{request['status']} · {request['subject']} · {request['full_name']} · {request['submitted_at']}"):
                    st.badge(request["status"], color=sup_color)
                    st.write(request["details"])
                    if request["status"] != "Resolved":
                        resolution_reason = st.text_input("Review note", key=f"support_reason_{request['id']}")
                        next_status = "Resolved" if request["status"] == "In Review" else "In Review"
                        if st.button(f"Mark {next_status}", key=f"support_status_{request['id']}"):
                            if auth.update_support_request_status(request["id"], next_status, user["staff_id"], resolution_reason): st.success("Support report status updated."); st.rerun()
                            else: st.error("Enter a review note and try again.")

    elif section == "System Configuration":
        render_system_configuration_page(user)
    elif section == "My Profile":
        render_profile_page()
    elif section == "Settings":
        render_settings_page()
    elif section == "Help & Support":
        render_help_page()
    elif section == "About FinGuard AI":
        render_about_page()


user = st.session_state.get("staff_user") if st.session_state.get("authenticated") else None
if not user:
    _auth_screen()
    st.stop()
try:
    persisted = auth.get_current_staff_profile()
except PermissionError:
    auth.logout()
    st.session_state.auth_error_notice = "Your staff account is no longer active. Contact the System Administrator."
    st.rerun()
old_role = user.get("role")
user.update(name=persisted["full_name"], role=persisted["role"], email=persisted["email"],
            status=persisted["status"], must_change_password=bool(persisted["must_change_password"]))
st.session_state.staff_user = user
from frontend.core.settings_store import apply_personal_appearance, get_system_configuration
apply_personal_appearance()
role_was_changed = old_role != persisted["role"]
if role_was_changed:
    from frontend.core.permissions import normalize_role
    st.session_state.staff_role = normalize_role(persisted["role"])
if user.get("must_change_password"):
    st.title("Set a New Password")
    st.info("Your administrator issued a temporary password. Set a new password to continue.")
    with st.form("force_password_change"):
        new_password = st.text_input("New Password", type="password")
        confirm_password = st.text_input("Confirm New Password", type="password")
        save_password = st.form_submit_button("Update Password", type="primary")
    if save_password:
        if not _password_rules(new_password): st.error("Use at least 10 characters with uppercase, lowercase, and a number.")
        elif new_password != confirm_password: st.error("Passwords do not match.")
        else:
            ok, message = auth.change_password(user["staff_id"], new_password)
            if ok:
                user["must_change_password"] = False
                st.session_state.staff_user = user
                st.success(message)
                st.rerun()
            else:
                st.error(message)
    st.stop()
if user["role"] == auth.ADMIN:
    _admin_workspace(user)
    st.stop()

role_lookup = {name.lower(): name for name in STAFF_ROLES}
role_key = user["role"].lower()
if role_key not in role_lookup:
    st.error("Your account does not have a valid banking role. Contact your administrator.")
    st.stop()
role_name = role_lookup[role_key]
role_meta = STAFF_ROLES[role_name]
st.session_state.staff_role = role_name
init_session_state()

ALL_PAGES = {
    "dashboard": st.Page("app_pages/dashboard.py", title="Dashboard", url_path="dashboard", icon=":material/space_dashboard:", default=True),
    "loan-applications": st.Page("app_pages/loan_applications.py", title="Loan applications", url_path="loan-applications", icon=":material/description:"),
    "credit-assessment": st.Page("app_pages/credit_assessment.py", title="Credit assessment", url_path="credit-assessment", icon=":material/verified_user:"),
    "debt-analysis": st.Page("app_pages/debt_analysis.py", title="Debt analysis", url_path="debt-analysis", icon=":material/account_balance_wallet:"),
    "loan-management": st.Page("app_pages/loan_management.py", title="Loan management", url_path="loan-management", icon=":material/payments:"),
    "risk-monitoring": st.Page("app_pages/risk_monitoring.py", title="Risk monitoring", url_path="risk-monitoring", icon=":material/monitoring:"),
    "banking-analytics": st.Page("app_pages/banking_analytics.py", title="Banking analytics", url_path="banking-analytics", icon=":material/analytics:"),
    "my-profile": st.Page("app_pages/profile.py", title="My Profile", url_path="my-profile", icon=":material/person:"),
    "settings": st.Page("app_pages/settings.py", title="Settings", url_path="settings", icon=":material/settings:"),
    "help-support": st.Page("app_pages/help_support.py", title="Help & Support", url_path="help-support", icon=":material/help:"),
}
allowed = set(pages_for_role(role_name))
nav_sections = {"Workspace": [ALL_PAGES["dashboard"]]}
role_groups = {
    "Loan officer": [("Loan Operations", ("loan-applications", "debt-analysis"))],
    "Credit analyst": [("Credit & Analysis", ("loan-applications", "credit-assessment", "debt-analysis", "banking-analytics"))],
    "Loan manager": [
        ("Loan Operations", ("loan-applications", "loan-management")),
        ("Credit & Affordability", ("credit-assessment", "debt-analysis")),
        ("Risk & Insights", ("risk-monitoring", "banking-analytics")),
    ],
    "Risk management officer": [("Portfolio Risk", ("credit-assessment", "debt-analysis", "loan-management", "risk-monitoring", "banking-analytics"))],
    "Customer service officer": [("Customer Operations", ("loan-applications", "loan-management"))],
}
for group_name, page_ids in role_groups.get(role_name, []):
    group_pages = [ALL_PAGES[page_id] for page_id in page_ids if page_id in allowed]
    if group_pages:
        nav_sections[group_name] = group_pages
nav_sections["Personal"] = [ALL_PAGES[page_id] for page_id in ("my-profile", "settings", "help-support")]
current_page = st.navigation(nav_sections, position="hidden")
if role_was_changed and current_page.url_path != ALL_PAGES["dashboard"].url_path:
    st.switch_page(ALL_PAGES["dashboard"])
with st.sidebar:
    render_sidebar_brand()
    render_staff_navigation(nav_sections, current_page)
    st.caption(role_meta["description"])
    render_role_inbox(role_name)
    render_sidebar_account(user["name"], role_name, logout_page=ALL_PAGES["dashboard"])
system_settings = get_system_configuration()
if system_settings["announcement_enabled"] and system_settings["announcement_message"].strip():
    st.info(system_settings["announcement_message"])
render_page_banner(current_page.title, role_meta["short"], "Intelligent Credit Risk & Loan Lifecycle Management")
if user["role"] != auth.ADMIN:
    render_assistive_touch(role_name)
current_page.run()
