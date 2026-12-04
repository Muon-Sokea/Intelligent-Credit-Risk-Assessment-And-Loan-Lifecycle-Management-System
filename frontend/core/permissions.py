"""Central role access and action policy for the authenticated FinGuard workspace."""
from __future__ import annotations

from typing import Any

import streamlit as st


ADMIN = "System Administrator"
ROLES = (
    "Loan officer",
    "Credit analyst",
    "Loan manager",
    "Risk management officer",
    "Customer service officer",
)
ALL_ROLES = (ADMIN, *ROLES)
BANKING_PAGE_ORDER = (
    "dashboard", "loan-applications", "credit-assessment", "debt-analysis",
    "loan-management", "risk-monitoring", "banking-analytics", "my-profile",
    "settings", "about-finguard", "help-support",
)

# Stable route IDs are used by app navigation and by guards inside page modules.
FEATURE_ACCESS: dict[str, frozenset[str]] = {
    "dashboard": frozenset(ROLES),
    "loan-applications": frozenset(("Loan officer", "Credit analyst", "Loan manager", "Customer service officer")),
    "credit-assessment": frozenset(("Credit analyst", "Loan manager", "Risk management officer")),
    "debt-analysis": frozenset(("Loan officer", "Credit analyst", "Loan manager", "Risk management officer")),
    "loan-management": frozenset(("Loan manager", "Risk management officer", "Customer service officer")),
    "risk-monitoring": frozenset(("Loan manager", "Risk management officer")),
    "banking-analytics": frozenset(("Credit analyst", "Loan manager", "Risk management officer")),
    "staff-administration": frozenset((ADMIN,)),
    "my-profile": frozenset(ALL_ROLES),
    "settings": frozenset(ALL_ROLES),
    "about-finguard": frozenset(ALL_ROLES),
    "help-support": frozenset(ALL_ROLES),
    "system-configuration": frozenset((ADMIN,)),
}

# Action permissions are separate from feature visibility. Button visibility is
# only a presentation layer; service functions consult this same policy.
ACTION_ACCESS: dict[str, frozenset[str]] = {
    "application.create": frozenset(("Loan officer",)),
    "application.edit_intake": frozenset(("Loan officer",)),
    "application.edit_contact": frozenset(("Loan officer", "Customer service officer")),
    "application.upload_documents": frozenset(("Loan officer", "Customer service officer")),
    "document_vault.collect": frozenset(("Customer service officer",)),
    "document_vault.review": frozenset(("Loan officer",)),
    "document_vault.view_pii": frozenset(("Customer service officer", "Loan officer", "Loan manager")),
    "application.verify_documents": frozenset(("Loan officer", "Credit analyst")),
    "application.submit_assessment": frozenset(("Loan officer",)),
    "application.request_information": frozenset(("Loan officer", "Credit analyst", "Loan manager", "Customer service officer")),
    "application.update_information_request": frozenset(("Loan officer", "Credit analyst", "Loan manager", "Customer service officer")),
    "application.review_sensitive_change": frozenset(("Loan manager",)),
    "application.final_decision": frozenset(("Loan manager",)),
    "assessment.edit": frozenset(("Credit analyst",)),
    "assessment.submit_recommendation": frozenset(("Credit analyst",)),
    "assessment.request_reassessment": frozenset(("Loan manager",)),
    "debt.edit_financial_inputs": frozenset(("Loan officer",)),
    "loan.disburse": frozenset(("Loan manager",)),
    "loan.record_repayment": frozenset(("Loan manager",)),
    "loan.change_terms": frozenset(("Loan manager",)),
    "loan.record_customer_communication": frozenset(("Customer service officer",)),
    "risk.record_observation": frozenset(("Risk management officer",)),
    "risk.respond_to_observation": frozenset(("Loan manager",)),
    "risk.resolve_followup": frozenset(("Loan manager", "Risk management officer")),
    "risk.record_collection_followup": frozenset(("Risk management officer", "Loan manager")),
    "admin.manage_staff": frozenset((ADMIN,)),
    "admin.create_staff_account": frozenset((ADMIN,)),
    "admin.delete_staff_account": frozenset((ADMIN,)),
    "admin.edit_staff_profile": frozenset((ADMIN,)),
    "admin.manage_account_status": frozenset((ADMIN,)),
    "admin.initiate_password_reset": frozenset((ADMIN,)),
    "admin.configure_system": frozenset((ADMIN,)),
    "support.submit": frozenset(ALL_ROLES),
    "support.review": frozenset((ADMIN,)),
    "profile.update_self": frozenset(ALL_ROLES),
    "profile.change_own_password": frozenset(ALL_ROLES),
    "settings.update_personal": frozenset(ALL_ROLES),
    "handoff.send": frozenset(ALL_ROLES),
}

