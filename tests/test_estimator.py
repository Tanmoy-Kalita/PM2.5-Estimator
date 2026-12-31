import csv, io, json, time
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from api.main import app, datasets, jobs, bundle, ALL_FEATURES
from src.estimate import estimate
from src.aqi import pm25_to_aqi
from src.data_loader import load_csv_data
from src import models
import numpy as np
import pandas as pd

client = TestClient(app)
study = bundle()
row = study["samples"][0]


def payload():
    return dict(
        site=row["site"], date=row["date"], inputs={k: row[k] for k in study["keys"]}
    )


@pytest.mark.parametrize(
    "measurements",
    [
        {"pm10": 0},
        {"pm10": 500},
        payload()["inputs"],
        {"temperature": -5, "o3": 0, "relativehumidity": 100},
        dict(zip(study["gridKeys"], [44, 22, 80, 300])),
    ],
)
def test_parity(measurements):
    body = payload()
    body["inputs"] = measurements
    if "grid_pm10" in measurements:
        body["source"] = "grid"
    actual = client.post("/predict", json=body)
    assert actual.status_code == 200, actual.text
    expected = estimate(
        study, body["site"], body["date"], body["inputs"], body.get("source", "station")
    )
    assert (
        actual.json() == expected
        and 0 <= expected["lower"] <= expected["estimate"] <= expected["upper"]
    )


@pytest.mark.parametrize(
    "change",
    [{"inputs": {"pm10": v}} for v in [-1, 501, None, "13", False]]
    + [
        {"inputs": {}},
        {"inputs": {"pm25": 20}},
        {"inputs": {"pm10": 20, "relativehumidity": 101}},
        {"site": "unknown"},
        {"date": "2026-02-30"},
        {"pm25": 18},
        {"source": "x"},
    ],
)
def test_bad(change):
    assert client.post("/predict", json={**payload(), **change}).status_code == 422


@pytest.mark.parametrize("url", ["/predict", "/api/datasets/live", "/api/jobs"])
@pytest.mark.parametrize("body", ["", "{", "null", "{}", '{"x":NaN}', "[]"])
def test_malformed(url, body):
    assert (
        client.post(
            url, content=body, headers={"Content-Type": "application/json"}
        ).status_code
        == 422
    )


def test_india():
    req = dict(site="Ranchi", source="india", date="2026-11-10", inputs={"pm10": 115})
    actual = client.post("/predict", json=req)
    assert actual.status_code == 200
    assert actual.json() == estimate(
        study, "Ranchi", req["date"], req["inputs"], "india"
    )
    for inputs in [{"pm10": 1, "pm25": 1}, {"pm10": 501}, {"pm10": -1}, {"o3": 30}, {}]:
        assert (
            client.post("/predict", json={**req, "inputs": inputs}).status_code == 422
        )
    assert client.post("/predict", json={**req, "site": " "}).status_code == 422


def test_hourly():
    x = dict(
        pm10=111,
        nitrogen_dioxide=18,
        sulphur_dioxide=10,
        carbon_monoxide=540,
        ozone=32,
        dust=45,
        aerosol_optical_depth=0.57,
    )
    req = dict(site="Kolkata", date="2026-09-30T14:00", source="hourly", inputs=x)
    actual = client.post("/predict", json=req)
    assert actual.status_code == 200
    assert actual.json() == estimate(study, req["site"], req["date"], x, "hourly")
    for bad in [
        dict(inputs={**x, "pm25": 45}),
        dict(inputs={**x, "dust": -1}),
        dict(inputs={**x, "ozone": None}),
        dict(inputs={}),
        dict(date="2099-10-01T12:00"),
        dict(date="2026-01-02T02:30"),
        dict(date="2026-01-02T02:00Z"),
    ]:
        assert client.post("/predict", json={**req, **bad}).status_code == 422


def test_config():
    for url in ["/health", "/api/health"]:
        assert client.get(url).json()["study"] == study["sha256"]
    assert client.get("/api/config").json()["features"] == ALL_FEATURES
    for path in ["/api/jobs/invalid", "/api/datasets/invalid/csv"]:
        assert client.get(path).status_code == 404
    for origin, code in [
        ("http://localhost:5173", 200),
        ("https://example.invalid", 400),
    ]:
        assert (
            client.options(
                "/predict",
                headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
            ).status_code
            == code
        )
    assert client.get("/predict").status_code == 405


def frame():
    df = pd.DataFrame({k: np.linspace(1, 50, 60) for k in ALL_FEATURES + ["PM2.5"]})
    df["aerosol_optical_depth"] /= 100
    df["Date"] = pd.date_range("2025-01-01", periods=len(df))
    return df


