"""About, help, and administrator-only global configuration screens."""
from __future__ import annotations

import streamlit as st

from frontend import config
from frontend.components.branding import BRAND_LOGO_SVG
from frontend.core import auth
from frontend.core.permissions import ADMIN, get_current_staff, require_page_access
from frontend.core.settings_store import (
    get_organization_logo,
    get_system_configuration,
    save_organization_logo,
    save_system_configuration,
    system_health,
)


def _configuration_widget_key(name: str) -> str:
    version = st.session_state.get("_system_config_form_version", 0)
    return f"{name}_{version}"


def _cancel_configuration_form() -> None:
    st.session_state["_system_config_form_version"] = (
        st.session_state.get("_system_config_form_version", 0) + 1
    )
    st.rerun()


def render_about_page() -> None:
    require_page_access("about-finguard")
    settings = get_system_configuration()
    health = system_health()
    organization_logo = get_organization_logo()
    st.title("About FinGuard AI")
    st.caption("Product, organization, and release information available in this application configuration.")

    with st.container(border=True):
        logo_col, info_col = st.columns([0.9, 5.5], vertical_alignment="center")
        with logo_col:
            if BRAND_LOGO_SVG.is_file():
                st.image(str(BRAND_LOGO_SVG), width=68)
        with info_col:
            st.subheader(settings["system_display_name"] or config.PROJECT_TITLE)
            st.caption(config.SYSTEM_FULL_TITLE)
            st.write(settings["full_description"] or config.PROJECT_DESCRIPTION)
        st.markdown(f"**Purpose:** {config.SYSTEM_PURPOSE}")

    with st.container(border=True):
        st.subheader("System & Organization Details", icon=":material/info:")
        left, right = st.columns(2)
        left.markdown(f"**System version**  \n{getattr(config, 'SYSTEM_VERSION', 'Not configured')}")
        right.markdown(f"**Organization**  \n{settings['organization_name'] or 'Not configured'}")
        left.markdown(f"**System category**  \n{config.SYSTEM_CATEGORY}")
        right.markdown(f"**Last updated**  \n{getattr(config, 'LAST_UPDATED', None) or 'Not configured'}")
        left.markdown(f"**Development team**  \n{getattr(config, 'DEVELOPMENT_TEAM', 'Not configured')}")
        right.markdown(f"**Release date**  \n{getattr(config, 'RELEASE_DATE', None) or 'Not configured'}")
        left.markdown(f"**Support contact**  \n{settings['organization_email'] or getattr(config, 'SUPPORT_EMAIL', '') or 'Not configured'}")
        right.markdown(f"**Organization phone**  \n{settings['organization_phone'] or 'Not configured'}")
        left.markdown(f"**Organization address**  \n{settings['organization_address'] or 'Not configured'}")
        right.markdown(f"**Organization website**  \n{settings['organization_website'] or 'Not configured'}")
        if organization_logo:
            st.markdown("**Organization logo**")
            st.image(organization_logo["content"], width=100)
        st.markdown(f"**Technology stack**  \n{', '.join(config.TECHNOLOGY_STACK)}")
        st.markdown(f"**Release notes**  \n{settings['release_notes'] or 'Not configured'}")

    with st.container(border=True):
        st.subheader("System status", icon=":material/monitor_heart:")
        status_cols = st.columns(min(4, max(1, len(health))))
        for idx, (label, value) in enumerate(health.items()):
            status_cols[idx % len(status_cols)].metric(label, str(value), border=True)

    st.caption(f"Copyright or ownership: {getattr(config, 'COPYRIGHT_OWNER', '') or 'Not configured'}")


def render_help_page() -> None:
    require_page_access("help-support")
    user = get_current_staff()
    st.title("Help & Support")
    st.caption("Practical guidance and a tracked issue form. No external email or ticketing connection is configured.")
    with st.expander("Signing in and account access", expanded=True):
        st.markdown("New staff accounts require administrator approval and role assignment. Use the Staff ID or work email registered to your account. Suspended or archived accounts cannot sign in.")
    with st.expander("Using role-based features"):
        st.markdown("Your sidebar lists features authorized for your assigned role. Use Role Inbox to exchange internal handoff notes. Banking operations and decisions are limited to their authorized roles.")
    with st.expander("Profile, Settings, and password help"):
        st.markdown("My Profile displays your staff information and activity. Settings holds personal contact, in-app notification preferences, appearance, and security controls. Never share your password or reset code.")
    with st.form("help_report_problem", clear_on_submit=True):
        st.subheader("Report a problem")
        subject = st.text_input("Subject", max_chars=120)
        details = st.text_area("What happened?", max_chars=2000)
        submitted = st.form_submit_button("Submit report", type="primary")
    if submitted:
        if not subject.strip() or not details.strip():
            st.error("Enter a subject and details.")
        else:
            auth.submit_support_request(user["staff_id"], subject, details)
            st.success("Your report was recorded for administrator review.")
    cfg = get_system_configuration()
    support = cfg["organization_email"] or getattr(config, "SUPPORT_EMAIL", "")
    st.caption(f"Support contact: {support or 'Not configured'}")


