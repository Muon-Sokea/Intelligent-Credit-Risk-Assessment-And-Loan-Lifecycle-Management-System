"""FinGuard AI — Floating AssistiveTouch Role Network & Live Handoff Hub."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import time

import pandas as pd
import streamlit as st

from utils.calculations import calculate_dpd_and_bucket, illustrative_risk_assessment
from utils.ml_bridge import load_model_metrics, predict_default_risk
from utils.state import (
    STAFF_ROLES,
    add_handoff,
    get_handoffs_for_role,
    get_record_by_id,
    get_records,
    mark_handoff_read,
)

_CATEGORIES = [
    {"name": "Origination (Maker)", "itemStyle": {"color": "#2563EB"}},
    {"name": "Assessment (Checker)", "itemStyle": {"color": "#7C3AED"}},
    {"name": "ML Engine", "itemStyle": {"color": "#059669"}},
    {"name": "Approval (Approver)", "itemStyle": {"color": "#D97706"}},
    {"name": "Risk Monitoring", "itemStyle": {"color": "#DC2626"}},
    {"name": "Customer Support", "itemStyle": {"color": "#0284C7"}},
]

_ROLE_POSITIONS = {
    "Loan officer": (100, 150, 0, "Intake · Submit · Follow-up"),
    "Credit analyst": (300, 90, 1, "Assess · Debt · Recommend"),
    "ML Scoring Engine": (300, 230, 2, "Auto PD% Scoring"),
    "Loan manager": (500, 90, 3, "Final Decision · Servicing"),
    "Risk management officer": (690, 150, 4, "Monitor · Risk Analytics"),
    "Customer service officer": (500, 230, 5, "Docs · Inquiries · Support"),
}

_BASE_LINKS = [
    ("Loan officer", "Credit analyst", "Intake → Assessment", 0.14),
    ("Credit analyst", "Loan officer", "Corrections / Docs", 0.20),
    ("Credit analyst", "ML Scoring Engine", "Live PD%", 0.18),
    ("ML Scoring Engine", "Credit analyst", "Risk Score", 0.18),
    ("Credit analyst", "Loan manager", "Recommendation", 0.14),
    ("Loan manager", "Loan officer", "Final Decision", 0.22),
    ("Loan manager", "Risk management officer", "Disbursed", 0.14),
    ("Risk management officer", "Loan manager", "Risk Alert", 0.20),
    ("Customer service officer", "Loan officer", "Docs Packet", 0.16),
    ("Loan officer", "Customer service officer", "Missing Docs Request", 0.22),
    ("Customer service officer", "Loan manager", "Inquiry / Escalation", 0.18),
    ("Loan manager", "Customer service officer", "Loan Terms", 0.18),
]

_ROLE_DEFAULT_TARGET = {
    "Loan officer": ("app_pages/loan_applications.py", "loan-applications"),
    "Credit analyst": ("app_pages/credit_assessment.py", "credit-assessment"),
    "Loan manager": ("app_pages/credit_assessment.py", "credit-assessment"),
    "Risk management officer": ("app_pages/risk_monitoring.py", "risk-monitoring"),
    "Customer service officer": ("app_pages/loan_management.py", "loan-management"),
}

_PERMISSION_MATRIX_ROWS = [
    {
        "Feature": "Dashboard",
        "Loan officer": "View own workload",
        "Credit analyst": "View assessment workload",
        "Loan manager": "View overall performance",
        "Risk management officer": "View risk overview",
        "Customer service officer": "View support workload",
    },
    {
        "Feature": "Loan Applications",
        "Loan officer": "Review docs (read-only), request missing docs, create & submit",
        "Credit analyst": "View (PII masked), review, request corrections",
        "Loan manager": "Review, approve/reject sensitive changes",
        "Risk management officer": "View risk info (PII masked)",
        "Customer service officer": "Limited view, collect & update borrower documents",
    },
    {
        "Feature": "Credit Assessment",
        "Loan officer": "Submit applications, view status",
        "Credit analyst": "Manage assessment, analyze, recommend",
        "Loan manager": "Review, final lending decision",
        "Risk management officer": "View risk results",
        "Customer service officer": "No access",
    },
    {
        "Feature": "Debt Analysis",
        "Loan officer": "Enter initial financial data",
        "Credit analyst": "Analyze, calculate, evaluate",
        "Loan manager": "Review results",
        "Risk management officer": "View risk indicators",
        "Customer service officer": "No access",
    },
    {
        "Feature": "Loan Management",
        "Loan officer": "View, follow up",
        "Credit analyst": "View loan information",
        "Loan manager": "Manage loans, disbursement & repayment",
        "Risk management officer": "Monitor loan performance",
        "Customer service officer": "View customer loan info, record inquiries",
    },
    {
        "Feature": "Risk Monitoring",
        "Loan officer": "View permitted alerts",
        "Credit analyst": "View borrower risk indicators",
        "Loan manager": "Review risk alerts",
        "Risk management officer": "Manage monitoring & risk analysis",
        "Customer service officer": "No access",
    },
    {
        "Feature": "Banking Analytics",
        "Loan officer": "No access",
        "Credit analyst": "View credit analytics",
        "Loan manager": "View & export management reports",
        "Risk management officer": "View & analyze risk analytics",
        "Customer service officer": "No access",
    },
]

_GLOSSARY_ITEMS = [
    # --- Abbreviations ---
    {"Term": "PD / PD%", "Category": "Abbreviation", "Full Form": "Probability of Default", "Explanation": "Estimated percentage chance that a borrower may fail to repay a loan on time."},
    {"Term": "DTI", "Category": "Abbreviation", "Full Form": "Debt-to-Income Ratio", "Explanation": "Total monthly debt payments (existing + new loan) divided by monthly income."},
    {"Term": "DSCR", "Category": "Abbreviation", "Full Form": "Debt Service Coverage Ratio", "Explanation": "Net cash flow available (income minus expenses) divided by total monthly debt service."},
    {"Term": "DPD", "Category": "Abbreviation", "Full Form": "Days Past Due", "Explanation": "Number of calendar days a scheduled loan installment is overdue past its due date."},
    {"Term": "PAR30", "Category": "Abbreviation", "Full Form": "Portfolio at Risk (30+ Days)", "Explanation": "Share of total active loan balance belonging to accounts with 30 or more days past due."},
    {"Term": "CBC", "Category": "Abbreviation", "Full Form": "Credit Bureau Cambodia", "Explanation": "National credit reporting agency providing borrower credit history and consent forms."},
    {"Term": "KYC", "Category": "Abbreviation", "Full Form": "Know Your Customer", "Explanation": "Identity and residence verification checks (ID/Passport, Family Record Book / Carnet de Résidence)."},
    {"Term": "MFI", "Category": "Abbreviation", "Full Form": "Microfinance Institution", "Explanation": "Financial institution providing small-to-medium loans, commonly tracked for existing debt."},
    {"Term": "ROC-AUC", "Category": "Abbreviation", "Full Form": "Receiver Operating Characteristic — Area Under Curve", "Explanation": "ML classification metric (0.5–1.0) measuring how well the model separates default vs. non-default borrowers."},
    {"Term": "RBAC", "Category": "Abbreviation", "Full Form": "Role-Based Access Control", "Explanation": "Security model restricting pages and actions based on the logged-in staff role."},
    {"Term": "ML", "Category": "Abbreviation", "Full Form": "Machine Learning", "Explanation": "Data-driven predictive model trained on historical loan data to support credit risk scoring."},
    {"Term": "CSV", "Category": "Abbreviation", "Full Form": "Comma-Separated Values", "Explanation": "Standard tabular file format used to export schedules, reports, and stress-test outputs."},
    # --- Technical & Banking Terms ---
    {"Term": "Thin Credit File", "Category": "Technical Term", "Full Form": "Limited Bureau History", "Explanation": "Borrower with little or no traditional bank loan history; reviewed using alternative evidence rather than auto-declined."},
    {"Term": "Alternative Data", "Category": "Technical Term", "Full Form": "Non-Traditional Financial Evidence", "Explanation": "Utility bills, rent receipts, payroll deposits, or mobile-money records used to evaluate thin-file borrowers."},
    {"Term": "Amortization Schedule", "Category": "Technical Term", "Full Form": "Installment Repayment Table", "Explanation": "Month-by-month repayment plan breaking each installment into principal, interest, and closing balance."},
    {"Term": "Aging Bucket", "Category": "Technical Term", "Full Form": "Delinquency Grouping", "Explanation": "Classification of active loans by overdue severity: Current, 1–30 DPD, 31–60 DPD, 61–90 DPD, and 90+ DPD."},
    {"Term": "Stress Testing", "Category": "Technical Term", "Full Form": "Shock / Scenario Simulation", "Explanation": "Simulating income drops, interest-rate hikes, or expense increases to test borrower and portfolio resilience."},
    {"Term": "Over-Indebtedness", "Category": "Technical Term", "Full Form": "Excessive Debt Burden", "Explanation": "Condition where a borrower's total debt payments exceed sustainable income capacity (high DTI / negative surplus)."},
    {"Term": "Disbursement", "Category": "Technical Term", "Full Form": "Loan Fund Release", "Explanation": "Activating an approved loan, issuing a loan account ID, and generating its repayment schedule."},
    {"Term": "Carnet de Résidence", "Category": "Technical Term", "Full Form": "Residence Book", "Explanation": "Official Cambodian household residence document accepted alongside Family Record Book for KYC."},
    {"Term": "Maker-Checker-Approver", "Category": "Technical Term", "Full Form": "Segregation of Duties", "Explanation": "Banking control flow: Loan Officer creates → Credit Analyst reviews & recommends → Loan Manager makes final decision."},
    {"Term": "Handoff", "Category": "Technical Term", "Full Form": "Inter-Role Task Transfer", "Explanation": "Structured notification passing a borrower case and context from one banking role to the next."},
    {"Term": "Decision-Support Aid", "Category": "Technical Term", "Full Form": "Human-in-the-Loop Risk Indicator", "Explanation": "AI/rule risk score designed to inform human credit officers rather than automate final approval or rejection."},
    # --- Application & Loan Statuses ---
    {"Term": "Pending", "Category": "Status", "Full Form": "Initial Intake", "Explanation": "New application created by Loan Officer; awaiting initial document collection and verification."},
    {"Term": "Under Review", "Category": "Status", "Full Form": "Correction / Document Follow-up", "Explanation": "Application returned for missing documents or corrections before credit assessment."},
    {"Term": "Under Assessment", "Category": "Status", "Full Form": "Credit Risk Evaluation", "Explanation": "Submitted to Credit Analyst for ML default risk scoring (PD%), DTI/DSCR check, and recommendation."},
    {"Term": "Pending Approval", "Category": "Status", "Full Form": "Awaiting Final Decision", "Explanation": "Credit Analyst submitted a recommendation; awaiting Loan Manager's final Approve or Reject decision."},
    {"Term": "Approved", "Category": "Status", "Full Form": "Approved for Disbursement", "Explanation": "Loan Manager approved the loan; ready for disbursement and amortization schedule generation."},
    {"Term": "Disbursed", "Category": "Status", "Full Form": "Active Loan Account", "Explanation": "Funds released, loan account ID issued, repayment schedule active, and monitored for DPD / PAR30."},
    {"Term": "Fully Repaid", "Category": "Status", "Full Form": "Closed / Settled Loan", "Explanation": "All scheduled principal and interest installments have been paid in full."},
    {"Term": "Rejected", "Category": "Status", "Full Form": "Declined Application", "Explanation": "Loan Manager declined the application (e.g., excessive debt burden or unmitigated high risk)."},
    {"Term": "Low / Medium / High Risk", "Category": "Status", "Full Form": "Risk Tier Classification", "Explanation": "Indicative borrower risk band derived from ML PD% and financial capacity indicators."},
]

_STAGES = [
    ("1. Intake", "Loan officer"),
    ("2. Assessment + ML", "Credit analyst"),
    ("3. Final Approval", "Loan manager"),
    ("4. Disbursement", "Loan manager"),
    ("5. Monitoring", "Risk officer"),
]

_STAGE_INDEX_BY_STATUS = {
    "Pending": 0,
    "Under Review": 0,
    "Under Assessment": 1,
    "Pending Approval": 2,
    "Approved": 3,
    "Disbursed": 4,
    "Fully Repaid": 5,
    "Rejected": 2,
}

_SIM_SPEEDS = {"Slow": 2.6, "Normal": 1.6, "Fast": 0.9}

# Read-only walkthrough of one existing loan across the network (never changes records).
_SIM_STEP_COUNT = 9


def _build_steps(rec: dict) -> list[dict]:
    """Build the 9-step demonstration from the selected case's existing data."""
    name = rec["applicant_name"]
    amount = float(rec["loan_amount"])
    term = int(rec["loan_term_months"])
    ml = predict_default_risk(rec)
    assess = illustrative_risk_assessment(rec)
    pd_val = ml["pd_pct"] if ml else assess["pd_pct"]
    tier = ml["tier"] if ml else assess["tier"]
    model = ml["model_name"] if ml else "rule-based indicators"
    verdict = "Recommend Approve" if pd_val < 42 else "Recommend Decline"
    docs = rec.get("docs_verified", {})
    docs_done = sum(1 for v in docs.values() if v)
    schedule = rec.get("repayment_schedule") or []
    if schedule:
        dpd, bucket, overdue = calculate_dpd_and_bucket(schedule)
        account = rec.get("loan_account_id") or "loan account"
        monitor_txt = (
            f"{account}: {len(schedule)} installments, status {bucket}"
            + (f", {dpd} days past due (${overdue:,.0f} overdue)." if dpd else ", all payments on time.")
        )
        disb_txt = f"{account} was disbursed on {rec.get('disbursed_date')} with {len(schedule)} scheduled installments."
        terms_txt = f"{account} schedule and balances are available for {name}'s inquiries."
    else:
        monitor_txt = "No schedule yet; monitoring starts once the loan is disbursed."
        disb_txt = f"On approval a loan account and {term}-month schedule would be created (installment about ${assess['estimated_installment']:,.0f})."
        terms_txt = "Once disbursed, Customer service can read the schedule and balances."

    return [
        {
            "title": "Borrower applies & documents collected",
            "nodes": ["Loan officer", "Customer service officer"],
            "edges": [("Customer service officer", "Loan officer")],
            "stage": 0,
            "text": (
                f"{name} ({rec['borrower_type']}, {rec['occupation']}) requests ${amount:,.0f} for "
                f"{rec['loan_purpose']} over {term} months at {rec['interest_rate']:.1f}%. "
                f"Loan officer enters initial financials while Customer service assists with document collection "
                f"({docs_done} of {len(docs)} verified)."
            ),
        },
        {
            "title": "Handoff to Credit analyst",
            "nodes": ["Loan officer", "Credit analyst"],
            "edges": [("Loan officer", "Credit analyst")],
            "stage": 1,
            "text": (
                f"{rec['application_id']} enters the Credit analyst queue. Monthly income ${rec['monthly_income']:,.0f}, "
                f"expenses ${rec['monthly_expenses']:,.0f}, existing debt payments ${rec['monthly_debt_payment']:,.0f}."
            ),
        },
        {
            "title": "ML model scores default risk",
            "nodes": ["Credit analyst", "ML Scoring Engine"],
            "edges": [("Credit analyst", "ML Scoring Engine"), ("ML Scoring Engine", "Credit analyst")],
            "stage": 1,
            "text": (
                f"{model} returns a {pd_val:.1f}% default probability ({tier}). "
                f"Projected DTI {assess['projected_dti']:.1f}%, monthly surplus ${assess['net_surplus']:,.0f}."
            ),
        },
        {
            "title": "Recommendation to Loan manager",
            "nodes": ["Credit analyst", "Loan manager"],
            "edges": [("Credit analyst", "Loan manager")],
            "stage": 2,
            "text": f"Analyst submits: {verdict}. The case would become Pending Approval (recorded status: {rec['status']}).",
        },
        {
            "title": "Loan manager makes final decision",
            "nodes": ["Loan manager"],
            "edges": [],
            "stage": 2,
            "text": (
                f"Loan manager reviews Credit Assessment (PD {pd_val:.1f}%) and Debt Analysis (DTI {assess['projected_dti']:.1f}%) "
                f"for this {'thin credit file' if rec.get('thin_file') else 'standard credit file'} and records the final Approve / Reject."
            ),
        },
        {
            "title": "Decision notice to Loan officer",
            "nodes": ["Loan manager", "Loan officer"],
            "edges": [("Loan manager", "Loan officer")],
            "stage": 3,
            "text": f"Loan officer is told the outcome so {name} can be informed and disbursement prepared.",
        },
        {
            "title": "Disbursement to monitoring",
            "nodes": ["Loan manager", "Risk management officer"],
            "edges": [("Loan manager", "Risk management officer")],
            "stage": 3,
            "text": disb_txt,
        },
        {
            "title": "Risk monitoring begins",
            "nodes": ["Risk management officer"],
            "edges": [],
            "stage": 4,
            "text": monitor_txt,
        },
        {
            "title": "Customer service supports borrower",
            "nodes": ["Loan manager", "Customer service officer"],
            "edges": [("Loan manager", "Customer service officer")],
            "stage": 4,
            "text": f"{terms_txt} Customer service records borrower inquiries on Loan Management.",
        },
    ]


