"""frontend/views/evaluation.py — RAGAS Evaluation page"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from frontend.utils.api_client import APIError, get_eval_results, run_evaluation

_EVAL_FILE = Path(__file__).parent.parent.parent / "tests" / "eval" / "questions.json"

_METRICS = [
    ("faithfulness",      "Faithfulness",      "Hallucination resistance"),
    ("answer_relevancy",  "Answer Relevancy",  "On-topic responses"),
    ("context_precision", "Context Precision", "Retrieval signal/noise"),
    ("context_recall",    "Context Recall",    "Retrieval coverage"),
]

_METRIC_ICONS = {
    "faithfulness":      "▣",
    "answer_relevancy":  "◎",
    "context_precision": "◫",
    "context_recall":    "◩",
}


def render():
    st.markdown("""
    <div style="margin-bottom:2rem;">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:0.5rem;">
            <div style="width:40px;height:40px;background:rgba(234,179,8,0.12);border:1px solid rgba(234,179,8,0.25);
                        border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:1.2rem;">◎</div>
            <div>
                <h1 style="font-family:'Inter',sans-serif;font-size:1.6rem;font-weight:800;
                           color:#fafafa;margin:0;letter-spacing:-0.03em;">RAGAS Evaluation</h1>
                <p style="color:#52525b;margin:0;font-size:0.82rem;font-family:'Inter',sans-serif;">
                    Benchmark faithfulness, relevancy, precision, and recall
                </p>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Metric explainers ─────────────────────────────────────
    with st.expander("What do these metrics mean?"):
        cols = st.columns(2)
        items = [
            ("▣", "Faithfulness",      "Does every claim appear in the retrieved context? Detects hallucination."),
            ("◎", "Answer Relevancy",  "Is the answer on-topic and concise? Detects verbose/off-topic answers."),
            ("◫", "Context Precision", "What fraction of retrieved chunks were useful? Detects noisy retrieval."),
            ("◩", "Context Recall",    "Did context cover everything needed? Detects missing information."),
        ]
        for i, (icon, name, desc) in enumerate(items):
            with cols[i % 2]:
                st.markdown(
                    f"<div style='padding:10px 0;'>"
                    f"<span style='color:#eab308;font-size:1rem;'>{icon}</span>&nbsp;"
                    f"<strong style='font-family:\"Inter\",sans-serif;color:#e4e4e7;'>{name}</strong>"
                    f"<p style='color:#71717a;font-size:0.83rem;margin:4px 0 0;'>{desc}</p>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    st.markdown("<hr style='border-color:#27272a;margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Load questions ────────────────────────────────────────
    questions = []
    if _EVAL_FILE.exists():
        with open(_EVAL_FILE) as f:
            questions = json.load(f)
        st.success(f"Loaded **{len(questions)}** questions from `tests/eval/questions.json`")
    else:
        st.warning("No built-in question file found. Paste custom questions below.")

    with st.expander("Use custom questions (JSON)", expanded=not _EVAL_FILE.exists()):
        custom_json = st.text_area(
            "Paste a JSON array of {question, ground_truth} objects",
            height=180,
            placeholder='[{"question": "What is...", "ground_truth": "It is..."}]',
            label_visibility="collapsed",
        )
        if custom_json.strip():
            try:
                questions = json.loads(custom_json)
                st.success(f"Loaded {len(questions)} custom questions")
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {e}")
                questions = []

    if not questions:
        st.markdown("""
        <div style="background:#18181b;border:1px dashed #3f3f46;border-radius:12px;
                    padding:2.5rem;text-align:center;margin-top:1rem;">
            <div style="font-family:'Inter',sans-serif;color:#52525b;">
                Add questions above to run an evaluation.
            </div>
        </div>
        """, unsafe_allow_html=True)
        return

    st.markdown(
        f"<p style='color:#71717a;font-size:0.83rem;'>"
        f"<span style='color:#eab308;font-weight:600;'>{len(questions)}</span> questions ready</p>",
        unsafe_allow_html=True,
    )

    # ── Run / Load buttons ────────────────────────────────────
    c1, c2, _ = st.columns([2, 1, 1])
    with c1:
        run_btn = st.button(
            "Run RAGAS Evaluation",
            type="primary",
            use_container_width=True,
            disabled=(len(questions) == 0),
        )
    with c2:
        prev_btn = st.button("Load Previous", use_container_width=True)

    report = None

    if run_btn:
        with st.spinner(f"Running {len(questions)} questions through pipeline + RAGAS judge… (2–5 min)"):
            try:
                report = run_evaluation(questions)
                st.success("Evaluation complete.")
            except APIError as e:
                st.error(f"Evaluation failed: {e.detail}")
                return

    if prev_btn:
        report = get_eval_results()
        if not report:
            st.warning("No previous results. Run an evaluation first.")

    if report:
        _render_report(report)


def _render_report(report: dict):
    st.markdown("<hr style='border-color:#27272a;margin:1.5rem 0;'>", unsafe_allow_html=True)

    run_id = report.get("run_id", "?")
    ts     = report.get("timestamp", "")[:19].replace("T", " ")

    st.markdown(
        f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:1.5rem;'>"
        f"<span style='font-family:\"Inter\",sans-serif;font-size:1.1rem;font-weight:700;color:#fafafa;'>"
        f"Results</span>"
        f"<code style='background:#27272a;padding:3px 8px;border-radius:5px;font-size:0.78rem;color:#eab308;'>"
        f"Run {run_id}</code>"
        f"<span style='color:#3f3f46;font-size:0.8rem;'>{ts}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    metrics = report.get("metrics", {})
    cols = st.columns(4)
    for col, (key, label, desc) in zip(cols, _METRICS):
        val   = metrics.get(key, 0.0)
        color = "#22c55e" if val >= 0.8 else "#eab308" if val >= 0.5 else "#ef4444"
        icon  = _METRIC_ICONS.get(key, "◎")
        col.markdown(
            f"""<div style="background:#18181b;border:1px solid #27272a;border-radius:10px;
                padding:16px;text-align:center;">
                <div style="font-size:1.3rem;margin-bottom:6px;color:{color};">{icon}</div>
                <div style="font-family:'Inter',sans-serif;font-size:1.5rem;font-weight:700;
                            color:{color};">{val:.3f}</div>
                <div style="font-size:0.72rem;color:#52525b;font-family:'Inter',sans-serif;
                            margin-top:4px;text-transform:uppercase;letter-spacing:0.05em;">{label}</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:1.5rem;'></div>", unsafe_allow_html=True)
    st.markdown("""
    <p style="font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;
              color:#71717a;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.75rem;">
        Score Breakdown
    </p>
    """, unsafe_allow_html=True)

    for key, label, _ in _METRICS:
        val   = metrics.get(key, 0.0)
        color = "#22c55e" if val >= 0.8 else "#eab308" if val >= 0.5 else "#ef4444"
        icon  = _METRIC_ICONS.get(key, "◎")
        st.markdown(
            f"""<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
                <span style="color:#52525b;font-size:0.9rem;">{icon}</span>
                <span style="width:160px;color:#a1a1aa;font-size:0.85rem;
                             font-family:'Inter',sans-serif;">{label}</span>
                <span style="color:{color};font-weight:700;font-family:'Inter',sans-serif;
                             width:52px;font-size:0.9rem;">{val:.4f}</span>
            </div>""",
            unsafe_allow_html=True,
        )
        st.progress(min(val, 1.0))

    per_q = report.get("per_question", [])
    if per_q:
        st.markdown("<hr style='border-color:#27272a;margin:1.5rem 0;'>", unsafe_allow_html=True)
        st.markdown(
            f"<p style='font-family:\"Inter\",sans-serif;font-size:0.78rem;font-weight:600;"
            f"color:#71717a;text-transform:uppercase;letter-spacing:0.08em;'>"
            f"Per-Question Breakdown ({len(per_q)} questions)</p>",
            unsafe_allow_html=True,
        )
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
                "Download CSV",
                data=csv,
                file_name=f"eval_{run_id}.csv",
                mime="text/csv",
            )