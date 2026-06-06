"""frontend/views/admin.py — Admin Dashboard page"""
from __future__ import annotations

import streamlit as st

from frontend.utils.api_client import clear_cache, get_cache_stats, get_stats, health_check


def render():
    st.markdown("""
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:.25rem;">
        <span style="font-size:2rem;">⚙️</span>
        <span style="font-size:1.6rem;font-weight:700;color:#C4B5FD;">Admin Dashboard</span>
    </div>
    <p style="color:#6B6B8A;margin-bottom:1.5rem;">
        System health, statistics, and cache management.
    </p>
    """, unsafe_allow_html=True)

    # ── Health ────────────────────────────────────────────────
    hdr, btn = st.columns([5, 1])
    with hdr:
        st.markdown("<h3 style='color:#C4B5FD;margin:0;'>🩺 System Health</h3>", unsafe_allow_html=True)
    with btn:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()

    health = health_check()
    status = health.get("status", "unknown")

    if status == "ok":
        st.markdown(
            "<div style='background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.3);"
            "border-radius:10px;padding:10px 16px;color:#10B981;font-weight:600;margin-bottom:1rem;'>"
            "✅ All systems operational</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            "<div style='background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.3);"
            "border-radius:10px;padding:10px 16px;color:#F59E0B;font-weight:600;margin-bottom:1rem;'>"
            "⚠️ One or more components degraded</div>",
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🌐 Overall",  "Operational" if status == "ok" else "Degraded")
    c2.metric("🔴 Redis",    "🟢 Up" if health.get("redis")  else "🔴 Down")
    c3.metric("🗄️ ChromaDB", "🟢 Up" if health.get("chroma") else "🔴 Down")
    c4.metric("🤖 OpenAI",   "🟢 Up" if health.get("openai") else "🔴 Down")

    st.markdown(
        f"<small style='color:#3D3D5C;'>Env: <code>{health.get('env','?')}</code> "
        f"· Version: <code>{health.get('version','?')}</code></small>",
        unsafe_allow_html=True,
    )

    st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Statistics ────────────────────────────────────────────
    st.markdown("<h3 style='color:#C4B5FD;margin:0 0 1rem;'>📊 System Statistics</h3>", unsafe_allow_html=True)

    stats = get_stats()
    if stats:
        s1, s2, s3, s4, s5 = st.columns(5)
        s1.metric("📁 Documents",    stats.get("total_documents", 0))
        s2.metric("🧩 Chunks",       f"{stats.get('total_chunks', 0):,}")
        s3.metric("⚡ Cache Entries", stats.get("cache_entries", 0))
        s4.metric("🔍 Total Queries", stats.get("total_queries", 0))
        s5.metric("💰 Total Cost",    f"${stats.get('total_cost_usd', 0):.4f}")
    else:
        st.info("📡 Could not fetch statistics. Is the backend running?")

    st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Cache ─────────────────────────────────────────────────
    st.markdown("<h3 style='color:#C4B5FD;margin:0 0 1rem;'>⚡ Semantic Cache</h3>", unsafe_allow_html=True)

    cache_stats = get_cache_stats()
    if cache_stats:
        cc1, cc2, cc3 = st.columns(3)
        cc1.metric("📦 Cached Entries",      cache_stats.get("entries", 0))
        cc2.metric("🎯 Similarity Threshold", f"{cache_stats.get('threshold', 0):.2f}")
        cc3.metric("⏰ TTL",                  f"{cache_stats.get('ttl_secs', 0) // 3600}h")

    st.markdown("")

    with st.expander("🚨 Danger Zone", expanded=False):
        st.markdown(
            "<p style='color:#F87171;'>Clearing the cache forces all queries to re-hit the LLM "
            "(higher cost, slower responses until warmed up).</p>",
            unsafe_allow_html=True,
        )
        if st.button("🗑️ Clear Semantic Cache", type="secondary"):
            try:
                result = clear_cache()
                st.success(f"✅ Cleared {result.get('deleted_keys', 0)} cache keys.")
            except Exception as e:
                st.error(f"❌ Failed: {e}")

    st.markdown("<hr style='border-color:rgba(124,58,237,0.2);margin:1.5rem 0;'>", unsafe_allow_html=True)
    st.markdown(
        "<small style='color:#3D3D5C;'>DocMind · FastAPI · ChromaDB · Redis · OpenAI · RAGAS</small>",
        unsafe_allow_html=True,
    )