def _init_sim_state() -> None:
    st.session_state.setdefault("at_sim_step", -1)
    st.session_state.setdefault("at_sim_count", 0)
    st.session_state.setdefault("at_sim_running", False)
    st.session_state.setdefault("at_sim_done", False)
    st.session_state.setdefault("at_sim_current", None)
    st.session_state.setdefault("at_sim_last_tick", 0.0)
    st.session_state.setdefault("at_sim_log", [])


def _selected_case() -> dict | None:
    return get_record_by_id(st.session_state.get("at_selected_app", st.session_state.selected_app_id))


def _advance_sim() -> None:
    rec = _selected_case()
    nxt = st.session_state.at_sim_step + 1
    if rec is None or nxt >= _SIM_STEP_COUNT:
        st.session_state.at_sim_running = False
        st.session_state.at_sim_done = True
        return
    step = _build_steps(rec)[nxt]
    st.session_state.at_sim_step = nxt
    st.session_state.at_sim_count = nxt + 1
    st.session_state.at_sim_current = step
    st.session_state.at_sim_last_tick = time.time()
    st.session_state.at_sim_log.append(f"{nxt + 1}. {step['title']} - {step['text']}")
    if nxt == _SIM_STEP_COUNT - 1:
        st.session_state.at_sim_running = False
        st.session_state.at_sim_done = True
        st.session_state.at_sim_log.append("Walkthrough complete.")


