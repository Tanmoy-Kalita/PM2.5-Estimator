"""Run one training job in an isolated process."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.aqi import pm25_to_aqi
from src.metrics import build_aqi_accuracy_table, compute_comparison_stats
from src.models import run_training_pipeline


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def main():
    folder = Path(sys.argv[1])
    request = json.loads((folder / "input.json").read_text(encoding="utf-8"))
    df = pd.DataFrame(request["rows"])
    if "Date" in df:
        df["Date"] = pd.to_datetime(df["Date"])

    def progress(label):
        temp = folder / "progress.tmp"
        temp.write_text(json.dumps({"message": label}), encoding="utf-8")
        temp.replace(folder / "progress.json")

    result = run_training_pipeline(df, **request["settings"], progress=progress)
    actual = np.asarray(result["y_test"]).flatten()
    dates = result["test_dates"]
    labels = (
        pd.to_datetime(dates).strftime("%Y-%m-%d").tolist()
        if dates is not None
        else [str(i) for i in result["X_test_index"]]
    )
    models = {}
    for name, predictions in result["pred_store"].items():
        predicted = np.asarray(predictions).flatten()
        stats = compute_comparison_stats(actual, predicted)
        aqi, _ = build_aqi_accuracy_table(actual, predicted)
        models[name] = {
            **result["all_results"][name],
            "MAE": stats["mae"],
            "within10": stats["within_10"],
            "within20": stats["within_20"],
            "predicted": predicted.tolist(),
            "aqi": aqi.to_dict(orient="records"),
            "aqiMatch": round(float(np.mean([
                pm25_to_aqi(a)[0] == pm25_to_aqi(p)[0]
                for a, p in zip(actual, predicted)
            ]) * 100), 1),
        }
    output = {
        "models": models,
        "actual": actual.tolist(),
        "dates": labels,
        "kfold": result["kfold_results"],
    }
    (folder / "result.json").write_text(
        json.dumps(clean(output), allow_nan=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
