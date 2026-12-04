"""Shared session-state store and illustrative FinGuard AI banking records."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd
import streamlit as st

from utils.calculations import (
    build_amortization_schedule,
    calculate_dpd_and_bucket,
    illustrative_risk_assessment,
)

ALL_PERMISSIONS: frozenset[str] = frozenset(
    {
        "apps.create_edit_submit",
        "apps.collect_docs",
        "apps.review_docs",
        "apps.view_pii",
        "apps.request_corrections",
        "apps.approve_sensitive",
        "apps.limited_view",
        "assess.submit_status",
        "assess.manage_recommend",
        "assess.final_decision",
        "debt.enter_financials",
        "debt.analyze_evaluate",
        "loans.manage_disburse_repay",
        "loans.follow_up",
        "loans.record_inquiry",
        "risk.manage_monitoring",
        "analytics.export_reports",
        "analytics.macro_stress",
    }
)

STAFF_ROLES: dict[str, dict[str, Any]] = {
    "All roles (full preview)": {
        "short": "All roles",
        "description": "Full access to all seven FinGuard AI prototype modules and actions.",
        "dashboard_focus": "Full executive & operational overview across all banking roles.",
        "pages": [
            "dashboard",
            "loan-applications",
            "credit-assessment",
            "debt-analysis",
            "loan-management",
            "risk-monitoring",
            "banking-analytics",
        ],
        "permissions": ALL_PERMISSIONS - {"apps.limited_view"},
    },
    "Loan officer": {
        "short": "Loan officer",
        "description": "Review collected documents (read-only), request missing docs from CS, create/submit loan applications, and follow up loans.",
        "dashboard_focus": "Own workload — document packet review, official loan intake, and borrower follow-ups.",
        "pages": [
            "dashboard",
            "loan-applications",
            "credit-assessment",
            "debt-analysis",
            "loan-management",
            "risk-monitoring",
        ],
        "permissions": frozenset(
            {
                "apps.create_edit_submit",
                "apps.review_docs",
                "apps.view_pii",
                "assess.submit_status",
                "debt.enter_financials",
                "loans.follow_up",
            }
        ),
    },
    "Credit analyst": {
        "short": "Credit analyst",
        "description": "Review applications, request corrections, manage credit assessment & debt analysis, and view credit analytics.",
        "dashboard_focus": "Assessment workload — applications awaiting credit risk evaluation and recommendation.",
        "pages": [
            "dashboard",
            "loan-applications",
            "credit-assessment",
            "debt-analysis",
            "loan-management",
            "risk-monitoring",
            "banking-analytics",
        ],
        "permissions": frozenset(
            {
                "apps.request_corrections",
                "assess.manage_recommend",
                "debt.enter_financials",
                "debt.analyze_evaluate",
            }
        ),
    },
    "Loan manager": {
        "short": "Loan manager",
        "description": "Final lending decisions, sensitive approvals, loan disbursement/repayment management, and management reports.",
        "dashboard_focus": "Overall performance — approval queue, active portfolio balance, and management KPIs.",
        "pages": [
            "dashboard",
            "loan-applications",
            "credit-assessment",
            "debt-analysis",
            "loan-management",
            "risk-monitoring",
            "banking-analytics",
        ],
        "permissions": frozenset(
            {
                "apps.approve_sensitive",
                "apps.view_pii",
                "assess.final_decision",
                "loans.manage_disburse_repay",
                "risk.manage_monitoring",
                "analytics.export_reports",
                "analytics.macro_stress",
            }
        ),
    },
    "Risk management officer": {
        "short": "Risk officer",
        "description": "Monitor portfolio risk, manage early-warning alerts & risk analysis, and run macro stress analytics.",
        "dashboard_focus": "Risk overview — high-risk exposure, PAR30, and early-warning borrower alerts.",
        "pages": [
            "dashboard",
            "loan-applications",
            "credit-assessment",
            "debt-analysis",
            "loan-management",
            "risk-monitoring",
            "banking-analytics",
        ],
        "permissions": frozenset(
            {
                "risk.manage_monitoring",
                "analytics.export_reports",
                "analytics.macro_stress",
            }
        ),
    },
    "Customer service officer": {
        "short": "Customer service",
        "description": "Limited application view to collect documents, view customer loan terms, and record borrower inquiries.",
        "dashboard_focus": "Support workload — customer loan accounts, repayment status, and document collection.",
        "pages": [
            "dashboard",
            "loan-applications",
            "loan-management",
        ],
        "permissions": frozenset(
            {
                "apps.limited_view",
                "apps.collect_docs",
                "apps.view_pii",
                "loans.record_inquiry",
            }
        ),
    },
}


def has_permission(role_name: str, permission: str) -> bool:
    """Return True if the given staff role holds the specified feature permission."""
    role_meta = STAFF_ROLES.get(role_name)
    if not role_meta:
        return False
    return permission in role_meta.get("permissions", frozenset())

LOAN_PURPOSES = ("Business", "Personal", "Home", "Education", "Agriculture", "Vehicle")
APPLICATION_STATUSES = (
    "Pending",
    "Under Review",
    "Under Assessment",
    "Pending Approval",
    "Approved",
    "Disbursed",
    "Fully Repaid",
    "Rejected",
)


def _make_initial_records(reference_date: date | None = None) -> list[dict[str, Any]]:
    """Build cohesive, clearly labelled illustrative banking records."""
    today = reference_date or date.today()

    raw_templates: list[dict[str, Any]] = [
        {
            "application_id": "FG-2026-0101",
            "applicant_name": "Sokha Dara",
            "borrower_type": "Business",
            "phone": "+855 12 401 101",
            "email": "sokha.dara@demo.invalid",
            "province": "Phnom Penh",
            "employment_status": "Business owner",
            "occupation": "Wholesale grocery distributor",
            "work_experience_years": 7,
            "monthly_income": 6800.0,
            "monthly_expenses": 3100.0,
            "existing_debt_balance": 9500.0,
            "monthly_debt_payment": 480.0,
            "loan_amount": 35000.0,
            "loan_purpose": "Business",
            "loan_term_months": 36,
            "interest_rate": 11.0,
            "days_ago": 195,
            "status": "Disbursed",
            "thin_file": False,
            "alt_data_verified": True,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": True},
            "disbursed_days_ago": 185,
            "paid_installments": 6,
            "partial_payment": 0.0,
            "analyst_notes": "Strong wholesale cash flow and consistent bank turnover.",
            "recommendation": "Approve with standard quarterly check-in",
        },
        {
            "application_id": "FG-2026-0102",
            "applicant_name": "Vannak Chan",
            "borrower_type": "Personal",
            "phone": "+855 17 502 204",
            "email": "vannak.chan@demo.invalid",
            "province": "Siem Reap",
            "employment_status": "Full-time",
            "occupation": "Hospitality operations lead",
            "work_experience_years": 5,
            "monthly_income": 2400.0,
            "monthly_expenses": 1150.0,
            "existing_debt_balance": 4200.0,
            "monthly_debt_payment": 240.0,
            "loan_amount": 12000.0,
            "loan_purpose": "Personal",
            "loan_term_months": 24,
            "interest_rate": 12.5,
            "days_ago": 160,
            "status": "Disbursed",
            "thin_file": True,
            "alt_data_verified": True,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": False},
            "disbursed_days_ago": 152,
            "paid_installments": 4,
            "partial_payment": 200.0,
            "analyst_notes": "Thin bureau history supplemented with 12-month payroll & utility records.",
            "recommendation": "Approve (financial inclusion review)",
        },
        {
            "application_id": "FG-2026-0103",
            "applicant_name": "Channary Kim",
            "borrower_type": "Business",
            "phone": "+855 89 310 882",
            "email": "channary.kim@demo.invalid",
            "province": "Battambang",
            "employment_status": "Self-employed",
            "occupation": "Rice milling & logistics",
            "work_experience_years": 9,
            "monthly_income": 5400.0,
            "monthly_expenses": 2950.0,
            "existing_debt_balance": 18500.0,
            "monthly_debt_payment": 920.0,
            "loan_amount": 42000.0,
            "loan_purpose": "Agriculture",
            "loan_term_months": 36,
            "interest_rate": 10.5,
            "days_ago": 240,
            "status": "Disbursed",
            "thin_file": False,
            "alt_data_verified": False,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": True},
            "disbursed_days_ago": 230,
            "paid_installments": 5,
            "partial_payment": 0.0,
            "analyst_notes": "Seasonal harvest revenue; monitor debt burden closely.",
            "recommendation": "Approve with seasonal monitoring",
        },
        {
            "application_id": "FG-2026-0104",
            "applicant_name": "Rithy Meas",
            "borrower_type": "Personal",
            "phone": "+855 77 884 119",
            "email": "rithy.meas@demo.invalid",
            "province": "Phnom Penh",
            "employment_status": "Full-time",
            "occupation": "Senior civil engineer",
            "work_experience_years": 11,
            "monthly_income": 4900.0,
            "monthly_expenses": 1900.0,
            "existing_debt_balance": 6000.0,
            "monthly_debt_payment": 310.0,
            "loan_amount": 65000.0,
            "loan_purpose": "Home",
            "loan_term_months": 120,
            "interest_rate": 8.9,
            "days_ago": 130,
            "status": "Disbursed",
            "thin_file": False,
            "alt_data_verified": True,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": True},
            "disbursed_days_ago": 120,
            "paid_installments": 4,
            "partial_payment": 0.0,
            "analyst_notes": "Low leverage and verified property collateral.",
            "recommendation": "Approve",
        },
        {
            "application_id": "FG-2026-0105",
            "applicant_name": "Bopha Lim",
            "borrower_type": "Business",
            "phone": "+855 96 441 720",
            "email": "bopha.lim@demo.invalid",
            "province": "Kandal",
            "employment_status": "Business owner",
            "occupation": "Garment subcontractor",
            "work_experience_years": 4,
            "monthly_income": 4100.0,
            "monthly_expenses": 2650.0,
            "existing_debt_balance": 21000.0,
            "monthly_debt_payment": 1150.0,
            "loan_amount": 28000.0,
            "loan_purpose": "Business",
            "loan_term_months": 24,
            "interest_rate": 13.0,
            "days_ago": 14,
            "status": "Under Assessment",
            "thin_file": False,
            "alt_data_verified": False,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": False, "Collateral": True},
            "analyst_notes": "Elevated existing debt service; verifying second MFI facility.",
            "recommendation": "Pending analyst review",
        },
        {
            "application_id": "FG-2026-0106",
            "applicant_name": "Piseth Nhem",
            "borrower_type": "Personal",
            "phone": "+855 15 229 603",
            "email": "piseth.nhem@demo.invalid",
            "province": "Phnom Penh",
            "employment_status": "Full-time",
            "occupation": "Software developer",
            "work_experience_years": 3,
            "monthly_income": 2800.0,
            "monthly_expenses": 1050.0,
            "existing_debt_balance": 1200.0,
            "monthly_debt_payment": 95.0,
            "loan_amount": 9500.0,
            "loan_purpose": "Education",
            "loan_term_months": 24,
            "interest_rate": 9.5,
            "days_ago": 7,
            "status": "Under Assessment",
            "thin_file": True,
            "alt_data_verified": True,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": False},
            "analyst_notes": "No prior bank loans; strong salary deposits and zero missed utility bills.",
            "recommendation": "Pending analyst review",
        },
        {
            "application_id": "FG-2026-0107",
            "applicant_name": "Sreypov Heng",
            "borrower_type": "Personal",
            "phone": "+855 92 773 418",
            "email": "sreypov.heng@demo.invalid",
            "province": "Kampong Cham",
            "employment_status": "Self-employed",
            "occupation": "Pharmacy owner",
            "work_experience_years": 6,
            "monthly_income": 3500.0,
            "monthly_expenses": 1600.0,
            "existing_debt_balance": 3500.0,
            "monthly_debt_payment": 180.0,
            "loan_amount": 18000.0,
            "loan_purpose": "Business",
            "loan_term_months": 36,
            "interest_rate": 11.2,
            "days_ago": 4,
            "status": "Approved",
            "thin_file": False,
            "alt_data_verified": True,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": True},
            "analyst_notes": "Credit committee approved; awaiting disbursement setup.",
            "recommendation": "Approve",
        },
        {
            "application_id": "FG-2026-0108",
            "applicant_name": "Daro Keo",
            "borrower_type": "Personal",
            "phone": "+855 10 618 905",
            "email": "daro.keo@demo.invalid",
            "province": "Phnom Penh",
            "employment_status": "Contract",
            "occupation": "Independent logistics driver",
            "work_experience_years": 2,
            "monthly_income": 1650.0,
            "monthly_expenses": 980.0,
            "existing_debt_balance": 5800.0,
            "monthly_debt_payment": 340.0,
            "loan_amount": 14000.0,
            "loan_purpose": "Vehicle",
            "loan_term_months": 36,
            "interest_rate": 13.5,
            "days_ago": 2,
            "status": "Pending",
            "thin_file": True,
            "alt_data_verified": False,
            "docs_verified": {"ID / KYC": True, "Income Proof": False, "Bank Statements": False, "Collateral": False},
            "analyst_notes": "Awaiting mobile-money statements and vehicle valuation.",
            "recommendation": "Pending initial review",
        },
        {
            "application_id": "FG-2026-0109",
            "applicant_name": "Kosal Prak",
            "borrower_type": "Personal",
            "phone": "+855 88 904 312",
            "email": "kosal.prak@demo.invalid",
            "province": "Preah Sihanouk",
            "employment_status": "Full-time",
            "occupation": "Port supervisor",
            "work_experience_years": 8,
            "monthly_income": 3200.0,
            "monthly_expenses": 1350.0,
            "existing_debt_balance": 0.0,
            "monthly_debt_payment": 0.0,
            "loan_amount": 10000.0,
            "loan_purpose": "Personal",
            "loan_term_months": 12,
            "interest_rate": 10.0,
            "days_ago": 390,
            "status": "Fully Repaid",
            "thin_file": False,
            "alt_data_verified": True,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": False},
            "disbursed_days_ago": 385,
            "paid_installments": 12,
            "partial_payment": 0.0,
            "analyst_notes": "All 12 installments paid on time.",
            "recommendation": "Approve",
        },
        {
            "application_id": "FG-2026-0110",
            "applicant_name": "Sovannarith Tep",
            "borrower_type": "Business",
            "phone": "+855 11 337 540",
            "email": "sovannarith.tep@demo.invalid",
            "province": "Phnom Penh",
            "employment_status": "Self-employed",
            "occupation": "Electronics reseller",
            "work_experience_years": 1,
            "monthly_income": 2100.0,
            "monthly_expenses": 1450.0,
            "existing_debt_balance": 19000.0,
            "monthly_debt_payment": 890.0,
            "loan_amount": 25000.0,
            "loan_purpose": "Business",
            "loan_term_months": 24,
            "interest_rate": 14.0,
            "days_ago": 28,
            "status": "Rejected",
            "thin_file": False,
            "alt_data_verified": False,
            "docs_verified": {"ID / KYC": True, "Income Proof": True, "Bank Statements": True, "Collateral": False},
            "analyst_notes": "Declined due to severe over-indebtedness (projected DTI > 90%).",
            "recommendation": "Decline — excessive debt burden",
        },
    ]

    records: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_templates, start=1):
        app_date = today - timedelta(days=item["days_ago"])
        assessment = illustrative_risk_assessment(item)

        record: dict[str, Any] = {
            **{k: v for k, v in item.items() if k not in {"days_ago", "disbursed_days_ago", "paid_installments", "partial_payment"}},
            "application_date": app_date,
            "risk_tier": assessment["tier"],
            "risk_pd_pct": assessment["pd_pct"],
            "projected_dti": assessment["projected_dti"],
            "estimated_installment": assessment["estimated_installment"],
            "loan_account_id": None,
            "disbursed_date": None,
            "repayment_schedule": [],
            "payments": [],
            "collection_logs": [],
            "activity_log": [
                {
                    "timestamp": datetime.combine(app_date, datetime.min.time(), tzinfo=timezone.utc)
                    .strftime("%Y-%m-%d %H:%M UTC"),
                    "actor": "Loan officer",
                    "event": f"Application {item['application_id']} created (demo data)",
                }
            ],
        }

        if item["status"] in {"Disbursed", "Fully Repaid"}:
            disb_date = today - timedelta(days=item["disbursed_days_ago"])
            first_due = disb_date + timedelta(days=30)
            schedule = build_amortization_schedule(
                principal=item["loan_amount"],
                annual_rate_pct=item["interest_rate"],
                months=item["loan_term_months"],
                first_due_date=first_due,
                paid_installments=item["paid_installments"],
                partial_payment=item["partial_payment"],
            )
            record["loan_account_id"] = f"LN-2026-{idx:04d}"
            record["disbursed_date"] = disb_date
            record["repayment_schedule"] = schedule
            record["payments"] = [
                {
                    "payment_id": f"PAY-{idx:02d}-{row['installment_no']:02d}",
                    "payment_date": row["due_date"] - timedelta(days=1),
                    "amount": row["amount_paid"],
                    "method": "Bank transfer",
                    "notes": f"Installment #{row['installment_no']}",
                }
                for row in schedule
                if row["amount_paid"] > 0
            ]
            dpd, _, _ = calculate_dpd_and_bucket(schedule, as_of=today)
            if dpd > 0:
                record["collection_logs"].append(
                    {
                        "date": (today - timedelta(days=min(dpd, 3))).isoformat(),
                        "officer": "Loan manager",
                        "channel": "Phone call",
                        "outcome": "Borrower contacted — requested short grace window",
                        "promise_date": (today + timedelta(days=5)).isoformat(),
                    }
                )

        records.append(record)

    return records


def _make_initial_handoffs() -> list[dict[str, Any]]:
    """Seed illustrative inter-role handoff messages so the Role Inbox is live on launch."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return [
        {
            "id": "HO-0001",
            "timestamp": now_str,
            "from_role": "Loan officer",
            "to_role": "Credit analyst",
            "application_id": "FG-2026-0105",
            "subject": "Submitted for credit assessment",
            "message": "Bopha Lim application ready for review. Please check existing MFI debt service.",
            "target_page": "app_pages/credit_assessment.py",
            "target_slug": "credit-assessment",
            "read": False,
        },
        {
            "id": "HO-0002",
            "timestamp": now_str,
            "from_role": "Credit analyst",
            "to_role": "Loan manager",
            "application_id": "FG-2026-0107",
            "subject": "Approved — ready for disbursement",
            "message": "Sreypov Heng ($18,000) approved by credit review. Ready for disbursement and schedule setup.",
            "target_page": "app_pages/loan_management.py",
            "target_slug": "loan-management",
            "read": False,
        },
        {
            "id": "HO-0003",
            "timestamp": now_str,
            "from_role": "Risk management officer",
            "to_role": "Loan manager",
            "application_id": "FG-2026-0103",
            "subject": "Early-warning DPD alert",
            "message": "Channary Kim (LN-2026-0003) has overdue installments. Please follow up on seasonal repayment.",
            "target_page": "app_pages/risk_monitoring.py",
            "target_slug": "risk-monitoring",
            "read": False,
        },
    ]