def _sim_play() -> None:
    if st.session_state.at_sim_done:
        _sim_reset()
    st.session_state.at_sim_running = True
    st.session_state.at_sim_last_tick = 0.0


def _sim_pause() -> None:
    st.session_state.at_sim_running = False


def _sim_step_once() -> None:
    st.session_state.at_sim_running = False
    if st.session_state.at_sim_done:
        _sim_reset()
    _advance_sim()


def _sim_reset() -> None:
    st.session_state.at_sim_step = -1
    st.session_state.at_sim_count = 0
    st.session_state.at_sim_running = False
    st.session_state.at_sim_done = False
    st.session_state.at_sim_current = None
    st.session_state.at_sim_last_tick = 0.0
    st.session_state.at_sim_log = []


def _sim_panel(records: list[dict], handoffs: list[dict], ml_model_name: str, interval: float, active_role: str = "") -> None:
    """Animated network graph + current step. Re-runs on its own timer while playing."""
    if st.session_state.at_sim_running and time.time() - st.session_state.at_sim_last_tick >= interval * 0.85:
        _advance_sim()

    sim = st.session_state.at_sim_current
    selected_rec = _selected_case()

    st.echarts_chart(
        _build_network_option(records, handoffs, ml_model_name, sim, active_role=active_role, selected_rec=selected_rec),
        height=340,
        alt="Interactive live role communication network graph highlighting only active case stakeholders and flow wires",
    )

    if sim:
        st.progress(
            st.session_state.at_sim_count / _SIM_STEP_COUNT,
            text=f"Step {st.session_state.at_sim_count} of {_SIM_STEP_COUNT}: {sim['title']}",
        )
        st.caption(sim["text"])
        stage_cols = st.columns(len(_STAGES))
        for idx, (stage_title, owner_role) in enumerate(_STAGES):
            with stage_cols[idx]:
                with st.container(border=True):
                    st.markdown(f"**{stage_title}**")
                    st.caption(owner_role)
                    if idx < sim["stage"]:
                        st.badge("Done", icon=":material/check:", color="green")
                    elif idx == sim["stage"]:
                        st.badge("In progress", icon=":material/radio_button_checked:", color="orange")
                    else:
                        st.badge("Waiting", color="gray")
    else:
        st.caption(
            "Press Play to walk the selected case through every role. Each step shows that case's "
            "existing data (borrower, ML risk score, DTI, schedule). Nothing is changed."
        )

    log = st.session_state.at_sim_log
    if log:
        with st.container(border=True):
            st.markdown("**Walkthrough log**")
            for line in reversed(log[-6:]):
                st.caption(line)


