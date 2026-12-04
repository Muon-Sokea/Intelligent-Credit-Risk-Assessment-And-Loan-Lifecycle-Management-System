"""Subtle Cambodian banking visual accents for FinGuard AI."""

from __future__ import annotations

import base64
import html
from pathlib import Path

import streamlit as st

ASSETS_PNG_DIR = Path(__file__).resolve().parents[2] / "assets" / "png"
BRAND_LOGO_SVG = Path(__file__).resolve().parents[2] / "assets" / "svg" / "finguard_ai_logo.svg"


@st.cache_data(show_spinner=False)
def _load_png_data_uri(filename: str) -> str:
    """Load a transparent PNG from assets/png as a base64 data URI."""
    path = ASSETS_PNG_DIR / filename
    if not path.exists():
        return ""
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@st.cache_data(show_spinner=False)
def _load_brand_logo_data_uri() -> str:
    """Load the shared vector FinGuard AI logo as a self-contained data URI."""
    if not BRAND_LOGO_SVG.exists():
        return ""
    encoded = base64.b64encode(BRAND_LOGO_SVG.read_bytes()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def render_auth_branding() -> None:
    """Render the shared logo lockup used by login, registration, and setup."""
    logo_uri = _load_brand_logo_data_uri()
    st.html(
        f"""
        <div class="auth-brand-lockup" style="text-align:center;">
          <img src="{logo_uri}" alt="FinGuard AI logo" width="58" height="58"
               style="display:block;width:58px;height:58px;max-width:58px;max-height:58px;margin:0 auto .55rem;" />
          <h1>FinGuard AI</h1>
          <p>Intelligent Credit Risk &amp; Loan Lifecycle Management</p>
        </div>
        """
    )


def render_sidebar_navigation_alignment() -> None:
    """Align icons, labels, and section headings across sidebar navigation types."""
    st.html("""
    <style>
      input[type="password"]::-ms-reveal,
      input[type="password"]::-ms-clear {
        display:none !important;
      }
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavLink"] {
        display:flex !important;
        align-items:center;
        gap:8px;
        box-sizing:border-box;
        min-height:40px;
      }
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavLink"] > :first-child {
        width:20px;
        min-width:20px;
        flex:0 0 20px;
        height:20px;
        display:grid;
        place-items:center;
        margin:0;
      }
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavLink"] > :first-child svg,
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavLink"] > :first-child [data-testid="stIconMaterial"] {
        width:20px !important;
        height:20px !important;
      }
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavLink"] > :nth-child(2) {
        flex:1 1 auto;
        width:auto !important;
        max-width:none !important;
        min-width:0;
        text-align:left;
        white-space:nowrap;
      }
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavLink"] > :nth-child(2) * {
        max-width:none !important;
        white-space:nowrap !important;
        word-break:normal !important;
        overflow-wrap:normal !important;
      }
      [data-testid="stSidebarNav"] [data-testid="stSidebarNavSectionHeader"] {
        padding-left:12px !important;
      }
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {
        display:flex !important;
        align-items:center;
        justify-content:flex-start;
        gap:9px;
        width:100%;
        min-height:34px;
        box-sizing:border-box;
        padding:4px 10px;
        border:none;
        border-radius:8px;
        white-space:nowrap;
        text-align:left !important;
        color:#E2E8F0 !important;
        font-size:0.88rem;
        transition:background 120ms ease;
      }
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > :first-child {
        display:grid;
        place-items:center;
        width:18px;
        min-width:18px;
        height:18px;
        flex:0 0 18px;
      }
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > :first-child svg,
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > :first-child [data-testid="stIconMaterial"] {
        width:18px !important;
        height:18px !important;
      }
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > :nth-child(2) {
        display:block;
        flex:1 1 auto;
        width:auto !important;
        max-width:none !important;
        min-width:0;
        white-space:nowrap !important;
        word-break:normal !important;
        overflow-wrap:normal !important;
        text-align:left;
      }
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > :nth-child(2) * {
        text-align:left !important;
      }
      .st-key-staff-active-page-link [data-testid="stPageLink-NavLink"] {
        color:#FFFFFF !important;
        font-weight:600 !important;
        background:rgba(59,130,246,0.22) !important;
        box-shadow:none !important;
      }
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover {
        background:rgba(255,255,255,.08) !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button {
        display:flex;
        align-items:center;
        justify-content:flex-start;
        box-sizing:border-box;
        width:100%;
        min-height:34px;
        padding:4px 10px !important;
        gap:9px;
        border:none !important;
        border-radius:8px !important;
        background:transparent !important;
        color:#E2E8F0 !important;
        font-size:0.88rem !important;
        box-shadow:none !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button > div {
        display:flex !important;
        align-items:center;
        justify-content:flex-start !important;
        gap:9px;
        width:100%;
        min-width:0;
        text-align:left !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button [data-testid="stIconMaterial"] {
        width:18px !important;
        min-width:18px !important;
        flex:0 0 18px !important;
        height:18px !important;
        display:grid;
        place-items:center;
        margin:0 !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button p {
        flex:1 1 auto;
        width:auto !important;
        max-width:none !important;
        min-width:0;
        margin:0;
        text-align:left;
        white-space:nowrap !important;
        word-break:normal !important;
        overflow-wrap:normal !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button[kind="secondary"]:hover {
        color:#FFFFFF !important;
        background:rgba(255,255,255,.08) !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button[kind="primary"] {
        color:#FFFFFF !important;
        font-weight:600 !important;
        background:rgba(59,130,246,0.22) !important;
        box-shadow:none !important;
      }
      .st-key-admin-sidebar-nav [data-testid="stButton"] button:focus-visible,
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:focus-visible {
        outline:2px solid #E5B95C !important;
        outline-offset:2px;
      }
      .st-key-admin-sidebar-nav [data-testid="stCaptionContainer"] {
        padding-left:40px;
      }
      [data-testid="stSidebar"] [data-testid="stExpander"] {
        border:none !important;
        background:transparent !important;
        box-shadow:none !important;
        margin:0 !important;
      }
      [data-testid="stSidebar"] [data-testid="stExpander"] details {
        border:none !important;
        background:transparent !important;
      }
      [data-testid="stSidebar"] [data-testid="stExpander"] summary {
        padding:6px 8px !important;
        min-height:30px !important;
        border-radius:8px !important;
        color:#94A3B8 !important;
        font-size:0.78rem !important;
        font-weight:600 !important;
        background:transparent !important;
      }
      [data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
        color:#E2E8F0 !important;
        background:rgba(255,255,255,0.05) !important;
      }
      [data-testid="stSidebar"] [data-testid="stExpanderDetails"] {
        padding:2px 0 4px 0 !important;
        border:none !important;
      }
      [data-testid="stSidebarHeader"] {
        padding:0.45rem 0.75rem 0.15rem !important;
        min-height:2.1rem !important;
      }
    </style>
    """)


def render_sidebar_brand() -> None:
    """Render FinGuard AI sidebar brand header cleanly inside its rounded gold-bordered frame."""
    render_sidebar_navigation_alignment()
    cloud_uri = _load_png_data_uri("khmer_cloud_gold.png")
    cloud_img = (
        f'<img src="{cloud_uri}" alt="" '
        'style="position:absolute;right:12px;top:50%;transform:translateY(-50%);height:30px;opacity:0.28;pointer-events:none;" />'
        if cloud_uri
        else ""
    )
    with st.container(key="sidebar-brand"):
        st.html(
            f"""
            <style>
            [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] > div:has(.st-key-sidebar-brand),
            .st-key-sidebar-brand {{
                position:static !important;
                flex:0 0 auto !important;
                background:transparent !important;
                padding:0 0 6px 0 !important;
            }}
            </style>
            <div style="
                position:relative;
                overflow:hidden;
                padding:12px 14px;
                border-radius:10px;
                background:linear-gradient(135deg, rgba(27,58,107,0.78) 0%, rgba(15,35,66,0.94) 100%);
                border:1px solid rgba(217,169,78,0.40);
                box-sizing:border-box;
            ">
                {cloud_img}
                <div style="display:flex;align-items:center;gap:8px;position:relative;z-index:1;">
                    <span style="
                        display:inline-block;width:8px;height:8px;border-radius:50%;
                        background:#E5B95C;box-shadow:0 0 8px rgba(229,185,92,0.7);
                    "></span>
                    <span style="font-size:1.06rem;font-weight:700;letter-spacing:-0.01em;color:#F8FAFC;">
                        FinGuard AI
                    </span>
                </div>
                <div style="font-size:0.73rem;color:#CBD5E1;margin-top:3px;position:relative;z-index:1;">
                    Credit Risk &amp; Loan Lifecycle
                </div>
            </div>
            """
        )



def render_sidebar_identity(full_name: str, role: str) -> None:
    """Render the signed-in user's compact navy-and-gold identity card."""
    name = html.escape(full_name)
    safe_role = html.escape(role)
    words = [word for word in full_name.split() if word]
    initials = (words[0][0] + words[-1][0]).upper() if len(words) > 1 else (words[0][0].upper() if words else "FG")
    st.html(
        f"""
        <div style="
            display:flex;align-items:center;gap:10px;padding:10px 11px;margin-top:8px;
            border-radius:10px;
            background:linear-gradient(135deg, rgba(27,58,107,0.55) 0%, rgba(15,35,66,0.85) 100%);
            border:1px solid rgba(217,169,78,0.30);
        ">
          <div aria-label="{name} initials" style="
              width:36px;height:36px;flex:0 0 36px;border-radius:50%;display:grid;place-items:center;
              background:#1B3A6B;color:#FDE68A;font-size:.80rem;font-weight:700;
              border:1px solid rgba(229,185,92,0.55);
          ">{html.escape(initials)}</div>
          <div style="min-width:0;">
            <div style="color:#F8FAFC;font-weight:600;font-size:.82rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{name}</div>
            <div style="color:#E5C98B;font-size:.71rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{safe_role}</div>
          </div>
        </div>
        """
    )


def render_sidebar_footer() -> None:
    """Render a pinned golden lotus heritage footer that automatically inherits the active sidebar theme color."""
    lotus_uri = _load_png_data_uri("khmer_lotus_bottom_gold.png")
    lotus_img = (
        f'<img src="{lotus_uri}" alt="" '
        'style="display:block;width:96px;margin:0 auto 4px;opacity:0.36;pointer-events:none;" />'
        if lotus_uri
        else ""
    )
    st.html(
        """
        <style>
        [data-testid="stSidebarContent"] {
            display: flex !important;
            flex-direction: column !important;
            height: 100vh !important;
            min-height: 100vh !important;
            background-color: inherit !important;
        }
        [data-testid="stSidebarNav"] {
            flex: 0 1 auto !important;
        }
        [data-testid="stSidebarUserContent"] {
            display: flex !important;
            flex-direction: column !important;
            flex: 1 1 auto !important;
            padding-bottom: 12px !important;
            background-color: inherit !important;
        }
        [data-testid="stSidebarUserContent"] > div,
        [data-testid="stSidebarUserContent"] > div > div,
        [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {
            display: flex !important;
            flex-direction: column !important;
            flex: 1 1 auto !important;
            height: 100% !important;
            background-color: inherit !important;
        }
        [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] > div {
            flex: 0 0 auto;
        }
        [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] > div:has(.st-key-sidebar-heritage-footer),
        .st-key-sidebar-heritage-footer {
            margin-top: auto !important;
            position: sticky !important;
            bottom: 0 !important;
            z-index: 4;
            background-color: inherit !important;
            padding: 8px 0 6px;
        }
        [data-testid="stSidebar"] [data-testid="stButton"]:has(button[data-testid="stBaseButton-secondary"]) {
            margin-bottom: 8px;
        }
        </style>
        """
    )
    with st.container(key="sidebar-heritage-footer"):
        st.html(
            f"""
            <div style="
                padding-top:10px;
                border-top:1px solid rgba(217,169,78,0.26);
                text-align:center;
            ">
                {lotus_img}
                <div style="font-size:0.68rem;color:#94A3B8;letter-spacing:0.04em;text-transform:uppercase;">
                    Cambodia Banking Decision Support
                </div>
            </div>
            """
        )


def render_page_banner(title: str, role_short: str, subtitle: str = "") -> None:
    """Render a compact navy-and-gold executive header banner with Khmer skyline watermark."""
    skyline_uri = _load_png_data_uri("khmer_skyline_gold.png")
    frame_uri = _load_png_data_uri("khmer_frame_gold.png")

    skyline_img = (
        f'<img src="{skyline_uri}" alt="" '
        'style="position:absolute;right:18px;bottom:-4px;height:78px;opacity:0.24;pointer-events:none;" />'
        if skyline_uri
        else ""
    )
    frame_img = (
        f'<img src="{frame_uri}" alt="" '
        'style="position:absolute;left:-6px;top:-6px;height:94px;opacity:0.16;pointer-events:none;" />'
        if frame_uri
        else ""
    )

    safe_title = html.escape(title)
    safe_role = html.escape(role_short)
    safe_sub = html.escape(subtitle)
    sub_html = (
        f'<div style="font-size:0.8rem;color:#CBD5E1;margin-top:4px;max-width:640px;">{safe_sub}</div>'
        if safe_sub
        else ""
    )

    st.html(
        f"""
        <div style="
            position:relative;
            overflow:hidden;
            padding:16px 22px;
            border-radius:12px;
            background:linear-gradient(125deg, #0F2342 0%, #1B3A6B 62%, #1E3A5F 100%);
            border:1px solid rgba(217,169,78,0.42);
            margin-bottom:8px;
        ">
            {frame_img}
            {skyline_img}
            <div style="position:relative;z-index:1;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                <div>
                    <div style="font-size:1.45rem;font-weight:700;color:#FFFFFF;line-height:1.2;letter-spacing:-0.02em;">
                        {safe_title}
                    </div>
                    {sub_html}
                </div>
                <div style="display:flex;gap:8px;align-items:center;">
                    <span style="
                        padding:4px 10px;border-radius:999px;font-size:0.74rem;font-weight:600;
                        color:#FDE68A;background:rgba(217,169,78,0.16);
                        border:1px solid rgba(217,169,78,0.45);
                    ">
                        Role: {safe_role}
                    </span>
                    <span style="
                        padding:4px 10px;border-radius:999px;font-size:0.74rem;font-weight:500;
                        color:#E2E8F0;background:rgba(255,255,255,0.08);
                        border:1px solid rgba(255,255,255,0.18);
                    ">
                        Decision Support
                    </span>
                </div>
            </div>
        </div>
        """
    )


def render_admin_khmer_theme() -> None:
    """Apply FinGuard AI's Khmer navy-and-gold banking aesthetic to the Admin workspace."""
    border_uri = _load_png_data_uri("khmer_border_gold.png")
    border_bg = (
        f"background-image:url('{border_uri}');background-repeat:repeat-x;background-size:auto 14px;"
        if border_uri
        else "background:linear-gradient(90deg, rgba(217,169,78,0.0), rgba(217,169,78,0.55), rgba(217,169,78,0.0));"
    )
    st.html(
        f"""
        <style>
        [data-testid="stMain"] [data-testid="stMetric"] {{
            border-top: 3px solid #D9A94E !important;
            border-radius: 10px !important;
            box-shadow: 0 2px 8px rgba(15, 35, 66, 0.05) !important;
        }}
        [data-testid="stMain"] [data-testid="stMetricLabel"] {{
            font-weight: 600 !important;
            letter-spacing: 0.01em;
        }}
        [data-testid="stMain"] [data-testid="stMetricValue"] {{
            font-weight: 700 !important;
        }}
        [data-testid="stMain"] [data-testid="stTabs"] [aria-selected="true"] {{
            font-weight: 600 !important;
        }}
        [data-testid="stMain"] [data-testid="stTabHighlight"] {{
            background-color: #D9A94E !important;
        }}
        .finguard-khmer-divider {{
            height: 14px;
            width: 100%;
            opacity: 0.34;
            margin: 2px 0 12px 0;
            {border_bg}
        }}
        </style>
        <div class="finguard-khmer-divider" aria-hidden="true"></div>
        """
    )
