"""FastAPI application and bounded, process-isolated training jobs."""

import io
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.aqi import pm25_to_aqi
from src.config import ALL_FEATURES, AQI_CATEGORY_ORDER, TARGET
from src.data_loader import fetch_realtime_data, load_csv_data, search_locations

log = logging.getLogger("pm25")
app = FastAPI(title="PM2.5 Estimator API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
lock = threading.RLock()
datasets = OrderedDict()
jobs = OrderedDict()
executor = ThreadPoolExecutor(max_workers=1)
ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 10 * 1024 * 1024


def prune():
    cutoff = time.time() - 3600
    for key in list(datasets):
        if datasets[key]["created"] < cutoff:
            del datasets[key]
    for key in list(jobs):
        if jobs[key].get("finished", jobs[key]["created"]) < cutoff and jobs[key]["status"] in ("complete", "failed"):
            del jobs[key]
    finished = [key for key, job in jobs.items() if job["status"] in ("complete", "failed")]
    for key in finished[:-12]:
        del jobs[key]


def records(df):
    return json.loads(df.to_json(orient="records", date_format="iso", double_precision=8))


def store_dataset(df, name, source, live=None):
    missing = [c for c in ALL_FEATURES + [TARGET] if c not in df]
    if missing:
        raise HTTPException(422, detail="Missing columns: " + ", ".join(missing))
    if len(df) < 20 or len(df) > 10000:
        raise HTTPException(422, detail="Provide between 20 and 10,000 valid rows.")
    df = df.copy()
    for col in ALL_FEATURES + [TARGET]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        df[col] = df[col].replace([np.inf, -np.inf], np.nan)
    if df[ALL_FEATURES + [TARGET]].isna().any().any():
        raise HTTPException(422, detail="Dataset contains missing or non-finite numeric values.")
    if (df[TARGET] < 0).any():
        raise HTTPException(422, detail="PM2.5 values must be non-negative.")
    if "Date" in df and df["Date"].isna().any():
        raise HTTPException(422, detail="Date contains invalid values.")
    values = df[TARGET]
    if live:
        live = {
            key: (value.item() if isinstance(value, np.generic) else value)
            for key, value in live.items()
        }
        live = {
            key: (None if isinstance(value, float) and not np.isfinite(value) else value)
            for key, value in live.items()
        }
    counts = values.map(lambda v: pm25_to_aqi(v)[0]).value_counts()
    corr = df[ALL_FEATURES + [TARGET]].corr().round(3)
    payload = {
        "name": name[:80], "source": source, "live": live,
        "features": ALL_FEATURES, "rows": records(df[["Date"] + ALL_FEATURES + [TARGET]] if "Date" in df else df[ALL_FEATURES + [TARGET]]),
        "summary": {
            "count": len(df), "mean": round(float(values.mean()), 2),
            "max": round(float(values.max()), 2), "min": round(float(values.min()), 2),
            "category": pm25_to_aqi(values.mean())[0],
            "start": df["Date"].min().strftime("%Y-%m-%d") if "Date" in df else None,
            "end": df["Date"].max().strftime("%Y-%m-%d") if "Date" in df else None,
        },
        "distribution": [{"category": c, "count": int(counts.get(c, 0))} for c in AQI_CATEGORY_ORDER],
        "correlation": {"labels": list(corr.columns), "values": json.loads(corr.to_json())},
    }
    key = uuid.uuid4().hex
    payload["id"] = key
    with lock:
        prune()
        datasets[key] = {"df": df, "payload": payload, "created": time.time()}
        while len(datasets) > 12:
            datasets.popitem(last=False)
    return payload


def get_dataset(key):
    with lock:
        prune()
        item = datasets.get(key)
        if item is None:
            raise HTTPException(404, detail="Dataset expired. Load it again.")
        return item


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return {"features": ALL_FEATURES, "target": TARGET, "categories": AQI_CATEGORY_ORDER}


@app.get("/api/locations")
def locations(q: str = Query(min_length=2, max_length=100)):
    results, error = search_locations(q)
    if error:
        raise HTTPException(503, detail=error)
    return {"locations": results}


class LiveRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    name: str = Field(min_length=1, max_length=80)


@app.post("/api/datasets/live")
def live_dataset(body: LiveRequest):
    try:
        live, df = fetch_realtime_data(body.lat, body.lon)
    except Exception as exc:
        log.warning("Open-Meteo request failed: %s", exc)
        raise HTTPException(503, detail="Open-Meteo data is unavailable. Please try again.") from exc
    return store_dataset(df, body.name, "live", {**live, "lat": body.lat, "lon": body.lon})


@app.post("/api/datasets/csv")
async def csv_dataset(request: Request, name: str = Query(default="Uploaded dataset", max_length=80)):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_BYTES:
            raise HTTPException(413, detail="CSV must be smaller than 10 MB.")
    try:
        df = load_csv_data(io.BytesIO(body))
    except Exception as exc:
        raise HTTPException(422, detail="Unable to read this CSV file.") from exc
    return store_dataset(df, name, "csv")


@app.get("/api/datasets/{key}/csv")
def download_dataset(key: str):
    df = get_dataset(key)["df"]
    return Response(df.to_csv(index=False), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="pm25-data.csv"'})


class TrainingRequest(BaseModel):
    dataset_id: str
    run_ml: bool = True
    run_dl: bool = False
    run_ens: bool = False
    run_hyb: bool = False
    run_kfold: bool = False
    dl_epochs: int = Field(default=50, ge=1, le=200)
    dl_batch_size: int = Field(default=32, ge=8, le=128)


def run_job(key, rows, settings):
    with lock:
        jobs[key].update(status="running", message="Starting training process")
    try:
        with tempfile.TemporaryDirectory(prefix="pm25-job-") as tmp:
            folder = Path(tmp)
            (folder / "input.json").write_text(json.dumps({"rows": rows, "settings": settings}), encoding="utf-8")
            env = os.environ.copy()
            env.update({"OMP_NUM_THREADS": "2", "TF_NUM_INTRAOP_THREADS": "2",
                        "TF_NUM_INTEROP_THREADS": "1", "TF_CPP_MIN_LOG_LEVEL": "2",
                        "OPENBLAS_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"})
            with (folder / "worker.log").open("w", encoding="utf-8") as output:
                process = subprocess.Popen([sys.executable, "-m", "api.worker", str(folder)],
                                           cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT)
                deadline = time.monotonic() + 7200
                while process.poll() is None:
                    if time.monotonic() > deadline:
                        process.kill()
                        process.wait()
                        raise TimeoutError("Training exceeded the two-hour limit.")
                    progress = folder / "progress.json"
                    if progress.exists():
                        try:
                            message = json.loads(progress.read_text(encoding="utf-8"))["message"]
                            with lock:
                                jobs[key]["message"] = message
                        except (OSError, ValueError):
                            pass
                    time.sleep(0.5)
            if process.returncode != 0 or not (folder / "result.json").exists():
                log.error("Training worker failed: %s", (folder / "worker.log").read_text(encoding="utf-8", errors="replace")[-4000:])
                raise RuntimeError("Training failed. Check the server logs and dataset.")
            result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        with lock:
            jobs[key].update(status="complete", message="Analysis complete", result=result, finished=time.time())
    except Exception as exc:
        log.exception("Training job failed")
        with lock:
            jobs[key].update(status="failed", message=str(exc), finished=time.time())


@app.post("/api/jobs", status_code=202)
def create_job(body: TrainingRequest):
    dataset = get_dataset(body.dataset_id)
    settings = body.model_dump(exclude={"dataset_id"})
    if not any(settings[k] for k in ("run_ml", "run_dl", "run_ens", "run_hyb", "run_kfold")):
        raise HTTPException(422, detail="Select at least one model family or cross-validation.")
    key = uuid.uuid4().hex
    with lock:
        prune()
        if sum(j["status"] in ("queued", "running") for j in jobs.values()) >= 3:
            raise HTTPException(429, detail="Training queue is full. Try again later.")
        jobs[key] = {"id": key, "dataset_id": body.dataset_id, "status": "queued",
                     "message": "Waiting for training worker", "created": time.time()}
        rows = records(dataset["df"][(["Date"] if "Date" in dataset["df"] else []) + ALL_FEATURES + [TARGET]])
        executor.submit(run_job, key, rows, settings)
        return jobs[key].copy()


@app.get("/api/jobs/{key}")
def get_job(key: str):
    with lock:
        prune()
        if key not in jobs:
            raise HTTPException(404, detail="Training job expired.")
        return jobs[key].copy()


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="website")
