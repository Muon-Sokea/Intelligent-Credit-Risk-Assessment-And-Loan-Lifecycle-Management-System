"""FinGuard AI — Loan applications workspace."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from frontend.dialogs.document_collection import (
    open_document_collection_dialog,
    open_document_viewer_dialog,
    open_missing_docs_request_dialog,
)
from frontend.dialogs.new_application import open_new_application_dialog
from frontend.core.state import (
    APPLICATION_STATUSES,
    LOAN_PURPOSES,
    add_handoff,
    extract_deidentified_doc_features,
    get_document_packet_by_id,
    get_document_packets,
    get_record_by_id,
    get_records,
    mask_pii_value,
    records_to_dataframe,
)
from frontend.core.application_workflow import (
    create_information_request,
    decide_change_review,
    save_application_changes,
    update_information_request,
    update_document_verification,
    upload_supporting_document,
    record_customer_communication,
    submit_for_assessment,
)
from frontend.core.permissions import can_perform_action, pages_for_role, require_page_access

active_role = require_page_access("loan-applications")

st.caption(
    "Review, filter, and create customer loan applications. "
    "Select any row to inspect borrower details or advance an application to credit assessment."
)


df = records_to_dataframe()
can_intake = can_perform_action(active_role, "application.create")
can_collect_docs = can_perform_action(active_role, "document_vault.collect")
can_review_docs = can_perform_action(active_role, "document_vault.review")
can_view_pii = can_perform_action(active_role, "document_vault.view_pii")
allowed_pages = set(pages_for_role(active_role))

# Summary metrics
pending_review = int(df["Status"].isin(["Pending", "Under Review"]).sum())
under_assessment = int((df["Status"] == "Under Assessment").sum())
approved_active = int(df["Status"].isin(["Approved", "Disbursed", "Fully Repaid"]).sum())

with st.grid(4, gap="medium"):
    st.metric("Total applications", len(df), border=True, height="stretch")
    st.metric("Pending review", pending_review, border=True, height="stretch")
    st.metric("Under assessment", under_assessment, border=True, height="stretch")
    st.metric("Approved / active", approved_active, border=True, height="stretch")

# Filter toolbar + Role action button (New application for Loan officer / Collect documents for CS)
with st.container(border=True):
    if can_intake or can_collect_docs:
        f_col1, f_col2, f_col3, f_col4 = st.columns([3, 2, 2, 1.7], vertical_alignment="bottom")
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
        if can_intake:
            if f_col4.button("New application", type="primary", icon=":material/add:", width="stretch"):
                open_new_application_dialog()
        elif can_collect_docs:
            if f_col4.button("Collect documents", type="primary", icon=":material/upload_file:", width="stretch"):
                open_document_collection_dialog(None)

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

# Interactive application table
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
                    type="primary",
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
                    st.markdown("**Collected files in Sensitive Vault** *(read-only picture preview for Loan Officer)*")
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
                risk_color = "red" if record["risk_tier"] == "High Risk" else "orange" if record["risk_tier"] == "Medium Risk" else "green"
                st.badge(record["status"], color="blue")
                st.badge(record["risk_tier"], color=risk_color)
                if record.get("thin_file"):
                    st.badge("Thin file", icon=":material/diversity_3:", color="violet")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Requested loan", f"${record['loan_amount']:,.0f}")
        m2.metric("Monthly income", f"${record['monthly_income']:,.0f}")
        m3.metric("Est. installment", f"${record['estimated_installment']:,.0f}/mo")
        m4.metric("Projected DTI", f"{record['projected_dti']:.1f}%")

        editable_status = record.get("status") in {"Pending", "Under Review", "Under Assessment", "Pending Approval"}
        can_edit = (can_perform_action(active_role, "application.edit_intake") or can_perform_action(active_role, "application.edit_contact")) and editable_status
        can_request = can_perform_action(active_role, "application.request_information") and record.get("status") not in {"Approved", "Disbursed", "Fully Repaid", "Rejected"}
        edit_form_key = f"show_edit_{record['application_id']}"
        request_form_key = f"show_request_{record['application_id']}"
        doc_col, action_col = st.columns([3, 2], gap="medium")
        with doc_col:
            # Preserve the existing checklist role policy (loan intake staff); other
            # roles can track received/verified information through requests below.
            can_verify_docs = can_perform_action(active_role, "application.verify_documents")
            st.markdown("**Document checklist**" + ("" if can_verify_docs else " (read-only)"))
            docs = record.get("docs_verified", {})
            doc_cols = st.columns(len(docs) or 1)
            for idx, (doc_name, verified) in enumerate(docs.items()):
                new_val = doc_cols[idx].checkbox(
                    doc_name,
                    value=bool(verified),
                    disabled=not can_verify_docs,
                    key=f"doc_{record['application_id']}_{doc_name}",
                )
                if can_verify_docs and new_val != bool(verified):
                    update_document_verification(record, doc_name, new_val, active_role)

        with action_col:
            st.markdown("**Workflow actions**")
            with st.container(border=True):
                open_requests = [item for item in record.get("information_requests", []) if item.get("status") not in {"Completed", "Rejected"}]
                if open_requests:
                    st.caption("Information requests")
                    for item in open_requests:
                        st.badge(f"{item['id']} · {item['status']}", color="orange")
                action_options = ["Select an action"]
                if can_edit:
                    action_options.append("Edit Application")
                if can_request:
                    action_options.append("Request More Information")
                docs_complete = all(record.get("docs_verified", {}).values())
                if can_perform_action(active_role, "application.submit_assessment") and record["status"] in {"Pending", "Under Review"} and docs_complete:
                    action_options.append("Send to Assessment")
                if "credit-assessment" in allowed_pages:
                    action_options.append("Open Credit Assessment")
                elif "debt-analysis" in allowed_pages:
                    action_options.append("Open Debt Analysis")
                action_key = f"workflow-action-{record['application_id']}"
                if action_key not in st.session_state:
                    st.session_state[action_key] = action_options[0]
                if can_perform_action(active_role, "application.submit_assessment") and not docs_complete and record["status"] in {"Pending", "Under Review"}:
                    st.caption("Complete the document checklist before handing this application to Credit Assessment.")

                def handle_workflow_action() -> None:
                    selected_action = st.session_state.get(action_key)
                    if selected_action == "Edit Application":
                        st.session_state[edit_form_key] = True
                    elif selected_action == "Request More Information":
                        st.session_state[request_form_key] = True
                    elif selected_action == "Send to Assessment" and can_perform_action(active_role, "application.submit_assessment"):
                        ok, message = submit_for_assessment(record, active_role)
                        if ok:
                            add_handoff(
                                from_role=active_role, to_role="Credit analyst",
                                application_id=record["application_id"], subject="New case for credit assessment",
                                message=f"{record['applicant_name']} (${record['loan_amount']:,.0f}, {record['loan_purpose']}) submitted by Loan Officer for assessment.",
                                target_page="app_pages/credit_assessment.py", target_slug="credit-assessment",
                            )
                        st.session_state["workflow_action_message"] = (ok, message)
                    elif selected_action == "Open Credit Assessment" and "credit-assessment" in allowed_pages:
                        st.session_state["workflow_navigation_target"] = "app_pages/credit_assessment.py"
                    elif selected_action == "Open Debt Analysis" and "debt-analysis" in allowed_pages:
                        st.session_state["workflow_navigation_target"] = "app_pages/debt_analysis.py"
                    st.session_state[action_key] = action_options[0]

                st.selectbox(
                    "Workflow actions",
                    options=action_options,
                    key=action_key,
                    label_visibility="collapsed",
                    on_change=handle_workflow_action,
                )
                navigation_target = st.session_state.pop("workflow_navigation_target", None)
                action_message = st.session_state.pop("workflow_action_message", None)
                if action_message:
                    (st.success if action_message[0] else st.warning)(action_message[1])
                if navigation_target:
                    st.switch_page(navigation_target)

    # Controlled application editing, internal requests, and audit trail.
    st.divider()
    if can_edit and st.session_state.get(edit_form_key, False):
        with st.expander("Edit Application", icon=":material/edit:", expanded=True):
            st.caption("Application ID, submission date, and assessment records are protected. Sensitive financial changes require manager review.")
            with st.form(f"application-edit-{record['application_id']}"):
                st.markdown("**Applicant information**")
                c1, c2, c3 = st.columns(3)
                name = c1.text_input("Full name", value=record.get("applicant_name", ""), disabled=active_role == "Customer service officer")
                dob = c2.text_input("Date of birth", value=record.get("date_of_birth", ""), disabled=active_role == "Customer service officer")
                gender = c3.selectbox("Gender", ["Not specified", "Female", "Male", "Other"], index=["Not specified", "Female", "Male", "Other"].index(record.get("gender", "Not specified")) if record.get("gender", "Not specified") in ["Not specified", "Female", "Male", "Other"] else 0, disabled=active_role == "Customer service officer")
                c1, c2, c3 = st.columns(3)
                phone = c1.text_input("Phone number", value=record.get("phone", ""))
                email = c2.text_input("Email address", value=record.get("email", ""))
                province = c3.text_input("Residential province / address", value=record.get("province", ""))
                address = st.text_input("Residential address", value=record.get("residential_address", ""), disabled=active_role == "Customer service officer")
                identification = st.text_input("Identification information", value=record.get("identification_info", ""), disabled=active_role == "Customer service officer")
                st.markdown("**Employment and income**")
                c1, c2, c3 = st.columns(3)
                employment = c1.text_input("Employment status", value=record.get("employment_status", ""), disabled=active_role == "Customer service officer")
                employer = c2.text_input("Employer or business", value=record.get("employer", ""), disabled=active_role == "Customer service officer")
                occupation = c3.text_input("Occupation", value=record.get("occupation", ""), disabled=active_role == "Customer service officer")
                c1, c2, c3 = st.columns(3)
                income = c1.number_input("Monthly income ($)", min_value=0.0, value=float(record.get("monthly_income", 0)), disabled=active_role == "Customer service officer")
                additional = c2.number_input("Additional monthly income ($)", min_value=0.0, value=float(record.get("additional_income", 0)), disabled=active_role == "Customer service officer")
                expenses = c3.number_input("Monthly expenses ($)", min_value=0.0, value=float(record.get("monthly_expenses", 0)), disabled=active_role == "Customer service officer")
                c1, c2, c3 = st.columns(3)
                debt_payment = c1.number_input("Existing monthly obligations ($)", min_value=0.0, value=float(record.get("monthly_debt_payment", 0)), disabled=active_role == "Customer service officer")
                debt_balance = c2.number_input("Existing debt balance ($)", min_value=0.0, value=float(record.get("existing_debt_balance", 0)), disabled=active_role == "Customer service officer")
                years = c3.number_input("Employment duration (years)", min_value=0.0, value=float(record.get("work_experience_years", 0)), disabled=active_role == "Customer service officer")
                st.markdown("**Loan request**")
                c1, c2, c3 = st.columns(3)
                loan_type = c1.selectbox("Loan type", list(LOAN_PURPOSES), index=list(LOAN_PURPOSES).index(record.get("borrower_type", "Personal")) if record.get("borrower_type") in LOAN_PURPOSES else 0, disabled=active_role == "Customer service officer")
                amount = c2.number_input("Requested amount ($)", min_value=0.0, value=float(record.get("loan_amount", 0)), disabled=active_role == "Customer service officer")
                term = c3.number_input("Loan term (months)", min_value=1, max_value=600, value=max(1, min(600, int(record.get("loan_term_months", 12)))), disabled=active_role == "Customer service officer")
                c1, c2, c3 = st.columns(3)
                rate = c1.number_input("Interest rate (%)", min_value=0.0, max_value=100.0, value=float(record.get("interest_rate", 0)), disabled=active_role == "Customer service officer")
                purpose = c2.selectbox("Loan purpose", list(LOAN_PURPOSES), index=list(LOAN_PURPOSES).index(record.get("loan_purpose", LOAN_PURPOSES[0])) if record.get("loan_purpose") in LOAN_PURPOSES else 0, disabled=active_role == "Customer service officer")
                frequency_options = ["Monthly", "Weekly", "Biweekly", "Quarterly"]
                frequency = c3.selectbox("Repayment frequency", frequency_options, index=frequency_options.index(record.get("repayment_frequency", "Monthly")) if record.get("repayment_frequency", "Monthly") in frequency_options else 0, disabled=active_role == "Customer service officer")
                reason = st.text_input("Change reason (required)")
                uploaded = st.file_uploader("Additional or replacement supporting document", key=f"doc-upload-{record['application_id']}")
                doc_description = st.text_input("Document description", key=f"doc-description-{record['application_id']}")
                save, cancel = st.columns(2)
                submitted = save.form_submit_button("Save changes", type="primary", width="stretch")
                cancelled = cancel.form_submit_button("Cancel", width="stretch")
                if cancelled:
                    st.session_state[edit_form_key] = False
                    st.rerun()
                if submitted:
                    proposed = {"phone": phone.strip(), "email": email.strip(), "province": province.strip()}
                    if active_role != "Customer service officer":
                        proposed.update({"applicant_name": name.strip(), "date_of_birth": dob.strip(), "gender": gender,
                            "residential_address": address.strip(), "identification_info": identification.strip(),
                            "employment_status": employment.strip(), "employer": employer.strip(), "occupation": occupation.strip(),
                            "monthly_income": income, "additional_income": additional, "monthly_expenses": expenses,
                            "monthly_debt_payment": debt_payment, "existing_debt_balance": debt_balance,
                            "work_experience_years": years, "borrower_type": loan_type, "loan_amount": amount,
                            "loan_term_months": term, "interest_rate": rate, "loan_purpose": purpose,
                            "repayment_frequency": frequency})
                    staff_id = st.session_state.get("staff_user", {}).get("staff_id")
                    proposed = {key: value for key, value in proposed.items() if record.get(key) != value}
                    if proposed:
                        ok, message = save_application_changes(record, proposed, active_role, reason, staff_id)
                    elif uploaded:
                        ok, message = True, ""
                    else:
                        ok, message = False, "No application changes were made."
                    upload_message = ""
                    if ok and uploaded:
                        upload_ok, upload_message = upload_supporting_document(record, active_role, uploaded.name, doc_description, uploaded.getvalue())
                        if not upload_ok:
                            ok, message = False, upload_message
                    final_message = "; ".join(item for item in (message, upload_message) if item)
                    (st.success if ok else st.error)(final_message)
                    if ok:
                        st.session_state[edit_form_key] = False
                        st.rerun()

    if can_request and st.session_state.get(request_form_key, False):
        with st.expander("Request More Information", icon=":material/assignment_late:", expanded=True):
            request_items = st.multiselect("Missing or corrected information", ["Identification / KYC", "Income proof", "Bank statements", "Employment details", "Residential address", "Loan purpose details", "Other"])
            request_message = st.text_area("Request message")
            if st.button("Record information request", key=f"request-info-{record['application_id']}"):
                ok, message = create_information_request(record, active_role, request_items, request_message)
                (st.success if ok else st.error)(message)
                if ok:
                    handoff_to = "Customer service officer" if active_role == "Loan officer" else "Loan officer"
                    add_handoff(
                        from_role=active_role, to_role=handoff_to,
                        application_id=record["application_id"], subject="Application information follow-up",
                        message=f"{', '.join(request_items)}: {request_message.strip()}",
                        target_page="app_pages/loan_applications.py", target_slug="loan-applications",
                    )
                    st.session_state[request_form_key] = False
                    st.rerun()

    pending_reviews = [x for x in record.get("pending_change_reviews", []) if x.get("status") == "Pending"]
    if pending_reviews:
        with st.expander(f"Sensitive changes awaiting review ({len(pending_reviews)})", icon=":material/rule:"):
            for review in pending_reviews:
                st.markdown(f"**{review['id']}** · Proposed by {review['proposed_by']} · {review['created_at']}  \nReason: {review['reason']}")
                for field, value in review["changes"].items():
                    st.write(f"{field.replace('_', ' ').title()}: `{record.get(field)}` → `{value}`")
                if active_role == "Loan manager":
                    decision_reason = st.text_input("Review reason", key=f"review-reason-{review['id']}")
                    yes, no = st.columns(2)
                    if yes.button("Approve changes", key=f"approve-{review['id']}", type="primary"):
                        reviewer_id = st.session_state.get("staff_user", {}).get("staff_id")
                        ok, message = decide_change_review(record, review["id"], active_role, True, decision_reason, reviewer_id)
                        (st.success if ok else st.error)(message)
                        if ok: st.rerun()
                    if no.button("Reject changes", key=f"reject-{review['id']}"):
                        reviewer_id = st.session_state.get("staff_user", {}).get("staff_id")
                        ok, message = decide_change_review(record, review["id"], active_role, False, decision_reason, reviewer_id)
                        (st.success if ok else st.error)(message)
                        if ok: st.rerun()

    outstanding = record.get("information_requests", [])
    if outstanding:
        with st.expander(f"Information requests ({len(outstanding)})", icon=":material/inbox:"):
            for req in outstanding:
                st.markdown(f"**{req['id']} · {req['status']}** · {', '.join(req['items'])}  \n{req['message']}  \nCreated by {req['created_by']} · {req['created_at']}")
                if req["status"] not in {"Completed", "Rejected"} and can_perform_action(active_role, "application.update_information_request"):
                    request_actions = ("Received",) if active_role == "Customer service officer" else ("Received", "Under Verification", "Completed", "Rejected")
                    cols = st.columns(len(request_actions))
                    for col, action in zip(cols, request_actions):
                        if col.button(action, key=f"{action}-{req['id']}"):
                            ok, message = update_information_request(record, req["id"], action, active_role)
                            (st.success if ok else st.error)(message)
                            if ok: st.rerun()

    with st.expander("Activity & History", icon=":material/history:"):
        st.markdown(f"- **Application created** — {record.get('application_date', 'Submission date unavailable')}")
        activity = record.get("activity_log", [])
        if activity:
            st.markdown("**Workflow activity**")
            for item in reversed(activity):
                st.markdown(f"- **{item.get('event', 'Application activity')}** — {item.get('actor', 'Staff')}, {item.get('timestamp', 'Time unavailable')}")
        st.markdown("**Field changes and review decisions**")
        history = sorted(record.get("change_history", []), key=lambda x: x.get("timestamp", ""), reverse=True)
        if history:
            st.dataframe([{ "Date and time": x.get("timestamp"), "Staff member": x.get("staff_member"), "Role": x.get("staff_role"), "Field": x.get("field"), "Previous value": str(x.get("previous_value")), "New value": str(x.get("new_value")), "Reason": x.get("reason"), "Review status": x.get("review_status"), "Reviewer": x.get("reviewer", "—"), "Decision": x.get("review_decision", "—")} for x in history], hide_index=True, width="stretch")
        else:
            st.caption("No application changes have been recorded.")
    for document in record.get("supporting_documents", []):
        st.caption(f"{document['name']} · {document.get('description') or 'No description'} · {document.get('verification_status', 'Pending')} verification · {document.get('uploaded_at')}")
    if can_perform_action(active_role, "loan.record_customer_communication"):
        with st.expander("Customer communication log", icon=":material/forum:"):
            with st.form(f"customer_communication_{record['application_id']}"):
                channel = st.selectbox("Contact channel", ["Phone call", "Branch visit", "SMS reminder", "Email"])
                communication = st.text_area("Communication summary", placeholder="Record the inquiry, information provided, or follow-up agreed.")
                save_communication = st.form_submit_button("Record communication", type="primary")
            if save_communication and can_perform_action(active_role, "loan.record_customer_communication"):
                ok, message = record_customer_communication(record, active_role, channel, communication)
                (st.success if ok else st.error)(message)
                if ok: st.rerun()
            for entry in record.get("customer_communications", [])[:5]:
                st.caption(f"{entry['timestamp']} · {entry['channel']} · {entry['summary']}")