def _case_related_focus(rec: dict | None) -> tuple[set[str], set[tuple[str, str]]]:
    """Return the related stakeholder nodes and wires for the selected dataset case."""
    if rec is None:
        return set(_ROLE_POSITIONS.keys()), {(s, d) for s, d, _, _ in _BASE_LINKS}

    status = rec.get("status", "Pending")
    if status in {"Pending", "Under Review"}:
        return (
            {"Loan officer", "Customer service officer"},
            {("Customer service officer", "Loan officer")},
        )
    if status == "Under Assessment":
        return (
            {"Loan officer", "Credit analyst", "ML Scoring Engine"},
            {
                ("Loan officer", "Credit analyst"),
                ("Credit analyst", "ML Scoring Engine"),
                ("ML Scoring Engine", "Credit analyst"),
            },
        )
    if status == "Pending Approval":
        return (
            {"Credit analyst", "Loan manager"},
            {("Credit analyst", "Loan manager")},
        )
    if status == "Approved":
        return (
            {"Loan manager", "Loan officer"},
            {("Loan manager", "Loan officer")},
        )
    if status == "Disbursed":
        schedule = rec.get("repayment_schedule") or []
        dpd, _, _ = calculate_dpd_and_bucket(schedule) if schedule else (0, "Current", 0.0)
        edges = {
            ("Loan manager", "Risk management officer"),
            ("Loan manager", "Customer service officer"),
        }
        if dpd > 0:
            edges.add(("Risk management officer", "Loan manager"))
        return {"Loan manager", "Risk management officer", "Customer service officer"}, edges
    if status == "Fully Repaid":
        return (
            {"Loan manager", "Customer service officer"},
            {("Loan manager", "Customer service officer")},
        )
    if status == "Rejected":
        return (
            {"Credit analyst", "Loan manager", "Loan officer"},
            {("Credit analyst", "Loan manager"), ("Loan manager", "Loan officer")},
        )
    return {"Loan officer"}, set()


