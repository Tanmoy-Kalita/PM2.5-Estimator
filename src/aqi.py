"""India CPCB daily pollutant band helpers for PM2.5 concentrations."""

from src.config import AQI_BREAKPOINTS


def pm25_to_aqi(val: float) -> tuple[str, str]:
    """Map a PM2.5 concentration (µg/m³) to (label, css_class) with no float gaps."""
    try:
        v = float(val)
    except (TypeError, ValueError):
        return "Unavailable", "aqi-unknown"

    if v < 0 or not (v < float("inf")):
        return "Unavailable", "aqi-unknown"
    v = int(v+0.5)

    for _, hi, label, css in AQI_BREAKPOINTS:
        if v <= hi:
            return label, css
    return "Unavailable", "aqi-unknown"


def aqi_pill(val: float) -> str:
    """Return an HTML badge snippet for a PM2.5 AQI category."""
    label, css = pm25_to_aqi(val)
    return f'<span class="aqi-pill {css}">{label}</span>'
