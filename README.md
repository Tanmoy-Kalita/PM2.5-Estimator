---
title: PM2.5 Concentration Estimator
emoji: 🌫️
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8501
---

# PM2.5 Estimator

A responsive React and FastAPI website for exploring PM2.5 data and evaluating machine learning, deep learning, ensemble, and hybrid models.

## Run locally with Docker

```powershell
docker compose up -d --build
```

Open http://localhost:8501. Docker publishes the port to the local machine only. Stop the service with `docker compose down`.

## Develop locally

Use Python 3.11 and Node.js 22 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload --port 8501
```

In a second terminal:

```powershell
npm.cmd ci --prefix frontend
npm.cmd run dev --prefix frontend
```

Open http://localhost:5173. Vite proxies API requests to the backend on port 8501.

## Features

- Search for a location and load Open-Meteo air quality and weather history.
- Upload a CSV with `NO2`, `SO2`, `CO`, `O3`, `Optical_Depth_047`, `temperature_2m`, `RelativeHumidity`, `WindSpeed`, and `PM2.5` columns. A `Date` column is optional and enables chronological evaluation.
- Train machine learning, dense neural network, LSTM, ensemble, and hybrid models.
- Compare R², RMSE, MAE, weighted AQI F1, category matches, and cross-validation results.
- Explore time series, correlations, AQI distributions, and records. Export data and results as CSV.

## Architecture

- `frontend/` contains the React, Vite, and Recharts website.
- `api/main.py` serves the API and built website.
- `api/worker.py` runs training in an isolated process. One job runs at a time.
- `src/` contains data loading, model training, evaluation, and AQI helpers.

Datasets and results are held in memory and expire after one hour. Restarting the server clears them. Training is resource intensive, especially ensembles and neural networks. The API documentation is available at http://localhost:8501/docs.

Data is provided by [Open-Meteo](https://open-meteo.com/). Consult its terms before commercial use.
