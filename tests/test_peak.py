"""Temporal controls for station history. No network or local archive required."""

from datetime import date, datetime, timedelta
from pathlib import Path
import sys
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import peak_train as peak


def test_archive_cutoff(monkeypatch):
    day = date(2026, 4, 12)
    rows = []

    def listing(site, year):
        return {
            day
            - timedelta(days=lag): (
                "",
                datetime(2026, 4, 12, 1, 0) if lag == 4 else datetime(2026, 4, 11),
            )
            for lag in (0, 4, 8, 12, 16, 20, -4)
        }

    monkeypatch.setattr(peak, "index", listing)
    for lag in (0, 4, 8, 12, 16, 20, -4):
        for h in range(24):
            rows.append(
                dict(
                    site=100,
                    stamp=f"{day-timedelta(days=lag)}T{h:02d}:00",
                    pm25=lag * 10 if lag > 0 else 999,
                    **dict.fromkeys(peak.VARS, 2.0),
                )
            )
    raw = pd.DataFrame(rows)

    def check():
        d = peak.engineer(raw)
        return d[d.date == day].reset_index(drop=True)

    a = check()
    assert a.days.tolist() == [3] + [4] * 23
    assert a.profile.tolist() == [120] + [100] * 23
    raw.loc[raw.stamp >= "2026-04-12", "pm25"] = 0
    b = check()
    assert np.array_equal(a[peak.FEATURES], b[peak.FEATURES])


def test_history_quorum():
    assert peak.context([[(10, 10, 10, 10)] * 12], 10, 1, 1) is None
    assert set(peak.FEATURES).isdisjoint(
        {"site", "pm25", "cams", "held", "city", "slots"}
    )
