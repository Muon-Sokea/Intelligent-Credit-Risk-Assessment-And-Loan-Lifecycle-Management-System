"""Shared profile workspace for every authenticated account type."""

from frontend.components.profile import render_profile_page
from frontend.core.permissions import require_page_access

require_page_access("my-profile")

render_profile_page(show_heading=False)
