"""About FinGuard AI product information page."""
from frontend.core.permissions import require_page_access
from frontend.components.system_pages import render_about_page

require_page_access("about-finguard")
render_about_page()
