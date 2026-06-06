"""frontend/views/upload.py — Upload Documents page"""
from __future__ import annotations

import time

import streamlit as st

from frontend.utils.api_client import (
    APIError, delete_document, get_document, list_documents, upload_document,
)

_STATUS_ICON = {
    "ready":      ("🟢", "Ready"),
    "processing": ("🟡", "Processing"),
    "pending":    ("⚪", "Pending"),
    "failed":     ("🔴", "Failed"),
}


def render():
    st.markdown("""
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:.25rem;">
        <span style="font-size:2rem;">📄</span>
        <span style="font-size:1.6rem;font-weight:700;color:#C4B5FD;">Upload Documents</span>
    </div>
    <p style="color:#6B6B8A;margin-bottom:1.5rem;">
        Drop any PDF, TXT, or DOCX — automatically chunked, embedded, and indexed for Q&A.
    </p>
    """, unsafe_allow_html=True)

    # ── Upload card ───────────────────────────────────────────
    uploaded = st.file_uploader(
        "Drag & drop or click to browse",
        type=["pdf", "txt", "md", "docx"],
        accept_multiple_files=False,
        help="Max 50 MB · PDF · TXT · Markdown · DOCX",
    )

    if uploaded is not None:
        col1, col2 = st.columns([3, 1])
        with col1:
            size_kb = len(uploaded.getvalue()) / 1024
            st.markdown(
                f"<div style='background:rgba(124,58,237,0.1);border:1px solid rgba(124,58,237,0.3);"
                f"border-radius:10px;padding:10px 14px;color:#C4B5FD;'>"
                f"📎 <strong>{uploaded.name}</strong> &nbsp;·&nbsp; {size_kb:.1f} KB</div>",
                unsafe_allow_html=True,
            )
        with col2:
            upload_btn = st.button("🚀 Upload & Index", type="primary", use_container_width=True)

        if upload_btn:
            with st.spinner("Uploading…"):
                try:
                    record = upload_document(uploaded.getvalue(), uploaded.name)
                    doc_id = record["doc_id"]
                    st.success(f"✅ Uploaded — Doc ID: `{doc_id}`")
                except APIError as e:
                    st.error(f"❌ Upload failed: {e.detail}")
                    return

            st.markdown("**⏳ Indexing in progress…**")
            progress = st.progress(0)
            status_ph = st.empty()

            for i in range(60):
                time.sleep(1)
                doc = get_document(doc_id)
                if not doc:
                    break
                status = doc.get("status", "pending")
                progress.progress(min((i + 1) / 60, 0.95))
                status_ph.markdown(f"Status: **{status}**")

                if status == "ready":
                    progress.progress(1.0)
                    status_ph.empty()
                    st.success(
                        f"✅ **{uploaded.name}** indexed — "
                        f"{doc.get('chunk_count', 0)} chunks · {doc.get('page_count', 0)} pages"
                    )
                    break
                if status == "failed":
                    progress.progress(0)
                    status_ph.empty()
                    st.error("❌ Ingestion failed. Check backend logs.")
                    break
            else:
                st.warning("⏱️ Taking longer than expected. Check the library below.")

    st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Document library ──────────────────────────────────────
    hdr, btn_col = st.columns([5, 1])
    with hdr:
        st.markdown("<h3 style='color:#C4B5FD;margin:0;'>🗂️ Document Library</h3>", unsafe_allow_html=True)
    with btn_col:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()

    docs = list_documents()
    if not docs:
        st.info("📭 No documents yet. Upload one above to get started.")
        return

    ready  = sum(1 for d in docs if d.get("status") == "ready")
    chunks = sum(d.get("chunk_count", 0) for d in docs)

    m1, m2, m3 = st.columns(3)
    m1.metric("📁 Total Documents", len(docs))
    m2.metric("✅ Ready", ready)
    m3.metric("🧩 Total Chunks", f"{chunks:,}")

    st.markdown("")

    for doc in docs:
        status   = doc.get("status", "unknown")
        filename = doc.get("filename", "unknown")
        doc_id   = doc.get("doc_id", "")
        icon, label = _STATUS_ICON.get(status, ("⚪", status.title()))

        with st.expander(f"{icon} {filename} · {label} · {doc.get('chunk_count',0)} chunks", expanded=False):
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"**Doc ID:** `{doc_id}`")
                st.markdown(f"**Status:** {label}")
                st.markdown(f"**Size:** {doc.get('size_bytes',0)/1024:.1f} KB")
                uploaded_at = doc.get("upload_time", "N/A")
                if uploaded_at != "N/A":
                    uploaded_at = uploaded_at[:19].replace("T", " ")
                st.markdown(f"**Uploaded:** {uploaded_at}")
                st.markdown(f"**Pages:** {doc.get('page_count', 0)}")
            with c2:
                if st.button("🗑️ Delete", key=f"del_{doc_id}"):
                    if delete_document(doc_id):
                        st.success("Deleted!")
                        time.sleep(0.4)
                        st.rerun()
                    else:
                        st.error("Delete failed")
