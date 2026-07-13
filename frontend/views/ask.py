"""frontend/views/ask.py — Ask Questions page"""

from __future__ import annotations

import uuid

import streamlit as st

from frontend.utils.api_client import list_documents, stream_query


def render():
    st.markdown(
        """
    <div style="margin-bottom:2rem;">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:0.5rem;">
            <div style="width:40px;height:40px;background:rgba(234,179,8,0.12);border:1px solid rgba(234,179,8,0.25);
                        border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:1.2rem;">◈</div>
            <div>
                <h1 style="font-family:'Syne',sans-serif;font-size:1.6rem;font-weight:800;
                           color:#fafafa;margin:0;letter-spacing:-0.03em;">Ask Questions</h1>
                <p style="color:#52525b;margin:0;font-size:0.82rem;font-family:'DM Sans',sans-serif;">
                    Stream answers in real-time with source citations
                </p>
            </div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    # ── Session state ─────────────────────────────────────────
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())[:8]
    if "session_cost" not in st.session_state:
        st.session_state.session_cost = 0.0
    if "session_tokens" not in st.session_state:
        st.session_state.session_tokens = 0

    # ── Sidebar controls ──────────────────────────────────────
    with st.sidebar:
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        st.markdown(
            """
        <p style="font-family:'Syne',sans-serif;font-size:0.72rem;font-weight:600;
                  color:#52525b;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.75rem;">
            Query Settings
        </p>
        """,
            unsafe_allow_html=True,
        )

        docs = list_documents()
        ready_docs = [d for d in docs if d.get("status") == "ready"]

        if ready_docs:
            doc_options = {d["filename"]: d["doc_id"] for d in ready_docs}
            selected_filenames = st.multiselect(
                "Filter documents",
                options=list(doc_options.keys()),
                help="Leave empty to search all documents",
            )
            selected_doc_ids = [doc_options[f] for f in selected_filenames] or None
        else:
            st.info("No ready documents. Upload a PDF first.")
            selected_doc_ids = None

        st.markdown(
            "<div style='height:1px;background:#27272a;margin:1rem 0;'></div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            """
        <p style="font-family:'Syne',sans-serif;font-size:0.72rem;font-weight:600;
                  color:#52525b;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.75rem;">
            Session Stats
        </p>
        """,
            unsafe_allow_html=True,
        )

        st.metric("Session Cost", f"${st.session_state.session_cost:.5f}")
        st.metric("Tokens Used", f"{st.session_state.session_tokens:,}")
        st.markdown(
            f"<small style='color:#3f3f46;font-family:monospace;'>ID: {st.session_state.session_id}</small>",
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        if st.button("Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.session_state.session_cost = 0.0
            st.session_state.session_tokens = 0
            st.rerun()

    # ── Guard ─────────────────────────────────────────────────
    if not ready_docs:
        st.markdown(
            """
        <div style="background:#18181b;border:1px solid #3f3f46;border-radius:12px;
                    padding:2.5rem;text-align:center;margin-top:1rem;">
            <div style="font-size:2rem;margin-bottom:0.5rem;">◫</div>
            <div style="font-family:'Syne',sans-serif;color:#52525b;">
                Upload at least one document before asking questions.
            </div>
        </div>
        """,
            unsafe_allow_html=True,
        )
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
            answer_ph = st.empty()
            citations_ph = st.empty()
            cost_ph = st.empty()

            full_answer = ""
            citations: list[dict] = []
            cost_data: dict | None = None
            cached = False

            with st.spinner("Searching…"):
                for event in stream_query(
                    question=question,
                    doc_ids=selected_doc_ids,
                    session_id=st.session_state.session_id,
                ):
                    etype = event.get("type")
                    data = event.get("data", {})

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
                            st.session_state.session_cost += data.get("cost_usd", 0.0)
                            st.session_state.session_tokens += data.get(
                                "total_tokens", 0
                            )
                        with cost_ph.container():
                            _render_cost_badge(data)
                    elif etype == "error":
                        st.error(data.get("message", "Unknown error"))
                        return
                    elif etype == "done":
                        answer_ph.markdown(full_answer)

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": full_answer,
                "citations": citations,
                "cost": cost_data,
            }
        )
        # Rerun so the sidebar metrics (session cost / tokens) refresh with new values.
        # Without this, the sidebar rendered at script-start still shows the pre-query zeros.
        st.rerun()


def _render_citations(citations: list[dict]):
    if not citations:
        return
    with st.expander(f"◩ {len(citations)} source(s)", expanded=False):
        for i, cit in enumerate(citations):
            sim = cit.get("similarity", 0.0)
            page = cit.get("page", 0)
            fname = cit.get("filename", "unknown")
            excerpt = cit.get("excerpt", "")
            bar_w = int(sim * 100)

            st.markdown(
                f"""<div style="border-left:2px solid #eab308;padding:10px 14px;
                margin-bottom:10px;border-radius:0 8px 8px 0;background:#18181b;">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
                        <span style="font-family:'Syne',sans-serif;font-weight:600;
                                     font-size:0.85rem;color:#e4e4e7;">[{i+1}] {fname}</span>
                        <span style="font-size:0.75rem;color:#52525b;">p.{page}</span>
                    </div>
                    <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
                        <div style="flex:1;height:3px;background:#27272a;border-radius:99px;">
                            <div style="width:{bar_w}%;height:100%;background:#eab308;border-radius:99px;"></div>
                        </div>
                        <span style="font-size:0.72rem;color:#eab308;font-family:monospace;">{sim:.3f}</span>
                    </div>
                    {"<span style='font-size:0.8rem;color:#71717a;'>" + excerpt + "…</span>" if excerpt else ""}
                </div>""",
                unsafe_allow_html=True,
            )


def _render_cost_badge(cost_data: dict):
    cached = cost_data.get("cached", False)
    tokens = cost_data.get("total_tokens", 0)
    cost = cost_data.get("cost_usd", 0.0)

    if cached:
        badge = "⚡ Cache hit · $0.00 · 0 tokens"
        color = "#22c55e"
    else:
        badge = f"◎ ${cost:.6f} · {tokens:,} tokens · {cost_data.get('model','')}"
        color = "#52525b"

    st.markdown(
        f"<span style='font-size:0.74rem;color:{color};font-family:\"DM Sans\",sans-serif;'>{badge}</span>",
        unsafe_allow_html=True,
    )
