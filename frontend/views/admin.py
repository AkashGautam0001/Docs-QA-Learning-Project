"""frontend/views/admin.py — Admin Dashboard page"""
from __future__ import annotations

import streamlit as st

from frontend.utils.api_client import clear_cache, get_cache_stats, get_stats, health_check


def render():
    st.markdown("""
    <div style="margin-bottom:2rem;">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:0.5rem;">
            <div style="width:40px;height:40px;background:rgba(234,179,8,0.12);border:1px solid rgba(234,179,8,0.25);
                        border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:1.2rem;">⊙</div>
            <div>
                <h1 style="font-family:'Inter',sans-serif;font-size:1.6rem;font-weight:800;
                           color:#fafafa;margin:0;letter-spacing:-0.03em;">Admin Dashboard</h1>
                <p style="color:#52525b;margin:0;font-size:0.82rem;font-family:'Inter',sans-serif;">
                    System health, statistics, and cache management
                </p>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Health ────────────────────────────────────────────────
    hdr, btn = st.columns([5, 1])
    with hdr:
        st.markdown("""
        <p style="font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;
                  color:#71717a;text-transform:uppercase;letter-spacing:0.08em;margin:0;">
            System Health
        </p>
        """, unsafe_allow_html=True)
    with btn:
        if st.button("Refresh", use_container_width=True):
            st.rerun()

    health = health_check()
    status = health.get("status", "unknown")

    if status == "ok":
        st.markdown(
            """<div style="background:rgba(34,197,94,0.08);border:1px solid rgba(34,197,94,0.2);
            border-radius:10px;padding:12px 16px;display:flex;align-items:center;gap:10px;margin-bottom:1rem;">
                <span style="color:#22c55e;font-size:0.9rem;">●</span>
                <span style="font-family:'Inter',sans-serif;font-weight:600;color:#22c55e;font-size:0.9rem;">
                    All systems operational
                </span>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """<div style="background:rgba(234,179,8,0.08);border:1px solid rgba(234,179,8,0.2);
            border-radius:10px;padding:12px 16px;display:flex;align-items:center;gap:10px;margin-bottom:1rem;">
                <span style="color:#eab308;font-size:0.9rem;">●</span>
                <span style="font-family:'Inter',sans-serif;font-weight:600;color:#eab308;font-size:0.9rem;">
                    One or more components degraded
                </span>
            </div>""",
            unsafe_allow_html=True,
        )

    def _svc_pill(up: bool, name: str):
        color  = "#22c55e" if up else "#ef4444"
        label  = "Up" if up else "Down"
        return (
            f"<div style='background:#18181b;border:1px solid #27272a;border-radius:10px;"
            f"padding:14px 16px;text-align:center;'>"
            f"<div style='font-size:0.72rem;color:#52525b;text-transform:uppercase;"
            f"letter-spacing:0.06em;font-family:\"Inter\",sans-serif;margin-bottom:6px;'>{name}</div>"
            f"<div style='color:{color};font-family:\"Inter\",sans-serif;font-weight:700;font-size:0.9rem;'>"
            f"● {label}</div></div>"
        )

    overall_up = status == "ok"
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(_svc_pill(overall_up,               "Overall"),  unsafe_allow_html=True)
    c2.markdown(_svc_pill(bool(health.get("redis")), "Redis"),   unsafe_allow_html=True)
    c3.markdown(_svc_pill(bool(health.get("chroma")),"ChromaDB"),unsafe_allow_html=True)
    c4.markdown(_svc_pill(bool(health.get("openai")),"OpenAI"),  unsafe_allow_html=True)

    st.markdown(
        f"<small style='color:#3f3f46;font-family:\"Inter\",sans-serif;'>"
        f"Env: <code>{health.get('env','?')}</code> · "
        f"Version: <code>{health.get('version','?')}</code></small>",
        unsafe_allow_html=True,
    )

    st.markdown("<hr style='border-color:#27272a;margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Statistics ────────────────────────────────────────────
    st.markdown("""
    <p style="font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;
              color:#71717a;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.75rem;">
        System Statistics
    </p>
    """, unsafe_allow_html=True)

    stats = get_stats()
    if stats:
        s1, s2, s3, s4, s5 = st.columns(5)
        s1.metric("Documents",    stats.get("total_documents", 0))
        s2.metric("Chunks",       f"{stats.get('total_chunks', 0):,}")
        s3.metric("Cache Entries", stats.get("cache_entries", 0))
        s4.metric("Total Queries", stats.get("total_queries", 0))
        s5.metric("Total Cost",    f"${stats.get('total_cost_usd', 0):.4f}")
    else:
        st.info("Could not fetch statistics. Is the backend running?")

    st.markdown("<hr style='border-color:#27272a;margin:1.5rem 0;'>", unsafe_allow_html=True)

    # ── Cache ─────────────────────────────────────────────────
    st.markdown("""
    <p style="font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;
              color:#71717a;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.75rem;">
        Semantic Cache
    </p>
    """, unsafe_allow_html=True)

    cache_stats = get_cache_stats()
    if cache_stats:
        cc1, cc2, cc3 = st.columns(3)
        cc1.metric("Cached Entries",      cache_stats.get("entries", 0))
        cc2.metric("Similarity Threshold", f"{cache_stats.get('threshold', 0):.2f}")
        cc3.metric("TTL",                  f"{cache_stats.get('ttl_secs', 0) // 3600}h")

    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)

    with st.expander("Danger Zone"):
        st.markdown(
            "<p style='color:#f87171;font-size:0.85rem;font-family:\"Inter\",sans-serif;'>"
            "Clearing the cache forces all queries to re-hit the LLM "
            "(higher cost, slower responses until warmed up).</p>",
            unsafe_allow_html=True,
        )
        if st.button("Clear Semantic Cache", type="secondary"):
            try:
                result = clear_cache()
                st.success(f"Cleared {result.get('deleted_keys', 0)} cache keys.")
            except Exception as e:
                st.error(f"Failed: {e}")

    st.markdown("<hr style='border-color:#27272a;margin:1.5rem 0;'>", unsafe_allow_html=True)
    st.markdown(
        "<small style='color:#3f3f46;font-family:\"Inter\",sans-serif;'>"
        "DocMind · FastAPI · ChromaDB · Redis · OpenAI · RAGAS</small>",
        unsafe_allow_html=True,
    )