"""Personal staff profile and activity history."""
from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from frontend.core import auth


def _initials(name: str) -> str:
    words = [word for word in name.split() if word]
    return (words[0][0] + words[-1][0]).upper() if len(words) > 1 else (words[0][0].upper() if words else "FG")


def render_profile_page(*, show_heading: bool = True) -> None:
    """Show personal identity and activity; preferences and security live in Settings."""
    try:
        profile = auth.get_current_staff_profile()
        activity = auth.get_current_staff_activity()
    except PermissionError as error:
        st.error(str(error))
        st.stop()

    if show_heading:
        st.subheader("My Profile")
    st.caption("Home / My Profile")
    st.write("Review your staff identity and recorded activity.")
    st.html("""
    <style>
      .profile-avatar { width:64px;height:64px;border-radius:50%;display:grid;place-items:center;
        background:linear-gradient(135deg,#0F2342,#1B3A6B);color:#FDE68A;font-size:1.3rem;font-weight:700;letter-spacing:.03em;
        border:2.5px solid rgba(217,169,78,0.68);box-shadow:0 4px 12px rgba(15,35,66,.18); }
      .profile-summary h2 { margin:0 0 .2rem;font-size:1.32rem;font-weight:700;letter-spacing:-.015em; }
      .profile-summary p { margin:0;color:#64748B;font-size:.9rem; }
    </style>
    """)
    status_color = "green" if profile["status"] == "Active" else "red" if profile["status"] == "Suspended" else "orange"
    with st.container(border=True):
        avatar_col, detail_col, action_col = st.columns([0.75, 5.25, 1.35], vertical_alignment="center")
        avatar_col.html(f'<div class="profile-avatar" aria-label="{escape(profile["full_name"])} initials">{escape(_initials(profile["full_name"]))}</div>')
        with detail_col:
            st.markdown(
                f'<div class="profile-summary"><h2>{escape(profile["full_name"])}</h2>'
                f'<p>{escape(profile["staff_id"])} &nbsp;&middot;&nbsp; {escape(profile["email"])}</p></div>',
                unsafe_allow_html=True,
            )
            with st.container(horizontal=True):
                st.badge(profile["role"], color="blue")
                st.badge(profile["status"], color=status_color)
        if not st.session_state.get("profile_editing", False):
            if action_col.button("Edit Profile", icon=":material/edit:", key="profile_edit_toggle", width="stretch"):
                st.session_state.profile_editing = True
                st.rerun()

    personal_tab, activity_tab = st.tabs(["Personal Information", "Activity History"])
    with personal_tab:
        st.subheader("Personal information")
        if st.session_state.get("profile_editing", False):
            with st.form("profile_edit_form"):
                full_name = st.text_input("Full Name", value=profile["full_name"], max_chars=120, key="profile_edit_full_name")
                phone = st.text_input("Phone Number", value=profile.get("phone") or "", max_chars=40, key="profile_edit_phone")
                st.text_input("Staff ID", value=profile["staff_id"], disabled=True)
                st.text_input("Work Email", value=profile["email"], disabled=True)
                st.text_input("Account Role", value=profile["role"], disabled=True)
                st.text_input("Account Status", value=profile["status"], disabled=True)
                left, right = st.columns(2)
                save = left.form_submit_button("Save Changes", type="primary", width="stretch")
                cancel = right.form_submit_button("Cancel", width="stretch")
            if cancel:
                st.session_state.pop("profile_edit_full_name", None)
                st.session_state.pop("profile_edit_phone", None)
                st.session_state.profile_editing = False
                st.rerun()
            if save:
                ok, message = auth.update_current_staff_profile(full_name, phone)
                if ok:
                    st.session_state.pop("profile_edit_full_name", None)
                    st.session_state.pop("profile_edit_phone", None)
                    st.session_state.profile_editing = False
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)
        else:
            left, right = st.columns(2)
            left.markdown(f"**Full Name**  \n{profile['full_name']}")
            right.markdown(f"**Staff ID**  \n{profile['staff_id']}")
            left.markdown(f"**Work Email**  \n{profile['email']}")
            right.markdown(f"**Account Role**  \n{profile['role']}")
            left.markdown(f"**Phone Number**  \n{profile.get('phone') or 'Not recorded'}")
            right.markdown(f"**Account Status**  \n{profile['status']}")
            left.markdown(f"**Department**  \n{profile.get('department') or 'Not recorded'}")
            right.markdown(f"**Job Title**  \n{profile.get('job_title') or 'Not recorded'}")
            left.markdown(f"**Branch**  \n{profile.get('branch') or 'Not recorded'}")
            right.markdown(f"**Date Joined**  \n{profile.get('created_at') or 'Not recorded'}")
            st.caption("Work email, Staff ID, role, status, department, job title, and branch are managed through authorized administration.")

    with activity_tab:
        st.subheader("Your activity history")
        if not activity:
            st.info("No activity has been recorded for this account yet.")
        else:
            frame = pd.DataFrame(activity).rename(columns={
                "timestamp": "Date and time", "action": "Activity", "feature": "Feature",
                "description": "Description", "status": "Status",
            })
            st.dataframe(frame, hide_index=True, width="stretch")