def _build_network_option(
    records: list[dict],
    handoffs: list[dict],
    ml_model_name: str,
    sim: dict | None = None,
    active_role: str = "",
    selected_rec: dict | None = None,
) -> dict:
    unread_by_role: dict[str, int] = defaultdict(int)
    edge_stats: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: {"total": 0, "unread": 0})
    for h in handoffs:
        src, dst = h["from_role"], h["to_role"]
        edge_stats[(src, dst)]["total"] += 1
        if not h["read"]:
            unread_by_role[dst] += 1
            edge_stats[(src, dst)]["unread"] += 1

    owned_counts = {
        "Loan officer": sum(1 for r in records if r["status"] in {"Pending", "Under Review"}),
        "Credit analyst": sum(1 for r in records if r["status"] == "Under Assessment"),
        "ML Scoring Engine": len(records),
        "Loan manager": sum(1 for r in records if r["status"] in {"Pending Approval", "Approved"}),
        "Risk management officer": sum(1 for r in records if r["status"] == "Disbursed"),
        "Customer service officer": sum(1 for r in records if r["status"] in {"Disbursed", "Fully Repaid"}),
    }

    # Spotlight ONLY the active simulation step (when playing/stepped) or the selected case's related stakeholders
    if sim:
        focus_nodes = set(sim["nodes"])
        focus_edges = set(sim["edges"])
    else:
        focus_nodes, focus_edges = _case_related_focus(selected_rec)

    nodes = []
    for role_name, (x, y, cat_idx, subtitle) in _ROLE_POSITIONS.items():
        u_cnt = unread_by_role.get(role_name, 0)
        o_cnt = owned_counts.get(role_name, 0)
        sub_label = f"{subtitle} ({ml_model_name})" if role_name == "ML Scoring Engine" else subtitle
        badge_txt = f" ({u_cnt})" if u_cnt else ""
        is_focused = role_name in focus_nodes
        is_current_role = (role_name == active_role) and not sim

        if is_focused:
            node_size = 56 if sim else 52
            item_style = {
                "opacity": 1.0,
                "borderColor": "#F59E0B" if sim else ("#38BDF8" if is_current_role else "#FFFFFF"),
                "borderWidth": 5 if sim else 4,
                "shadowBlur": 24 if sim else 14,
                "shadowColor": "rgba(245, 158, 11, 0.85)" if sim else "rgba(37, 99, 235, 0.45)",
            }
            label_style = {
                "show": True,
                "position": "bottom",
                "distance": 6,
                "fontWeight": "bold",
                "fontSize": 11,
                "opacity": 1.0,
                "formatter": f"{role_name}{' ★' if is_current_role else ''}{badge_txt}",
            }
        else:
            # Blend unrelated stakeholders cleanly into the background
            node_size = 38
            item_style = {
                "opacity": 0.20,
                "borderColor": "#CBD5E1",
                "borderWidth": 1,
                "shadowBlur": 0,
            }
            label_style = {
                "show": True,
                "position": "bottom",
                "distance": 5,
                "fontWeight": "normal",
                "fontSize": 10,
                "color": "#94A3B8",
                "opacity": 0.45,
                "formatter": role_name,
            }

        nodes.append(
            {
                "name": role_name,
                "category": cat_idx,
                "x": x,
                "y": y,
                "symbolSize": node_size,
                "itemStyle": item_style,
                "label": label_style,
                "value": f"{sub_label} | Cases: {o_cnt} | Unread: {u_cnt}",
            }
        )

    seen_pairs: set[tuple[str, str]] = set()
    links = []
    for src, dst, default_label, curveness in _BASE_LINKS:
        seen_pairs.add((src, dst))
        stats = edge_stats.get((src, dst), {"total": 0, "unread": 0})
        is_ml = "ML Scoring Engine" in (src, dst)
        is_focused_edge = (src, dst) in focus_edges

        if is_focused_edge:
            if sim:
                edge_label = "▶ " + sim["title"]
                line_color, width, line_type = "#F59E0B", 5.0, "solid"
            elif is_ml:
                edge_label, line_color, width, line_type = default_label, "#059669", 3.2, "solid"
            elif stats["unread"] > 0:
                edge_label = f"{default_label} ({stats['unread']} new)"
                line_color, width, line_type = "#D97706", 3.6, "solid"
            else:
                edge_label, line_color, width, line_type = default_label, "#2563EB", 3.4, "solid"

            links.append(
                {
                    "source": src,
                    "target": dst,
                    "label": {
                        "show": True,
                        "formatter": edge_label,
                        "fontSize": 10,
                        "fontWeight": "bold",
                        "color": "#EA580C" if sim else line_color,
                    },
                    "lineStyle": {
                        "color": line_color,
                        "width": width,
                        "curveness": curveness,
                        "type": line_type,
                        "opacity": 1.0,
                    },
                }
            )
        else:
            # Blend all unrelated wires into the background so active flow stands out clearly
            links.append(
                {
                    "source": src,
                    "target": dst,
                    "label": {"show": False},
                    "lineStyle": {
                        "color": "#94A3B8",
                        "width": 1.1,
                        "curveness": curveness,
                        "type": "dashed",
                        "opacity": 0.14,
                    },
                }
            )

    for (src, dst), stats in edge_stats.items():
        if (src, dst) not in seen_pairs and src in _ROLE_POSITIONS and dst in _ROLE_POSITIONS:
            is_focused_edge = (src, dst) in focus_edges
            links.append(
                {
                    "source": src,
                    "target": dst,
                    "label": {
                        "show": is_focused_edge,
                        "formatter": f"{stats['total']} ({stats['unread']} new)" if stats["unread"] else f"{stats['total']} msg",
                        "fontSize": 10,
                        "fontWeight": "bold",
                        "color": "#D97706" if stats["unread"] else "#2563EB",
                    },
                    "lineStyle": {
                        "color": ("#D97706" if stats["unread"] else "#2563EB") if is_focused_edge else "#94A3B8",
                        "width": 3.2 if is_focused_edge else 1.1,
                        "curveness": 0.24,
                        "type": "solid" if is_focused_edge else "dashed",
                        "opacity": 1.0 if is_focused_edge else 0.14,
                    },
                }
            )

    return {
        "tooltip": {"trigger": "item"},
        "legend": {
            "top": 0,
            "left": "center",
            "itemWidth": 12,
            "itemHeight": 12,
            "textStyle": {"fontSize": 11},
            "data": [c["name"] for c in _CATEGORIES],
        },
        "animationDurationUpdate": 500,
        "series": [
            {
                "type": "graph",
                "layout": "none",
                "left": "10%",
                "right": "10%",
                "top": "18%",
                "bottom": "16%",
                "roam": False,
                "categories": _CATEGORIES,
                "edgeSymbol": ["circle", "arrow"],
                "edgeSymbolSize": [4, 10],
                "data": nodes,
                "links": links,
                "emphasis": {"focus": "adjacency", "lineStyle": {"width": 4}},
            }
        ],
    }