DOCUMENT_PACKET_STATUSES: tuple[str, ...] = (
    "Submitted to Loan Officer",
    "Missing Documents",
    "Verified / Ready",
    "Converted to Application",
)


def _make_initial_document_packets() -> list[dict[str, Any]]:
    """Seed illustrative in-session sensitive document packets collected by Customer Service."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return [
        {
            "packet_id": "DOC-2026-0001",
            "applicant_name": "Nary Sokha",
            "borrower_type": "Personal",
            "province": "Phnom Penh",
            "phone": "+855 12 884 210",
            "relative_phone": "+855 17 443 912",
            "email": "nary.sokha@example.com",
            "facebook_url": "https://facebook.com/nary.sokha",
            "residence_doc_type": "Family record book",
            "status": "Submitted to Loan Officer",
            "linked_application_id": None,
            "missing_items": [],
            "missing_note": "",
            "collection_note": "Original National ID sighted at front desk; 6-month bank statement attached.",
            "collected_by": "Customer service officer",
            "created_at": now_str,
            "updated_at": now_str,
            "documents": {
                "id_card_front": {
                    "label": "ID card or passport (front side)",
                    "file_name": "nary_id_front.jpg",
                    "asset_path": "assets/jpg/nary_id_front.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "73.2 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "residence_doc": {
                    "label": "Family record book",
                    "file_name": "nary_family_book.jpg",
                    "asset_path": "assets/jpg/nary_family_book.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "272.5 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "bank_statement": {
                    "label": "Bank statement",
                    "file_name": "nary_bank_statement.jpg",
                    "asset_path": "assets/jpg/nary_bank_statement.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "80.1 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "income_proof": {
                    "label": "Income proof",
                    "file_name": "nary_income_proof.jpg",
                    "asset_path": "assets/jpg/nary_income_proof.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "22.1 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "borrower_face": {
                    "label": "Borrower photo (face)",
                    "file_name": "nary_face.jpg",
                    "asset_path": "assets/jpg/nary_face.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "32.2 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "cbc_form": {
                    "label": "CBC form",
                    "file_name": "nary_cbc_form.jpg",
                    "asset_path": "assets/jpg/nary_cbc_form.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "116.2 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
            },
            "activity_log": [
                {
                    "timestamp": now_str,
                    "actor": "Customer service officer",
                    "event": "Document packet DOC-2026-0001 collected and delivered to Loan Officer",
                }
            ],
        },
        {
            "packet_id": "DOC-2026-0002",
            "applicant_name": "Piseth Chhorn",
            "borrower_type": "Business",
            "province": "Siem Reap",
            "phone": "+855 89 512 309",
            "relative_phone": "+855 12 309 778",
            "email": "",
            "facebook_url": "",
            "residence_doc_type": "Carnet de Résidence",
            "status": "Missing Documents",
            "linked_application_id": None,
            "missing_items": ["Bank statement", "CBC form"],
            "missing_note": "Please collect the latest 6-month bank statement and signed CBC consent form.",
            "collection_note": "Initial KYC collected; customer returning with bank statement.",
            "collected_by": "Customer service officer",
            "created_at": now_str,
            "updated_at": now_str,
            "documents": {
                "id_card_front": {
                    "label": "ID card or passport (front side)",
                    "file_name": "piseth_id_front.jpg",
                    "asset_path": "assets/jpg/piseth_id_front.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "190.9 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "residence_doc": {
                    "label": "Carnet de Résidence",
                    "file_name": "piseth_carnet_residence.jpg",
                    "asset_path": "assets/jpg/piseth_carnet_residence.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "157.2 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "income_proof": {
                    "label": "Income proof",
                    "file_name": "piseth_income_proof.jpg",
                    "asset_path": "assets/jpg/piseth_income_proof.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "98.6 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
                "borrower_face": {
                    "label": "Borrower photo (face)",
                    "file_name": "piseth_face.jpg",
                    "asset_path": "assets/jpg/piseth_face.jpg",
                    "mime_type": "image/jpeg",
                    "size_label": "235.4 KB",
                    "uploaded_at": now_str,
                    "uploaded_by": "Customer service officer",
                },
            },
            "activity_log": [
                {
                    "timestamp": now_str,
                    "actor": "Customer service officer",
                    "event": "Document packet DOC-2026-0002 submitted to Loan Officer",
                },
                {
                    "timestamp": now_str,
                    "actor": "Loan officer",
                    "event": "Requested missing documents: Bank statement, CBC form",
                },
            ],
        },
    ]


def init_session_state() -> None:
    """Initialize FinGuard AI shared session state once per user session."""
    if "staff_role" not in st.session_state:
        st.session_state.staff_role = "All roles (full preview)"
    if "loan_records" not in st.session_state:
        st.session_state.loan_records = _make_initial_records()
    if "selected_app_id" not in st.session_state:
        st.session_state.selected_app_id = st.session_state.loan_records[0]["application_id"]
    if "handoff_messages" not in st.session_state:
        st.session_state.handoff_messages = _make_initial_handoffs()
    if "document_packets" not in st.session_state:
        st.session_state.document_packets = _make_initial_document_packets()
    if "selected_packet_id" not in st.session_state:
        st.session_state.selected_packet_id = st.session_state.document_packets[0]["packet_id"]


def add_handoff(
    from_role: str,
    to_role: str,
    application_id: str,
    subject: str,
    message: str,
    target_page: str = "app_pages/dashboard.py",
    target_slug: str = "dashboard",
) -> dict[str, Any]:
    """Create a new inter-role handoff notification in session state."""
    init_session_state()
    items = st.session_state.handoff_messages
    entry = {
        "id": f"HO-{len(items) + 1:04d}",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "from_role": from_role,
        "to_role": to_role,
        "application_id": application_id,
        "subject": subject,
        "message": message,
        "target_page": target_page,
        "target_slug": target_slug,
        "read": False,
    }
    items.insert(0, entry)
    return entry


def get_handoffs_for_role(role_name: str) -> list[dict[str, Any]]:
    """Return handoff messages addressed to a role (or all messages in All roles view)."""
    init_session_state()
    items = st.session_state.handoff_messages
    if role_name == "All roles (full preview)":
        return items
    return [m for m in items if m["to_role"] == role_name]


def mark_handoff_read(handoff_id: str) -> None:
    """Mark a handoff message as read."""
    init_session_state()
    for item in st.session_state.handoff_messages:
        if item["id"] == handoff_id:
            item["read"] = True
            break


def get_records() -> list[dict[str, Any]]:
    """Return the shared list of loan application & lifecycle records."""
    init_session_state()
    return st.session_state.loan_records


def get_record_by_id(app_id: str) -> dict[str, Any] | None:
    """Look up a single record by application ID."""
    for rec in get_records():
        if rec["application_id"] == app_id:
            return rec
    return None


def records_to_dataframe(records: list[dict[str, Any]] | None = None) -> pd.DataFrame:
    """Convert session records into a summary DataFrame with live monitoring metrics."""
    items = records if records is not None else get_records()
    today = date.today()
    rows: list[dict[str, Any]] = []
    for rec in items:
        schedule = rec.get("repayment_schedule") or []
        dpd, bucket, overdue_amt = calculate_dpd_and_bucket(schedule, as_of=today)
        outstanding = round(
            sum(
                max(row["scheduled_principal"] - max(row["amount_paid"] - row["scheduled_interest"], 0.0), 0.0)
                for row in schedule
            ),
            2,
        )
        rows.append(
            {
                "Application ID": rec["application_id"],
                "Loan Account": rec.get("loan_account_id") or "—",
                "Applicant": rec["applicant_name"],
                "Type": rec["borrower_type"],
                "Purpose": rec["loan_purpose"],
                "Date": rec["application_date"],
                "Loan Amount": float(rec["loan_amount"]),
                "Term (mo)": int(rec["loan_term_months"]),
                "Rate (%)": float(rec["interest_rate"]),
                "Monthly Income": float(rec["monthly_income"]),
                "Projected DTI (%)": float(rec["projected_dti"]),
                "Risk Tier": rec["risk_tier"],
                "PD (%)": float(rec["risk_pd_pct"]),
                "Thin File": bool(rec.get("thin_file", False)),
                "Status": rec["status"],
                "Outstanding": outstanding,
                "DPD": dpd,
                "Aging Bucket": bucket,
                "Overdue Amount": overdue_amt,
            }
        )
    return pd.DataFrame(rows)


def next_application_id() -> str:
    """Generate the next sequential FinGuard application ID."""
    records = get_records()
    max_num = 100
    for rec in records:
        parts = rec["application_id"].split("-")
        if parts and parts[-1].isdigit():
            max_num = max(max_num, int(parts[-1]))
    return f"FG-2026-{max_num + 1:04d}"


def get_document_packets() -> list[dict[str, Any]]:
    """Return the in-session sensitive Document Vault packets."""
    init_session_state()
    return st.session_state.document_packets


def get_document_packet_by_id(packet_id: str | None) -> dict[str, Any] | None:
    """Look up a single sensitive document packet by packet ID."""
    if not packet_id:
        return None
    for pkt in get_document_packets():
        if pkt["packet_id"] == packet_id:
            return pkt
    return None


def next_document_packet_id() -> str:
    """Generate the next sequential Document Collection packet ID."""
    packets = get_document_packets()
    max_num = 0
    for pkt in packets:
        parts = pkt["packet_id"].split("-")
        if parts and parts[-1].isdigit():
            max_num = max(max_num, int(parts[-1]))
    return f"DOC-2026-{max_num + 1:04d}"


def mask_pii_value(value: str | None, kind: str = "phone") -> str:
    """Mask direct PII strings for roles without apps.view_pii permission."""
    raw = (value or "").strip()
    if not raw or raw == "Not provided":
        return "Protected (PII)"
    if kind == "email" and "@" in raw:
        local, domain = raw.split("@", 1)
        return f"{local[:1]}•••@{domain}"
    if kind == "phone" and len(raw) >= 4:
        return f"•••• ••{raw[-3:]}"
    return "Protected (PII)"


def extract_deidentified_doc_features(packet: dict[str, Any] | None) -> dict[str, Any]:
    """Return PII-free document completeness features suitable for downstream roles and ML."""
    docs = (packet or {}).get("documents") or {}
    required_keys = (
        "id_card_front",
        "residence_doc",
        "bank_statement",
        "income_proof",
        "borrower_face",
        "cbc_form",
    )
    optional_keys = ("employee_id_card", "workplace_photo")
    req_present = sum(1 for k in required_keys if k in docs)
    opt_present = sum(1 for k in optional_keys if k in docs)
    return {
        "doc_completeness_pct": round((req_present / len(required_keys)) * 100.0, 1),
        "required_docs_count": req_present,
        "required_docs_total": len(required_keys),
        "optional_docs_count": opt_present,
        "has_id_card": "id_card_front" in docs,
        "has_residence_doc": "residence_doc" in docs,
        "has_bank_statement": "bank_statement" in docs,
        "has_income_proof": "income_proof" in docs,
        "has_borrower_face": "borrower_face" in docs,
        "has_cbc_form": "cbc_form" in docs,
    }


def refresh_record_metrics(record: dict[str, Any]) -> None:
    """Recompute illustrative risk and DTI fields after an edit."""
    assessment = illustrative_risk_assessment(record)
    record["risk_tier"] = assessment["tier"]
    record["risk_pd_pct"] = assessment["pd_pct"]
    record["projected_dti"] = assessment["projected_dti"]
    record["estimated_installment"] = assessment["estimated_installment"]
