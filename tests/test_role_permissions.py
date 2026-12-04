"""Central access matrix and direct service-action enforcement tests."""
from types import SimpleNamespace

from frontend.core import auth
from frontend.core import permissions
from frontend.core.application_workflow import (
    record_disbursement,
    record_final_decision,
    record_repayment,
    record_risk_observation,
    respond_to_risk_observation,
    resolve_risk_followup,
    record_customer_communication,
    save_application_changes,
    update_document_verification,
    upload_supporting_document,
)
from frontend.core.permissions import ACTION_ACCESS, FEATURE_ACCESS, can_access_page, can_perform_action, pages_for_role


def test_feature_matrix_matches_the_staff_banking_roles():
    expected = {
        "Loan officer": {"dashboard", "loan-applications", "debt-analysis", "my-profile", "settings", "about-finguard", "help-support"},
        "Credit analyst": {"dashboard", "loan-applications", "credit-assessment", "debt-analysis", "banking-analytics", "my-profile", "settings", "about-finguard", "help-support"},
        "Loan manager": {"dashboard", "loan-applications", "credit-assessment", "debt-analysis", "loan-management", "risk-monitoring", "banking-analytics", "my-profile", "settings", "about-finguard", "help-support"},
        "Risk management officer": {"dashboard", "credit-assessment", "debt-analysis", "loan-management", "risk-monitoring", "banking-analytics", "my-profile", "settings", "about-finguard", "help-support"},
        "Customer service officer": {"dashboard", "loan-applications", "loan-management", "my-profile", "settings", "about-finguard", "help-support"},
    }
    for role, pages in expected.items():
        assert set(pages_for_role(role)) == pages
        for page in FEATURE_ACCESS:
            assert can_access_page(role, page) is (page in pages or page == "help-support")
    assert FEATURE_ACCESS["staff-administration"] == frozenset({"System Administrator"})
    assert pages_for_role("System Administrator") == ["my-profile", "settings", "about-finguard", "help-support"]
    assert not any(can_access_page("System Administrator", page) for page in (
        "dashboard", "loan-applications", "credit-assessment", "debt-analysis",
        "loan-management", "risk-monitoring", "banking-analytics",
    ))
    assert can_access_page("System Administrator", "system-configuration")


def test_action_matrix_separates_reading_a_feature_from_mutating_it():
    assert can_access_page("Credit Analyst", "loan-applications")
    assert not can_perform_action("Credit Analyst", "application.edit_intake")
    assert can_perform_action("Credit Analyst", "assessment.submit_recommendation")
    assert not can_perform_action("Credit Analyst", "application.final_decision")
    assert can_access_page("Risk Management Officer", "loan-management")
    assert not can_perform_action("Risk Management Officer", "loan.disburse")
    assert not can_perform_action("Customer Service Officer", "loan.record_repayment")
    assert can_perform_action("Loan Manager", "loan.record_repayment")
    assert can_perform_action("System Administrator", "handoff.send")
    assert can_perform_action("System Administrator", "admin.configure_system")
    assert can_perform_action("System Administrator", "admin.create_staff_account")
    assert can_perform_action("System Administrator", "admin.delete_staff_account")
    assert not can_perform_action("Loan Manager", "admin.configure_system")
    assert not can_perform_action("Loan Manager", "admin.create_staff_account")
    assert not can_perform_action("Loan Manager", "admin.delete_staff_account")
    assert can_perform_action("Customer Service Officer", "settings.update_personal")
    assert set(ACTION_ACCESS["application.final_decision"]) == {"Loan manager"}


def test_services_reject_unauthorized_direct_actions_without_mutating_records():
    app = {"application_id": "APP-1", "status": "Pending Approval", "loan_amount": 1000,
           "docs_verified": {"ID": False}, "pending_change_reviews": [], "activity_log": []}
    assert not record_final_decision(app, "Credit analyst", True, "Recommend approval")[0]
    assert app["status"] == "Pending Approval"
    assert not update_document_verification(app, "ID", True, "Risk management officer")[0]
    assert not save_application_changes(app, {"monthly_income": 2000}, "Customer service officer", "correction")[0]
    assert not upload_supporting_document(app, "Credit analyst", "paystub.pdf", "Income", b"doc")[0]
    assert not record_risk_observation(app, "Customer service officer", "high risk")[0]
    assert not record_customer_communication(app, "Credit analyst", "Phone call", "status question")[0]

    app["status"] = "Approved"
    assert not record_disbursement(app, "Risk management officer", "LN-1", "2026-01-01", 5, 12, [{"remaining_due": 100}])[0]
    assert app["status"] == "Approved"

    app.update(status="Disbursed", repayment_schedule=[{"remaining_due": 100, "total_due": 100, "amount_paid": 0}], payments=[])
    assert not record_repayment(app, "Customer service officer", "2026-01-01", 10, "Cash")[0]
    assert app["payments"] == []


