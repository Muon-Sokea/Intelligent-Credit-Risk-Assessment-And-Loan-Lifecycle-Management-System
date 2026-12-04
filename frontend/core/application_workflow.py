"""Role-checked application and loan-lifecycle operations with audit history."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from frontend.core.state import refresh_record_metrics
from frontend.core.permissions import can_perform_action


EDITABLE_FIELDS = {
    "applicant_name", "date_of_birth", "gender", "phone", "email", "province",
    "residential_address", "identification_info", "employment_status", "employer",
    "occupation", "monthly_income", "additional_income", "monthly_expenses",
    "monthly_debt_payment", "existing_debt_balance", "work_experience_years",
    "borrower_type", "loan_amount", "loan_term_months", "interest_rate",
    "loan_purpose", "repayment_frequency",
}
SENSITIVE_FIELDS = {
    "monthly_income", "additional_income", "monthly_expenses", "monthly_debt_payment",
    "existing_debt_balance", "loan_amount", "loan_term_months", "interest_rate",
}
ACTIVE_STATUSES = {"Pending", "Under Review", "Under Assessment", "Pending Approval"}
def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _history(record: dict[str, Any], role: str, field: str, old: Any, new: Any,
             reason: str, review_status: str = "Directly saved") -> None:
    record.setdefault("change_history", []).append({
        "application_id": record["application_id"], "staff_member": role,
        "staff_role": role, "field": field, "previous_value": old,
        "new_value": new, "reason": reason, "timestamp": now(),
        "review_status": review_status,
    })


def save_application_changes(record: dict[str, Any], updates: dict[str, Any], role: str,
                             reason: str, staff_id: str | None = None) -> tuple[bool, str]:
    """Validate and save direct changes or submit sensitive values for manager review."""
    if not isinstance(updates, dict) or not updates:
        return False, "No changes were provided."
    if not reason.strip():
        return False, "Enter a reason for the change."
    if record.get("status") not in ACTIVE_STATUSES:
        return False, f"Editing is restricted for applications in {record.get('status')} status."
    if role == "Loan officer" and can_perform_action(role, "application.edit_intake"):
        permitted = EDITABLE_FIELDS
    elif role == "Customer service officer" and can_perform_action(role, "application.edit_contact"):
        permitted = {"phone", "email", "province", "residential_address"}
    else:
        return False, "This role cannot edit applicant information."
    if set(updates) - permitted:
        return False, "This role is not permitted to edit one or more selected fields."
    for key, value in updates.items():
        if key in {"monthly_income", "additional_income", "monthly_expenses", "monthly_debt_payment", "existing_debt_balance", "loan_amount", "interest_rate"} and float(value) < 0:
            return False, f"{key.replace('_', ' ').title()} cannot be negative."
        if key == "loan_term_months" and not 1 <= int(value) <= 600:
            return False, "Loan term must be between 1 and 600 months."
        if key == "applicant_name" and not str(value).strip():
            return False, "Full name is required."
        if key in {"phone", "email"} and not str(value).strip():
            return False, f"{key.title()} is required."
    changed = {key: value for key, value in updates.items() if record.get(key) != value}
    if not changed:
        return False, "No values changed."
    sensitive = {key: value for key, value in changed.items() if key in SENSITIVE_FIELDS}
    direct = {key: value for key, value in changed.items() if key not in SENSITIVE_FIELDS}
    if sensitive:
        pending = record.setdefault("pending_change_reviews", [])
        pending_id = f"REV-{len(pending) + 1:04d}"
        pending.append({"id": pending_id, "proposed_by": role, "proposed_by_staff_id": staff_id, "created_at": now(),
                        "reason": reason.strip(), "changes": sensitive, "status": "Pending"})
        for key, value in sensitive.items():
            _history(record, role, key, record.get(key), value, reason, "Pending review")
        record["status"] = "Pending Approval"
        record["assessment_requires_reassessment"] = True
        record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
            "event": f"Sensitive changes submitted for Loan Manager review ({pending_id})"})
    for key, value in direct.items():
        old = record.get(key)
        record[key] = value
        _history(record, role, key, old, value, reason)
    if direct:
        record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
            "event": f"Application information updated ({len(direct)} fields)"})
    if any(key in SENSITIVE_FIELDS for key in changed):
        record["assessment_requires_reassessment"] = True
    if set(direct) & {"monthly_income", "additional_income", "monthly_expenses", "monthly_debt_payment", "loan_amount", "loan_term_months", "interest_rate"}:
        refresh_record_metrics(record)
    return True, ("Changes saved; sensitive financial changes are pending Loan Manager review." if sensitive
                  else "Application changes saved.")


def decide_change_review(record: dict[str, Any], review_id: str, role: str, approve: bool,
                         reason: str, reviewer_staff_id: str | None = None) -> tuple[bool, str]:
    if not can_perform_action(role, "application.review_sensitive_change"):
        return False, "Only a Loan Manager can decide sensitive change reviews."
    if not reason.strip():
        return False, "Enter a review reason."
    item = next((x for x in record.get("pending_change_reviews", []) if x["id"] == review_id and x["status"] == "Pending"), None)
    if item is None:
        return False, "Pending review was not found."
    if item.get("proposed_by_staff_id") and item.get("proposed_by_staff_id") == reviewer_staff_id:
        return False, "You cannot review your own sensitive change."
    item.update(status="Approved" if approve else "Rejected", reviewer=role,
                decision_at=now(), decision_reason=reason.strip())
    for key, value in item["changes"].items():
        old = record.get(key)
        if approve:
            record[key] = value
            if key in {"monthly_income", "additional_income", "monthly_expenses", "monthly_debt_payment", "loan_amount", "loan_term_months", "interest_rate"}:
                refresh_record_metrics(record)
        _history(record, item["proposed_by"], key, old, value, item["reason"], item["status"])
        record["change_history"][-1].update(reviewer=role, review_decision=item["status"], reviewed_at=item["decision_at"], review_reason=reason.strip())
    if not any(x["status"] == "Pending" for x in record.get("pending_change_reviews", [])):
        record["status"] = "Under Assessment" if approve else "Under Review"
        if approve:
            record["assessment_requires_reassessment"] = True
        else:
            record["assessment_requires_reassessment"] = False
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"{item['status']} sensitive change review {review_id}: {reason.strip()}"})
    return True, f"Sensitive changes {item['status'].lower()}."


def create_information_request(record: dict[str, Any], role: str, items: list[str], message: str) -> tuple[bool, str]:
    if not can_perform_action(role, "application.request_information"):
        return False, "This role cannot request additional information."
    if not items or not message.strip():
        return False, "Select requested information and enter a message."
    requests = record.setdefault("information_requests", [])
    request_id = f"INFO-{len(requests) + 1:04d}"
    requests.insert(0, {"id": request_id, "items": items, "message": message.strip(),
                        "created_by": role, "created_at": now(), "status": "Awaiting Applicant",
                        "received_at": None, "verified_by": None})
    _history(record, role, "information request", None, ", ".join(items), message.strip(), "Information requested")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Information request created ({request_id}); internal tracking only"})
    return True, "Information request recorded for internal tracking. No message was sent."


def update_information_request(record: dict[str, Any], request_id: str, action: str,
                               role: str, reason: str = "") -> tuple[bool, str]:
    if not can_perform_action(role, "application.update_information_request"):
        return False, "This role cannot update information requests."
    if role == "Customer service officer" and action != "Received":
        return False, "Customer Service can record receipt; only authorized loan staff can verify or close the request."
    req = next((x for x in record.get("information_requests", []) if x["id"] == request_id), None)
    if req is None:
        return False, "Information request was not found."
    statuses = {"Received": "Received", "Under Verification": "Under Verification",
                "Completed": "Completed", "Rejected": "Rejected"}
    if action not in statuses:
        return False, "Invalid request status."
    req["status"] = statuses[action]
    if action == "Received": req["received_at"] = now()
    if action in {"Completed", "Rejected"}: req["verified_by"] = role
    req["updated_at"] = now()
    req["reason"] = reason.strip()
    _history(record, role, "information request status", None, action, reason or request_id, action)
    return True, f"Request marked {action.lower()}."


def update_document_verification(record: dict[str, Any], document_name: str, verified: bool,
                                 role: str) -> tuple[bool, str]:
    if not can_perform_action(role, "application.verify_documents"):
        return False, "This role cannot update document verification."
    docs = record.setdefault("docs_verified", {})
    if document_name not in docs:
        return False, "Document was not found."
    old = bool(docs[document_name])
    if old == bool(verified):
        return True, "No document status change."
    docs[document_name] = bool(verified)
    _history(record, role, f"document verification: {document_name}", old, bool(verified),
             "Document verification status updated", "Document updated")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Document verification updated: {document_name} ({'verified' if verified else 'not verified'})"})
    return True, "Document verification status updated."


def submit_for_assessment(record: dict[str, Any], role: str) -> tuple[bool, str]:
    if not can_perform_action(role, "application.submit_assessment"):
        return False, "Only a Loan Officer can submit an application for credit assessment."
    if record.get("status") not in {"Pending", "Under Review"}:
        return False, "This application is not ready to enter the credit assessment queue."
    if any(not verified for verified in record.get("docs_verified", {}).values()):
        return False, "Complete required document verification before submitting for assessment."
    record["status"] = "Under Assessment"
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": "Submitted to Credit Assessment queue"})
    _history(record, role, "workflow status", "Under Review", "Under Assessment", "Application submitted for credit assessment", "Handoff")
    return True, "Application submitted to the Credit Analyst queue."


def submit_credit_recommendation(record: dict[str, Any], role: str,
                                 recommendation: str, notes: str = "") -> tuple[bool, str, str | None]:
    if not can_perform_action(role, "assessment.submit_recommendation"):
        return False, "Only a Credit Analyst can submit a credit recommendation.", None
    if recommendation not in {"Pending analyst review", "Recommend Approve", "Recommend Approve with conditions", "Request additional documentation", "Recommend Decline"}:
        return False, "Select a supported credit recommendation.", None
    if record.get("status") in {"Approved", "Disbursed", "Fully Repaid", "Rejected"}:
        return False, "This application already has a final lending decision.", None
    if record.get("assessment_requires_reassessment") and not notes.strip():
        return False, "Record updated findings before completing the required reassessment.", None
    if recommendation != "Pending analyst review" and not notes.strip():
        return False, "Add assessment findings before submitting this recommendation.", None
    if record.get("assessment_requires_reassessment"):
        record["assessment_requires_reassessment"] = False
    record["recommendation"] = recommendation
    if notes.strip():
        record["analyst_notes"] = notes.strip()
    target_role = None
    if recommendation in {"Recommend Approve", "Recommend Approve with conditions", "Recommend Decline"}:
        old = record.get("status")
        record["status"] = "Pending Approval"
        target_role = "Loan manager"
        _history(record, role, "credit recommendation", old, recommendation, notes, "Submitted for manager decision")
    elif recommendation == "Request additional documentation":
        old = record.get("status")
        record["status"] = "Under Review"
        target_role = "Loan officer"
        _history(record, role, "credit recommendation", old, recommendation, notes, "Information required")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Analyst submitted: {recommendation} (Status: {record['status']})", "note": notes.strip()})
    return True, f"Recommendation submitted ({record['status']}).", target_role


def update_assessment_evidence(record: dict[str, Any], role: str, thin_file: bool,
                               alternate_data_verified: bool) -> tuple[bool, str]:
    if not can_perform_action(role, "assessment.edit"):
        return False, "Only a Credit Analyst can update assessment evidence."
    old_values = (bool(record.get("thin_file", False)), bool(record.get("alt_data_verified", False)))
    new_values = (bool(thin_file), bool(alternate_data_verified))
    if old_values == new_values:
        return True, "No assessment evidence changes."
    record["thin_file"], record["alt_data_verified"] = new_values
    refresh_record_metrics(record)
    _history(record, role, "assessment evidence", old_values, new_values,
             "Credit assessment evidence updated", "Assessment update")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Assessment evidence updated: thin file {old_values[0]} → {new_values[0]}; alternate data verified {old_values[1]} → {new_values[1]}"})
    return True, "Assessment evidence updated."


def request_assessment_reassessment(record: dict[str, Any], role: str,
                                    reason: str) -> tuple[bool, str]:
    if not can_perform_action(role, "assessment.request_reassessment"):
        return False, "Only a Loan Manager can request reassessment."
    if record.get("status") in {"Approved", "Disbursed", "Fully Repaid", "Rejected"}:
        return False, "A final decision is already recorded for this application."
    if not reason.strip():
        return False, "Record why the assessment must be reviewed again."
    record["assessment_requires_reassessment"] = True
    record["status"] = "Under Assessment"
    _history(record, role, "assessment reassessment", record.get("recommendation"), "Reassessment required", reason, "Returned to Credit Analyst")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Assessment returned for reassessment: {reason.strip()}"})
    return True, "Assessment returned to the Credit Analyst queue."


def record_customer_communication(record: dict[str, Any], role: str, channel: str,
                                  note: str) -> tuple[bool, str]:
    if not can_perform_action(role, "loan.record_customer_communication"):
        return False, "Only Customer Service can record customer communications here."
    if not note.strip():
        return False, "Enter a brief communication summary."
    entry = {"timestamp": now(), "role": role, "channel": channel, "summary": note.strip()}
    record.setdefault("customer_communications", []).insert(0, entry)
    _history(record, role, "customer communication", None, note.strip(), channel, "Communication recorded")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Customer communication recorded ({channel})"})
    return True, "Customer communication recorded in the application history."


def upload_supporting_document(record: dict[str, Any], role: str, name: str,
                               description: str, content: bytes) -> tuple[bool, str]:
    if not can_perform_action(role, "application.upload_documents"):
        return False, "This role cannot upload supporting documents."
    if not name or not content:
        return False, "Select a document to upload."
    record.setdefault("supporting_documents", []).append({
        "name": name, "description": description.strip(), "bytes": content,
        "uploaded_by": role, "uploaded_at": now(), "verification_status": "Pending",
    })
    _history(record, role, "supporting document", None, name, description or "Document uploaded", "Document uploaded")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Supporting document uploaded: {name}"})
    return True, "Supporting document uploaded and recorded."


def record_risk_observation(record: dict[str, Any], role: str, observation: str,
                            severity: str = "Moderate", recommended_action: str = "") -> tuple[bool, str]:
    if not can_perform_action(role, "risk.record_observation"):
        return False, "Only a Risk Management Officer can record a risk observation."
    if not observation.strip():
        return False, "Enter the risk observation."
    if severity not in {"Low", "Moderate", "High", "Critical"}:
        return False, "Select a supported risk severity."
    record.setdefault("risk_observations", []).insert(0, {
        "id": f"RISK-{len(record.get('risk_observations', [])) + 1:04d}",
        "timestamp": now(), "role": role, "observation": observation.strip(),
        "severity": severity, "recommended_action": recommended_action.strip(),
        "status": "Open",
    })
    _history(record, role, "risk observation", None, observation.strip(), "Portfolio risk monitoring", "Observation recorded")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": "Risk observation recorded"})
    return True, "Risk observation recorded for follow-up."


def respond_to_risk_observation(record: dict[str, Any], role: str, observation_id: str,
                                response: str, assigned_to: str) -> tuple[bool, str]:
    if not can_perform_action(role, "risk.respond_to_observation"):
        return False, "Only a Loan Manager can respond to a risk observation."
    if not response.strip():
        return False, "Record the management response."
    if assigned_to not in {"Loan manager", "Risk management officer"}:
        return False, "Assign the follow-up to the Loan Manager or Risk Management Officer."
    original = next((item for item in record.get("risk_observations", []) if item.get("id") == observation_id), None)
    if original is None:
        return False, "Risk observation was not found."
    record.setdefault("risk_observation_responses", []).append({
        "id": f"RRESP-{len(record.get('risk_observation_responses', [])) + 1:04d}",
        "observation_id": observation_id, "timestamp": now(), "role": role,
        "response": response.strip(), "assigned_to": assigned_to,
        "status": "Assigned",
    })
    _history(record, role, "risk observation response", observation_id, response.strip(),
             f"Follow-up assigned to {assigned_to}", "Manager response")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Management response recorded for {observation_id}; follow-up assigned to {assigned_to}"})
    return True, "Management response recorded; the original risk observation was preserved."


def resolve_risk_followup(record: dict[str, Any], role: str, response_id: str,
                          closing_note: str) -> tuple[bool, str]:
    if not can_perform_action(role, "risk.resolve_followup"):
        return False, "You do not have permission to close this risk follow-up."
    response = next((item for item in record.get("risk_observation_responses", [])
                     if item.get("id") == response_id and item.get("status") == "Assigned"), None)
    if response is None:
        return False, "Open risk follow-up was not found."
    if role != "Loan manager" and response.get("assigned_to") != role:
        return False, "This follow-up is assigned to another role."
    if not closing_note.strip():
        return False, "Record the follow-up outcome before closing it."
    response.update(status="Completed", completed_by=role, completed_at=now(), completion_note=closing_note.strip())
    _history(record, role, "risk follow-up", response_id, "Completed", closing_note.strip(), "Follow-up closed")
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Risk follow-up {response_id} completed: {closing_note.strip()}"})
    return True, "Risk follow-up marked complete."


def record_final_decision(record: dict[str, Any], role: str, approve: bool,
                          reason: str) -> tuple[bool, str]:
    if not can_perform_action(role, "application.final_decision"):
        return False, "You do not have permission to make a final lending decision."
    if record.get("status") != "Pending Approval":
        return False, "This application is not waiting for a final decision."
    if not reason.strip():
        return False, "Record the reason for this lending decision."
    if any(x.get("status") == "Pending" for x in record.get("pending_change_reviews", [])):
        return False, "Resolve all sensitive changes before making a final decision."
    if record.get("assessment_requires_reassessment"):
        return False, "The application must be reassessed before a final decision."
    outcome = "Approved" if approve else "Rejected"
    record["status"] = outcome
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Final decision: {outcome}. {reason.strip()}"})
    _history(record, role, "lending decision", "Pending Approval", outcome, reason.strip(), "Decision recorded")
    return True, f"Application {outcome.lower()} and decision reason recorded."


def record_disbursement(record: dict[str, Any], role: str, account_id: str,
                        disbursed_date, rate: float, term: int,
                        schedule: list[dict[str, Any]]) -> tuple[bool, str]:
    if not can_perform_action(role, "loan.disburse"):
        return False, "Only a Loan Manager can authorize and record disbursement."
    if record.get("status") != "Approved" or not schedule or not account_id or not 0 <= rate <= 36 or not 6 <= term <= 240:
        return False, "Only an approved loan with valid terms can be recorded for disbursement."
    previous_rate = record.get("interest_rate")
    previous_term = record.get("loan_term_months")
    if (previous_rate != float(rate) or previous_term != int(term)) and not can_perform_action(role, "loan.change_terms"):
        return False, "You do not have permission to change approved loan terms."
    record.update(loan_account_id=account_id, disbursed_date=disbursed_date,
                  interest_rate=float(rate), loan_term_months=int(term),
                  status="Disbursed", repayment_schedule=schedule)
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Disbursement recorded as {account_id}; ${record['loan_amount']:,.2f} at {float(rate):.2f}% for {int(term)} months (prototype operation)"})
    if previous_rate != float(rate):
        _history(record, role, "interest rate at disbursement", previous_rate, float(rate), "Manager-confirmed disbursement terms", "Terms confirmed")
    if previous_term != int(term):
        _history(record, role, "loan term at disbursement", previous_term, int(term), "Manager-confirmed disbursement terms", "Terms confirmed")
    _history(record, role, "loan disbursement", "Approved", "Disbursed", str(disbursed_date), "Disbursement recorded")
    return True, "Disbursement recorded in the prototype. No external bank transfer was made."


def record_repayment(record: dict[str, Any], role: str, payment_date,
                     amount: float, method: str, notes: str = "") -> tuple[bool, str]:
    if not can_perform_action(role, "loan.record_repayment"):
        return False, "Only a Loan Manager can record official repayment transactions."
    schedule = record.get("repayment_schedule") or []
    if record.get("status") != "Disbursed" or not schedule or amount <= 0:
        return False, "A positive repayment can only be recorded against an active disbursed loan."
    remaining = float(amount)
    for row in schedule:
        if remaining <= 0.01:
            break
        if float(row.get("remaining_due", 0)) > 0.01:
            applied = min(remaining, float(row["remaining_due"]))
            row["amount_paid"] = round(float(row.get("amount_paid", 0)) + applied, 2)
            row["remaining_due"] = round(max(float(row["total_due"]) - row["amount_paid"], 0), 2)
            row["status"] = "Paid" if row["remaining_due"] <= 0.01 else "Partial"
            remaining = round(remaining - applied, 2)
    applied_amount = round(float(amount) - remaining, 2)
    if applied_amount <= 0:
        return False, "No outstanding installment balance is available for this repayment."
    record.setdefault("payments", []).append({
        "payment_id": f"PAY-{len(record.get('payments', [])) + 1:03d}",
        "payment_date": payment_date, "amount": applied_amount, "method": method,
        "notes": notes.strip() or "Recorded in session",
    })
    if all(float(row.get("remaining_due", 0)) <= 0.01 for row in schedule):
        record["status"] = "Fully Repaid"
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Repayment recorded: {applied_amount:.2f} via {method}"})
    _history(record, role, "repayment", None, applied_amount, notes or method, "Payment recorded")
    return True, f"Recorded repayment of {applied_amount:.2f}."


def record_collection_followup(record: dict[str, Any], role: str, channel: str,
                               outcome: str, promise_date) -> tuple[bool, str]:
    if not can_perform_action(role, "risk.record_collection_followup"):
        return False, "You do not have permission to record loan follow-up."
    if not outcome.strip() or record.get("status") != "Disbursed":
        return False, "Select an active loan and enter a follow-up outcome."
    record.setdefault("collection_logs", []).insert(0, {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "officer": role, "channel": channel, "outcome": outcome.strip(),
        "promise_date": promise_date.isoformat() if hasattr(promise_date, "isoformat") else str(promise_date),
    })
    record.setdefault("activity_log", []).append({"timestamp": now(), "actor": role,
        "event": f"Collection follow-up logged: {outcome.strip()}"})
    _history(record, role, "collection follow-up", None, outcome.strip(), channel, "Follow-up recorded")
    return True, "Collection follow-up recorded."
