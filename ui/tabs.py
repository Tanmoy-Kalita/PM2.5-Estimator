"""The 5 main dashboard tabs: Data Overview, Model Results, Visualizations, AQI Analysis, K-Fold CV."""

import io

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from src.aqi import aqi_pill, pm25_to_aqi
from src.config import ALL_FEATURES, AQI_CATEGORY_ORDER, TARGET
from src.metrics import (
    build_aqi_accuracy_table,
    build_comparison_table,
    compute_comparison_stats,
)
from src.plots import (
    plot_actual_vs_estimated_timeseries,
    plot_aqi_distribution,
    plot_correlation_heatmap,
    plot_kfold_results,
    plot_pm25_timeseries,
    plot_r2_comparison,
    plot_scatter_actual_vs_predicted,
)


def render_data_overview_tab(df: pd.DataFrame, display_name: str, data_src_tag: str, today_info: dict | None) -> None:
    src_label = "Live Data" if data_src_tag == "realtime" else "Uploaded CSV"
    st.markdown(f'<div class="section-title">{src_label} Summary</div>', unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value">{len(df):,}</div>
                <div class="metric-label">Days of Data</div></div>''',
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value">{df[TARGET].mean():.1f}</div>
                <div class="metric-label">Mean PM2.5 (µg/m³)</div></div>''',
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value">{df[TARGET].max():.1f}</div>
                <div class="metric-label">Max PM2.5 (µg/m³)</div></div>''',
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1rem">{aqi_pill(df[TARGET].mean())}</div>
                <div class="metric-label">Avg AQI Category</div></div>''',
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)
    if "Date" in df.columns:
        d_min = pd.to_datetime(df["Date"]).min().strftime("%d %b %Y")
        d_max = pd.to_datetime(df["Date"]).max().strftime("%d %b %Y")
        st.markdown(f"**Training Data Period:** {d_min} → {d_max}")
    if data_src_tag == "realtime":
        st.markdown(
            f"**Coordinates:** `{st.session_state.get('lat', 0):.4f}°N, "
            f"{st.session_state.get('lon', 0):.4f}°E`"
        )
        st.markdown(
            """
            <div class="source-attribution">
                <div class="src-title">About this data</div>
                Air quality (PM2.5, NO2, SO2, CO, O3, Aerosol OD) from
                <a href="https://open-meteo.com/en/docs/air-quality-api">Open-Meteo Air Quality API</a> ·
                Weather (Temperature, Humidity, Wind) from
                <a href="https://open-meteo.com/en/docs">Open-Meteo Weather API</a> ·
                Location geocoding by <a href="https://open-meteo.com/en/docs/geocoding-api">Open-Meteo Geocoding API (GeoNames)</a> ·
                <span style="color:#3fb950">All sources are free and open · No API key required</span>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-title">Statistics</div>', unsafe_allow_html=True)
    st.dataframe(df[ALL_FEATURES + [TARGET]].describe().round(4), use_container_width=True)

    st.markdown('<div class="section-title">Data Preview</div>', unsafe_allow_html=True)
    st.dataframe(df.head(60), use_container_width=True)

    st.markdown('<div class="section-title">PM2.5 Time Series</div>', unsafe_allow_html=True)
    fig = plot_pm25_timeseries(df, display_name, TARGET, today_info, data_src_tag == "realtime")
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    csv_buf = io.StringIO()
    df.to_csv(csv_buf, index=False)
    st.download_button(
        "⬇  Download Data as CSV",
        csv_buf.getvalue(),
        file_name=f"{display_name.replace(' ', '_')}_data.csv",
        mime="text/csv",
    )


def render_model_results_tab(df: pd.DataFrame, display_name: str) -> None:
    if "ran" not in st.session_state or not st.session_state.get("all_results"):
        st.info("Select at least one model family and click **Run Analysis** after loading data.")
        return

    all_results = st.session_state["all_results"]
    best_name = max(all_results, key=lambda k: all_results[k]["R2"])

    st.markdown('<div class="section-title">Best Model</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1.2rem">{best_name}</div>
                <div class="metric-label">Best Model</div></div>''',
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value">{all_results[best_name]["R2"]}</div>
                <div class="metric-label">R² Score</div></div>''',
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value">{all_results[best_name]["RMSE"]}</div>
                <div class="metric-label">RMSE (µg/m³)</div></div>''',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-title">All Model Results</div>', unsafe_allow_html=True)
    rows = [{"Model": m, "R²": v["R2"], "RMSE": v["RMSE"], "F1-Score": v["F1"]} for m, v in all_results.items()]
    res_df = pd.DataFrame(rows).sort_values("R²", ascending=False).reset_index(drop=True)
    res_df.index += 1
    st.dataframe(res_df, use_container_width=True)

    csv_buf = io.StringIO()
    res_df.to_csv(csv_buf, index=False)
    st.download_button(
        "⬇  Download Results CSV",
        csv_buf.getvalue(),
        file_name=f"{display_name.replace(' ', '_')}_results.csv",
        mime="text/csv",
    )

    st.markdown('<div class="section-title">R² Comparison</div>', unsafe_allow_html=True)
    fig = plot_r2_comparison(res_df, display_name)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    st.markdown('<div class="section-title">Actual vs Estimated PM2.5 Comparison</div>', unsafe_allow_html=True)
    y_test = st.session_state["y_test"]
    pred_store = st.session_state["pred_store"]
    x_test_idx = st.session_state.get("X_test_index", [])

    model_keys = list(pred_store.keys())
    comp_model = st.selectbox(
        "Select model for comparison",
        model_keys,
        index=model_keys.index(best_name) if best_name in model_keys else 0,
        key="comp_model_select",
    )

    yp_comp = np.array(pred_store[comp_model]).flatten()
    y_actual = np.array(y_test).flatten()

    test_dates = st.session_state.get("test_dates", None)
    if test_dates is not None and len(test_dates) == len(y_actual):
        dates = np.array(test_dates)
        has_dates = True
    elif "Date" in df.columns and len(x_test_idx) == len(y_actual):
        dates = pd.to_datetime(df["Date"]).iloc[x_test_idx].values
        has_dates = True
    else:
        dates = np.arange(len(y_actual))
        has_dates = False

    sort_idx = np.argsort(dates)
    dates_s = dates[sort_idx]
    actual_s = y_actual[sort_idx]
    predicted_s = yp_comp[sort_idx]

    fig = plot_actual_vs_estimated_timeseries(dates_s, actual_s, predicted_s, display_name, comp_model, has_dates)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    stats = compute_comparison_stats(actual_s, predicted_s)
    st.markdown('<div class="section-title">Estimation Accuracy Summary</div>', unsafe_allow_html=True)
    sc1, sc2, sc3, sc4, sc5 = st.columns(5)
    with sc1:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1.4rem">{stats["mae"]}</div>
                <div class="metric-label">MAE (µg/m³)</div></div>''',
            unsafe_allow_html=True,
        )
    with sc2:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1.4rem">{all_results[comp_model]["RMSE"]}</div>
                <div class="metric-label">RMSE (µg/m³)</div></div>''',
            unsafe_allow_html=True,
        )
    with sc3:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1.4rem">{all_results[comp_model]["R2"]}</div>
                <div class="metric-label">R² Score</div></div>''',
            unsafe_allow_html=True,
        )
    with sc4:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1.4rem">{stats["within_10"]}%</div>
                <div class="metric-label">Within ±10 µg/m³</div></div>''',
            unsafe_allow_html=True,
        )
    with sc5:
        st.markdown(
            f'''<div class="metric-card">
                <div class="metric-value" style="font-size:1.4rem">{stats["within_20"]}%</div>
                <div class="metric-label">Within ±20 µg/m³</div></div>''',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-title">Sample-by-Sample Comparison Table</div>', unsafe_allow_html=True)
    comp_df = build_comparison_table(dates_s, actual_s, predicted_s, stats["diff"], has_dates)
    st.dataframe(comp_df, use_container_width=True, hide_index=True)

    comp_csv = io.StringIO()
    comp_df.to_csv(comp_csv, index=False)
    st.download_button(
        "⬇  Download Comparison Table",
        comp_csv.getvalue(),
        file_name=f"{display_name.replace(' ', '_')}_{comp_model}_comparison.csv",
        mime="text/csv",
    )


def render_visualizations_tab(df: pd.DataFrame) -> None:
    if "ran" not in st.session_state or not st.session_state.get("pred_store"):
        st.info("Run the analysis to see plots.")
        return

    y_test = st.session_state["y_test"]
    pred_store = st.session_state["pred_store"]
    all_results = st.session_state["all_results"]

    st.markdown('<div class="section-title">Feature Correlation Heatmap</div>', unsafe_allow_html=True)
    fig = plot_correlation_heatmap(df, ALL_FEATURES + [TARGET])
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    st.markdown('<div class="section-title">Actual vs Predicted</div>', unsafe_allow_html=True)
    chosen = st.selectbox("Select Model", list(pred_store.keys()), index=0)
    fig = plot_scatter_actual_vs_predicted(y_test, pred_store[chosen], chosen, all_results[chosen]["R2"])
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)


def render_aqi_analysis_tab(df: pd.DataFrame, display_name: str) -> None:
    if "ran" not in st.session_state or not st.session_state.get("pred_store"):
        st.info("Run the analysis to see AQI results.")
        return

    y_test = st.session_state["y_test"]
    pred_store = st.session_state["pred_store"]

    st.markdown('<div class="section-title">AQI Distribution (Actual)</div>', unsafe_allow_html=True)
    aqi_s = df[TARGET].apply(lambda v: pm25_to_aqi(v)[0])
    counts = aqi_s.value_counts().reindex([c for c in AQI_CATEGORY_ORDER if c in aqi_s.unique()])
    fig = plot_aqi_distribution(counts, display_name)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    st.markdown('<div class="section-title">AQI Prediction Accuracy</div>', unsafe_allow_html=True)
    sel = st.selectbox("Select Model", list(pred_store.keys()), key="aqi_sel")
    acc_df, f1v = build_aqi_accuracy_table(y_test, pred_store[sel])
    st.dataframe(acc_df, use_container_width=True, hide_index=True)

    st.markdown(
        f'''<div class="metric-card" style="margin-top:1rem">
            <div class="metric-value">{f1v:.4f}</div>
            <div class="metric-label">Weighted F1-Score — {sel}</div></div>''',
        unsafe_allow_html=True,
    )


def render_kfold_tab(display_name: str) -> None:
    if "ran" not in st.session_state or not st.session_state.get("kfold_results"):
        st.info("Enable K-Fold CV and run the analysis.")
        return

    kfold_results = st.session_state["kfold_results"]
    st.markdown('<div class="section-title">5-Fold Cross Validation Results</div>', unsafe_allow_html=True)
    kf_df = pd.DataFrame([{"Model": m, **v} for m, v in kfold_results.items()]).sort_values(
        "Mean R2", ascending=False
    ).reset_index(drop=True)
    kf_df.index += 1
    st.dataframe(kf_df, use_container_width=True)

    fig = plot_kfold_results(kf_df, display_name)
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)

    csv_buf = io.StringIO()
    kf_df.to_csv(csv_buf, index=False)
    st.download_button(
        "⬇️  Download K-Fold CSV",
        csv_buf.getvalue(),
        file_name=f"{display_name.replace(' ', '_')}_kfold.csv",
        mime="text/csv",
    )
