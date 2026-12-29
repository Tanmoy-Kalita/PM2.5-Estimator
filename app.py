"""
PM2.5 Estimation - Streamlit Frontend
Run with: streamlit run app.py
"""

import warnings

import streamlit as st

from src.config import ALL_FEATURES, TARGET
from src.data_loader import fetch_realtime_data, load_csv_data
from src.models import run_training_pipeline
from src.styles import inject_custom_css
from ui.landing import render_header, render_landing_page, render_live_banner
from ui.sidebar import render_sidebar
from ui.tabs import (
    render_aqi_analysis_tab,
    render_data_overview_tab,
    render_kfold_tab,
    render_model_results_tab,
    render_visualizations_tab,
)

warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="PM2.5 Estimator",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()
controls = render_sidebar()
render_header()

# ─── Load Data ────────────────────────────────────────────────────────────────
if controls["load_btn"]:
    if controls["data_source"] == "Real-Time Data":
        selected_location = controls["selected_location"]
        if not selected_location:
            st.error("Please search and select a location first.")
            st.stop()
        with st.spinner(f"Fetching live data for {selected_location['short_name']}..."):
            try:
                today_info, df = fetch_realtime_data(
                    selected_location["lat"], selected_location["lon"]
                )
                st.session_state.update({
                    "df": df,
                    "today_info": today_info,
                    "display_name": selected_location["short_name"],
                    "full_name": selected_location["display_name"],
                    "lat": selected_location["lat"],
                    "lon": selected_location["lon"],
                    "data_source": "realtime",
                    "data_loaded": True,
                })
                st.session_state.pop("ran", None)
                st.success(
                    f"✅ Live data fetched for **{selected_location['short_name']}** "
                    f"· **{len(df)} days** (1 year) for model training · "
                    f"Latest reading: **{today_info['pm25']} µg/m³** "
                    f"at {today_info['time']}"
                )
            except Exception as e:
                st.error(f"Failed to fetch data: {e}")
                st.stop()
    else:
        uploaded_file = controls["uploaded_file"]
        csv_city_name = controls["csv_city_name"]
        if uploaded_file is None:
            st.error("Please upload a CSV file first.")
            st.stop()
        try:
            df = load_csv_data(uploaded_file)
            missing = [c for c in ALL_FEATURES + [TARGET] if c not in df.columns]
            if missing:
                st.error(f"CSV missing columns: {missing}")
                st.stop()
            st.session_state.update({
                "df": df,
                "today_info": None,
                "display_name": csv_city_name,
                "full_name": csv_city_name,
                "data_source": "csv",
                "data_loaded": True,
            })
            st.session_state.pop("ran", None)
            st.success(f"✅ Loaded **{len(df)} records** from CSV for **{csv_city_name}**!")
        except Exception as e:
            st.error(f"Failed to load CSV: {e}")
            st.stop()

# ─── Landing Page ─────────────────────────────────────────────────────────────
if "data_loaded" not in st.session_state:
    render_landing_page()
    st.stop()

# ─── Loaded State ─────────────────────────────────────────────────────────────
df = st.session_state["df"]
display_name = st.session_state.get("display_name", "Unknown")
data_src_tag = st.session_state.get("data_source", "csv")
today_info = st.session_state.get("today_info", None)

render_live_banner(display_name, data_src_tag, today_info)

# ─── Run Models ───────────────────────────────────────────────────────────────
if controls["run_btn"]:
    if len(df) < 20:
        st.error("Not enough data. Please fetch more data or check your CSV.")
        st.stop()
    if not any([controls["run_ml"], controls["run_dl"], controls["run_ens"], controls["run_hyb"], controls["run_kfold"]]):
        st.warning("Please enable at least one model family or K-Fold CV before running.")
    else:
        results = run_training_pipeline(
            df=df,
            run_ml=controls["run_ml"],
            run_dl=controls["run_dl"],
            run_ens=controls["run_ens"],
            run_hyb=controls["run_hyb"],
            run_kfold=controls["run_kfold"],
            dl_epochs=controls["dl_epochs"],
            dl_batch_size=controls["dl_batch_size"],
        )
        st.session_state.update(results)
        st.success(f"✅ Analysis complete for **{display_name}**!")

# ─── Dashboard Tabs ───────────────────────────────────────────────────────────
tab_data, tab_results, tab_plots, tab_aqi, tab_kfold = st.tabs([
    "Data Overview",
    "Model Results",
    "Visualizations",
    "AQI Analysis",
    "K-Fold CV",
])

with tab_data:
    render_data_overview_tab(df, display_name, data_src_tag, today_info)

with tab_results:
    render_model_results_tab(df, display_name)

with tab_plots:
    render_visualizations_tab(df)

with tab_aqi:
    render_aqi_analysis_tab(df, display_name)

with tab_kfold:
    render_kfold_tab(display_name)
