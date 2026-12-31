"""Shared constants, feature definitions, AQI breakpoints, and model hyperparameters."""

AQI_BREAKPOINTS = [
    (0,30,"Good","aqi-good"),
    (31,60,"Satisfactory","aqi-moderate"),
    (61,90,"Moderately polluted","aqi-sensitive"),
    (91,120,"Poor","aqi-unhealthy"),
    (121,250,"Very poor","aqi-very"),
    (251,float("inf"),"Severe","aqi-hazardous"),
]
AQI_CATEGORY_ORDER = [row[2] for row in AQI_BREAKPOINTS]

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
    "aerosol_optical_depth",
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
