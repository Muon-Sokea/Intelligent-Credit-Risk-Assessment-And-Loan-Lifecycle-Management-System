"""Personal settings screen shared by all authenticated staff roles."""
from __future__ import annotations

import streamlit as st

from frontend.core import auth
from frontend.core.permissions import ADMIN, get_current_staff
from frontend.core.settings_store import ROLE_NOTIFICATION_CATEGORIES, get_preferences, save_preferences
from frontend.components.system_pages import render_about_page, render_help_page


def render_settings_page() -> None:
    user = get_current_staff()
    if not user:
        st.error("Sign in to manage personal settings.")
        st.stop()
    profile = auth.get_current_staff_profile()
    preferences = get_preferences()
    st.title("Settings")
    st.caption("Manage your own account details, notification preferences, appearance, and security.")
    settings_sections = ["Account Settings", "Notifications", "Appearance", "Security"]
    if user.get("role") == ADMIN:
        settings_sections.append("About FinGuard AI")
    settings_sections.append("Help & Support")
    section = st.radio(
        "Settings section",
        settings_sections,
        horizontal=True,
        label_visibility="collapsed",
        key="personal_settings_section",
    )

    if section == "Account Settings":
        st.subheader("Personal account details")
        st.caption("Staff ID, work email, department, job title, and role are administrator-managed. Email verification is not configured, so email cannot be edited here.")
        with st.form("settings_account_form"):
            name = st.text_input("Full Name", value=profile["full_name"], max_chars=120)
            st.text_input("Staff ID", value=profile["staff_id"], disabled=True)
            st.text_input("Work Email", value=profile["email"], disabled=True)
            phone = st.text_input("Phone Number", value=profile.get("phone") or "", max_chars=40)
            c1, c2 = st.columns(2)
            c1.text_input("Department", value=profile.get("department") or "Not recorded", disabled=True)
            c2.text_input("Job Title", value=profile.get("job_title") or "Not recorded", disabled=True)
            st.text_input("Branch", value=profile.get("branch") or "Not recorded", disabled=True)
            submitted = st.form_submit_button("Save Account Settings", type="primary")
        if submitted:
            ok, message = auth.update_current_staff_profile(name, phone)
            (st.success if ok else st.error)(message)
            if ok: st.rerun()
        st.caption(f"Account role: {profile['role']} | Status: {profile['status']}")

    elif section == "Notifications":
        st.subheader("In-app notification preferences")
        st.info("Preferences are saved per staff account. This build has no in-app notification dispatcher; email and SMS delivery are also not configured.")
        categories = ROLE_NOTIFICATION_CATEGORIES.get(user["role"], ())
        current_notifications = preferences["notifications"]
        with st.form("settings_notifications_form"):
            notify_values = {
                "system_announcements": st.checkbox("System announcements", value=current_notifications.get("system_announcements", True)),
                "account_security": st.checkbox("Account security updates", value=current_notifications.get("account_security", True)),
            }
            if categories:
                st.markdown(f"**{user['role']} notification preferences**")
                notify_values.update({key: st.checkbox(key.replace("_", " ").title(), value=current_notifications.get(key, True), key=f"notify_{key}") for key in categories})
            submitted = st.form_submit_button("Save Notification Settings", type="primary")
        if submitted:
            ok, message = save_preferences({**preferences, "notifications": notify_values})
            (st.success if ok else st.error)(message)
            if ok: st.rerun()

    elif section == "Appearance":
        st.subheader("Appearance")
        with st.form("settings_appearance_form"):
            theme = st.radio("Color mode", ["Light", "Dark"], index=["Light", "Dark"].index(preferences["theme"]), horizontal=True)
            st.selectbox("Language", ["English"], index=0, help="English is the only currently translated interface language.")
            submitted = st.form_submit_button("Save Appearance", type="primary")
        if submitted:
            ok, message = save_preferences({**preferences, "theme": theme})
            (st.success if ok else st.error)(message)
            if ok: st.rerun()

    elif section == "Security":
        st.subheader("Account security")
        left, right = st.columns(2)
        left.metric("Last successful login", profile.get("last_login_at") or "Not recorded")
        right.metric("Last password change", profile.get("password_changed_at") or "Not recorded")
        login_history = [
            item for item in auth.get_current_staff_activity()
            if item["action"] == "Signed in"
        ]
        st.markdown("**Recent sign-in activity**")
        if login_history:
            st.dataframe(
                [{"Date and time": item["timestamp"], "Result": item["status"]}
                 for item in login_history[:10]],
                hide_index=True,
                width="stretch",
            )
        else:
            st.caption("No recent sign-ins have been recorded.")
        st.caption("Other active sessions are not tracked by this application. Use Log Out to end this session.")
        with st.form("settings_change_password", clear_on_submit=True):
            current_password = st.text_input("Current Password", type="password")
            new_password = st.text_input("New Password", type="password", help=f"At least {auth._password_policy()} characters, with uppercase, lowercase, and a number.")
            confirm = st.text_input("Confirm New Password", type="password")
            submitted = st.form_submit_button("Change Password", type="primary")
        if submitted:
            if not current_password or not new_password or not confirm:
                st.error("Complete all password fields.")
            elif new_password != confirm:
                st.error("New password and confirmation do not match.")
            else:
                ok, message = auth.change_current_staff_password(current_password, new_password)
                (st.success if ok else st.error)(message)
                if ok: st.rerun()

    elif section == "About FinGuard AI":
        render_about_page()

    else:
        render_help_page()
