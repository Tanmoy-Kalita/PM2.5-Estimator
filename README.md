---
title: PM2.5 Concentration Estimator
emoji: 🌫️
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8501
pinned: false
---

# PM2.5 Concentration Estimator

A modular **Streamlit** web app that estimates and benchmarks `PM2.5` (µg/m³) from satellite/atmospheric gas and meteorological features using **ML**, **Deep Learning**, **Ensemble**, and **Hybrid** models.

## Features
- **Real-Time Mode:** Worldwide city autocomplete + live reading and ~1 year of daily history via Open-Meteo APIs (no API key required).
- **Upload CSV Mode:** Analyze your own historical dataset offline.
- **15 Models (leak-free chronological pipeline):**
  - ML: Random Forest, XGBoost, SVM (`SVR`), KNN, LightGBM, CatBoost
  - Deep Learning: SNN, LSTM (`TensorFlow CPU`)
  - Ensembles: Bagging, Voting, Stacking (expanding-window OOF), Blending
  - Hybrids: RF-LSTM, XGBoost-LSTM, SVM-LSTM (expanding-window OOF)
- **5-Fold Time-Series CV**, **US EPA AQI classification**, **interactive comparison tables**, and **CSV exports**.

## Project Structure
```text
├── app.py                 # Thin Streamlit entrypoint
├── src/                   # Core logic (config, AQI, data loader, models, metrics, plots, styles)
├── ui/                    # Streamlit UI (sidebar, landing page, 5 dashboard tabs)
├── Dockerfile             # Production Docker image (port 8501)
├── docker-compose.yml     # Local / VPS one-command deploy
└── requirements.txt       # Python dependencies (uses tensorflow-cpu)
```

## Run Locally with Docker
```bash
docker compose up --build
```
Open `http://localhost:8501`.

## Deploy on Hugging Face Spaces (Docker SDK)
1. Create a new Space at [huggingface.co/new-space](https://huggingface.co/new-space).
2. Choose **SDK: Docker** (Blank template) and **CPU Basic (2 vCPU, 16 GB RAM)**.
3. Push this repository to the Space's Git remote (or connect/mirror it). The YAML header above configures `sdk: docker` and `app_port: 8501` automatically.

> **Note:** On free Hugging Face accounts, Docker compute Spaces may require a **PRO** plan (\$9/mo) depending on account eligibility, and free `cpu-basic` Spaces sleep after 48 hours of inactivity.