def render_system_configuration_page(user: dict) -> None:
    if not auth._is_active_administrator(user.get("staff_id", "")):
        st.error("System Configuration is available only to an active System Administrator.")
        st.stop()
    st.title("System Configuration")
    st.caption("Manage supported global application information and access policy. Personal Settings are managed separately.")
    settings = get_system_configuration()
    section = st.radio("Configuration section", [
        "Organization Information", "General Configuration", "User & Access Policy",
        "Notification Configuration", "Security Configuration", "Maintenance", "System Information",
    ], horizontal=True, label_visibility="collapsed", key="system_config_section")

    if section == "Organization Information":
        st.subheader(section)
        st.caption("These details are shown on About FinGuard AI. The FinGuard AI product logo remains separate.")
        with st.form("system_org_form"):
            name = st.text_input("Organization Name", value=settings["organization_name"], key=_configuration_widget_key("org_name"))
            address = st.text_area("Organization Address", value=settings["organization_address"], key=_configuration_widget_key("org_address"))
            c1, c2 = st.columns(2)
            phone = c1.text_input("Contact Phone", value=settings["organization_phone"], key=_configuration_widget_key("org_phone"))
            email = c2.text_input("Official Email", value=settings["organization_email"], key=_configuration_widget_key("org_email"))
            website = st.text_input("Website", value=settings["organization_website"], placeholder="https://example.org", key=_configuration_widget_key("org_website"))
            st.info("The organization logo is stored separately from the FinGuard AI product logo. Branch directory management is not supported.")
            reason = st.text_input("Reason for change", key=_configuration_widget_key("org_reason"))
            confirmed = st.checkbox("Confirm organization information changes", key=_configuration_widget_key("org_confirm"))
            submitted = st.form_submit_button("Save Organization Information", type="primary")
            cancelled = st.form_submit_button("Cancel")
        if cancelled:
            _cancel_configuration_form()
        if submitted:
            if not confirmed:
                st.error("Confirm the organization information changes before saving.")
            else:
                ok, message = save_system_configuration({"organization_name": name, "organization_address": address, "organization_phone": phone, "organization_email": email, "organization_website": website}, user["staff_id"], reason)
                (st.success if ok else st.error)(message)
                if ok: st.rerun()
        current_logo = get_organization_logo()
        if current_logo:
            st.image(current_logo["content"], caption="Current organization logo", width=140)
        with st.form("system_org_logo_form", clear_on_submit=True):
            logo_file = st.file_uploader(
                "Upload organization logo (PNG, JPEG, or WebP; maximum 1 MB)",
                type=["png", "jpg", "jpeg", "webp"],
                key=_configuration_widget_key("org_logo_file"),
            )
            remove_logo = st.checkbox("Remove the current organization logo", key=_configuration_widget_key("org_logo_remove"))
            logo_reason = st.text_input("Reason for logo change", key=_configuration_widget_key("org_logo_reason"))
            logo_confirmed = st.checkbox("Confirm organization logo change", key=_configuration_widget_key("org_logo_confirm"))
            save_logo = st.form_submit_button("Save Organization Logo")
            cancel_logo = st.form_submit_button("Cancel")
        if cancel_logo:
            _cancel_configuration_form()
        if save_logo:
            if not logo_confirmed:
                st.error("Confirm the organization logo change before saving.")
            elif logo_file and remove_logo:
                st.error("Choose either a new logo or removal, not both.")
            elif not logo_file and not remove_logo:
                st.error("Upload a logo or select the removal option.")
            else:
                ok, message = save_organization_logo(
                    logo_file.getvalue() if logo_file else None,
                    logo_file.type if logo_file else None,
                    user["staff_id"],
                    logo_reason,
                )
                (st.success if ok else st.error)(message)
                if ok: st.rerun()

    elif section == "General Configuration":
        st.subheader(section)
        with st.form("system_general_form"):
            display_name = st.text_input("System Display Name", value=settings["system_display_name"], key=_configuration_widget_key("general_display_name"))
            short = st.text_input("Short Description", value=settings["short_description"], key=_configuration_widget_key("general_short_description"))
            full = st.text_area("Full Description", value=settings["full_description"], height=120, key=_configuration_widget_key("general_full_description"))
            reason = st.text_input("Reason for change", key=_configuration_widget_key("general_reason"))
            confirmed = st.checkbox("Confirm general configuration changes", key=_configuration_widget_key("general_confirm"))
            submitted = st.form_submit_button("Save General Configuration", type="primary")
            cancelled = st.form_submit_button("Cancel")
        if cancelled:
            _cancel_configuration_form()
        if submitted:
            if not confirmed:
                st.error("Confirm the general configuration changes before saving.")
            else:
                ok, message = save_system_configuration({"system_display_name": display_name, "short_description": short, "full_description": full}, user["staff_id"], reason)
                (st.success if ok else st.error)(message)
                if ok: st.rerun()

    elif section == "User & Access Policy":
        st.subheader(section)
        st.caption("Role definitions and authorization checks remain fixed in the centralized permission policy.")
        with st.form("system_access_policy_form"):
            registration = st.toggle("Allow new staff registration", value=settings["registration_enabled"], key=_configuration_widget_key("registration_enabled"))
            st.checkbox("Require administrator approval and role assignment", value=True, disabled=True)
            min_length = st.number_input("Minimum password length", min_value=10, max_value=32, value=int(settings["password_min_length"]), step=1, key=_configuration_widget_key("password_min_length"))
            reason = st.text_input("Reason for policy change", key=_configuration_widget_key("access_policy_reason"))
            confirmed = st.checkbox("Confirm access policy changes", key=_configuration_widget_key("access_policy_confirm"))
            submitted = st.form_submit_button("Save Access Policy", type="primary")
            cancelled = st.form_submit_button("Cancel")
        if cancelled:
            _cancel_configuration_form()
        if submitted:
            if not confirmed:
                st.error("Confirm the access policy changes before saving.")
            else:
                ok, message = save_system_configuration({"registration_enabled": registration, "password_min_length": int(min_length)}, user["staff_id"], reason)
                (st.success if ok else st.error)(message)
                if ok: st.rerun()

    elif section == "Notification Configuration":
        st.subheader(section)
        st.caption("The current application can display a system-wide in-app announcement. Email and SMS notification delivery are not integrated.")
        with st.form("system_announcement_form"):
            enabled = st.toggle("Display system announcement to signed-in staff", value=settings["announcement_enabled"], key=_configuration_widget_key("announcement_enabled"))
            message_text = st.text_area("Announcement", value=settings["announcement_message"], max_chars=1000, key=_configuration_widget_key("announcement_message"))
            reason = st.text_input("Reason for change", key=_configuration_widget_key("announcement_reason"))
            confirmed = st.checkbox("Confirm notification configuration changes", key=_configuration_widget_key("announcement_confirm"))
            submitted = st.form_submit_button("Save Notification Configuration", type="primary")
            cancelled = st.form_submit_button("Cancel")
        if cancelled:
            _cancel_configuration_form()
        if submitted:
            if not confirmed:
                st.error("Confirm the notification configuration changes before saving.")
            else:
                ok, message = save_system_configuration({"announcement_enabled": enabled, "announcement_message": message_text}, user["staff_id"], reason)
                (st.success if ok else st.error)(message)
                if ok: st.rerun()

    elif section == "Security Configuration":
        st.subheader(section)
        st.metric("Minimum password length", max(10, int(settings["password_min_length"])))
        st.write("Password rules also require uppercase, lowercase, and numeric characters. These baseline checks cannot be disabled.")
        st.write("Account lockout, multi-factor authentication, and centralized session revocation are not implemented.")

    elif section == "Maintenance":
        st.subheader(section)
        st.info("Maintenance mode is unavailable because this application does not implement a maintenance gate. No toggle is shown, so staff will not be misled into thinking access is blocked.")

    else:
        st.subheader(section)
        for label, value in system_health().items():
            st.write(f"**{label}:** {value}")
        st.write(f"**System name:** {settings['system_display_name']}")
        st.write(f"**Full system title:** {config.SYSTEM_FULL_TITLE}")
        st.write(f"**Purpose:** {config.SYSTEM_PURPOSE}")
        st.write(f"**System category:** {config.SYSTEM_CATEGORY}")
        st.write(f"**Technology stack:** {', '.join(config.TECHNOLOGY_STACK)}")
        st.write(f"**Version:** {getattr(config, 'SYSTEM_VERSION', 'Not configured')}")
        st.write(f"**Release date:** {getattr(config, 'RELEASE_DATE', None) or 'Not configured'}")
        st.write(f"**Last updated:** {getattr(config, 'LAST_UPDATED', None) or 'Not configured'}")
        st.write(f"**Organization:** {settings['organization_name'] or 'Not configured'}")
        st.write(f"**Release notes:** {settings['release_notes'] or 'Not configured'}")
        with st.form("system_release_notes_form"):
            release_notes = st.text_area(
                "Release Notes",
                value=settings["release_notes"],
                max_chars=2000,
                key=_configuration_widget_key("release_notes"),
            )
            reason = st.text_input("Reason for change", key=_configuration_widget_key("release_notes_reason"))
            confirmed = st.checkbox("Confirm release notes changes", key=_configuration_widget_key("release_notes_confirm"))
            submitted = st.form_submit_button("Save Release Notes", type="primary", key="save_release_notes")
            cancelled = st.form_submit_button("Cancel", key="cancel_release_notes")
        if cancelled:
            _cancel_configuration_form()
        if submitted:
            if not confirmed:
                st.error("Confirm the release notes changes before saving.")
            else:
                ok, message = save_system_configuration(
                    {"release_notes": release_notes}, user["staff_id"], reason
                )
                (st.success if ok else st.error)(message)
                if ok: st.rerun()
        st.caption("Maintenance history is unavailable because maintenance mode is not implemented.")
