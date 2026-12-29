"""Matplotlib and Seaborn dark-theme chart builders."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.config import AQI_BREAKPOINTS, AQI_CATEGORY_COLORS


def plot_pm25_timeseries(df, display_name: str, target_col: str, today_info: dict | None, is_realtime: bool):
    fig, ax = plt.subplots(figsize=(12, 4), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    date_col = pd.to_datetime(df["Date"]) if "Date" in df.columns else df.index
    ax.plot(date_col, df[target_col], color="#58a6ff", linewidth=1.2, alpha=0.9)
    ax.fill_between(date_col, df[target_col], alpha=0.12, color="#58a6ff")

    if is_realtime and today_info and today_info.get("pm25") is not None:
        ax.axhline(
            y=today_info["pm25"],
            color="#3fb950",
            linestyle="--",
            linewidth=1,
            alpha=0.7,
            label=f"Current: {today_info['pm25']} µg/m³",
        )
    for _, hi, _, _ in AQI_BREAKPOINTS[1:4]:
        ax.axhline(y=hi, linestyle="--", linewidth=0.5, alpha=0.25, color="#8b949e")

    ax.set_xlabel("Date", color="#8b949e")
    ax.set_ylabel("PM2.5 (µg/m³)", color="#8b949e")
    ax.set_title(f"PM2.5 — {display_name}", color="#e6edf3", fontsize=11)
    ax.tick_params(colors="#8b949e")
    if is_realtime and today_info:
        ax.legend(facecolor="#161b22", edgecolor="#30363d", labelcolor="#8b949e", fontsize=8)
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    plt.tight_layout()
    return fig


def plot_r2_comparison(res_df: pd.DataFrame, display_name: str):
    fig, ax = plt.subplots(figsize=(12, 4), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    models = res_df["Model"].tolist()
    r2_vals = res_df["R²"].tolist()
    bar_colors = ["#3fb950" if v >= 0.8 else "#d29922" if v >= 0.6 else "#f85149" for v in r2_vals]
    bars = ax.bar(models, r2_vals, color=bar_colors, edgecolor="#30363d", linewidth=0.5)
    ax.axhline(y=0.8, color="#58a6ff", linestyle="--", linewidth=1, alpha=0.6, label="R²=0.8")
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("R²", color="#8b949e")
    ax.set_title(f"Model R² — {display_name}", color="#e6edf3")
    ax.tick_params(colors="#8b949e")
    plt.xticks(rotation=45, ha="right", color="#8b949e")
    for bar, val in zip(bars, r2_vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.01,
            f"{val:.3f}",
            ha="center",
            color="#e6edf3",
            fontsize=8,
        )
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    ax.legend(facecolor="#161b22", edgecolor="#30363d", labelcolor="#8b949e")
    plt.tight_layout()
    return fig


def plot_actual_vs_estimated_timeseries(
    dates_s, actual_s, predicted_s, display_name: str, comp_model: str, has_dates: bool
):
    fig, ax = plt.subplots(figsize=(13, 5), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    ax.plot(dates_s, actual_s, color="#58a6ff", linewidth=1.5, alpha=0.9, label="Actual PM2.5", zorder=3)
    ax.plot(
        dates_s,
        predicted_s,
        color="#f85149",
        linewidth=1.5,
        alpha=0.85,
        linestyle="--",
        label=f"Estimated PM2.5 ({comp_model})",
        zorder=3,
    )
    ax.fill_between(dates_s, actual_s, predicted_s, alpha=0.08, color="#d29922", label="Difference")
    ax.set_xlabel("Date" if has_dates else "Sample Index", color="#8b949e")
    ax.set_ylabel("PM2.5 (µg/m³)", color="#8b949e")
    ax.set_title(f"Actual vs Estimated PM2.5 — {display_name}  [{comp_model}]", color="#e6edf3", fontsize=11)
    ax.tick_params(colors="#8b949e")
    ax.legend(facecolor="#161b22", edgecolor="#30363d", labelcolor="#e6edf3", fontsize=9)
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    plt.tight_layout()
    return fig


def plot_correlation_heatmap(df: pd.DataFrame, columns: list[str]):
    fig, ax = plt.subplots(figsize=(10, 8), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    sns.heatmap(
        df[columns].corr(),
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        ax=ax,
        linewidths=0.3,
        linecolor="#30363d",
        annot_kws={"size": 8, "color": "white"},
    )
    ax.set_title("Feature Correlation", color="#e6edf3")
    ax.tick_params(colors="#e6edf3")
    plt.tight_layout()
    return fig


def plot_scatter_actual_vs_predicted(y_test, y_pred, model_name: str, r2_val: float):
    yp = np.array(y_pred).flatten()
    fig, ax = plt.subplots(figsize=(8, 6), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    ax.scatter(y_test, yp, alpha=0.4, color="#58a6ff", s=20, edgecolors="none")
    mn = min(float(np.min(y_test)), float(yp.min()))
    mx = max(float(np.max(y_test)), float(yp.max()))
    ax.plot([mn, mx], [mn, mx], color="#f85149", linestyle="--", linewidth=1.5, label="Perfect fit")
    ax.set_xlabel("Actual PM2.5 (µg/m³)", color="#8b949e")
    ax.set_ylabel("Predicted PM2.5 (µg/m³)", color="#8b949e")
    ax.set_title(f"{model_name} — R²={r2_val}", color="#e6edf3")
    ax.tick_params(colors="#8b949e")
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    ax.legend(facecolor="#161b22", edgecolor="#30363d", labelcolor="#8b949e")
    plt.tight_layout()
    return fig


def plot_aqi_distribution(counts: pd.Series, display_name: str):
    fig, ax = plt.subplots(figsize=(10, 4), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    bars = ax.bar(counts.index, counts.values, color=AQI_CATEGORY_COLORS[: len(counts)], edgecolor="#30363d", linewidth=0.5)
    ax.set_ylabel("Days", color="#8b949e")
    ax.set_title(f"AQI Distribution — {display_name}", color="#e6edf3")
    ax.tick_params(colors="#8b949e")
    plt.xticks(rotation=30, ha="right", color="#8b949e")
    for bar, val in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3, str(val), ha="center", color="#e6edf3", fontsize=9)
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    plt.tight_layout()
    return fig


def plot_kfold_results(kf_df: pd.DataFrame, display_name: str):
    fig, ax = plt.subplots(figsize=(10, 5), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")
    models = kf_df["Model"].tolist()
    r2m = kf_df["Mean R2"].tolist()
    r2s = kf_df["Std R2"].tolist()
    x = np.arange(len(models))
    bars = ax.bar(x, r2m, yerr=r2s, capsize=5, color="#1f6feb", alpha=0.85, edgecolor="#30363d", linewidth=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=45, ha="right", color="#8b949e")
    ax.set_ylabel("Mean R² (± std)", color="#8b949e")
    ax.set_title(f"5-Fold CV — {display_name}", color="#e6edf3")
    ax.set_ylim(0, 1.15)
    ax.tick_params(colors="#8b949e")
    for sp in ax.spines.values():
        sp.set_edgecolor("#30363d")
    for bar, val, std in zip(bars, r2m, r2s):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + std + 0.02, f"{val:.3f}", ha="center", color="#e6edf3", fontsize=8)
    plt.tight_layout()
    return fig
