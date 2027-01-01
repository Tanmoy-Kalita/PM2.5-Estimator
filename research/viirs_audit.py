"""Fixed satellite residual experiment. Use Phase 5 inputs and NOAA sample."""

import json
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, LogisticRegression
from extreme_train import regression, FULL, detect
from phase5_data import V

CUTOFF = "2026-10-01"


def match(d, sample):
    d = d.copy().reset_index(drop=True)
    clock = pd.to_datetime(d.stamp).dt.tz_localize("Asia/Kolkata")
    seconds = (clock - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    d["delta"] = np.nan
    d["passEnd"] = 0
    d["aod"] = np.nan
    for _, end, pub, cells in sorted(sample, key=lambda row: row[1]):
        if not cells or pub < end:
            continue
        possible = d[(seconds >= pub) & (seconds <= end + 86400)]
        i, n, aod = np.array(cells).T
        y, x = 6.05 + (i // 330) / 10, 66.05 + (i % 330) / 10
        for site, rows in possible.groupby("site"):
            lat, lon = rows.iloc[0][["latitude", "longitude"]]
            mask = 111.2 * np.hypot(y - lat, (x - lon) * np.cos(np.radians(lat))) <= 20
            if not mask.any():
                continue
            value = np.average(aod[mask], weights=n[mask])
            # Shrink old observations as the boundary layer and air mass change.
            d.loc[rows.index, "delta"] = (value - rows.aerosol_optical_depth).clip(
                -1.5, 1.5
            ) * np.exp(-(seconds[rows.index] - end) / 43200)
            d.loc[rows.index, "aod"] = value
            d.loc[rows.index, "passEnd"] = end
    return d


def predict(train, test):
    return np.maximum(0, regression("Expanded", train).predict(test[FULL]))


def context(d):
    return np.column_stack(
        [
            d.base / 100,
            d.aerosol_optical_depth,
            d.relative_humidity_2m / 100,
            np.log1p(d.boundary_layer_height) / 7,
            d.hourSin,
            d.hourCos,
            d.aod,
            d.delta,
            d.aod * (1 - d.relative_humidity_2m / 100),
            d.aod * (1 - np.log1p(d.boundary_layer_height) / 7),
        ]
    )


def correction(a, b):
    # One shared slope, zero intercept and equal total weight per station/pass.
    a = a.dropna(subset=["delta"])
    weights = 1 / a.groupby(["site", "passEnd"]).pm25.transform("size")
    slope = (
        Ridge(alpha=5, fit_intercept=False, positive=True)
        .fit(a[["delta"]], (a.pm25 - a.base).clip(-100, 100), sample_weight=weights)
        .coef_[0]
    )
    b = b.copy()
    b["candidate"] = (b.base + slope * b.delta.fillna(0)).clip(lower=0)
    idx = b.delta.notna()
    for name, width in [("control", 6), ("context", 10)]:
        model = Ridge(alpha=10).fit(
            context(a)[:, :width],
            (a.pm25 - a.base).clip(-100, 100),
            sample_weight=weights,
        )
        b[name] = b.base.copy()
        if idx.any():
            delta = model.predict(context(b[idx])[:, :width]).clip(-30, 30)
            b.loc[idx, name] = np.maximum(0, b.loc[idx, "base"] + delta)
    b["risk"] = b.base > 100
    days = sorted(a.date.unique())
    boundary = days[int(len(days) * 0.7)]
    calibrate = a[a.date >= boundary]
    train = a[
        (a.date < boundary)
        & (a.available < pd.Timestamp(boundary))
        & ~a.passEnd.isin(calibrate.passEnd)
    ]
    if train.pm25.gt(100).nunique() == 2 and idx.any():
        alarm = LogisticRegression(C=1).fit(
            context(train), train.pm25 > 100, sample_weight=weights.loc[train.index]
        )
        negatives = calibrate[calibrate.pm25 <= 100]
        budget = int((negatives.base > 100).sum())
        if len(negatives) > budget:
            cut = np.sort(alarm.decision_function(context(negatives)))[::-1][budget]
            b.loc[idx, "risk"] = alarm.decision_function(context(b[idx])) > cut
    return b, float(slope)


def report(d):
    out = {
        "hours": len(d),
        "cities": d.city.nunique(),
        "matched": int(d.delta.notna().sum()),
        "matchedPeaks": int(((d.pm25 > 100) & d.delta.notna()).sum()),
    }
    for key in ("base", "candidate", "control", "context"):
        error = abs(d.pm25 - d[key])
        high = error[d.pm25 > 100]
        out[key] = dict(
            mae=error.mean(),
            peak=high.mean() if len(high) else None,
            **detect(d.pm25, d[key] > 100)
        )
    out["detector"] = detect(d.pm25, d.risk)
    return out


def main():
    sample = json.loads((V.parents[1] / "sample.tmp").read_bytes())
    dev = pd.read_pickle(V / "dev.pkl")
    original = dev[dev.origin != "added"]
    early = original[
        (original.date < CUTOFF) & (original.available < pd.Timestamp(CUTOFF))
    ]
    fitted = match(original[original.date >= CUTOFF], sample)
    fitted["base"] = predict(early, fitted)
    other = match(dev[dev.origin == "added"], sample)
    assert set(other.city).isdisjoint(original.city)
    folds, frames = [], []
    for start in ["2026-11-02", "2026-11-10", "2026-11-18", "2026-11-26", "2026-12-04"]:
        end = str((pd.Timestamp(start) + pd.Timedelta(days=8)).date())
        b = other[(other.date >= start) & (other.date < end)].copy()

        def prior(df):
            return df[(df.date < start) & (df.available < pd.Timestamp(start))]

        a = prior(fitted)
        assert not set(a.passEnd[a.passEnd > 0]) & set(b.passEnd)
        b["base"] = predict(prior(original), b)
        result, slope = correction(a, b)
        folds.append(dict(start=start, slope=slope, **report(result)))
        frames.append(result)
    audit = match(pd.read_csv(V / "scored.csv"), sample)
    assert dev.available.max() < pd.Timestamp(audit.date.min())
    assert set(audit.city).isdisjoint(dev.city)
    assert not audit.duplicated(["site", "stamp"]).any()
    audit["base"] = audit.Regional
    check, slope = correction(fitted, audit)
    results = dict(
        swaths=len(sample),
        folds=folds,
        pooled=report(pd.concat(frames)),
        slope=slope,
        audit=report(check),
        matched=report(check.dropna(subset=["delta"])),
    )
    with open("research/viirs_results.json", "w") as file:
        json.dump(results, file, indent=2, allow_nan=False)
    for name in ("pooled", "audit", "matched"):
        print(name, results[name])


if __name__ == "__main__":
    main()