def test_live():
    assert client.get("/api/locations?q=x").status_code == 422
    with patch("api.main.search_locations", return_value=([{"name": "Pune"}], None)):
        assert (
            client.get("/api/locations?q=Pune").json()["locations"][0]["name"] == "Pune"
        )
    with patch("api.main.search_locations", return_value=([], "Unavailable")):
        assert client.get("/api/locations?q=test").status_code == 503
    req = {"lat": 90, "lon": -180, "name": "Pune"}
    assert client.post("/api/datasets/live", json={**req, "lat": 91}).status_code == 422
    with patch("api.main.fetch_realtime_data", return_value=({"pm25": 3}, frame())):
        assert (
            client.post("/api/datasets/live", json=req).json()["summary"]["count"] == 60
        )
    with patch("api.main.fetch_realtime_data", side_effect=TimeoutError):
        assert client.post("/api/datasets/live", json=req).status_code == 503


def test_csv_jobs():
    path = "/api/datasets/csv"

    def send(df):
        return client.post(path, content=df.to_csv(index=False).encode())

    for raw in [b"", b"bad,data", b"\xff\x00", b"no2,pm25\n1,3"]:
        assert client.post(path, content=raw).status_code == 422
    assert client.post(path, content=b"x" * (10 * 1024 * 1024 + 1)).status_code == 413
    for k, value in [
        ("Date", "not-a-date"),
        ("PM2.5", np.nan),
        ("NO2", -2),
        ("RelativeHumidity", 101),
        ("SO2", np.inf),
        ("CO", 1e300),
        ("temperature_2m", 999),
        ("PM2.5", 500000),
        ("aerosol_optical_depth", 11),
    ]:
        df = frame()
        if k == "Date":
            df[k] = df[k].astype(str)
        df.loc[4, k] = value
        assert send(df).status_code == 422
    df = frame()
    df.loc[3, "PM2.5"] = np.nan
    assert pd.isna(load_csv_data(io.StringIO(df.to_csv(index=False))).loc[3, "PM2.5"])
    assert send(pd.concat([frame(), frame()])).status_code == 422
    assert send(frame().iloc[:19]).status_code == 422
    key = send(frame()).json()["id"]
    assert "PM2.5" in client.get(f"/api/datasets/{key}/csv").text
    assert client.post("/api/jobs", json={"dataset_id": "invalid"}).status_code == 404
    job = {"dataset_id": key, "run_ml": False, "run_dl": False}
    assert client.post("/api/jobs", json=job).status_code == 422
    with patch("api.main.executor.submit"):
        job["run_ml"] = True
        created = client.post("/api/jobs", json=job)
        assert created.status_code == 202
        key = created.json()["id"]
        assert client.get("/api/jobs/" + key).json()["status"] == "queued"
        del jobs[key]


@pytest.mark.parametrize("size", [20, 23, 30, 60])
def test_training_dates(size):
    from sklearn.model_selection import KFold, TimeSeriesSplit, train_test_split
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import r2_score, mean_squared_error
    from sklearn.linear_model import LinearRegression
    from unittest.mock import MagicMock

    libs = locals().copy()
    libs.update(tf=MagicMock(), EarlyStopping=MagicMock())
    seen = []

    class Track(LinearRegression):
        def fit(self, X, y):
            assert len(X) >= models.BEST_PARAMS["KNN"]["n_neighbors"]
            self.last = max(X.index)
            return super().fit(X, y)

        def predict(self, X):
            assert min(X.index) > self.last
            seen.extend(X.index)
            return super().predict(X)

    with patch.object(models, "load_ml_libs", return_value=libs), patch.object(
        models, "_make_model", return_value=Track()
    ):
        models.run_training_pipeline(
            frame().iloc[:size], False, False, False, False, True, 2, 8
        )
    assert seen and max(seen) < int(size * 0.8)


def test_extreme_csv_before_summaries():
    df = frame()
    df["PM2.5"] = 1e308
    res = client.post("/api/datasets/csv", content=df.to_csv(index=False).encode())
    assert res.status_code == 422 and "PM2.5" in res.json()["detail"]


def test_bands():
    assert [pm25_to_aqi(i)[0] for i in [0, 30.5, 61, 91, 121, 251]] == [
        "Good",
        "Satisfactory",
        "Moderately polluted",
        "Poor",
        "Very poor",
        "Severe",
    ]


def test_dates_and_selection():
    for a, b, c, d in study["folds"]:
        assert a < b < c < d < study["cutoff"]
    for k, r in study["results"].items():
        assert len(r["stats"][r["chosen"]]["folds"]) == 5
        assert r["chosen"] == min(
            ["Boosting", "Ridge"], key=lambda n: r["stats"][n]["mae"][0]
        )
        assert (
            "pm25" not in study["models"][k]["order"]
            and "grid_pm2_5" not in study["models"][k]["order"]
        )
