"""Location geocoding, real-time Open-Meteo data ingestion, and CSV loading."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
import requests
from src.cache import ttl_cache

from src.config import ALL_FEATURES, TARGET


@ttl_cache(ttl=300, maxsize=256)
def search_locations(query: str):
    """Search cities/regions worldwide via Open-Meteo Geocoding API."""
    if not query or len(query.strip()) < 2:
        return [], None
    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": query.strip(), "count": 7, "language": "en", "format": "json"},
            timeout=8,
        )
        resp.raise_for_status()
        out = []
        for r in resp.json().get("results", []):
            name = r.get("name", "").strip()
            admin1 = r.get("admin1", "").strip()
            country = r.get("country", "").strip()
            place_parts = [name]
            if admin1 and admin1.casefold() != name.casefold():
                place_parts.append(admin1)
            if country:
                place_parts.append(country)
            display_name = ", ".join(part for part in place_parts if part)
            out.append({
                "display_name": display_name,
                "short_name": display_name,
                "lat": float(r["latitude"]),
                "lon": float(r["longitude"]),
            })
        return out, None
    except Exception:
        return [], "Location search is temporarily unavailable. Please try again shortly."


def _fetch_aq(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    r = requests.get(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        params={
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "start_date": start,
            "end_date": end,
            "hourly": (
                "pm2_5,nitrogen_dioxide,sulphur_dioxide,"
                "carbon_monoxide,ozone,aerosol_optical_depth"
            ),
        },
        timeout=60,
    )
    r.raise_for_status()
    h = r.json()["hourly"]
    return pd.DataFrame({
        "datetime": pd.to_datetime(h["time"]),
        "PM2.5": h["pm2_5"],
        "NO2": h["nitrogen_dioxide"],
        "SO2": h["sulphur_dioxide"],
        "CO": h["carbon_monoxide"],
        "O3": h["ozone"],
        "aerosol_optical_depth": h["aerosol_optical_depth"],
    })


def _fetch_wx_archive(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    r = requests.get(
        "https://archive-api.open-meteo.com/v1/archive",
        params={
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "start_date": start,
            "end_date": end,
            "hourly": "temperature_2m,relativehumidity_2m,windspeed_10m",
        },
        timeout=60,
    )
    r.raise_for_status()
    h = r.json()["hourly"]
    return pd.DataFrame({
        "datetime": pd.to_datetime(h["time"]),
        "temperature_2m": h["temperature_2m"],
        "RelativeHumidity": h["relativehumidity_2m"],
        "WindSpeed": h["windspeed_10m"],
    })


def _fetch_wx_recent(lat: float, lon: float) -> tuple[pd.DataFrame, str]:
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "past_days": 7,
            "forecast_days": 1,
            "hourly": "temperature_2m,relativehumidity_2m,windspeed_10m",
        },
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    h = data["hourly"]
    tz = data.get("timezone", "UTC")
    return pd.DataFrame({
        "datetime": pd.to_datetime(h["time"]),
        "temperature_2m": h["temperature_2m"],
        "RelativeHumidity": h["relativehumidity_2m"],
        "WindSpeed": h["windspeed_10m"],
    }), tz


@ttl_cache(ttl=1800, maxsize=32)
def fetch_realtime_data(lat: float, lon: float) -> tuple[dict, pd.DataFrame]:
    """Fetch current day's live reading plus ~1 year of daily history for model training."""
    # Use the location's calendar, not the host's. Only train on closed days.
    df_wx_recent, tz_str = _fetch_wx_recent(lat, lon)
    try:
        local_now = datetime.now(ZoneInfo(tz_str)).replace(tzinfo=None)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unrecognized provider timezone")
    today = local_now.date()
    hist_start = today - timedelta(days=365)
    archive_end = today - timedelta(days=6)
    recent_start = archive_end + timedelta(days=1)

    start_str = hist_start.strftime("%Y-%m-%d")
    arch_end_s = archive_end.strftime("%Y-%m-%d")
    today_str = today.strftime("%Y-%m-%d")
    fetch_time = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

    df_aq = pd.concat(
        [
            _fetch_aq(lat, lon, start_str, arch_end_s),
            _fetch_aq(lat, lon, recent_start.strftime("%Y-%m-%d"), today_str),
        ],
        ignore_index=True,
    ).drop_duplicates(subset="datetime").sort_values("datetime")

    df_wx_hist = _fetch_wx_archive(lat, lon, start_str, arch_end_s)
    df_wx = pd.concat(
        [df_wx_hist, df_wx_recent],
        ignore_index=True,
    ).drop_duplicates(subset="datetime").sort_values("datetime")

    df = pd.merge(df_aq, df_wx, on="datetime", how="inner")

    df_valid_today = df[df["datetime"] <= local_now].dropna(subset=[TARGET])
    if len(df_valid_today) == 0:
        raise ValueError("No observations before the current time")

    latest_row = df_valid_today.iloc[-1]
    today_info = {
        "pm25": round(latest_row["PM2.5"], 2) if pd.notna(latest_row["PM2.5"]) else None,
        "temperature": round(latest_row["temperature_2m"], 1) if pd.notna(latest_row["temperature_2m"]) else None,
        "humidity": round(latest_row["RelativeHumidity"], 1) if pd.notna(latest_row["RelativeHumidity"]) else None,
        "wind_speed": round(latest_row["WindSpeed"], 1) if pd.notna(latest_row["WindSpeed"]) else None,
        "time": latest_row["datetime"].strftime("%d %b %Y, %H:%M"),
        "fetch_time": fetch_time,
        "timezone": tz_str,
    }

    df["Date"] = df["datetime"].dt.date
    df = df[df["Date"] < today]
    daily = df.groupby("Date").mean(numeric_only=True).reset_index()
    daily["Date"] = pd.to_datetime(daily["Date"])
    daily = daily.dropna(subset=[TARGET])

    daily = daily.dropna(subset=ALL_FEATURES)

    return today_info, daily.reset_index(drop=True)


def load_csv_data(uploaded_file) -> pd.DataFrame:
    """Load and lightly clean an uploaded CSV dataset."""
    df = pd.read_csv(uploaded_file)
    if "Optical_Depth_047" in df and "aerosol_optical_depth" not in df:
        df.rename(columns={"Optical_Depth_047":"aerosol_optical_depth"},inplace=True)
    if not df.columns.is_unique or len(df)>10000: raise ValueError("Invalid CSV size")
    if "Date" in df.columns:
        parsed = pd.to_datetime(df["Date"], format="%d-%m-%Y", errors="coerce")
        if parsed.isna().all():
            parsed = pd.to_datetime(df["Date"], errors="coerce")
        df["Date"] = parsed

    for col in ALL_FEATURES + [TARGET]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")


    # Labeled research jobs require complete records. Leave gaps for /predict.
    return df
