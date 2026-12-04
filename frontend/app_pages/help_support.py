"""Help and issue reporting page."""
from frontend.core.permissions import require_page_access
from frontend.components.system_pages import render_help_page

require_page_access("help-support")
render_help_page()