ROLE_DESCRIPTIONS: dict[str, str] = {
    ADMIN: "Staff access administration and internal role handoffs only.",
    "Loan officer": "Customer intake, application preparation, document collection, and assessment handoff.",
    "Credit analyst": "Financial verification, affordability analysis, model review, and credit recommendations.",
    "Loan manager": "Final lending decisions, sensitive-change review, disbursement, and servicing oversight.",
    "Risk management officer": "Portfolio risk monitoring, risk observations, and escalation to Loan Management.",
    "Customer service officer": "Customer inquiries, permitted contact updates, document collection, and status support.",
}

_ROLE_BY_CASE = {role.casefold(): role for role in ALL_ROLES}
_PAGE_ALIASES = {
    "dashboard": "dashboard", "loan-applications": "loan-applications", "loan applications": "loan-applications",
    "credit-assessment": "credit-assessment", "credit assessment": "credit-assessment",
    "debt-analysis": "debt-analysis", "debt & affordability": "debt-analysis", "debt analysis": "debt-analysis",
    "loan-management": "loan-management", "loan management": "loan-management",
    "risk-monitoring": "risk-monitoring", "risk monitoring": "risk-monitoring",
    "banking-analytics": "banking-analytics", "banking analytics": "banking-analytics",
    "staff-administration": "staff-administration", "staff administration": "staff-administration",
    "my-profile": "my-profile", "my profile": "my-profile", "profile": "my-profile",
    "settings": "settings", "about-finguard": "about-finguard", "about finguard ai": "about-finguard",
    "system-configuration": "system-configuration", "system configuration": "system-configuration",
    "help-support": "help-support", "help & support": "help-support",
}


class PermissionDenied(PermissionError):
    """Raised when a protected service operation is called without its role."""


def normalize_role(role: str | None) -> str | None:
    return _ROLE_BY_CASE.get(str(role or "").strip().casefold())


def get_current_staff() -> dict[str, Any] | None:
    """Return the authenticated account only; never trust a UI role selector."""
    user = st.session_state.get("staff_user")
    if not st.session_state.get("authenticated") or not isinstance(user, dict):
        return None
    role = normalize_role(user.get("role"))
    session_role = normalize_role(st.session_state.get("staff_role"))
    if role is None or session_role not in (None, role):
        return None
    return {**user, "role": role}


def get_current_role() -> str | None:
    staff = get_current_staff()
    return staff["role"] if staff else None


def can_access_page(role: str | None, page: str) -> bool:
    canonical_role = normalize_role(role)
    page_id = _PAGE_ALIASES.get(str(page or "").strip().casefold())
    return bool(canonical_role and page_id and canonical_role in FEATURE_ACCESS.get(page_id, ()))


def pages_for_role(role: str | None) -> list[str]:
    return [page for page in BANKING_PAGE_ORDER if can_access_page(role, page)]


def can_perform_action(role: str | None, action: str) -> bool:
    canonical_role = normalize_role(role)
    if canonical_role is None or canonical_role not in ACTION_ACCESS.get(action, ()):
        return False
    staff = get_current_staff()
    # If an authenticated UI session exists, a caller-supplied role must match it.
    if st.session_state.get("authenticated") and (staff is None or staff["role"] != canonical_role):
        return False
    return True


def action_denial(role: str | None, action: str) -> str | None:
    if can_perform_action(role, action):
        return None
    explanations = {
        "application.final_decision": "You do not have permission to make a final lending decision.",
        "loan.disburse": "Only a Loan Manager can authorize and record disbursement.",
        "loan.record_repayment": "Only a Loan Manager can record official repayment transactions.",
        "application.review_sensitive_change": "This financial change requires Loan Manager review.",
        "application.edit_contact": "You do not have permission to update customer contact details.",
    }
    return explanations.get(action, "You do not have permission to perform this action.")


def require_action(role: str | None, action: str) -> None:
    reason = action_denial(role, action)
    if reason:
        raise PermissionDenied(reason)


def require_page_access(page: str) -> str:
    role = get_current_role()
    if not can_access_page(role, page):
        st.error("You do not have permission to open this feature.")
        st.stop()
    return role or ""