def test_manager_can_complete_authorized_decision_disbursement_and_repayment():
    app = {"application_id": "APP-2", "status": "Pending Approval", "loan_amount": 1000,
           "interest_rate": 5.0, "loan_term_months": 12, "pending_change_reviews": [],
           "activity_log": [], "repayment_schedule": [], "payments": []}
    assert not record_final_decision(app, "Loan manager", True, "")[0]
    assert app["status"] == "Pending Approval"
    assert record_final_decision(app, "Loan manager", True, "Verified assessment supports approval.")[0]
    schedule = [{"remaining_due": 100.0, "total_due": 100.0, "amount_paid": 0.0, "status": "Due"}]
    ok, message = record_disbursement(app, "Loan manager", "LN-APP-2", "2026-12-01", 5, 12, schedule)
    assert ok and "No external bank transfer" in message
    assert app["status"] == "Disbursed" and app["loan_account_id"] == "LN-APP-2"
    ok, _ = record_repayment(app, "Loan manager", "2026-12-31", 100, "Bank transfer", "Receipt 1")
    assert ok and app["status"] == "Fully Repaid"
    assert app["payments"][0]["amount"] == 100


def test_authorized_risk_and_customer_service_notes_are_audited():
    app = {"application_id": "APP-3", "status": "Disbursed", "risk_observations": [],
           "customer_communications": [], "activity_log": [], "change_history": []}
    assert record_risk_observation(app, "Risk management officer", "Delinquency trend increased.")[0]
    assert record_customer_communication(app, "Customer service officer", "Phone call", "Borrower requested a statement.")[0]
    assert app["risk_observations"][0]["status"] == "Open"
    assert "customer_communications" in app and len(app["customer_communications"]) == 1
    assert len(app["activity_log"]) == 2


def test_risk_manager_response_preserves_original_observation_and_tracks_followup():
    app = {"application_id": "APP-4", "status": "Disbursed", "risk_observations": [],
           "risk_observation_responses": [], "activity_log": [], "change_history": []}
    assert record_risk_observation(app, "Risk management officer", "Rising delinquency.", "High", "Review repayment capacity.")[0]
    original = dict(app["risk_observations"][0])
    ok, _ = respond_to_risk_observation(app, "Loan manager", original["id"], "Review in the next portfolio meeting.", "Risk management officer")
    assert ok and app["risk_observations"][0] == original
    response_id = app["risk_observation_responses"][0]["id"]
    assert not resolve_risk_followup(app, "Customer service officer", response_id, "Done")[0]
    assert resolve_risk_followup(app, "Risk management officer", response_id, "Portfolio review completed.")[0]
    assert app["risk_observation_responses"][0]["status"] == "Completed"
    assert app["risk_observations"][0] == original


def test_staff_administration_service_requires_active_administrator(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "staff.sqlite3")
    assert auth.register("Pending User", "STAFF-1", "staff@example.test", "SecurePass123")[0]
    pending = next(account for account in auth.accounts() if account["staff_id"] == "STAFF-1")
    assert not auth.approve(pending["id"], "Loan Officer", "STAFF-1")
    assert next(account for account in auth.accounts() if account["staff_id"] == "STAFF-1")["status"] == "Pending"
    assert auth.create_first_admin("Admin", "ADMIN-1", "admin@example.test", "SecurePass123")[0]
    state = {"authenticated": True, "staff_role": auth.ADMIN,
             "staff_user": {"role": auth.ADMIN, "staff_id": "ADMIN-1"}}
    fake_streamlit = SimpleNamespace(session_state=state)
    monkeypatch.setattr(auth, "st", fake_streamlit)
    monkeypatch.setattr(permissions, "st", fake_streamlit)
    assert auth.approve(pending["id"], "Loan Officer", "ADMIN-1", "Approved after review")
