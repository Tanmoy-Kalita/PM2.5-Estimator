"""Header, landing page, and live reading hero banner."""

import pandas as pd
import streamlit as st

from src.aqi import aqi_pill


def render_header() -> None:
    st.markdown('<div class="main-header">PM2.5 Concentration Estimator</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="main-sub">Satellite + Meteorological Data · ML · Deep Learning · Ensemble · Hybrid</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div style="margin-bottom:1.5rem">
            <span class="feature-tag">NO2</span>
            <span class="feature-tag">SO2</span>
            <span class="feature-tag">CO</span>
            <span class="feature-tag">O3</span>
            <span class="feature-tag">Aerosol OD</span>
            <span class="feature-tag">Temperature</span>
            <span class="feature-tag">Humidity</span>
            <span class="feature-tag">Wind Speed</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_landing_page() -> None:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="section-title">Real-Time Mode</div>', unsafe_allow_html=True)
        st.markdown(
            """<div class="metric-card">
                <p style="color:#e6edf3;font-size:0.9rem;margin-bottom:0.8rem">
                Type any city or region in the sidebar — a <b>dropdown</b> appears
                with matching locations. Select one and click <b>Fetch Live Data</b>
                to get <b>current readings</b> directly from Open-Meteo API.
                </p>
                <p style="color:#3fb950;font-size:0.8rem">
                ✓ Free · ✓ No API key · ✓ Any location worldwide · ✓ Current data
                </p></div>""",
            unsafe_allow_html=True,
        )

        st.markdown('<div class="section-title">Data Sources</div>', unsafe_allow_html=True)
        st.markdown(
            """
            <div class="source-attribution">
                <div class="src-title">Air Quality — Open-Meteo Air Quality API</div>
                PM2.5, NO2, SO2, CO, O3, Aerosol Optical Depth<br>
                <a href="https://open-meteo.com/en/docs/air-quality-api">open-meteo.com/en/docs/air-quality-api</a>
            </div>
            <div class="source-attribution">
                <div class="src-title">Weather — Open-Meteo Weather API</div>
                Temperature, Relative Humidity, Wind Speed<br>
                <a href="https://open-meteo.com/en/docs">open-meteo.com/en/docs</a>
            </div>
            <div class="source-attribution">
                <div class="src-title">Geocoding — Open-Meteo Geocoding API</div>
                Location search &amp; coordinates · GeoNames data<br>
                <a href="https://open-meteo.com/en/docs/geocoding-api">open-meteo.com/en/docs/geocoding-api</a>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        st.markdown('<div class="section-title">Upload CSV Mode</div>', unsafe_allow_html=True)
        st.markdown(
            """<div class="metric-card">
                <p style="color:#e6edf3;font-size:0.9rem;margin-bottom:0.8rem">
                Upload your own historical dataset CSV.
                Ideal for research or offline analysis.
                </p>
                <p style="color:#d29922;font-size:0.8rem">
                ✓ Your own data · ✓ Full control · ✓ Works offline
                </p></div>""",
            unsafe_allow_html=True,
        )

        st.markdown('<div class="section-title">Required CSV Columns</div>', unsafe_allow_html=True)
        st.dataframe(
            pd.DataFrame({
                "Column": [
                    "Date", "NO2", "SO2", "CO", "O3", "Optical_Depth_047",
                    "temperature_2m", "RelativeHumidity", "WindSpeed", "PM2.5",
                ],
                "Format": [
                    "DD-MM-YYYY", "mol/m²", "mol/m²", "mol/m²", "mol/m²",
                    "dimensionless", "°C", "%", "km/h", "µg/m³",
                ],
            }),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown('<div class="section-title">AQI Breakpoints (US EPA)</div>', unsafe_allow_html=True)
        st.dataframe(
            pd.DataFrame([
                {"Category": "Good", "PM2.5": "0.0 – 12.0 µg/m³"},
                {"Category": "Moderate", "PM2.5": "12.1 – 35.4 µg/m³"},
                {"Category": "Unhealthy for Sensitive Groups", "PM2.5": "35.5 – 55.4 µg/m³"},
                {"Category": "Unhealthy", "PM2.5": "55.5 – 150.4 µg/m³"},
                {"Category": "Very Unhealthy", "PM2.5": "150.5 – 250.4 µg/m³"},
                {"Category": "Hazardous", "PM2.5": "250.5+ µg/m³"},
            ]),
            use_container_width=True,
            hide_index=True,
        )


def render_live_banner(display_name: str, data_src_tag: str, today_info: dict | None) -> None:
    src_badge = (
        '<span class="source-badge-realtime">Real-Time</span>'
        if data_src_tag == "realtime"
        else '<span class="source-badge-upload">CSV Upload</span>'
    )
    st.markdown(f'<div class="city-badge">{display_name}</div>{src_badge}', unsafe_allow_html=True)

    if data_src_tag == "realtime" and today_info and today_info.get("pm25") is not None:
        c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 2])
        with c1:
            st.markdown(
                f"""
                <div class="live-card">
                    <div class="live-label">Current PM2.5 Reading</div>
                    <div class="live-value">{today_info['pm25']}<span style="font-size:1.2rem;color:#8b949e"> µg/m³</span></div>
                    <div style="margin-top:8px">{aqi_pill(today_info['pm25'])}</div>
                    <div class="live-meta">{today_info['time']} ({today_info['timezone']})</div>
                </div>""",
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f'''<div class="metric-card">
                    <div class="metric-value" style="font-size:1.4rem">{today_info["temperature"]}°</div>
                    <div class="metric-label">Temperature</div></div>''',
                unsafe_allow_html=True,
            )
        with c3:
            st.markdown(
                f'''<div class="metric-card">
                    <div class="metric-value" style="font-size:1.4rem">{today_info["humidity"]}%</div>
                    <div class="metric-label">Humidity</div></div>''',
                unsafe_allow_html=True,
            )
        with c4:
            st.markdown(
                f'''<div class="metric-card">
                    <div class="metric-value" style="font-size:1.4rem">{today_info["wind_speed"]}</div>
                    <div class="metric-label">Wind km/h</div></div>''',
                unsafe_allow_html=True,
            )
        with c5:
            st.markdown(
                f"""
                <div class="source-attribution" style="height:100%;box-sizing:border-box">
                    <div class="src-title">Data Sources</div>
                    <a href="https://open-meteo.com/en/docs/air-quality-api" target="_blank">Open-Meteo Air Quality API</a><br>
                    <a href="https://open-meteo.com/en/docs" target="_blank">Open-Meteo Weather API</a><br>
                    <a href="https://open-meteo.com/en/docs/geocoding-api" target="_blank">Open-Meteo Geocoding API (GeoNames)</a><br>
                    <span style="color:#3fb950;font-size:0.72rem">
                    Fetched: {today_info['fetch_time']}</span>
                </div>""",
                unsafe_allow_html=True,
            )
        st.markdown("<br>", unsafe_allow_html=True)
