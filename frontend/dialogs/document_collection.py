"""Customer Service Document Collection, Loan Officer Missing-Doc Request & Read-Only Picture Viewer dialogs.

Sensitive borrower files and contact PII are stored in the in-session Document Vault
(`st.session_state.document_packets`), separate from operational loan applications
and de-identified ML/analytics features.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st

from frontend.core.permissions import can_perform_action, get_current_role
from frontend.core.state import (
    add_handoff,
    extract_deidentified_doc_features,
    get_document_packet_by_id,
    get_document_packets,
    get_record_by_id,
    next_document_packet_id,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_DOC_TYPES = ["jpg", "jpeg", "pdf", "png", "svg"]

_NAME_RE = re.compile(r"^[A-Za-z\u1780-\u17FF][A-Za-z\u1780-\u17FF .'\-]{1,59}$")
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


def _active_role() -> str:
    return get_current_role() or str(st.session_state.get("staff_role") or "")


def sync_packet_to_linked_application(packet: dict[str, Any]) -> None:
    """Propagate non-PII verification flags & de-identified features to any linked application."""
    linked_id = packet.get("linked_application_id")
    if not linked_id:
        return
    rec = get_record_by_id(linked_id)
    if rec is None:
        return
    docs = packet.get("documents") or {}
    docs_verified = rec.setdefault("docs_verified", {})
    for field_key, _, _, checklist_key in DOCUMENT_FIELDS:
        if checklist_key and field_key in docs:
            docs_verified[checklist_key] = True
    rec["doc_packet_id"] = packet["packet_id"]
    rec["doc_features"] = extract_deidentified_doc_features(packet)


@st.dialog("Document Collected Application (Customer Service)", width="large")
def open_document_collection_dialog(default_packet_id: str | None = None) -> None:
    """Modal form restricted to Customer Service (document_vault.collect) to create or update a Document Packet."""
    active_role = _active_role()
    if not can_perform_action(active_role, "document_vault.collect"):
        st.error(
            "Only Customer Service Officers can create or edit Document Collection packets. "
            "Loan Officers may review packets (read-only) and request missing documents.",
            icon=":material/lock:",
        )
        return

    packets = get_document_packets()
    new_sentinel = "__NEW_PACKET__"
    options = [new_sentinel] + [p["packet_id"] for p in packets]
    default_idx = options.index(default_packet_id) if default_packet_id in options else 0

    selected_opt = st.selectbox(
        "Document packet mode",
        options=options,
        index=default_idx,
        format_func=lambda pid: (
            "+ New customer document collection packet"
            if pid == new_sentinel
            else next(
                f"{p['packet_id']} · {p['applicant_name']} ({p['status']})"
                for p in packets
                if p["packet_id"] == pid
            )
        ),
        key="dc_selected_packet",
    )

    is_new = selected_opt == new_sentinel
    packet = None if is_new else get_document_packet_by_id(selected_opt)
    existing_docs: dict[str, dict[str, Any]] = dict(packet.get("documents", {})) if packet else {}

    if packet and packet.get("status") == "Missing Documents":
        missing_txt = ", ".join(packet.get("missing_items") or []) or "Unspecified item(s)"
        st.warning(
            f"**Loan Officer requested missing document(s):** {missing_txt}"
            + (f"\n\n*Note:* {packet['missing_note']}" if packet.get("missing_note") else ""),
            icon=":material/warning:",
        )

    st.caption(
        "Stored in the in-session **Sensitive Document Vault** (`document_packets`) separate from operational "
        "applications and ML datasets. Accepted formats: **JPG, PDF, PNG, SVG**. Required fields have a red star."
    )

    form_key = f"doc_collection_form_{selected_opt}"
    with st.form(form_key, clear_on_submit=False):
        st.markdown("**1. Customer identity & contact information (Sensitive PII)**")
        id1, id2, id3 = st.columns([2, 1.2, 1.5])
        applicant_name = id1.text_input(
            "Customer full name :red[*]",
            value=str(packet.get("applicant_name", "")) if packet else "",
            placeholder="e.g. Nary Sokha",
        )
        b_types = ["Personal", "Business"]
        b_idx = b_types.index(packet["borrower_type"]) if packet and packet.get("borrower_type") in b_types else 0
        borrower_type = id2.selectbox("Borrower type", options=b_types, index=b_idx)
        province = id3.text_input(
            "Province / city",
            value=str(packet.get("province", "")) if packet else "",
            placeholder="e.g. Phnom Penh",
        )

        c1, c2 = st.columns(2)
        personal_phone = c1.text_input(
            "Personal number :red[*]",
            value=str(packet.get("phone", "")) if packet else "",
            placeholder="+855 12 345 678",
        )
        relative_phone = c2.text_input(
            "Relative number :red[*]",
            value=str(packet.get("relative_phone", "")) if packet else "",
            placeholder="+855 17 987 654",
        )
        c3, c4 = st.columns(2)
        facebook = c3.text_input(
            "Facebook link",
            value=str(packet.get("facebook_url", "")) if packet else "",
            placeholder="https://facebook.com/borrower.name",
        )
        email = c4.text_input(
            "Email",
            value=str(packet.get("email", "")) if packet else "",
            placeholder="name@example.com",
        )

        st.markdown("**2. Required documents** *(JPG, PDF, PNG, SVG)*")
        saved_res_type = (packet or {}).get("residence_doc_type", RESIDENCE_DOC_CHOICES[0])
        res_idx = RESIDENCE_DOC_CHOICES.index(saved_res_type) if saved_res_type in RESIDENCE_DOC_CHOICES else 0
        residence_doc_type = st.radio(
            "Select residence document to upload :red[*]",
            options=RESIDENCE_DOC_CHOICES,
            index=res_idx,
            horizontal=True,
            key=f"dc_res_type_{selected_opt}",
        )

        r_col1, r_col2 = st.columns(2)
        uploaded: dict[str, Any] = {}

        required_fields = [f for f in DOCUMENT_FIELDS if f[2]]
        optional_fields = [f for f in DOCUMENT_FIELDS if not f[2]]

        for i, (field_key, label, is_required, _) in enumerate(required_fields):
            target_col = r_col1 if i % 2 == 0 else r_col2
            display_label = residence_doc_type if field_key == "residence_doc" else label
            already = existing_docs.get(field_key)
            help_txt = (
                f"Already in vault: {already['file_name']} ({already['size_label']})"
                if already
                else "Accepted: jpg, jpeg, pdf, png, svg"
            )
            uploaded[field_key] = target_col.file_uploader(
                f"{display_label} :red[*]" if is_required else display_label,
                type=ALLOWED_DOC_TYPES,
                help=help_txt,
                key=f"dc_up_{selected_opt}_{field_key}",
            )

        st.markdown("**3. Optional documents** *(JPG, PDF, PNG, SVG)*")
        o_col1, o_col2 = st.columns(2)
        for i, (field_key, label, _, _) in enumerate(optional_fields):
            target_col = o_col1 if i % 2 == 0 else o_col2
            already = existing_docs.get(field_key)
            help_txt = (
                f"Already in vault: {already['file_name']} ({already['size_label']})"
                if already
                else "Optional · jpg, jpeg, pdf, png, svg"
            )
            uploaded[field_key] = target_col.file_uploader(
                label,
                type=ALLOWED_DOC_TYPES,
                help=help_txt,
                key=f"dc_up_{selected_opt}_{field_key}",
            )

        notes = st.text_input(
            "Collection note (optional)",
            value=str(packet.get("collection_note", "")) if packet else "",
            placeholder="e.g. Original ID sighted at front desk; bank statement covers last 6 months.",
        )

        submit_label = (
            "Submit document packet to Loan Officer"
            if is_new
            else "Update packet & re-deliver to Loan Officer"
        )
        submitted = st.form_submit_button(
            submit_label,
            type="primary",
            icon=":material/upload_file:",
            width="stretch",
        )

    if submitted:
        errors: list[str] = []
        clean_name = applicant_name.strip()
        clean_phone = personal_phone.strip()
        clean_rel_phone = relative_phone.strip()
        clean_email = email.strip()
        clean_fb = facebook.strip()
        clean_province = province.strip()

        if not clean_name:
            errors.append("Customer full name is required.")
        elif not _NAME_RE.match(clean_name):
            errors.append("Customer full name must use letters only (2-60 characters).")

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
        newly_uploaded_labels: list[str] = []

        for field_key, label, _, _ in DOCUMENT_FIELDS:
            file_obj = uploaded.get(field_key)
            if file_obj is not None:
                raw_bytes = file_obj.getvalue()
                saved_label = residence_doc_type if field_key == "residence_doc" else label
                existing_docs[field_key] = {
                    "label": saved_label,
                    "file_name": file_obj.name,
                    "mime_type": file_obj.type or "application/octet-stream",
                    "size_label": _format_size(len(raw_bytes)),
                    "file_bytes": raw_bytes,
                    "uploaded_at": now_str,
                    "uploaded_by": active_role,
                }
                newly_uploaded_labels.append(saved_label)

        if is_new:
            packet_id = next_document_packet_id()
            packet = {
                "packet_id": packet_id,
                "applicant_name": clean_name,
                "borrower_type": borrower_type,
                "province": clean_province or "Phnom Penh",
                "phone": clean_phone,
                "relative_phone": clean_rel_phone,
                "email": clean_email,
                "facebook_url": clean_fb,
                "residence_doc_type": residence_doc_type,
                "status": "Submitted to Loan Officer",
                "linked_application_id": None,
                "missing_items": [],
                "missing_note": "",
                "collection_note": notes.strip(),
                "collected_by": active_role,
                "created_at": now_str,
                "updated_at": now_str,
                "documents": existing_docs,
                "activity_log": [
                    {
                        "timestamp": now_str,
                        "actor": active_role,
                        "event": f"Created document packet {packet_id} and delivered to Loan Officer",
                        "note": notes.strip(),
                    }
                ],
            }
            packets.insert(0, packet)
        else:
            assert packet is not None
            packet_id = packet["packet_id"]
            packet["applicant_name"] = clean_name
            packet["borrower_type"] = borrower_type
            packet["province"] = clean_province or packet.get("province", "Phnom Penh")
            packet["phone"] = clean_phone
            packet["relative_phone"] = clean_rel_phone
            packet["email"] = clean_email
            packet["facebook_url"] = clean_fb
            packet["residence_doc_type"] = residence_doc_type
            packet["collection_note"] = notes.strip()
            packet["documents"] = existing_docs
            packet["updated_at"] = now_str
            packet["missing_items"] = []
            packet["missing_note"] = ""
            if packet.get("status") != "Converted to Application":
                packet["status"] = "Submitted to Loan Officer"
            summary_txt = (
                f"Uploaded documents: {', '.join(newly_uploaded_labels)}"
                if newly_uploaded_labels
                else "Updated customer contact & document packet"
            )
            packet["activity_log"].append(
                {
                    "timestamp": now_str,
                    "actor": active_role,
                    "event": f"{summary_txt} and delivered to Loan Officer",
                    "note": notes.strip(),
                }
            )
            sync_packet_to_linked_application(packet)

        try:
            add_handoff(
                from_role=active_role,
                to_role="Loan officer",
                application_id=packet_id,
                subject="Document packet ready for Loan Officer review",
                message=(
                    f"{clean_name} ({packet_id}): {len(existing_docs)} document(s) collected in vault. "
                    f"{notes.strip() or 'Ready for read-only verification and official loan application intake.'}"
                ),
                target_page="app_pages/loan_applications.py",
                target_slug="loan-applications",
            )
        except PermissionError:
            pass

        st.session_state.selected_packet_id = packet_id
        st.toast(f"Document packet {packet_id} delivered to Loan Officer.", icon=":material/check_circle:")
        st.rerun()


@st.dialog("Request missing documents from Customer Service", width="medium")
def open_missing_docs_request_dialog(packet_id: str) -> None:
    """Modal dialog for Loan Officers (document_vault.review) to request missing/unclear documents from CS."""
    active_role = _active_role()
    if not can_perform_action(active_role, "document_vault.review"):
        st.error("Only Loan Officers can request missing documents from Customer Service.", icon=":material/lock:")
        return

    packet = get_document_packet_by_id(packet_id)
    if packet is None:
        st.error("Document packet not found.", icon=":material/error:")
        return

    st.caption(
        f"Packet **{packet['packet_id']}** · **{packet['applicant_name']}** "
        "*(Read-only document review — specify missing or unclear items to return to Customer Service)*"
    )

    doc_choices = [
        (packet.get("residence_doc_type", "Family record book") if k == "residence_doc" else lbl)
        for k, lbl, _, _ in DOCUMENT_FIELDS
    ]
    existing_docs = packet.get("documents") or {}
    default_missing = [
        (packet.get("residence_doc_type", "Family record book") if k == "residence_doc" else lbl)
        for k, lbl, is_req, _ in DOCUMENT_FIELDS
        if is_req and k not in existing_docs
    ]

    with st.form(f"missing_docs_form_{packet_id}"):
        selected_missing = st.multiselect(
            "Missing or unclear document(s) :red[*]",
            options=doc_choices,
            default=packet.get("missing_items") or default_missing,
            placeholder="Select one or more documents...",
        )
        requirement_note = st.text_area(
            "Requirement note for Customer Service :red[*]",
            value=packet.get("missing_note", ""),
            placeholder="e.g. Bank statement must show the last 6 months; ID photo is blurry.",
        )
        send_req = st.form_submit_button(
            "Send requirement to Customer Service",
            type="primary",
            icon=":material/send:",
            width="stretch",
        )

    if send_req:
        if not selected_missing:
            st.error("Select at least one missing or unclear document.", icon=":material/error:")
            return
        if not requirement_note.strip():
            st.error("Provide a short note explaining what Customer Service needs to collect.", icon=":material/error:")
            return

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        packet["status"] = "Missing Documents"
        packet["missing_items"] = selected_missing
        packet["missing_note"] = requirement_note.strip()
        packet["updated_at"] = now_str
        packet["activity_log"].append(
            {
                "timestamp": now_str,
                "actor": active_role,
                "event": f"Requested missing documents: {', '.join(selected_missing)}",
                "note": requirement_note.strip(),
            }
        )

        try:
            add_handoff(
                from_role=active_role,
                to_role="Customer service officer",
                application_id=packet["packet_id"],
                subject="Missing documents required",
                message=(
                    f"{packet['applicant_name']} ({packet['packet_id']}): "
                    f"Missing/unclear: {', '.join(selected_missing)}. Note: {requirement_note.strip()}"
                ),
                target_page="app_pages/loan_applications.py",
                target_slug="loan-applications",
            )
        except PermissionError:
            pass

        st.toast("Missing-document requirement sent to Customer Service.", icon=":material/send:")
        st.rerun()


def resolve_document_media(item: dict[str, Any]) -> tuple[bytes | str | None, bool]:
    """Return (media_source, is_image) for a stored document item (live upload bytes or mockup asset)."""
    mime = str(item.get("mime_type", "")).lower()
    fname = str(item.get("file_name", "")).lower()
    is_image = mime.startswith("image/") or fname.endswith((".jpg", ".jpeg", ".png", ".svg"))

    raw = item.get("file_bytes")
    if raw is not None:
        return raw, is_image

    rel_path = item.get("asset_path")
    if rel_path:
        full_path = PROJECT_ROOT / rel_path
        if full_path.exists():
            return str(full_path), is_image

    return None, is_image


@st.dialog("Read-only document overview (Sensitive Vault)", width="large")
def open_document_viewer_dialog(packet_id: str) -> None:
    """Read-only picture viewer for Loan Officers and authorized staff to inspect collected documents."""
    active_role = _active_role()
    if not (
        can_perform_action(active_role, "document_vault.review")
        or can_perform_action(active_role, "document_vault.collect")
        or can_perform_action(active_role, "document_vault.view_pii")
    ):
        st.error("You do not have permission to view raw borrower documents.", icon=":material/lock:")
        return

    packet = get_document_packet_by_id(packet_id)
    if packet is None:
        st.error("Document packet not found.", icon=":material/error:")
        return

    feats = extract_deidentified_doc_features(packet)
    st.caption(
        f"**{packet['packet_id']} · {packet['applicant_name']}** ({packet['borrower_type']} · {packet['province']}) · "
        f"**{feats['required_docs_count']}/{feats['required_docs_total']}** required documents collected · "
        "**Read-only view** *(physical document images cannot be edited here)*."
    )

    if packet.get("status") == "Missing Documents":
        missing_txt = ", ".join(packet.get("missing_items") or []) or "Unspecified"
        st.warning(
            f"**Missing document(s) requested:** {missing_txt}"
            + (f" — *{packet['missing_note']}*" if packet.get("missing_note") else ""),
            icon=":material/warning:",
        )

    docs_map = packet.get("documents") or {}
    cols = st.columns(2, gap="medium")
    card_idx = 0

    for field_key, label, is_required, _ in DOCUMENT_FIELDS:
        display_label = (
            packet.get("residence_doc_type", "Family record book")
            if field_key == "residence_doc"
            else label
        )
        item = docs_map.get(field_key)
        if item is None and not is_required:
            continue

        col = cols[card_idx % 2]
        card_idx += 1

        with col:
            with st.container(border=True):
                if item is None:
                    st.markdown(f"**{display_label}**")
                    st.badge("Missing", color="orange")
                    st.caption("Not yet uploaded by Customer Service.")
                else:
                    st.markdown(f"**{item.get('label', display_label)}**")
                    st.caption(
                        f"`{item['file_name']}` ({item['size_label']}) · "
                        f"by {item['uploaded_by']} · {item['uploaded_at']}"
                    )
                    media, is_image = resolve_document_media(item)
                    if media is not None and is_image:
                        st.image(media, use_container_width=True)
                    elif isinstance(media, bytes):
                        st.download_button(
                            "Download PDF / file (read-only)",
                            data=media,
                            file_name=item["file_name"],
                            mime=item.get("mime_type", "application/pdf"),
                            icon=":material/download:",
                            key=f"dl_doc_{packet_id}_{field_key}",
                            width="stretch",
                        )
                    else:
                        st.info("Preview image not found on disk for this record.", icon=":material/image_not_supported:")
