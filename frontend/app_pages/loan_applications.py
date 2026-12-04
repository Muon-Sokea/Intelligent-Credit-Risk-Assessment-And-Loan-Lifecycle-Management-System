"""FinGuard AI — Loan applications workspace."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st

from utils.document_collection import (
    open_document_collection_dialog,
    open_document_viewer_dialog,
    open_missing_docs_request_dialog,
)
from utils.new_application import open_new_application_dialog
from utils.state import (
    APPLICATION_STATUSES,
    LOAN_PURPOSES,
    STAFF_ROLES,
    add_handoff,
    extract_deidentified_doc_features,
    get_document_packet_by_id,
    get_document_packets,
    get_record_by_id,
    get_records,
    has_permission,
    mask_pii_value,
    records_to_dataframe,
)

df = records_to_dataframe()
active_role = st.session_state.get("staff_role", "All roles (full preview)")
can_intake = has_permission(active_role, "apps.create_edit_submit")
can_collect_docs = has_permission(active_role, "apps.collect_docs")
can_review_docs = has_permission(active_role, "apps.review_docs")
can_view_pii = has_permission(active_role, "apps.view_pii")
can_request_corr = has_permission(active_role, "apps.request_corrections")
can_approve_sensitive = has_permission(active_role, "apps.approve_sensitive")
is_limited_view = has_permission(active_role, "apps.limited_view")
allowed_pages = set(STAFF_ROLES.get(active_role, {}).get("pages", []))

if is_limited_view:
    st.caption(
        "Customer service intake view: collect borrower documents in the Sensitive Document Vault, "
        "respond to Loan Officer missing-document requests, and check application status."
    )
elif can_intake and not can_collect_docs:
    st.caption(
        "Review Customer Service document packets (read-only), request missing documents when needed, "
        "and create/submit official customer loan applications."
    )
elif can_intake:
    st.caption(
        "Full preview: manage Customer Service document packets and create/submit official loan applications."
    )
elif can_request_corr:
    st.caption(
        "Review submitted loan applications, inspect de-identified document completeness, and request corrections when needed."
    )
elif can_approve_sensitive:
    st.caption(
        "Review loan applications and approve or reject sensitive application changes."
    )
else:
    st.caption(
        "Read-only risk view of customer loan applications and exposure indicators (direct PII masked)."
    )

# Summary metrics
pending_review = int(df["Status"].isin(["Pending", "Under Review"]).sum())
under_assessment = int((df["Status"] == "Under Assessment").sum())
approved_active = int(df["Status"].isin(["Approved", "Disbursed", "Fully Repaid"]).sum())

with st.grid(4, gap="medium"):
    st.metric("Total applications", len(df), border=True, height="stretch")
    st.metric("Pending review", pending_review, border=True, height="stretch")
    st.metric("Under assessment", under_assessment, border=True, height="stretch")
    st.metric("Approved / active", approved_active, border=True, height="stretch")

# Filter toolbar + Role action button (New application for Loan officer / Document Collected Application for CS)
with st.container(border=True):
    if can_intake or can_collect_docs:
        f_col1, f_col2, f_col3, f_col4 = st.columns([3, 2, 2, 1.8], vertical_alignment="bottom")
    else:
        f_col1, f_col2, f_col3 = st.columns([3, 2, 2], vertical_alignment="bottom")
        f_col4 = None
    search_query = f_col1.text_input(
        "Search applicant or ID",
        placeholder="Name, application ID, or loan account...",
        icon=":material/search:",
        key="apps_search",
    )
    status_filter = f_col2.multiselect(
        "Status",
        options=list(APPLICATION_STATUSES),
        default=[],
        placeholder="All statuses",
        key="apps_status_filter",
    )
    purpose_filter = f_col3.multiselect(
        "Loan purpose",
        options=list(LOAN_PURPOSES),
        default=[],
        placeholder="All purposes",
        key="apps_purpose_filter",
    )
    if f_col4 is not None:
        if can_collect_docs and not can_intake:
            if f_col4.button(
                "Collect documents",
                type="primary",
                icon=":material/upload_file:",
                width="stretch",
            ):
                open_document_collection_dialog(None)
        elif can_intake:
            if f_col4.button("New application", type="primary", icon=":material/add:", width="stretch"):
                open_new_application_dialog()

filtered = df.copy()
if search_query.strip():
    q = search_query.strip().lower()
    filtered = filtered[
        filtered["Application ID"].str.lower().str.contains(q)
        | filtered["Applicant"].str.lower().str.contains(q)
        | filtered["Loan Account"].str.lower().str.contains(q)
    ]
if status_filter:
    filtered = filtered[filtered["Status"].isin(status_filter)]
if purpose_filter:
    filtered = filtered[filtered["Purpose"].isin(purpose_filter)]

# Interactive application table (Customer service sees limited customer-safe columns)
if is_limited_view:
    table_cols = [
        "Application ID",
        "Applicant",
        "Type",
        "Purpose",
        "Date",
        "Loan Amount",
        "Term (mo)",
        "Status",
    ]
else:
    table_cols = [
        "Application ID",
        "Applicant",
        "Type",
        "Purpose",
        "Date",
        "Loan Amount",
        "Term (mo)",
        "Projected DTI (%)",
        "Risk Tier",
        "Status",
    ]

with st.container(border=True):
    top_bar_l, top_bar_r = st.columns([4, 1], vertical_alignment="center")
    top_bar_l.subheader(f"Applications ({len(filtered)})", icon=":material/table_chart:")
    if not is_limited_view:
        top_bar_r.download_button(
            "Export CSV",
            data=filtered[table_cols].to_csv(index=False).encode("utf-8"),
            file_name="finguard_loan_applications.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

    selection = st.dataframe(
        filtered[table_cols],
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Loan Amount": st.column_config.NumberColumn("Loan amount", format="$%,.0f"),
            "Projected DTI (%)": st.column_config.NumberColumn("Projected DTI", format="%.1f%%"),
        },
        alt="Filterable table of customer loan applications",
    )

selected_rows = selection.selection.rows if selection and selection.selection else []
if selected_rows and not filtered.empty:
    st.session_state.selected_app_id = filtered.iloc[selected_rows[0]]["Application ID"]

# --- Stage 1 & 2: Customer Service Document Collection Queue (Sensitive Vault) ---
if can_collect_docs or can_review_docs:
    packets = get_document_packets()
    with st.container(border=True):
        pk_head_l, pk_head_r = st.columns([3.5, 1.5], vertical_alignment="center")
        with pk_head_l:
            st.subheader(
                f"Document collection queue ({len(packets)})",
                icon=":material/folder_shared:",
            )
            st.caption(
                "Stage 1 (Customer Service collects documents in Sensitive Vault) → "
                "Stage 2 (Loan Officer reviews read-only, requests missing docs, or creates official application)."
            )
        with pk_head_r:
            if can_collect_docs:
                if st.button(
                    "New document packet",
                    type="primary" if is_limited_view else "secondary",
                    icon=":material/add_to_photos:",
                    width="stretch",
                    key="btn_new_doc_packet",
                ):
                    open_document_collection_dialog(None)

        if packets:
            pkt_rows = []
            for p in packets:
                feats = extract_deidentified_doc_features(p)
                pkt_rows.append(
                    {
                        "Packet ID": p["packet_id"],
                        "Customer": p["applicant_name"],
                        "Type": p["borrower_type"],
                        "Province": p["province"],
                        "Required Docs": f"{feats['required_docs_count']}/{feats['required_docs_total']} ({feats['doc_completeness_pct']:.0f}%)",
                        "Status": p["status"],
                        "Linked App": p.get("linked_application_id") or "Not created yet",
                    }
                )
            pkt_df = pd.DataFrame(pkt_rows)
            pkt_sel = st.dataframe(
                pkt_df,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="doc_packets_table",
                alt="Customer Service document collection packets",
            )
            sel_pkt_rows = pkt_sel.selection.rows if pkt_sel and pkt_sel.selection else []
            if sel_pkt_rows:
                st.session_state.selected_packet_id = pkt_df.iloc[sel_pkt_rows[0]]["Packet ID"]

            active_pkt = get_document_packet_by_id(st.session_state.get("selected_packet_id")) or packets[0]
            feats = extract_deidentified_doc_features(active_pkt)

            with st.container(border=True):
                p_top_l, p_top_r = st.columns([3.5, 1.5], vertical_alignment="center")
                p_top_l.markdown(
                    f"**{active_pkt['packet_id']} — {active_pkt['applicant_name']}** "
                    f"({active_pkt['borrower_type']} · {active_pkt['province']})"
                )
                pkt_status = active_pkt["status"]
                status_color = (
                    "green"
                    if pkt_status in {"Verified / Ready", "Converted to Application"}
                    else "orange"
                    if pkt_status == "Missing Documents"
                    else "blue"
                )
                with p_top_r:
                    with st.container(horizontal=True, horizontal_alignment="right"):
                        st.badge(pkt_status, color=status_color)
                        st.badge(
                            f"{feats['required_docs_count']}/{feats['required_docs_total']} req docs",
                            color="violet",
                        )

                if pkt_status == "Missing Documents":
                    missing_list = ", ".join(active_pkt.get("missing_items") or []) or "Unspecified"
                    st.warning(
                        f"**Missing document request from Loan Officer:** {missing_list}"
                        + (f" — *{active_pkt['missing_note']}*" if active_pkt.get("missing_note") else ""),
                        icon=":material/warning:",
                    )

                p_col_l, p_col_r = st.columns([3, 2], gap="medium")
                with p_col_l:
                    st.markdown("**Collected files in Sensitive Vault** *(read-only preview for Loan Officer)*")
                    docs_map = active_pkt.get("documents") or {}
                    if docs_map:
                        for item in docs_map.values():
                            st.caption(
                                f"• **{item['label']}**: `{item['file_name']}` ({item['size_label']}) — "
                                f"uploaded by {item['uploaded_by']} at {item['uploaded_at']}"
                            )
                    else:
                        st.caption("No files uploaded yet.")

                    contact_parts = [f"Personal: {active_pkt.get('phone', 'Not provided')}"]
                    if active_pkt.get("relative_phone"):
                        contact_parts.append(f"Relative: {active_pkt['relative_phone']}")
                    if active_pkt.get("email"):
                        contact_parts.append(f"Email: {active_pkt['email']}")
                    if active_pkt.get("facebook_url"):
                        contact_parts.append(f"Facebook: {active_pkt['facebook_url']}")
                    st.caption(" · ".join(contact_parts))

                with p_col_r:
                    st.markdown("**Packet workflow actions**")
                    with st.container(horizontal=True):
                        if st.button(
                            "Preview documents (read-only)",
                            icon=":material/visibility:",
                            key=f"view_pkt_{active_pkt['packet_id']}",
                        ):
                            open_document_viewer_dialog(active_pkt["packet_id"])
                        if can_collect_docs:
                            if st.button(
                                "Edit / upload documents",
                                type="primary",
                                icon=":material/upload_file:",
                                key=f"cs_edit_pkt_{active_pkt['packet_id']}",
                            ):
                                open_document_collection_dialog(active_pkt["packet_id"])
                        if can_review_docs and pkt_status != "Converted to Application":
                            if st.button(
                                "Request missing documents",
                                icon=":material/assignment_return:",
                                key=f"lo_req_missing_{active_pkt['packet_id']}",
                            ):
                                open_missing_docs_request_dialog(active_pkt["packet_id"])
                        if can_intake and pkt_status in {"Submitted to Loan Officer", "Verified / Ready"}:
                            if st.button(
                                "Create official loan application",
                                type="primary",
                                icon=":material/post_add:",
                                key=f"lo_convert_pkt_{active_pkt['packet_id']}",
                            ):
                                open_new_application_dialog(source_packet_id=active_pkt["packet_id"])
                        if active_pkt.get("linked_application_id"):
                            st.caption(f"Linked application: `{active_pkt['linked_application_id']}`")

# Selected application detail panel
record = get_record_by_id(st.session_state.selected_app_id)
if record:
    with st.container(border=True):
        d_head_l, d_head_r = st.columns([4, 2], vertical_alignment="center")
        display_phone = record["phone"] if can_view_pii else mask_pii_value(record.get("phone"), "phone")
        with d_head_l:
            st.subheader(
                f"{record['application_id']} — {record['applicant_name']}",
                icon=":material/person:",
            )
            st.caption(
                f"{record['borrower_type']} · {record['occupation']} · {record['province']} · {display_phone}"
                + (f" · Vault: {record['doc_packet_id']}" if record.get("doc_packet_id") else "")
            )
        with d_head_r:
            with st.container(horizontal=True, horizontal_alignment="right"):
                st.badge(record["status"], color="blue")
                if not is_limited_view:
                    risk_color = "red" if record["risk_tier"] == "High Risk" else "orange" if record["risk_tier"] == "Medium Risk" else "green"
                    st.badge(record["risk_tier"], color=risk_color)
                    if record.get("thin_file"):
                        st.badge("Thin file", icon=":material/diversity_3:", color="violet")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Requested loan", f"${record['loan_amount']:,.0f}")
        m2.metric("Loan term", f"{record['loan_term_months']} mo")
        if is_limited_view:
            docs_dict = record.get("docs_verified", {})
            docs_done = sum(1 for v in docs_dict.values() if v)
            m3.metric("Documents collected", f"{docs_done} / {len(docs_dict)}")
            m4.metric("Application status", record["status"])
        else:
            m3.metric("Monthly income", f"${record['monthly_income']:,.0f}")
            m4.metric("Projected DTI", f"{record['projected_dti']:.1f}%")

        doc_col, action_col = st.columns([3, 2], gap="medium")
        with doc_col:
            st.markdown("**Document checklist**" + ("" if can_collect_docs else " (read-only)"))
            docs = record.get("docs_verified", {})
            doc_cols = st.columns(len(docs) or 1)
            for idx, (doc_name, verified) in enumerate(docs.items()):
                new_val = doc_cols[idx].checkbox(
                    doc_name,
                    value=bool(verified),
                    disabled=not can_collect_docs,
                    key=f"doc_{record['application_id']}_{doc_name}",
                )
                if can_collect_docs:
                    docs[doc_name] = new_val

            linked_pkt = get_document_packet_by_id(record.get("doc_packet_id"))
            if linked_pkt:
                feats = extract_deidentified_doc_features(linked_pkt)
                st.caption(
                    f"De-identified vault summary (`{linked_pkt['packet_id']}`): "
                    f"**{feats['required_docs_count']}/{feats['required_docs_total']}** required docs "
                    f"({feats['doc_completeness_pct']:.0f}% complete)"
                )
                if can_view_pii:
                    for item in (linked_pkt.get("documents") or {}).values():
                        st.caption(
                            f"• **{item['label']}**: `{item['file_name']}` ({item['size_label']}) — "
                            f"by {item['uploaded_by']}"
                        )
                else:
                    st.caption("Raw borrower files & direct contact PII are masked for this role.")

        with action_col:
            st.markdown("**Workflow actions**")
            with st.container(horizontal=True):
                if can_view_pii and linked_pkt:
                    if st.button(
                        "Preview documents (read-only)",
                        icon=":material/visibility:",
                        key=f"view_app_docs_{record['application_id']}",
                    ):
                        open_document_viewer_dialog(linked_pkt["packet_id"])
                if can_collect_docs and linked_pkt:
                    if st.button(
                        "Update linked document packet",
                        type="primary" if not can_intake else "secondary",
                        icon=":material/upload_file:",
                        key=f"collect_docs_btn_{record['application_id']}",
                    ):
                        open_document_collection_dialog(linked_pkt["packet_id"])
                if can_intake and record["status"] in {"Pending", "Under Review"}:
                    if st.button(
                        "Send to assessment",
                        type="primary",
                        icon=":material/send:",
                        key=f"advance_{record['application_id']}",
                    ):
                        record["status"] = "Under Assessment"
                        record["activity_log"].append(
                            {
                                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                                "actor": active_role,
                                "event": "Submitted to Credit Assessment queue",
                            }
                        )
                        add_handoff(
                            from_role="Loan officer",
                            to_role="Credit analyst",
                            application_id=record["application_id"],
                            subject="New case for credit assessment",
                            message=(
                                f"{record['applicant_name']} (${record['loan_amount']:,.0f}, {record['loan_purpose']}) "
                                "submitted by Loan Officer for risk assessment."
                            ),
                            target_page="app_pages/credit_assessment.py",
                            target_slug="credit-assessment",
                        )
                        st.toast("Sent to Credit analyst inbox", icon=":material/send:")
                        st.rerun()

                if can_request_corr and record["status"] in {"Pending", "Under Assessment"}:
                    if st.button(
                        "Request corrections",
                        icon=":material/edit_note:",
                        key=f"req_corr_{record['application_id']}",
                    ):
                        record["status"] = "Under Review"
                        record["activity_log"].append(
                            {
                                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                                "actor": active_role,
                                "event": "Requested application corrections from Loan Officer",
                            }
                        )
                        st.toast("Correction request logged (Status: Under Review).", icon=":material/edit_note:")
                        st.rerun()

                if can_approve_sensitive and record["status"] in {"Pending", "Under Review", "Under Assessment", "Pending Approval"}:
                    if st.button(
                        "Approve change",
                        type="primary",
                        icon=":material/verified:",
                        key=f"app_sens_{record['application_id']}",
                    ):
                        record["activity_log"].append(
                            {
                                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                                "actor": active_role,
                                "event": "Approved sensitive application change",
                            }
                        )
                        st.toast("Sensitive change approved & logged.", icon=":material/check_circle:")
                        st.rerun()
                    if st.button(
                        "Reject change",
                        icon=":material/block:",
                        key=f"rej_sens_{record['application_id']}",
                    ):
                        record["activity_log"].append(
                            {
                                "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                                "actor": active_role,
                                "event": "Rejected sensitive application change",
                            }
                        )
                        st.toast("Sensitive change rejected & logged.", icon=":material/cancel:")
                        st.rerun()

                if "credit-assessment" in allowed_pages:
                    if st.button(
                        "Open credit assessment",
                        type="secondary" if (can_intake or can_approve_sensitive) else "primary",
                        icon=":material/verified_user:",
                        key=f"goto_assess_{record['application_id']}",
                    ):
                        st.switch_page("app_pages/credit_assessment.py")
                elif "debt-analysis" in allowed_pages:
                    if st.button(
                        "Open debt analysis",
                        icon=":material/account_balance_wallet:",
                        key=f"goto_debt_{record['application_id']}",
                    ):
                        st.switch_page("app_pages/debt_analysis.py")
