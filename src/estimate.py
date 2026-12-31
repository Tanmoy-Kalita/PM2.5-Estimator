"""Portable daily estimator. The public JS scorer consumes the same JSON."""

from datetime import date, datetime, timezone, timedelta
from math import cos, sin, pi, isfinite
import json, struct
from pathlib import Path
from functools import lru_cache


@lru_cache
def bundle():
    root = Path(__file__).resolve().parents[1] / "frontend"
    path = root / "public/study.json"
    return json.loads(
        (path if path.exists() else root / "dist/study.json").read_bytes()
    )


@lru_cache(maxsize=1)
def india_artifact():
    root = Path(__file__).resolve().parents[1] / "frontend"
    source = root / "public/india.json"
    return json.loads(
        (source if source.exists() else root / "dist/india.json").read_bytes()
    )


def vector(model, site, day, inputs):
    phase = (date.fromisoformat(day).month - 1) * pi / 6
    x = dict(inputs, sine=sin(phase), cosine=cos(phase))
    x.update({f"site_{s}": int(str(site) == str(s)) for s in model["sites"]})
    return [x[k] for k in model["order"]]


def score(model, values):
    if model["type"] == "ridge":
        return max(
            0.0,
            model["bias"]
            + sum(w * v for w, v in zip(model["weights"], values, strict=True)),
        )
    v = struct.unpack(f"{len(values)}f", struct.pack(f"{len(values)}f", *values))
    y = model["bias"]
    for tree in model["trees"]:
        node = tree
        while isinstance(node, list):
            node = node[2 if v[node[0]] <= node[1] else 3]
        y += node
    return max(0.0, y)


@lru_cache(maxsize=1)
def hourly_artifact():
    root = Path(__file__).resolve().parents[1] / "frontend"
    source = root / "public/hourly.json"
    return json.loads(
        (source if source.exists() else root / "dist/hourly.json").read_bytes()
    )


def hourly_estimate(site, stamp, inputs):
    model = hourly_artifact()["model"]
    t = datetime.fromisoformat(stamp)
    now = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None)
    if (
        not site.strip()
        or len(site) > 120
        or t.tzinfo is not None
        or t.isoformat(timespec="minutes") != stamp
        or t.minute
        or t > now
    ):
        raise ValueError(
            "Supply a location and YYYY-MM-DDTHH:00 in India up to the current hour."
        )
    if set(inputs) != set(model["required"]) or any(
        isinstance(v, bool)
        or not isinstance(v, (int, float))
        or not isfinite(v)
        or not 0 <= v <= (20 if k == "aerosol_optical_depth" else 100000)
        for k, v in inputs.items()
    ):
        raise ValueError("Provide the seven hourly predictors with valid units.")
    h = t.hour * pi / 12
    m = (t.month - 1) * pi / 6
    v = dict(
        inputs,
        hourSin=round(sin(h), 8),
        hourCos=round(cos(h), 8),
        monthSin=round(sin(m), 8),
        monthCos=round(cos(m), 8),
    )
    y = score(model, [v[k] for k in model["order"]])
    offset = model["radius"] * (y + 15)
    return dict(
        model="hourly",
        unit="µg/m³",
        estimate=y,
        lower=max(0, y - offset),
        upper=y + offset,
        outside=[
            k
            for k in model["required"]
            if not model["domain"][k][0] <= inputs[k] <= model["domain"][k][1]
        ],
    )


def estimate(data, site, day, inputs, source="station"):
    if source == "hourly":
        return hourly_estimate(site, day, inputs)
    if source not in {"grid", "india", "station"}:
        raise ValueError("Invalid source.")
    if source == "india":
        if not site.strip() or len(site) > 120 or set(inputs) != {"pm10"}:
            raise ValueError("Provide a station name and daily PM10 only.")
    elif str(site) not in data["stations"]:
        raise ValueError("Choose a supported station.")
    if (
        date.fromisoformat(day).isoformat() != day
        or date.fromisoformat(day)
        >= datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    ):
        raise ValueError("Use YYYY-MM-DD.")
    keys = data["gridKeys"] if source == "grid" else data["keys"]
    for k, v in inputs.items():
        if (
            k not in keys
            or not isinstance(v, (float, int))
            or isinstance(v, bool)
            or not isfinite(v)
            or not data["limits"][k][0] <= v <= data["limits"][k][1]
        ):
            raise ValueError("Invalid input or range: " + k)
    for name in (
        [source] if source in {"grid", "india"} else ["full", "particle", "gas"]
    ):
        model = india_artifact()["model"] if name == "india" else data["models"][name]
        if all(k in inputs for k in model["required"]):
            y = score(model, vector(model, site, day, inputs))
            offset = model["radius"] * (y + 15)
            return {
                "outside": [
                    k
                    for k in model["required"]
                    if not model["domain"][k][0] <= inputs[k] <= model["domain"][k][1]
                ],
                "estimate": y,
                "lower": max(0, y - offset),
                "upper": y + offset,
                "model": name,
                "unit": "µg/m³",
            }
    raise ValueError("Insufficient measurements.")
