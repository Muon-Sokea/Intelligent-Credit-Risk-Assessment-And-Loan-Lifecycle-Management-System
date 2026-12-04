"""Shared authenticated sidebar navigation and account controls."""
from __future__ import annotations

from html import escape

import streamlit as st

from frontend.components.branding import render_sidebar_footer, render_sidebar_identity
from frontend.core import auth


ADMIN_NAV_GROUPS = (
    ("Workspace", (("overview", "Overview", ":material/space_dashboard:"),)),
    ("Staff management", (
        ("staff_accounts", "Staff Accounts", ":material/group:"),
        ("pending_registrations", "Pending Registrations", ":material/person_check:"),
        ("role_management", "Role Management", ":material/shield:"),
    )),
    ("System oversight", (
        ("administrative_activity", "Administrative Activity", ":material/history:"),
        ("system_configuration", "System Configuration", ":material/settings_applications:"),
    )),
    ("Personal", (
        ("my_profile", "My Profile", ":material/person:"),
        ("settings", "Settings", ":material/settings:"),
        ("help_support", "Help & Support", ":material/help:"),
        ("about", "About FinGuard AI", ":material/info:"),
    )),
)


def _render_section_heading(label: str) -> None:
    """Render a subtle, native-style sidebar section heading matching the previous FinGuard sidebar."""
    st.html(
        f"""
        <div style="
            box-sizing:border-box;
            display:block;
            width:100%;
            padding:8px 0 2px 10px;
            color:#94A3B8;
            font-size:.76rem;
            font-weight:600;
            line-height:1.25;
            text-align:left;
        ">{escape(label)}</div>
        """,
        width="stretch",
    )


def render_admin_navigation() -> str:
    """Render the administrator's collapsible dropdown section buttons and return selection."""
    section = st.session_state.setdefault("admin_navigation_section", "Overview")
    with st.container(key="admin-sidebar-nav"):
        for heading, items in ADMIN_NAV_GROUPS:
            with st.expander(heading, expanded=True):
                for nav_key, label, icon in items:
                    if st.button(
                        label,
                        key=f"admin_nav_{nav_key}",
                        icon=icon,
                        type="primary" if section == label else "secondary",
                        width="stretch",
                    ):
                        st.session_state["admin_navigation_section"] = label
                        st.rerun()
    return st.session_state["admin_navigation_section"]


def render_staff_navigation(nav_sections, active_page) -> None:
    """Render registered role pages in collapsible dropdown sections below the shared brand."""
    with st.container(key="staff-sidebar-navigation"):
        for heading, pages in nav_sections.items():
            with st.expander(heading, expanded=True):
                for page in pages:
                    if page.url_path == active_page.url_path:
                        with st.container(key="staff-active-page-link"):
                            st.page_link(page, width="stretch")
                    else:
                        st.page_link(page, width="stretch")


def render_sidebar_account(full_name: str, role: str, *, logout_page=None) -> None:
    """Render the same authenticated identity, logout action, and footer for all roles."""
    render_sidebar_identity(full_name, role)
    if st.button("Log Out", type="secondary", width="stretch", key="sidebar_logout"):
        auth.logout()
        if logout_page is not None:
            # Reset the route to the authorized default before showing Login.
            st.switch_page(logout_page)
        st.rerun()
    render_sidebar_footer()
