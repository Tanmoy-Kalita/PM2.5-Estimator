"""Sidebar UI for data source selection, location search, and model settings."""

import streamlit as st

from src.data_loader import search_locations


def render_sidebar() -> dict:
    """Render sidebar controls and return a dict of user selections."""
    with st.sidebar:
        st.markdown("## PM2.5 Estimator")
        st.markdown("---")

        st.markdown("### Data Source")
        data_source = st.radio(
            "Choose how to load data",
            ["Real-Time Data", "Upload CSV File"],
            index=0,
        )
        st.markdown("---")

        selected_location = None
        uploaded_file = None
        csv_city_name = "My City"

        if data_source == "Real-Time Data":
            st.markdown("### Search Location")
            st.caption("Type any city, district, region or country")

            search_query = st.text_input(
                "Search",
                value=st.session_state.get("last_query", ""),
                placeholder="e.g. Delhi, Tokyo, New York...",
                label_visibility="collapsed",
                key="loc_search",
            )

            selected_location = st.session_state.get("selected_location", None)

            if search_query and len(search_query.strip()) >= 2:
                if search_query != st.session_state.get("last_query", ""):
                    st.session_state["last_query"] = search_query
                    st.session_state.pop("selected_location", None)
                    selected_location = None

                suggestions, search_error = search_locations(search_query)

                if suggestions:
                    option_labels = [s["short_name"] for s in suggestions]
                    option_map = {s["short_name"]: s for s in suggestions}

                    st.markdown('<div class="search-dropdown">', unsafe_allow_html=True)
                    chosen = st.selectbox(
                        "results",
                        ["Select a location ▾"] + option_labels,
                        label_visibility="collapsed",
                        key="loc_dropdown",
                    )
                    st.markdown("</div>", unsafe_allow_html=True)

                    if chosen != "Select a location ▾":
                        selected_location = option_map[chosen]
                        st.session_state["selected_location"] = selected_location
                elif search_error:
                    st.warning(search_error)
                else:
                    st.caption("⚠️ No locations found. Try a different or more specific name.")

            if selected_location:
                st.markdown(
                    f"""
                    <div style="background:#1c2333;border:1px solid #238636;
                                border-radius:8px;padding:8px 12px;margin-top:4px;
                                font-size:0.78rem">
                        <span style="color:#3fb950">✓ Selected:</span>
                        <span style="color:#e6edf3"> {selected_location['short_name']}</span><br>
                        <span style="color:#8b949e;font-family:monospace;font-size:0.72rem">
                        {selected_location['lat']:.4f}°N, {selected_location['lon']:.4f}°E</span>
                    </div>""",
                    unsafe_allow_html=True,
                )

            st.markdown(
                """
                <div class="source-attribution" style="margin-top:10px">
                    <div class="src-title">Data Sources</div>
                    <b>Air Quality:</b> <a href="https://open-meteo.com/en/docs/air-quality-api" target="_blank">Open-Meteo Air Quality API</a><br>
                    <b>Weather (recent):</b> <a href="https://open-meteo.com/en/docs" target="_blank">Open-Meteo Forecast API</a><br>
                    <b>Weather (history):</b> <a href="https://open-meteo.com/en/docs/historical-weather-api" target="_blank">Open-Meteo Archive API</a><br>
                    <b>Location:</b> <a href="https://open-meteo.com/en/docs/geocoding-api" target="_blank">Open-Meteo Geocoding API (GeoNames)</a><br>
                    <span style="color:#3fb950">Free · Open data · No API key · 1 year history</span>
                </div>""",
                unsafe_allow_html=True,
            )
        else:
            st.markdown("### City Name")
            csv_city_name = st.text_input(
                "Name (for display)",
                value="My City",
                label_visibility="collapsed",
                placeholder="e.g. Delhi, Mumbai...",
            )
            st.markdown("### Upload Dataset")
            uploaded_file = st.file_uploader(
                "Upload CSV File",
                type=["csv"],
                help=(
                    "Required: Date, NO2, SO2, CO, O3, Optical_Depth_047, "
                    "temperature_2m, RelativeHumidity, WindSpeed, PM2.5"
                ),
            )

        st.markdown("---")
        st.markdown("### Models")
        run_ml = st.checkbox("ML Models", value=True)
        run_dl = st.checkbox("Deep Learning", value=True)
        run_ens = st.checkbox("Ensemble Methods", value=True)
        run_hyb = st.checkbox("Hybrid Models", value=True)
        run_kfold = st.checkbox("K-Fold CV (5-Fold)", value=True)

        st.markdown("### DL Settings")
        dl_epochs = st.slider("Epochs", 10, 200, 100, 10)
        dl_batch_size = st.slider("Batch Size", 16, 128, 32, 16)

        st.markdown("---")
        if data_source == "Real-Time Data":
            load_btn = st.button("Fetch Live Data", disabled=(selected_location is None))
        else:
            load_btn = st.button("Load CSV Data")
        run_btn = st.button("Run Analysis")

    return {
        "data_source": data_source,
        "selected_location": selected_location,
        "uploaded_file": uploaded_file,
        "csv_city_name": csv_city_name,
        "run_ml": run_ml,
        "run_dl": run_dl,
        "run_ens": run_ens,
        "run_hyb": run_hyb,
        "run_kfold": run_kfold,
        "dl_epochs": dl_epochs,
        "dl_batch_size": dl_batch_size,
        "load_btn": load_btn,
        "run_btn": run_btn,
    }