@st.dialog("Role Network — Live Assistive Hub", width="large")
def open_role_network_dialog() -> None:
    """Floating AssistiveTouch overlay showing live role network, tracker, and messaging."""
    records = get_records()
    handoffs = st.session_state.get("handoff_messages", [])
    active_role = st.session_state.get("staff_role", "All roles (full preview)")
    metrics = load_model_metrics() or {}
    ml_model_name = metrics.get("best_model", "Rule-Based")
    ml_auc = metrics.get("test_metrics", {}).get("roc_auc")

    unread_all = sum(1 for h in handoffs if not h["read"])
    st.caption(
        f"Active role: **{active_role}** · Background ML: **{ml_model_name}**"
        + (f" (ROC-AUC {ml_auc:.3f})" if ml_auc else "")
        + f" · **{unread_all}** unread handoffs across roles"
    )

    tab_net, tab_perms, tab_glossary, tab_feed, tab_send = st.tabs(
        [
            ":material/hub: Live network & tracker",
            ":material/shield: Role permissions",
            ":material/menu_book: Glossary",
            f":material/forum: Feed ({len(handoffs)})",
            ":material/send: Broadcast",
        ]
    )

    with tab_net:
        _init_sim_state()
        running = st.session_state.at_sim_running

        app_ids = [r["application_id"] for r in records]
        default_idx = app_ids.index(st.session_state.selected_app_id) if st.session_state.selected_app_id in app_ids else 0
        sel_id = st.selectbox(
            "Case to demonstrate",
            options=app_ids,
            index=default_idx,
            format_func=lambda aid: next(
                f"{r['application_id']} - {r['applicant_name']} (${r['loan_amount']:,.0f} - {r['status']})"
                for r in records
                if r["application_id"] == aid
            ),
            key="at_selected_app",
            on_change=_sim_reset,
        )
        st.session_state.selected_app_id = sel_id
        st.caption("The walkthrough uses this case's existing data and never changes it.")

        speed_label = st.session_state.get("at_sim_speed", "Normal")
        interval = _SIM_SPEEDS.get(speed_label, 1.6)
        ctl_play, ctl_step, ctl_reset, ctl_speed = st.columns([2, 1.4, 1.4, 2.4], vertical_alignment="bottom")
        if running:
            ctl_play.button(
                "Pause",
                icon=":material/pause:",
                type="primary",
                width="stretch",
                on_click=_sim_pause,
                key="at_sim_pause_btn",
            )
        else:
            ctl_play.button(
                "Play simulation",
                icon=":material/play_arrow:",
                type="primary",
                width="stretch",
                on_click=_sim_play,
                key="at_sim_play_btn",
            )
        ctl_step.button("Step", icon=":material/skip_next:", width="stretch", on_click=_sim_step_once, key="at_sim_step_btn")
        ctl_reset.button("Reset", icon=":material/restart_alt:", width="stretch", on_click=_sim_reset, key="at_sim_reset_btn")
        ctl_speed.select_slider("Speed", options=list(_SIM_SPEEDS), value="Normal", key="at_sim_speed")

        # Timer-driven fragment: only the graph and step text refresh while playing.
        panel = st.fragment(run_every=interval if running else None)(_sim_panel)
        panel(records, handoffs, ml_model_name, interval, active_role)
        st.caption(
            "Bold color = stakeholders & wires active for this case/step · Faded/blended = other roles & background wires."
        )

    with tab_perms:
        role_meta = STAFF_ROLES.get(active_role, {})
        allowed_pages = role_meta.get("pages", [])
        st.markdown(f"**Active role:** `{active_role}` — {len(allowed_pages)} / 7 modules enabled")
        st.caption(role_meta.get("description", ""))

        perm_df = pd.DataFrame(_PERMISSION_MATRIX_ROWS)
        if active_role != "All roles (full preview)" and active_role in perm_df.columns:
            st.markdown(f"**{active_role} access summary**")
            st.dataframe(
                perm_df[["Feature", active_role]],
                hide_index=True,
                width="stretch",
                alt=f"Feature permissions for {active_role}",
            )
            with st.expander("View full 5-role permission matrix"):
                st.dataframe(
                    perm_df,
                    hide_index=True,
                    width="stretch",
                    alt="Full FinGuard AI staff role and feature permission summary",
                )
        else:
            st.dataframe(
                perm_df,
                hide_index=True,
                width="stretch",
                alt="Full FinGuard AI staff role and feature permission summary",
            )

    with tab_glossary:
        st.caption(
            "Quick reference for banking abbreviations and technical terms used across FinGuard AI."
        )
        g_col1, g_col2 = st.columns([3, 2], vertical_alignment="bottom")
        g_query = g_col1.text_input(
            "Search term or keyword",
            placeholder="e.g. DTI, CBC, PAR30, Thin file, Amortization...",
            icon=":material/search:",
            key="at_glossary_search",
        )
        g_cat = g_col2.segmented_control(
            "Filter",
            options=["All", "Abbreviation", "Technical Term", "Status"],
            default="All",
            key="at_glossary_cat",
        )

        glossary_df = pd.DataFrame(_GLOSSARY_ITEMS)
        if g_cat and g_cat != "All":
            glossary_df = glossary_df[glossary_df["Category"] == g_cat]
        if g_query.strip():
            q = g_query.strip().lower()
            glossary_df = glossary_df[
                glossary_df["Term"].str.lower().str.contains(q)
                | glossary_df["Full Form"].str.lower().str.contains(q)
                | glossary_df["Explanation"].str.lower().str.contains(q)
            ]

        if glossary_df.empty:
            st.info("No matching abbreviations or technical terms found.", icon=":material/search_off:")
        else:
            st.dataframe(
                glossary_df,
                hide_index=True,
                width="stretch",
                column_config={
                    "Term": st.column_config.TextColumn("Term / Abbr.", width="small"),
                    "Category": st.column_config.TextColumn("Type", width="small"),
                    "Full Form": st.column_config.TextColumn("Full Form / Meaning", width="medium"),
                    "Explanation": st.column_config.TextColumn("Explanation", width="large"),
                },
                alt="Searchable glossary of banking abbreviations and technical terms",
            )


    with tab_feed:
        role_filter = st.selectbox(
            "Filter by role",
            options=["All roles"] + [r for r in STAFF_ROLES if r != "All roles (full preview)"],
            key="at_feed_filter",
        )
        shown = [
            h
            for h in handoffs
            if role_filter == "All roles" or h["from_role"] == role_filter or h["to_role"] == role_filter
        ]
        if not shown:
            st.caption("No handoff messages yet.")
        else:
            for msg in shown[:8]:
                with st.container(border=True):
                    top_l, top_r = st.columns([4, 1], vertical_alignment="center")
                    top_l.markdown(f"**{msg['from_role']} → {msg['to_role']}** · `{msg['application_id']}`")
                    top_r.badge("New" if not msg["read"] else "Read", color="orange" if not msg["read"] else "gray")
                    st.markdown(f"**{msg['subject']}** — {msg['message']}")
                    b_l, b_r = st.columns([3, 1], vertical_alignment="center")
                    b_l.caption(msg["timestamp"])
                    if not msg["read"] and b_r.button("Mark read", key=f"at_read_{msg['id']}", width="stretch"):
                        mark_handoff_read(msg["id"])
                        st.rerun()

    with tab_send:
        role_list = [r for r in STAFF_ROLES if r != "All roles (full preview)"]
        is_all_roles = active_role == "All roles (full preview)"
        default_from_idx = role_list.index(active_role) if active_role in role_list else 0
        default_to_idx = (default_from_idx + 1) % len(role_list)

        with st.form("at_compose_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            from_r = c1.selectbox(
                "From role",
                options=role_list,
                index=default_from_idx,
                disabled=not is_all_roles,
            )
            to_r = c2.selectbox("To role", options=role_list, index=default_to_idx)
            case_id = st.selectbox("Related case", options=[r["application_id"] for r in records])
            subj = st.text_input("Subject", placeholder="e.g. Urgent income verification needed")
            body = st.text_area("Message", placeholder="Write message to light up the role network...", height=85)
            sent = st.form_submit_button("Broadcast handoff", type="primary", width="stretch")

        if sent:
            if from_r == to_r:
                st.error("Choose two different roles.")
            elif not subj.strip() or not body.strip():
                st.error("Enter both a subject and a message.")
            else:
                target_page, target_slug = _ROLE_DEFAULT_TARGET.get(
                    to_r, ("app_pages/dashboard.py", "dashboard")
                )
                add_handoff(
                    from_r,
                    to_r,
                    case_id,
                    subj.strip(),
                    body.strip(),
                    target_page=target_page,
                    target_slug=target_slug,
                )
                st.toast(f"Sent {from_r} → {to_r}", icon=":material/send:")
                st.rerun()


