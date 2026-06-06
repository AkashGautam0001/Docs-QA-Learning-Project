"""frontend/views/evaluation.py — RAGAS Evaluation page"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from frontend.utils.api_client import APIError, get_eval_results, run_evaluation

_EVAL_FILE = Path(__file__).parent.parent.parent / "tests" / "eval" / "questions.json"

_METRICS = [
    ("faithfulness",      "🛡️ Faithfulness",      "Hallucination resistance"),
    ("answer_relevancy",  "🎯 Answer Relevancy",  "On-topic responses"),
    ("context_precision", "🔬 Context Precision", "Retrieval signal/noise"),
    ("context_recall",    "📡 Context Recall",    "Retrieval coverage"),
]


def render():
    st.markdown("""
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:.25rem;">
        <span style="font-size:2rem;">📊</span>
        <span style="font-size:1.6rem;font-weight:700;color:#C4B5FD;">RAGAS Evaluation</span>
    </div>
    <p style="color:#6B6B8A;margin-bottom:1.5rem;">
        Benchmark your RAG pipeline quality across faithfulness, relevancy, precision, and recall.
    </p>
    """, unsafe_allow_html=True)

    # ── Metric explainers ─────────────────────────────────────
    with st.expander("ℹ️ What do these metrics mean?", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**🛡️ Faithfulness** — Does every claim appear in the retrieved context? Detects hallucination.")
            st.markdown("**🎯 Answer Relevancy** — Is the answer on-topic and concise? Detects verbose/off-topic answers.")
        with c2:
            st.markdown("**🔬 Context Precision** — What fraction of retrieved chunks were useful? Detects noisy retrieval.")
            st.markdown("**📡 Context Recall** — Did context cover everything needed? Detects missing information.")

    st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Load questions ────────────────────────────────────────
    questions = []
    if _EVAL_FILE.exists():
        with open(_EVAL_FILE) as f:
            questions = json.load(f)
        st.success(f"✅ Loaded **{len(questions)}** questions from `tests/eval/questions.json`")
    else:
        st.warning("⚠️ No built-in question file found. Paste custom questions below.")

    with st.expander("✏️ Use custom questions (JSON)", expanded=not _EVAL_FILE.exists()):
        custom_json = st.text_area(
            "Paste a JSON array of `{question, ground_truth}` objects",
            height=180,
            placeholder='[{"question": "What is...", "ground_truth": "It is..."}]',
        )
        if custom_json.strip():
            try:
                questions = json.loads(custom_json)
                st.success(f"✅ Loaded {len(questions)} custom questions")
            except json.JSONDecodeError as e:
                st.error(f"❌ Invalid JSON: {e}")
                questions = []

    if not questions:
        st.info("📝 Add questions above to run evaluation.")
        return

    st.markdown(f"<p style='color:#A89EC9;'>🔢 <strong>{len(questions)}</strong> questions ready</p>",
                unsafe_allow_html=True)

    # ── Run / Load buttons ────────────────────────────────────
    c1, c2, _ = st.columns([2, 1, 1])
    with c1:
        run_btn = st.button(
            "▶️ Run RAGAS Evaluation",
            type="primary",
            use_container_width=True,
            disabled=(len(questions) == 0),
        )
    with c2:
        prev_btn = st.button("📂 Load Previous", use_container_width=True)

    report = None

    if run_btn:
        with st.spinner(f"⏳ Running {len(questions)} questions through pipeline + RAGAS judge… (2–5 min)"):
            try:
                report = run_evaluation(questions)
                st.success("✅ Evaluation complete.")
            except APIError as e:
                st.error(f"❌ Evaluation failed: {e.detail}")
                return

    if prev_btn:
        report = get_eval_results()
        if not report:
            st.warning("📭 No previous results. Run an evaluation first.")

    if report:
        _render_report(report)


def _render_report(report: dict):
    st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)

    run_id = report.get("run_id", "?")
    ts     = report.get("timestamp", "")[:19].replace("T", " ")
    st.markdown(
        f"<h3 style='color:#C4B5FD;margin:0 0 1rem;'>📋 Results — Run <code>{run_id}</code> · {ts}</h3>",
        unsafe_allow_html=True,
    )

    metrics = report.get("metrics", {})
    cols    = st.columns(4)
    for col, (key, label, desc) in zip(cols, _METRICS):
        val = metrics.get(key, 0.0)
        col.metric(label, f"{val:.4f}", help=desc)

    st.markdown("#### 📈 Score Breakdown")
    for key, label, _ in _METRICS:
        val   = metrics.get(key, 0.0)
        color = "#10B981" if val >= 0.8 else "#F59E0B" if val >= 0.5 else "#EF4444"
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:6px;'>"
            f"<span style='width:180px;color:#A89EC9;font-size:.9rem;'>{label}</span>"
            f"<span style='color:{color};font-weight:700;width:50px;'>{val:.4f}</span>"
            f"</div>",
            unsafe_allow_html=True,
        )
        st.progress(min(val, 1.0))

    per_q = report.get("per_question", [])
    if per_q:
        st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)
        st.markdown(f"#### 🔍 Per-Question Breakdown ({len(per_q)} questions)")
        import pandas as pd
        df = pd.DataFrame(per_q)
        display_cols = [c for c in ["question", "faithfulness", "answer_relevancy",
                                     "context_precision", "context_recall"] if c in df.columns]
        if display_cols:
            styled = df[display_cols].style.background_gradient(
                subset=[c for c in display_cols if c != "question"],
                cmap="RdYlGn", vmin=0, vmax=1,
            )
            st.dataframe(styled, use_container_width=True)
            csv = df[display_cols].to_csv(index=False)
            st.download_button(
                "⬇️ Download CSV",
                data=csv,
                file_name=f"eval_{run_id}.csv",
                mime="text/csv",
            )
