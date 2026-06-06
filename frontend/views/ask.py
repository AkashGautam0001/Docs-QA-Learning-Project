"""frontend/views/ask.py — Ask Questions page"""
from __future__ import annotations

import uuid

import streamlit as st

from frontend.utils.api_client import list_documents, stream_query


def render():
    st.markdown("""
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:.25rem;">
        <span style="font-size:2rem;">💬</span>
        <span style="font-size:1.6rem;font-weight:700;color:#C4B5FD;">Ask Questions</span>
    </div>
    <p style="color:#6B6B8A;margin-bottom:1rem;">
        Ask anything about your uploaded documents. Answers stream in real-time with source citations.
    </p>
    """, unsafe_allow_html=True)

    # ── Session state ─────────────────────────────────────────
    if "messages"      not in st.session_state: st.session_state.messages      = []
    if "session_id"    not in st.session_state: st.session_state.session_id    = str(uuid.uuid4())[:8]
    if "session_cost"  not in st.session_state: st.session_state.session_cost  = 0.0
    if "session_tokens" not in st.session_state: st.session_state.session_tokens = 0

    # ── Sidebar controls ──────────────────────────────────────
    with st.sidebar:
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        st.markdown("#### 🎛️ Query Settings")

        docs = list_documents()
        ready_docs = [d for d in docs if d.get("status") == "ready"]

        if ready_docs:
            doc_options = {d["filename"]: d["doc_id"] for d in ready_docs}
            selected_filenames = st.multiselect(
                "🔎 Filter documents",
                options=list(doc_options.keys()),
                help="Leave empty to search all documents",
            )
            selected_doc_ids = [doc_options[f] for f in selected_filenames] or None
        else:
            st.info("📭 No ready documents. Upload a PDF first.")
            selected_doc_ids = None

        st.markdown("<hr style='border-color:rgba(124,58,237,0.2);'>", unsafe_allow_html=True)
        st.markdown("#### 📈 Session Stats")
        st.metric("💰 Session Cost",  f"${st.session_state.session_cost:.5f}")
        st.metric("🔤 Tokens Used",   f"{st.session_state.session_tokens:,}")
        st.markdown(
            f"<small style='color:#3D3D5C;'>ID: <code>{st.session_state.session_id}</code></small>",
            unsafe_allow_html=True,
        )
        st.markdown("")
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.messages       = []
            st.session_state.session_cost   = 0.0
            st.session_state.session_tokens = 0
            st.rerun()

    # ── Guard ─────────────────────────────────────────────────
    if not ready_docs:
        st.warning("📄 Upload at least one document before asking questions.")
        return

    # ── Chat history ──────────────────────────────────────────
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("citations"):
                _render_citations(msg["citations"])
            if msg.get("cost"):
                _render_cost_badge(msg["cost"])

    # ── Chat input ────────────────────────────────────────────
    question = st.chat_input("Ask something about your documents…")
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            answer_ph   = st.empty()
            citations_ph = st.empty()
            cost_ph     = st.empty()

            full_answer = ""
            citations: list[dict] = []
            cost_data:  dict | None = None
            cached = False

            with st.spinner("🔍 Searching…"):
                for event in stream_query(
                    question=question,
                    doc_ids=selected_doc_ids,
                    session_id=st.session_state.session_id,
                ):
                    etype = event.get("type")
                    data  = event.get("data", {})

                    if etype == "citation":
                        citations.append(data)
                        with citations_ph.container():
                            _render_citations(citations)

                    elif etype == "delta":
                        full_answer += data.get("content", "")
                        answer_ph.markdown(full_answer + "▌")

                    elif etype == "metadata":
                        cached = data.get("cached", False)

                    elif etype == "cost":
                        cost_data = data
                        if not cached:
                            st.session_state.session_cost   += data.get("cost_usd", 0.0)
                            st.session_state.session_tokens += data.get("total_tokens", 0)
                        with cost_ph.container():
                            _render_cost_badge(data)

                    elif etype == "error":
                        st.error(data.get("message", "Unknown error"))
                        return

                    elif etype == "done":
                        answer_ph.markdown(full_answer)

        st.session_state.messages.append({
            "role":      "assistant",
            "content":   full_answer,
            "citations": citations,
            "cost":      cost_data,
        })


def _render_citations(citations: list[dict]):
    if not citations:
        return
    with st.expander(f"📚 {len(citations)} source(s)", expanded=True):
        for i, cit in enumerate(citations):
            sim     = cit.get("similarity", 0.0)
            page    = cit.get("page", 0)
            fname   = cit.get("filename", "unknown")
            excerpt = cit.get("excerpt", "")
            bar     = int(sim * 10)

            st.markdown(
                f"<div style='border-left:3px solid #7C3AED;padding:8px 12px;"
                f"margin-bottom:10px;border-radius:0 8px 8px 0;"
                f"background:rgba(124,58,237,0.07);'>"
                f"<strong>[{i+1}] {fname}</strong> &nbsp;·&nbsp; Page {page} "
                f"&nbsp;·&nbsp; <code>{sim:.3f}</code> similarity<br>"
                + (f"<span style='font-size:0.82em;color:#A89EC9;'>{excerpt}…</span>" if excerpt else "")
                + "</div>",
                unsafe_allow_html=True,
            )


def _render_cost_badge(cost_data: dict):
    cached = cost_data.get("cached", False)
    tokens = cost_data.get("total_tokens", 0)
    cost   = cost_data.get("cost_usd", 0.0)

    if cached:
        badge = "⚡ <strong>Cache hit</strong> · $0.00 · 0 tokens"
        color = "#10B981"
    else:
        badge = f"💰 ${cost:.6f} · {tokens:,} tokens · {cost_data.get('model','')}"
        color = "#6B6B8A"

    st.markdown(
        f"<span style='font-size:0.75em;color:{color};'>{badge}</span>",
        unsafe_allow_html=True,
    )
