"""Shared, persistent personal Settings feature."""
from frontend.core.permissions import require_page_access
from frontend.components.settings import render_settings_page

require_page_access("settings")
render_settings_page()