def render_assistive_touch(active_role: str) -> None:
    """Render a floating AssistiveTouch orb pinned to bottom-right across all pages."""
    incoming = get_handoffs_for_role(active_role)
    unread = sum(1 for m in incoming if not m["read"])

    st.html(
        """
        <style>
        .st-key-assistive-touch-fab {
            position: fixed !important;
            bottom: 24px !important;
            right: 24px !important;
            z-index: 9999 !important;
            width: auto !important;
        }
        .st-key-assistive-touch-fab button {
            border-radius: 999px !important;
            min-height: 52px !important;
            padding: 0 18px !important;
            background: linear-gradient(135deg, #0F2342 0%, #1B3A6B 100%) !important;
            color: #FDE68A !important;
            border: 2px solid rgba(229, 185, 92, 0.85) !important;
            box-shadow: 0 8px 24px rgba(15, 35, 66, 0.42) !important;
            font-weight: 700 !important;
            transition: transform 150ms ease, box-shadow 150ms ease !important;
        }
        .st-key-assistive-touch-fab button:hover {
            transform: scale(1.06) !important;
            box-shadow: 0 12px 28px rgba(15, 35, 66, 0.55) !important;
            border-color: #FDE68A !important;
        }
        </style>
        """
    )

    with st.container(key="assistive-touch-fab"):
        label = f"Role Hub · {unread}" if unread else "Role Hub"
        if st.button(
            label,
            icon=":material/hub:",
            help="AssistiveTouch — Open Live Role Network & Handoffs",
            type="primary",
            key="assistive_touch_btn",
        ):
            open_role_network_dialog()
