import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

st.set_page_config(
    page_title="DocMind",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "page" not in st.session_state:
    st.session_state.page = "upload"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;500;600;700;800&family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;1,9..40,300&display=swap');

/* ── Reset & Base ─────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; }

html, body, [data-testid="stApp"], [data-testid="stAppViewContainer"] {
    background-color: #09090b !important;
    color: #e4e4e7 !important;
    font-family: 'DM Sans', sans-serif !important;
}

/* ── Sidebar ──────────────────────────────────── */
[data-testid="stSidebar"] {
    background: #0f0f11 !important;
    border-right: 1px solid #27272a !important;
}
[data-testid="stSidebar"] > div:first-child {
    padding-top: 1.5rem;
}
[data-testid="stSidebarCollapseButton"] { display: none !important; }

/* ── Typography ───────────────────────────────── */
h1,h2,h3,h4 {
    font-family: 'Inter', sans-serif !important;
    letter-spacing: -0.02em;
}

/* ── Buttons ──────────────────────────────────── */
.stButton > button {
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 500 !important;
    border-radius: 8px !important;
    border: 1px solid #3f3f46 !important;
    background: #18181b !important;
    color: #a1a1aa !important;
    transition: all 0.15s ease !important;
    letter-spacing: 0.01em;
}
.stButton > button:hover {
    border-color: #eab308 !important;
    color: #eab308 !important;
    background: rgba(234,179,8,0.06) !important;
}
.stButton > button[kind="primary"] {
    background: #eab308 !important;
    border-color: #eab308 !important;
    color: #09090b !important;
    font-weight: 700 !important;
}
.stButton > button[kind="primary"]:hover {
    background: #ca8a04 !important;
    border-color: #ca8a04 !important;
    color: #09090b !important;
}

/* ── Inputs ───────────────────────────────────── */
.stTextInput > div > div > input,
.stTextArea textarea,
.stMultiSelect > div > div {
    background: #18181b !important;
    border: 1px solid #3f3f46 !important;
    border-radius: 8px !important;
    color: #e4e4e7 !important;
    font-family: 'DM Sans', sans-serif !important;
}
.stTextInput > div > div > input:focus,
.stTextArea textarea:focus {
    border-color: #eab308 !important;
    box-shadow: 0 0 0 2px rgba(234,179,8,0.15) !important;
}

/* ── Chat input ───────────────────────────────── */
/* Strip all Streamlit wrapper styles */
[data-testid="stChatInput"],
[data-testid="stChatInput"]:focus-within,
[data-testid="stChatInput"] > div,
[data-testid="stChatInput"] > div:focus-within {
    border: none !important;
    box-shadow: none !important;
    outline: none !important;
    background: transparent !important;
    border-radius: 0 !important;
}

/* Flat, sharp textarea */
[data-testid="stChatInput"] textarea {
    background: #111113 !important;
    border: none !important;
    border-top: 1px solid #27272a !important;
    border-bottom: 1px solid #27272a !important;
    color: #e4e4e7 !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    outline: none !important;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 0.9rem !important;
    padding: 14px 16px !important;
    transition: border-color 0.15s ease !important;
    caret-color: #eab308 !important;
}
[data-testid="stChatInput"] textarea:focus,
[data-testid="stChatInput"] textarea:focus-visible {
    border-top-color: #eab308 !important;
    border-bottom-color: #eab308 !important;
    box-shadow: none !important;
    outline: none !important;
}
[data-testid="stChatInput"] textarea::placeholder {
    color: #3f3f46 !important;
}

/* Kill any focus outline on any child */
[data-testid="stChatInput"] *:focus,
[data-testid="stChatInput"] *:focus-visible {
    outline: none !important;
    box-shadow: none !important;
}

/* Submit button — sharp square, yellow */
[data-testid="stChatInputSubmitButton"] {
    background: #eab308 !important;
    border-radius: 0 !important;
    border: none !important;
    box-shadow: none !important;
    transition: background 0.15s ease !important;
}
[data-testid="stChatInputSubmitButton"]:hover {
    background: #ca8a04 !important;
}

/* ── Chat messages ────────────────────────────── */
[data-testid="stChatMessage"] {
    background: #18181b !important;
    border: 1px solid #27272a !important;
    border-radius: 12px !important;
    padding: 1rem !important;
}

/* ── Metrics ──────────────────────────────────── */
[data-testid="stMetric"] {
    background: #18181b !important;
    border: 1px solid #27272a !important;
    border-radius: 10px !important;
    padding: 12px 16px !important;
}
[data-testid="stMetricLabel"] {
    font-family: 'DM Sans', sans-serif !important;
    color: #71717a !important;
    font-size: 0.78rem !important;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
[data-testid="stMetricValue"] {
    font-family: 'Inter', sans-serif !important;
    color: #e4e4e7 !important;
    font-size: 1.4rem !important;
}

/* ── Expanders ────────────────────────────────── */
[data-testid="stExpander"] {
    background: #18181b !important;
    border: 1px solid #27272a !important;
    border-radius: 10px !important;
}
[data-testid="stExpander"] summary {
    color: #a1a1aa !important;
    font-family: 'DM Sans', sans-serif !important;
}

/* ── Progress bar ─────────────────────────────── */
[data-testid="stProgressBar"] > div > div {
    background: #eab308 !important;
    border-radius: 99px !important;
}
[data-testid="stProgressBar"] > div {
    background: #27272a !important;
    border-radius: 99px !important;
}

/* ── File uploader ────────────────────────────── */
[data-testid="stFileUploader"] {
    border: 1.5px dashed #3f3f46 !important;
    border-radius: 12px !important;
    background: #18181b !important;
    transition: border-color 0.2s;
}
[data-testid="stFileUploader"]:hover {
    border-color: #eab308 !important;
}

/* ── Alerts / Callouts ────────────────────────── */
.stSuccess {
    background: rgba(16,185,129,0.08) !important;
    border: 1px solid rgba(16,185,129,0.25) !important;
    border-radius: 8px !important;
    color: #34d399 !important;
}
.stWarning {
    background: rgba(234,179,8,0.08) !important;
    border: 1px solid rgba(234,179,8,0.25) !important;
    border-radius: 8px !important;
    color: #fbbf24 !important;
}
.stError {
    background: rgba(239,68,68,0.08) !important;
    border: 1px solid rgba(239,68,68,0.25) !important;
    border-radius: 8px !important;
    color: #f87171 !important;
}
.stInfo {
    background: rgba(59,130,246,0.08) !important;
    border: 1px solid rgba(59,130,246,0.2) !important;
    border-radius: 8px !important;
    color: #93c5fd !important;
}

/* ── Divider ──────────────────────────────────── */
hr { border-color: #27272a !important; }

/* ── Scrollbar ────────────────────────────────── */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: #09090b; }
::-webkit-scrollbar-thumb { background: #3f3f46; border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: #eab308; }

/* ── Multiselect tags ─────────────────────────── */
[data-testid="stMultiSelect"] span[data-baseweb="tag"] {
    background: rgba(234,179,8,0.15) !important;
    border: 1px solid rgba(234,179,8,0.3) !important;
    color: #eab308 !important;
    border-radius: 6px !important;
}

/* ── DataFrames ───────────────────────────────── */
[data-testid="stDataFrame"] {
    border: 1px solid #27272a !important;
    border-radius: 10px !important;
    overflow: hidden;
}

/* ── Spinner ──────────────────────────────────── */
[data-testid="stSpinner"] {
    color: #eab308 !important;
}

/* ── Main content padding ─────────────────────── */
[data-testid="stMain"] > div {
    padding-top: 2rem;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar Navigation ────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="padding: 0 0.5rem 1.5rem;">
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:0.25rem;">
            <div style="width:32px;height:32px;background:#eab308;border-radius:8px;
                        display:flex;align-items:center;justify-content:center;
                        font-size:1rem;font-weight:900;color:#09090b;font-family:'Inter',sans-serif;">D</div>
            <span style="font-family:'Inter',sans-serif;font-size:1.25rem;font-weight:800;
                         color:#fafafa;letter-spacing:-0.02em;">DocMind</span>
        </div>
        <p style="font-size:0.72rem;color:#52525b;margin:0;font-family:'DM Sans',sans-serif;
                  letter-spacing:0.04em;text-transform:uppercase;">RAG · ChromaDB · RAGAS</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:1px;background:#27272a;margin-bottom:1rem;'></div>", unsafe_allow_html=True)

    # (icon_emoji, icon_bg_color, label, sublabel)
    nav_items = [
        ("upload",   "📤", "#2563eb", "Upload",   "Ingest documents"),
        ("ask",      "💬", "#7c3aed", "Ask",       "Chat with your docs"),
        ("evaluate", "📊", "#059669", "Evaluate",  "RAGAS benchmarks"),
        ("admin",    "⚙️", "#dc2626", "Admin",     "System health"),
    ]

    for key, icon, icon_bg, label, sublabel in nav_items:
        active  = st.session_state.page == key
        row_bg  = "rgba(234,179,8,0.10)" if active else "transparent"
        border  = "rgba(234,179,8,0.35)" if active else "rgba(255,255,255,0.04)"
        lcolor  = "#e4e4e7"              if active else "#71717a"

        st.markdown(f"""
        <div style="background:{row_bg};border:1px solid {border};border-radius:10px;
                    padding:8px 12px 8px 8px;margin-bottom:5px;
                    cursor:pointer;transition:all .15s ease;">
            <div style="display:flex;align-items:center;gap:10px;">
                <div style="width:36px;height:36px;background:{icon_bg};border-radius:9px;
                            display:flex;align-items:center;justify-content:center;
                            font-size:1.05rem;flex-shrink:0;">{icon}</div>
                <div>
                    <div style="font-family:'Inter',sans-serif;font-weight:600;
                                font-size:0.88rem;color:{lcolor};line-height:1.2;">{label}</div>
                    <div style="font-size:0.7rem;color:#3f3f46;margin-top:1px;">{sublabel}</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button(label, key=f"nav_{key}", use_container_width=True,
                     type="primary" if active else "secondary"):
            st.session_state.page = key
            st.rerun()

    st.markdown("""
    <style>
    /* Overlay the invisible button on top of the HTML card above it */
    [data-testid="stSidebar"] .stButton > button {
        position:       absolute;
        opacity:        0;
        height:         0;
        padding:        0;
        margin:         -52px 0 0 0;
        width:          100%;
        pointer-events: all;
        cursor:         pointer;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown("<div style='flex:1'></div>", unsafe_allow_html=True)
    st.markdown("""
    <div style="padding: 1rem 0.5rem 0;border-top:1px solid #27272a;margin-top:1rem;">
        <p style="font-size:0.68rem;color:#3f3f46;text-align:center;font-family:'DM Sans',sans-serif;">
            DocMind v0.1 · FastAPI + OpenAI
        </p>
    </div>
    """, unsafe_allow_html=True)

# ── Page routing ──────────────────────────────────────────────────
_page = st.session_state.page

if _page == "upload":
    from frontend.views.upload import render
elif _page == "ask":
    from frontend.views.ask import render
elif _page == "evaluate":
    from frontend.views.evaluation import render
elif _page == "admin":
    from frontend.views.admin import render

render()