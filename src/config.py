"""Shared constants, feature definitions, AQI breakpoints, and model hyperparameters."""

AQI_BREAKPOINTS = [
    (0.0,   12.0,   "Good",                           "aqi-good"),
    (12.1,  35.4,   "Moderate",                       "aqi-moderate"),
    (35.5,  55.4,   "Unhealthy for Sensitive Groups", "aqi-sensitive"),
    (55.5,  150.4,  "Unhealthy",                      "aqi-unhealthy"),
    (150.5, 250.4,  "Very Unhealthy",                 "aqi-very"),
    (250.5, 9999.0, "Hazardous",                      "aqi-hazardous"),
]

AQI_CATEGORY_ORDER = [
    "Good",
    "Moderate",
    "Unhealthy for Sensitive Groups",
    "Unhealthy",
    "Very Unhealthy",
    "Hazardous",
]

AQI_CATEGORY_COLORS = [
    "#00e400",
    "#ffff00",
    "#ff7e00",
    "#ff0000",
    "#8f3f97",
    "#7e0023",
]

ALL_FEATURES = [
    "NO2",
    "SO2",
    "CO",
    "O3",
    "Optical_Depth_047",
    "temperature_2m",
    "RelativeHumidity",
    "WindSpeed",
]

TARGET = "PM2.5"

BEST_PARAMS = {
    "RF": dict(
        n_estimators=200,
        max_depth=20,
        min_samples_split=2,
        min_samples_leaf=1,
        random_state=42,
    ),
    "XGBoost": dict(
        n_estimators=200,
        max_depth=7,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
    ),
    "SVM": dict(C=10, gamma=0.1, epsilon=0.1, kernel="rbf"),
    "KNN": dict(n_neighbors=5, weights="distance", algorithm="auto"),
    "LightGBM": dict(
        n_estimators=200,
        max_depth=7,
        learning_rate=0.1,
        num_leaves=31,
        random_state=42,
        verbose=-1,
    ),
    "CatBoost": dict(
        iterations=200,
        depth=7,
        learning_rate=0.1,
        random_state=42,
        verbose=0,
    ),
}

ML_MODEL_NAMES = ["RF", "XGBoost", "SVM", "KNN", "LightGBM", "CatBoost"]
