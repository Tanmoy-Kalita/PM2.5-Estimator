"""Custom dark-theme CSS styling for the Streamlit app."""

import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap');

html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: #0d1117; color: #e6edf3; }

section[data-testid="stSidebar"] {
    background: #161b22 !important;
    border-right: 1px solid #30363d;
}
section[data-testid="stSidebar"] * { color: #e6edf3 !important; }

/* Make search text input and selectbox look like one widget */
div[data-testid="stTextInput"] input {
    border-radius: 8px 8px 0px 0px !important;
    border-bottom: none !important;
    background: #1c2333 !important;
    color: #e6edf3 !important;
    border-color: #30363d !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color: #58a6ff !important;
    box-shadow: none !important;
}
/* Selectbox that appears below search input */
.search-dropdown div[data-baseweb="select"] > div {
    border-radius: 0px 0px 8px 8px !important;
    border-top: 1px solid #30363d !important;
    background: #1c2333 !important;
    margin-top: -2px;
}
.search-dropdown div[data-baseweb="select"] > div:focus-within {
    border-color: #58a6ff !important;
}

.main-header {
    font-family: 'Space Mono', monospace;
    font-size: 2.2rem; font-weight: 700;
    color: #58a6ff; letter-spacing: -1px;
    line-height: 1.1; margin-bottom: 0.2rem;
}
.main-sub {
    font-size: 0.95rem; color: #8b949e;
    font-weight: 300; margin-bottom: 1.5rem;
}
.city-badge {
    display: inline-block;
    background: linear-gradient(135deg, #1f6feb, #388bfd);
    color: white; font-family: 'Space Mono', monospace;
    font-size: 0.75rem; padding: 4px 12px;
    border-radius: 20px; margin-bottom: 1rem;
    letter-spacing: 1px; text-transform: uppercase;
}
.source-badge-realtime {
    display: inline-block;
    background: linear-gradient(135deg, #238636, #2ea043);
    color: white; font-family: 'Space Mono', monospace;
    font-size: 0.72rem; padding: 3px 10px;
    border-radius: 20px; margin-left: 8px; letter-spacing: 1px;
}
.source-badge-upload {
    display: inline-block;
    background: linear-gradient(135deg, #9e6a03, #d29922);
    color: white; font-family: 'Space Mono', monospace;
    font-size: 0.72rem; padding: 3px 10px;
    border-radius: 20px; margin-left: 8px; letter-spacing: 1px;
}
.metric-card {
    background: #161b22; border: 1px solid #30363d;
    border-radius: 12px; padding: 1.2rem 1.5rem;
    text-align: center; transition: border-color 0.2s;
}
.metric-card:hover { border-color: #58a6ff; }
.metric-card .metric-value {
    font-family: 'Space Mono', monospace;
    font-size: 1.8rem; font-weight: 700; color: #58a6ff;
}
.metric-card .metric-label {
    font-size: 0.8rem; color: #8b949e;
    text-transform: uppercase; letter-spacing: 1px; margin-top: 4px;
}
/* Live reading hero card */
.live-card {
    background: linear-gradient(135deg, #0d2137, #0d1117);
    border: 1px solid #1f6feb;
    border-radius: 16px; padding: 1.5rem 2rem;
    margin-bottom: 1.5rem;
}
.live-card .live-value {
    font-family: 'Space Mono', monospace;
    font-size: 3.5rem; font-weight: 700; color: #58a6ff;
    line-height: 1;
}
.live-card .live-label {
    font-size: 0.85rem; color: #8b949e;
    text-transform: uppercase; letter-spacing: 2px;
    margin-top: 4px;
}
.live-card .live-meta {
    font-size: 0.78rem; color: #58a6ff;
    margin-top: 8px; font-family: 'Space Mono', monospace;
}
/* Data source attribution box */
.source-attribution {
    background: #161b22;
    border: 1px solid #30363d;
    border-left: 3px solid #58a6ff;
    border-radius: 8px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0;
    font-size: 0.8rem;
    color: #8b949e;
}
.source-attribution a { color: #58a6ff; text-decoration: none; }
.source-attribution a:hover { text-decoration: underline; }
.source-attribution .src-title {
    color: #e6edf3; font-weight: 600;
    font-size: 0.82rem; margin-bottom: 3px;
}
.section-title {
    font-family: 'Space Mono', monospace;
    font-size: 1rem; color: #58a6ff;
    text-transform: uppercase; letter-spacing: 2px;
    border-bottom: 1px solid #30363d;
    padding-bottom: 0.5rem; margin-bottom: 1rem; margin-top: 1.5rem;
}
.feature-tag {
    display: inline-block;
    background: #1c2333; border: 1px solid #30363d;
    color: #8b949e; font-size: 0.72rem;
    padding: 2px 8px; border-radius: 6px; margin: 2px;
    font-family: 'Space Mono', monospace;
}
.aqi-pill {
    display: inline-block; padding: 4px 14px;
    border-radius: 20px; font-size: 0.82rem;
    font-weight: 700; font-family: 'Space Mono', monospace;
}
.aqi-good      { background:#00e400; color:#000; }
.aqi-moderate  { background:#ffff00; color:#000; }
.aqi-sensitive { background:#ff7e00; color:#fff; }
.aqi-unhealthy { background:#ff0000; color:#fff; }
.aqi-very      { background:#8f3f97; color:#fff; }
.aqi-hazardous { background:#7e0023; color:#fff; }
.stButton > button {
    background: linear-gradient(135deg, #1f6feb, #388bfd);
    color: white; border: none; border-radius: 8px;
    font-family: 'Space Mono', monospace;
    font-size: 0.85rem; padding: 0.6rem 2rem;
    width: 100%; transition: opacity 0.2s;
}
.stButton > button:hover { opacity: 0.85; }
.stTabs [data-baseweb="tab-list"] {
    background: #161b22; border-radius: 8px; gap: 4px; padding: 4px;
}
.stTabs [data-baseweb="tab"] {
    background: transparent; color: #8b949e; border-radius: 6px;
    font-family: 'Space Mono', monospace; font-size: 0.78rem; letter-spacing: 1px;
}
.stTabs [aria-selected="true"] { background: #1f6feb !important; color: white !important; }
hr { border-color: #30363d; }
</style>
"""


def inject_custom_css() -> None:
    """Inject the application's dark-theme CSS into Streamlit."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
