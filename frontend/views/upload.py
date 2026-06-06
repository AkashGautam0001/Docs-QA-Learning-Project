"""frontend/views/upload.py — Upload Documents page"""
from __future__ import annotations

import time

import streamlit as st

from frontend.utils.api_client import (
    APIError, delete_document, get_document, list_documents, upload_document,
)

_STATUS_ICON = {
    "ready":      ("●", "#22c55e", "Ready"),
    "processing": ("●", "#eab308", "Processing"),
    "pending":    ("●", "#71717a", "Pending"),
    "failed":     ("●", "#ef4444", "Failed"),
}

def _page_header():
    st.markdown("""
    <div style="margin-bottom:2rem;">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:0.5rem;">
            <div style="width:40px;height:40px;background:rgba(234,179,8,0.12);border:1px solid rgba(234,179,8,0.25);
                        border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:1.2rem;">↑</div>
            <div>
                <h1 style="font-family:'Inter',sans-serif;font-size:1.6rem;font-weight:800;
                           color:#fafafa;margin:0;letter-spacing:-0.03em;">Upload Documents</h1>
                <p style="color:#52525b;margin:0;font-size:0.82rem;font-family:'Inter',sans-serif;">
                    PDF · TXT · Markdown · DOCX — chunked, embedded, and indexed instantly
                </p>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render():
    _page_header()

    # ── Upload card ───────────────────────────────────────────
    st.markdown("""
    <p style="font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;
              color:#71717a;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.5rem;">
        New Document
    </p>
    """, unsafe_allow_html=True)

    uploaded = st.file_uploader(
        "Drag & drop or click to browse",
        type=["pdf", "txt", "md", "docx"],
        accept_multiple_files=False,
        help="Max 50 MB · PDF · TXT · Markdown · DOCX",
        label_visibility="collapsed",
    )

    if uploaded is not None:
        size_kb = len(uploaded.getvalue()) / 1024
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(
                f"""<div style="background:#18181b;border:1px solid #3f3f46;border-radius:10px;
                padding:12px 16px;display:flex;align-items:center;gap:10px;">
                    <span style="font-size:1.4rem;">◫</span>
                    <div>
                        <div style="font-family:'Inter',sans-serif;font-weight:600;color:#e4e4e7;
                                    font-size:0.9rem;">{uploaded.name}</div>
                        <div style="font-size:0.75rem;color:#52525b;">{size_kb:.1f} KB</div>
                    </div>
                </div>""",
                unsafe_allow_html=True,
            )
        with col2:
            upload_btn = st.button("Upload & Index", type="primary", use_container_width=True)

        if upload_btn:
            with st.spinner("Uploading…"):
                try:
                    record = upload_document(uploaded.getvalue(), uploaded.name)
                    doc_id = record["doc_id"]
                    st.success(f"Uploaded — Doc ID: `{doc_id}`")
                except APIError as e:
                    st.error(f"Upload failed: {e.detail}")
                    return

            st.markdown("""
            <p style="font-family:'Inter',sans-serif;color:#eab308;font-size:0.85rem;margin:0.75rem 0 0.25rem;">
                Indexing in progress…
            </p>
            """, unsafe_allow_html=True)
            progress  = st.progress(0)
            status_ph = st.empty()

            for i in range(60):
                time.sleep(1)
                doc = get_document(doc_id)
                if not doc:
                    break
                status = doc.get("status", "pending")
                progress.progress(min((i + 1) / 60, 0.95))
                status_ph.markdown(f"<small style='color:#71717a;'>Status: <strong>{status}</strong></small>",
                                   unsafe_allow_html=True)
                if status == "ready":
                    progress.progress(1.0)
                    status_ph.empty()
                    st.success(
                        f"**{uploaded.name}** indexed — "
                        f"{doc.get('chunk_count', 0)} chunks · {doc.get('page_count', 0)} pages"
                    )
                    break
                if status == "failed":
                    progress.progress(0)
                    status_ph.empty()
                    st.error("Ingestion failed. Check backend logs.")
                    break
            else:
                st.warning("Taking longer than expected. Check the library below.")

    st.markdown("<hr style='border-color:#27272a;margin:2rem 0;'>", unsafe_allow_html=True)

    # ── Document library ──────────────────────────────────────
    hdr, btn_col = st.columns([5, 1])
    with hdr:
        st.markdown("""
        <p style="font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;
                  color:#71717a;text-transform:uppercase;letter-spacing:0.08em;margin:0;">
            Document Library
        </p>
        """, unsafe_allow_html=True)
    with btn_col:
        if st.button("Refresh", use_container_width=True):
            st.rerun()

    docs = list_documents()
    if not docs:
        st.markdown("""
        <div style="background:#18181b;border:1px dashed #3f3f46;border-radius:12px;
                    padding:3rem;text-align:center;margin-top:1rem;">
            <div style="font-size:2rem;margin-bottom:0.5rem;">◫</div>
            <div style="font-family:'Inter',sans-serif;color:#52525b;font-size:0.9rem;">
                No documents yet. Upload one above to get started.
            </div>
        </div>
        """, unsafe_allow_html=True)
        return

    ready  = sum(1 for d in docs if d.get("status") == "ready")
    chunks = sum(d.get("chunk_count", 0) for d in docs)

    m1, m2, m3 = st.columns(3)
    m1.metric("Documents", len(docs))
    m2.metric("Ready", ready)
    m3.metric("Total Chunks", f"{chunks:,}")

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    for doc in docs:
        status   = doc.get("status", "unknown")
        filename = doc.get("filename", "unknown")
        doc_id   = doc.get("doc_id", "")
        dot, color, label = _STATUS_ICON.get(status, ("●", "#71717a", status.title()))

        with st.expander(f"{filename} · {label} · {doc.get('chunk_count',0)} chunks"):
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"""
                <div style="font-family:'Inter',sans-serif;font-size:0.85rem;line-height:2;">
                    <div><span style="color:#52525b;">Doc ID</span>&nbsp;&nbsp;
                         <code style="background:#27272a;padding:2px 6px;border-radius:5px;
                                      font-size:0.8rem;color:#a1a1aa;">{doc_id}</code></div>
                    <div><span style="color:#52525b;">Status</span>&nbsp;&nbsp;
                         <span style="color:{color};">{dot} {label}</span></div>
                    <div><span style="color:#52525b;">Size</span>&nbsp;&nbsp;
                         <span style="color:#e4e4e7;">{doc.get('size_bytes',0)/1024:.1f} KB</span></div>
                    <div><span style="color:#52525b;">Uploaded</span>&nbsp;&nbsp;
                         <span style="color:#e4e4e7;">{(doc.get('upload_time','N/A') or 'N/A')[:19].replace('T',' ')}</span></div>
                    <div><span style="color:#52525b;">Pages</span>&nbsp;&nbsp;
                         <span style="color:#e4e4e7;">{doc.get('page_count', 0)}</span></div>
                </div>
                """, unsafe_allow_html=True)
            with c2:
                if st.button("Delete", key=f"del_{doc_id}"):
                    if delete_document(doc_id):
                        st.success("Deleted")
                        time.sleep(0.4)
                        st.rerun()
                    else:
                        st.error("Delete failed")