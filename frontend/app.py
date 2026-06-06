"""
frontend/app.py
─────────────────────────────────────────────────────────────────
Document Q&A — Streamlit Frontend  (dark-purple theme)

Run:
  streamlit run frontend/app.py
"""

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

st.set_page_config(
    page_title="DocMind · Q&A",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Base ── */
html, body, [data-testid="stAppViewContainer"] {
    background: #0D0D1A;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #12122A 0%, #1A1030 60%, #0D0D1A 100%);
    border-right: 1px solid rgba(124,58,237,0.25);
}
[data-testid="stSidebar"] .block-container { padding-top: 1.5rem; }

/* ── Radio nav pills ── */
div[data-testid="stRadio"] label {
    display:       flex;
    align-items:   center;
    gap:           10px;
    padding:       10px 16px;
    border-radius: 12px;
    margin-bottom: 4px;
    font-size:     0.95rem;
    font-weight:   500;
    cursor:        pointer;
    transition:    background 150ms ease, color 150ms ease;
    color:         #A89EC9;
}
div[data-testid="stRadio"] label:hover {
    background: rgba(124,58,237,0.15);
    color:      #E2E8F0;
}
div[data-testid="stRadio"] [aria-checked="true"] + div label,
div[data-testid="stRadio"] label:has(input:checked) {
    background: rgba(124,58,237,0.30);
    color:      #C4B5FD;
    font-weight: 600;
}

/* ── Buttons ── */
div.stButton > button {
    border-radius: 10px;
    border:        1px solid rgba(124,58,237,0.4);
    background:    rgba(124,58,237,0.12);
    color:         #C4B5FD;
    font-weight:   600;
    transition:    all 150ms ease;
}
div.stButton > button:hover {
    background:    rgba(124,58,237,0.30);
    border-color:  #7C3AED;
    transform:     translateY(-1px);
    box-shadow:    0 4px 20px rgba(124,58,237,0.3);
}
div.stButton > button[kind="primary"] {
    background:  linear-gradient(135deg,#7C3AED,#5B21B6);
    border:      none;
    color:       #fff;
}
div.stButton > button[kind="primary"]:hover {
    background:  linear-gradient(135deg,#8B5CF6,#6D28D9);
    box-shadow:  0 4px 24px rgba(124,58,237,0.5);
}

/* ── Metrics ── */
[data-testid="stMetric"] {
    background:    rgba(124,58,237,0.08);
    border:        1px solid rgba(124,58,237,0.2);
    border-radius: 12px;
    padding:       12px 16px;
}
[data-testid="stMetricValue"] { color: #C4B5FD; font-weight: 700; }
[data-testid="stMetricLabel"] { color: #A89EC9; font-size: 0.8rem; }

/* ── Expander ── */
details {
    border:        1px solid rgba(124,58,237,0.25) !important;
    border-radius: 12px !important;
    background:    rgba(124,58,237,0.05) !important;
}

/* ── Alerts ── */
[data-testid="stAlert"] { border-radius: 10px; }

/* ── Chat messages ── */
[data-testid="stChatMessage"] {
    border-radius: 14px;
    border:        1px solid rgba(124,58,237,0.15);
    background:    rgba(26,26,46,0.7);
}

/* ── File uploader ── */
[data-testid="stFileUploader"] {
    border:        2px dashed rgba(124,58,237,0.4) !important;
    border-radius: 14px !important;
    background:    rgba(124,58,237,0.05) !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar       { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #12122A; }
::-webkit-scrollbar-thumb { background: #5B21B6; border-radius: 3px; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────
with st.sidebar:
    # Branding
    st.markdown("""
    <div style="text-align:center;padding:0 0 1rem;">
        <div style="font-size:2.4rem;margin-bottom:4px;">🧠</div>
        <div style="font-size:1.2rem;font-weight:700;color:#C4B5FD;letter-spacing:.5px;">DocMind</div>
        <div style="font-size:0.72rem;color:#6B6B8A;margin-top:2px;">RAG · ChromaDB · GPT-4o</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:1px;background:rgba(124,58,237,0.25);margin-bottom:1rem;'></div>",
                unsafe_allow_html=True)

    page = st.radio(
        "nav",
        options=[
            "📄  Upload",
            "💬  Ask",
            "📊  Evaluate",
            "⚙️  Admin",
        ],
        label_visibility="collapsed",
    )

    st.markdown("<div style='flex:1'></div>", unsafe_allow_html=True)
    st.markdown("""
    <div style="position:absolute;bottom:1.5rem;left:1rem;right:1rem;text-align:center;">
        <div style="font-size:0.7rem;color:#3D3D5C;line-height:1.6;">
            FastAPI · ChromaDB · Redis<br>OpenAI · RAGAS · Streamlit
        </div>
    </div>
    """, unsafe_allow_html=True)

# ── Route ─────────────────────────────────────────────────────────
if page == "📄  Upload":
    from frontend.views.upload import render
    render()
elif page == "💬  Ask":
    from frontend.views.ask import render
    render()
elif page == "📊  Evaluate":
    from frontend.views.evaluation import render
    render()
elif page == "⚙️  Admin":
    from frontend.views.admin import render
    render()
