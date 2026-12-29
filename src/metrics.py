"""Evaluation metrics and comparison table builders."""

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, mean_squared_error, r2_score

from src.aqi import pm25_to_aqi
from src.config import AQI_CATEGORY_ORDER


def eval_regression_and_aqi(y_true, y_pred) -> tuple[float, float, float]:
    """Compute (R², RMSE, weighted AQI F1-score) rounded to 4 decimals."""
    yt = np.array(y_true).flatten()
    yp = np.array(y_pred).flatten()
    r2 = r2_score(yt, yp)
    rmse = np.sqrt(mean_squared_error(yt, yp))
    ac = [pm25_to_aqi(v)[0] for v in yt]
    pc = [pm25_to_aqi(v)[0] for v in yp]
    f1 = f1_score(ac, pc, average="weighted", zero_division=0)
    return round(float(r2), 4), round(float(rmse), 4), round(float(f1), 4)


def compute_comparison_stats(actual_s: np.ndarray, predicted_s: np.ndarray) -> dict:
    """Compute MAE and tolerance hit-rates between actual and predicted PM2.5."""
    diff = actual_s - predicted_s
    return {
        "diff": diff,
        "mae": round(float(np.mean(np.abs(diff))), 4),
        "within_10": round(float(np.mean(np.abs(diff) <= 10) * 100), 1),
        "within_20": round(float(np.mean(np.abs(diff) <= 20) * 100), 1),
    }


def build_comparison_table(
    dates_s: np.ndarray,
    actual_s: np.ndarray,
    predicted_s: np.ndarray,
    diff: np.ndarray,
    has_dates: bool,
) -> pd.DataFrame:
    """Build the sample-by-sample Actual vs Estimated comparison DataFrame."""
    return pd.DataFrame({
        "Date": pd.to_datetime(dates_s).strftime("%d %b %Y") if has_dates else dates_s,
        "Actual PM2.5": np.round(actual_s, 2),
        "Estimated PM2.5": np.round(predicted_s, 2),
        "Difference": np.round(diff, 2),
        "Abs Error": np.round(np.abs(diff), 2),
        "AQI (Actual)": [pm25_to_aqi(v)[0] for v in actual_s],
        "AQI (Estimated)": [pm25_to_aqi(v)[0] for v in predicted_s],
        "AQI Match": [
            "✅" if pm25_to_aqi(a)[0] == pm25_to_aqi(p)[0] else "❌"
            for a, p in zip(actual_s, predicted_s)
        ],
    })


def build_aqi_accuracy_table(y_true, y_pred) -> tuple[pd.DataFrame, float]:
    """Return per-category AQI accuracy table and overall weighted F1-score."""
    yt = np.array(y_true).flatten()
    yp = np.array(y_pred).flatten()
    ac = [pm25_to_aqi(v)[0] for v in yt]
    pc = [pm25_to_aqi(v)[0] for v in yp]
    rows = [
        {
            "AQI Category": cat,
            "Actual Count": ac.count(cat),
            "Predicted Count": pc.count(cat),
            "Match %": round(
                sum(a == p == cat for a, p in zip(ac, pc)) / max(ac.count(cat), 1) * 100,
                1,
            ),
        }
        for cat in AQI_CATEGORY_ORDER
        if cat in ac or cat in pc
    ]
    f1v = float(f1_score(ac, pc, average="weighted", zero_division=0))
    return pd.DataFrame(rows), f1v
