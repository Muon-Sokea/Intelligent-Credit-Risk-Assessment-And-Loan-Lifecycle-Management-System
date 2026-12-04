"""Document Collected Application dialog for collecting borrower files and contact details."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import streamlit as st

from utils.state import add_handoff, get_record_by_id, get_records

ALLOWED_DOC_TYPES = ["jpg", "jpeg", "pdf", "png", "svg"]

_PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{6,17}[0-9]$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_FB_RE = re.compile(r"^(https?://)?(www\.|m\.)?(facebook\.com|fb\.com)/\S+$", re.I)

DOCUMENT_FIELDS: list[tuple[str, str, bool, str | None]] = [
    ("id_card_front", "ID card or passport (front side)", True, "ID / KYC"),
    ("residence_doc", "Family record book / Carnet de Résidence", True, None),
    ("bank_statement", "Bank statement", True, "Bank Statements"),
    ("income_proof", "Income proof", True, "Income Proof"),
    ("borrower_face", "Borrower photo (face)", True, None),
    ("cbc_form", "CBC form", True, None),
    ("employee_id_card", "Employee ID card (optional)", False, None),
    ("workplace_photo", "Workplace photo (optional)", False, None),
]

RESIDENCE_DOC_CHOICES = ["Family record book", "Carnet de Résidence"]


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


@st.dialog("Document Collected Application", width="large")
def open_document_collection_dialog(default_app_id: str | None = None) -> None:
    """Modal form for Customer Service / Loan Officer to collect borrower documents and contact info."""
    records = get_records()
    if not records:
        st.info("No borrower applications available.", icon=":material/info:")
        return

    app_ids = [r["application_id"] for r in records]
    idx = app_ids.index(default_app_id) if default_app_id in app_ids else 0

    selected_id = st.selectbox(
        "Borrower application",
        options=app_ids,
        index=idx,
        format_func=lambda aid: next(
            f"{r['application_id']} · {r['applicant_name']} ({r['status']})"
            for r in records
            if r["application_id"] == aid
        ),
        key="dc_selected_app",
    )
    record = get_record_by_id(selected_id)
    if record is None:
        return

    active_role = st.session_state.get("staff_role", "Customer service officer")
    existing_docs: dict[str, dict[str, Any]] = record.setdefault("collected_documents", {})

    st.caption(
        "Upload borrower verification documents (**JPG, PDF, PNG, SVG**) and confirm contact details. "
        "Required items are marked with a red star."
    )

    with st.form(f"doc_collection_form_{selected_id}", clear_on_submit=False):
        st.markdown("**1. Contact information**")
        c1, c2 = st.columns(2)
        personal_phone = c1.text_input(
            "Personal number :red[*]",
            value="" if record.get("phone") == "Not provided" else str(record.get("phone", "")),
            placeholder="+855 12 345 678",
        )
        relative_phone = c2.text_input(
            "Relative number :red[*]",
            value=str(record.get("relative_phone", "")),
            placeholder="+855 17 987 654",
        )
        c3, c4 = st.columns(2)
        facebook = c3.text_input(
            "Facebook link",
            value=str(record.get("facebook_url", "")),
            placeholder="https://facebook.com/borrower.name",
        )
        email = c4.text_input(
            "Email",
            value="" if record.get("email") == "Not provided" else str(record.get("email", "")),
            placeholder="name@example.com",
        )

        st.markdown("**2. Required documents** *(JPG, PDF, PNG, SVG)*")
        saved_res_type = record.get("residence_doc_type", RESIDENCE_DOC_CHOICES[0])
        res_idx = RESIDENCE_DOC_CHOICES.index(saved_res_type) if saved_res_type in RESIDENCE_DOC_CHOICES else 0
        residence_doc_type = st.radio(
            "Select residence document to upload :red[*]",
            options=RESIDENCE_DOC_CHOICES,
            index=res_idx,
            horizontal=True,
            key=f"dc_res_type_{selected_id}",
        )

        r_col1, r_col2 = st.columns(2)
        uploaded: dict[str, Any] = {}

        required_fields = [f for f in DOCUMENT_FIELDS if f[2]]
        optional_fields = [f for f in DOCUMENT_FIELDS if not f[2]]

        for i, (field_key, label, is_required, _) in enumerate(required_fields):
            target_col = r_col1 if i % 2 == 0 else r_col2
            display_label = residence_doc_type if field_key == "residence_doc" else label
            already = existing_docs.get(field_key)
            help_txt = f"Already uploaded: {already['file_name']}" if already else "Accepted: jpg, jpeg, pdf, png, svg"
            uploaded[field_key] = target_col.file_uploader(
                f"{display_label} :red[*]" if is_required else display_label,
                type=ALLOWED_DOC_TYPES,
                help=help_txt,
                key=f"dc_up_{selected_id}_{field_key}",
            )

        st.markdown("**3. Optional documents** *(JPG, PDF, PNG, SVG)*")
        o_col1, o_col2 = st.columns(2)
        for i, (field_key, label, _, _) in enumerate(optional_fields):
            target_col = o_col1 if i % 2 == 0 else o_col2
            already = existing_docs.get(field_key)
            help_txt = f"Already uploaded: {already['file_name']}" if already else "Optional · jpg, jpeg, pdf, png, svg"
            uploaded[field_key] = target_col.file_uploader(
                label,
                type=ALLOWED_DOC_TYPES,
                help=help_txt,
                key=f"dc_up_{selected_id}_{field_key}",
            )

        notes = st.text_input(
            "Collection note (optional)",
            placeholder="e.g. Original ID sighted at front desk; bank statement covers last 6 months.",
        )

        submitted = st.form_submit_button(
            "Save collected documents",
            type="primary",
            icon=":material/upload_file:",
            width="stretch",
        )

    if submitted:
        errors: list[str] = []
        clean_phone = personal_phone.strip()
        clean_rel_phone = relative_phone.strip()
        clean_email = email.strip()
        clean_fb = facebook.strip()

        if not clean_phone:
            errors.append("Personal number is required.")
        elif not _PHONE_RE.match(clean_phone):
            errors.append("Enter a valid personal number, e.g. +855 12 345 678.")

        if not clean_rel_phone:
            errors.append("Relative number is required.")
        elif not _PHONE_RE.match(clean_rel_phone):
            errors.append("Enter a valid relative number, e.g. +855 17 987 654.")

        if clean_email and not _EMAIL_RE.match(clean_email):
            errors.append("Enter a valid email address, e.g. name@example.com.")

        if clean_fb and not _FB_RE.match(clean_fb):
            errors.append("Enter a valid Facebook URL, e.g. https://facebook.com/username.")

        # Ensure required docs are present (either newly uploaded or already stored)
        missing_req = [
            (residence_doc_type if field_key == "residence_doc" else label)
            for field_key, label, is_required, _ in DOCUMENT_FIELDS
            if is_required and uploaded.get(field_key) is None and field_key not in existing_docs
        ]
        if missing_req:
            errors.append("Missing required document(s): " + ", ".join(missing_req) + ".")

        if errors:
            for err in errors:
                st.error(err, icon=":material/error:")
            return

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        record["phone"] = clean_phone
        record["relative_phone"] = clean_rel_phone
        record["residence_doc_type"] = residence_doc_type
        if clean_email:
            record["email"] = clean_email
        record["facebook_url"] = clean_fb

        newly_uploaded_labels: list[str] = []
        docs_verified = record.setdefault("docs_verified", {})

        for field_key, label, _, checklist_key in DOCUMENT_FIELDS:
            file_obj = uploaded.get(field_key)
            if file_obj is not None:
                raw_bytes = file_obj.getvalue()
                saved_label = residence_doc_type if field_key == "residence_doc" else label
                existing_docs[field_key] = {
                    "label": saved_label,
                    "file_name": file_obj.name,
                    "mime_type": file_obj.type or "application/octet-stream",
                    "size_label": _format_size(len(raw_bytes)),
                    "uploaded_at": now_str,
                    "uploaded_by": active_role,
                }
                newly_uploaded_labels.append(saved_label)
                if checklist_key:
                    docs_verified[checklist_key] = True

        summary_txt = (
            f"Collected documents: {', '.join(newly_uploaded_labels)}"
            if newly_uploaded_labels
            else "Updated borrower contact & document collection record"
        )
        record["activity_log"].append(
            {
                "timestamp": now_str,
                "actor": active_role,
                "event": summary_txt,
                "note": notes.strip(),
            }
        )

        # Notify Loan officer when Customer service officer submits collected documents
        if active_role == "Customer service officer":
            add_handoff(
                from_role="Customer service officer",
                to_role="Loan officer",
                application_id=record["application_id"],
                subject="Borrower documents collected",
                message=(
                    f"{record['applicant_name']} ({record['application_id']}): {summary_txt}. "
                    f"{notes.strip() or 'Ready for Loan officer verification.'}"
                ),
                target_page="app_pages/loan_applications.py",
                target_slug="loan-applications",
            )

        st.session_state.selected_app_id = record["application_id"]
        st.toast("Document Collected Application saved.", icon=":material/check_circle:")
        st.rerun()
