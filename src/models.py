"""Lazy-loaded ML/DL/Ensemble/Hybrid model builders and training pipeline."""

import numpy as np
import pandas as pd
from contextlib import nullcontext
from functools import lru_cache

from src.config import ALL_FEATURES, BEST_PARAMS, ML_MODEL_NAMES, TARGET
from src.metrics import eval_regression


@lru_cache(maxsize=1)
def load_ml_libs() -> dict:
    """Lazily import heavy ML/DL libraries once per training process."""
    from catboost import CatBoostRegressor
    from lightgbm import LGBMRegressor
    from sklearn.ensemble import (
        BaggingRegressor,
        RandomForestRegressor,
        StackingRegressor,
        VotingRegressor,
    )
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_squared_error, r2_score
    from sklearn.model_selection import KFold, TimeSeriesSplit, train_test_split
    from sklearn.neighbors import KNeighborsRegressor
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVR
    import tensorflow as tf
    from tensorflow.keras.callbacks import EarlyStopping
    from tensorflow.keras.layers import LSTM, Dense, Dropout
    from tensorflow.keras.models import Sequential
    from tensorflow.keras.optimizers import Adam
    from xgboost import XGBRegressor

    return {
        "CatBoostRegressor": CatBoostRegressor,
        "LGBMRegressor": LGBMRegressor,
        "BaggingRegressor": BaggingRegressor,
        "RandomForestRegressor": RandomForestRegressor,
        "StackingRegressor": StackingRegressor,
        "VotingRegressor": VotingRegressor,
        "Ridge": Ridge,
        "mean_squared_error": mean_squared_error,
        "r2_score": r2_score,
        "KFold": KFold,
        "TimeSeriesSplit": TimeSeriesSplit,
        "train_test_split": train_test_split,
        "KNeighborsRegressor": KNeighborsRegressor,
        "make_pipeline": make_pipeline,
        "StandardScaler": StandardScaler,
        "SVR": SVR,
        "tf": tf,
        "EarlyStopping": EarlyStopping,
        "LSTM": LSTM,
        "Dense": Dense,
        "Dropout": Dropout,
        "Sequential": Sequential,
        "Adam": Adam,
        "XGBRegressor": XGBRegressor,
    }


def _make_model(name: str, libs: dict):
    """Instantiate an ML model; scale features for distance/kernel models (SVM, KNN)."""
    p = BEST_PARAMS[name]
    if name == "RF":
        return libs["RandomForestRegressor"](**p)
    if name == "XGBoost":
        return libs["XGBRegressor"](**p)
    if name == "SVM":
        return libs["make_pipeline"](libs["StandardScaler"](), libs["SVR"](**p))
    if name == "KNN":
        return libs["make_pipeline"](libs["StandardScaler"](), libs["KNeighborsRegressor"](**p))
    if name == "LightGBM":
        return libs["LGBMRegressor"](**p)
    if name == "CatBoost":
        return libs["CatBoostRegressor"](**p, allow_writing_files=False)
    raise ValueError(f"Unknown model name: {name}")


def _create_snn(input_dim: int, libs: dict):
    model = libs["Sequential"]([
        libs["Dense"](64, activation="relu", input_dim=input_dim),
        libs["Dropout"](0.2),
        libs["Dense"](32, activation="relu"),
        libs["Dropout"](0.2),
        libs["Dense"](16, activation="relu"),
        libs["Dense"](1, activation="linear"),
    ])
    model.compile(optimizer=libs["Adam"](0.001), loss="mse")
    return model


def _create_lstm(input_dim: int, libs: dict):
    model = libs["Sequential"]([
        libs["LSTM"](50, activation="tanh", input_shape=(1, input_dim), return_sequences=True),
        libs["Dropout"](0.2),
        libs["LSTM"](25, activation="tanh"),
        libs["Dropout"](0.2),
        libs["Dense"](12, activation="relu"),
        libs["Dense"](1, activation="linear"),
    ])
    model.compile(optimizer=libs["Adam"](0.001), loss="mse")
    return model


def run_training_pipeline(
    df: pd.DataFrame,
    run_ml: bool,
    run_dl: bool,
    run_ens: bool,
    run_hyb: bool,
    run_kfold: bool,
    dl_epochs: int,
    dl_batch_size: int,
    progress=None,
) -> dict:
    """Train selected model families and return metrics, predictions, and CV results."""
    def stage(label):
        if progress:
            progress(label)
        return nullcontext()

    stage("Loading model libraries")
    libs = load_ml_libs()
    train_test_split = libs["train_test_split"]
    StandardScaler = libs["StandardScaler"]
    r2_score = libs["r2_score"]
    mse_fn = libs["mean_squared_error"]
    KFold = libs["KFold"]
    TimeSeriesSplit = libs["TimeSeriesSplit"]
    tf = libs["tf"]

    np.random.seed(42)
    tf.random.set_seed(42)

    # Sort chronologically when a Date column exists to prevent future-to-past data leakage
    has_date = "Date" in df.columns
    if has_date:
        df_sorted = df.sort_values("Date").reset_index(drop=True)
    else:
        df_sorted = df.reset_index(drop=True)
        cv_splitter = KFold(n_splits=5, shuffle=True, random_state=42)

    X = df_sorted[ALL_FEATURES].copy()
    y = df_sorted[TARGET].copy()

    # Chronological 80/20 split when Date is present (no future rows in training set)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, shuffle=(not has_date), random_state=None if has_date else 42
    )
    if has_date:
        # With 18 training days, the default initial window contains just
        # three rows. Reserve enough for KNN in both stacking and CV.
        n = len(X_train)
        min_rows = BEST_PARAMS["KNN"]["n_neighbors"]
        window = min(n // 6, (n - min_rows) // 5)
        cv_splitter = TimeSeriesSplit(n_splits=5, test_size=window)
    scaler_X = StandardScaler()
    scaler_y = StandardScaler()
    X_train_sc = scaler_X.fit_transform(X_train)
    X_test_sc = scaler_X.transform(X_test)
    y_train_sc = scaler_y.fit_transform(y_train.values.reshape(-1, 1)).flatten()

    es = libs["EarlyStopping"](monitor="loss", patience=10, restore_best_weights=True)

    all_results: dict = {}
    pred_store: dict = {}

    if run_ml:
        with stage("Training ML Models..."):
            for i, name in enumerate(ML_MODEL_NAMES):
                model = _make_model(name, libs)
                model.fit(X_train, y_train)
                yp = model.predict(X_test)
                pred_store[name] = yp
                all_results[name] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))
                stage(f"Trained {name} ({i + 1}/{len(ML_MODEL_NAMES)})")

    if run_dl:
        X_tr_l = X_train_sc.reshape(X_train_sc.shape[0], 1, X_train_sc.shape[1])
        X_te_l = X_test_sc.reshape(X_test_sc.shape[0], 1, X_test_sc.shape[1])
        with stage("Training SNN..."):
            snn = _create_snn(X_train_sc.shape[1], libs)
            snn.fit(X_train_sc, y_train_sc, epochs=dl_epochs, batch_size=dl_batch_size, callbacks=[es], verbose=0)
            yp = scaler_y.inverse_transform(snn.predict(X_test_sc, verbose=0))
            pred_store["SNN"] = yp
            all_results["SNN"] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))

        with stage("Training LSTM..."):
            lstm_model = _create_lstm(X_train_sc.shape[1], libs)
            lstm_model.fit(X_tr_l, y_train_sc, epochs=dl_epochs, batch_size=dl_batch_size, callbacks=[es], verbose=0)
            yp = scaler_y.inverse_transform(lstm_model.predict(X_te_l, verbose=0))
            pred_store["LSTM"] = yp
            all_results["LSTM"] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))

    if run_ens:
        with stage("Training Ensemble Methods..."):
            for ename, estimator in [
                (
                    "Bagging",
                    libs["BaggingRegressor"](
                        estimator=_make_model("RF", libs),
                        n_estimators=10,
                        random_state=42,
                    ),
                ),
                (
                    "Voting",
                    libs["VotingRegressor"](estimators=[
                        ("rf", _make_model("RF", libs)),
                        ("xgb", _make_model("XGBoost", libs)),
                        ("lgbm", _make_model("LightGBM", libs)),
                    ]),
                ),
            ]:
                estimator.fit(X_train, y_train)
                yp = estimator.predict(X_test)
                pred_store[ename] = yp
                all_results[ename] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))

            # Stacking: use manual expanding-window OOF when chronological to avoid
            # sklearn's cross_val_predict partition restriction with TimeSeriesSplit.
            stack_base_names = ["RF", "XGBoost", "LightGBM", "CatBoost", "KNN"]
            if has_date:
                stack_oof_idx = []
                stack_oof_rows = []
                for tr_idx, val_idx in cv_splitter.split(X_train):
                    fold_preds = []
                    for bname in stack_base_names:
                        bm = _make_model(bname, libs)
                        bm.fit(X_train.iloc[tr_idx], y_train.iloc[tr_idx])
                        fold_preds.append(bm.predict(X_train.iloc[val_idx]).reshape(-1, 1))
                    stack_oof_idx.extend(val_idx.tolist())
                    stack_oof_rows.append(np.hstack(fold_preds))

                meta_X_tr = np.vstack(stack_oof_rows)
                meta_y_tr = y_train.iloc[stack_oof_idx]

                test_cols = []
                for bname in stack_base_names:
                    bm = _make_model(bname, libs)
                    bm.fit(X_train, y_train)
                    test_cols.append(bm.predict(X_test).reshape(-1, 1))
                meta_X_te = np.hstack(test_cols)

                stack_meta = libs["Ridge"]()
                stack_meta.fit(meta_X_tr, meta_y_tr)
                yp = stack_meta.predict(meta_X_te)
            else:
                stacker = libs["StackingRegressor"](
                    estimators=[(bname.lower(), _make_model(bname, libs)) for bname in stack_base_names],
                    final_estimator=libs["Ridge"](),
                    cv=cv_splitter,
                )
                stacker.fit(X_train, y_train)
                yp = stacker.predict(X_test)
            pred_store["Stacking"] = yp
            all_results["Stacking"] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))

            # Chronological holdout split for blending meta-learner when Date is present
            Xb_tr, Xb_val, yb_tr, yb_val = train_test_split(
                X_train, y_train, test_size=0.2, shuffle=(not has_date), random_state=None if has_date else 42
            )
            btr, bte = [], []
            for base_name in ["RF", "XGBoost", "LightGBM"]:
                mdl = _make_model(base_name, libs)
                mdl.fit(Xb_tr, yb_tr)
                btr.append(mdl.predict(Xb_val).reshape(-1, 1))
                bte.append(mdl.predict(X_test).reshape(-1, 1))
            meta = libs["Ridge"]()
            meta.fit(np.hstack(btr), yb_val)
            yp = meta.predict(np.hstack(bte))
            pred_store["Blending"] = yp
            all_results["Blending"] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))

    if run_hyb:
        # Use strictly out-of-fold / expanding-window predictions so the LSTM never sees in-sample or future targets
        n_splits = min(5, max(2, len(X_train) // 5))
        hyb_splitter = TimeSeriesSplit(n_splits=n_splits) if has_date else KFold(n_splits=n_splits, shuffle=True, random_state=42)

        def _train_hybrid(base_name: str):
            oof_indices = []
            oof_values = []
            for tr_idx, val_idx in hyb_splitter.split(X_train):
                base_fold = _make_model(base_name, libs)
                base_fold.fit(X_train.iloc[tr_idx], y_train.iloc[tr_idx])
                oof_indices.extend(val_idx.tolist())
                oof_values.extend(base_fold.predict(X_train.iloc[val_idx]).tolist())

            oof_idx_arr = np.array(oof_indices)
            oof_preds = np.array(oof_values).reshape(-1, 1)

            base_full = _make_model(base_name, libs)
            base_full.fit(X_train, y_train)
            test_preds = base_full.predict(X_test).reshape(-1, 1)

            meta_scaler = StandardScaler()
            oof_sc = meta_scaler.fit_transform(oof_preds)
            test_sc = meta_scaler.transform(test_preds)

            Xh_tr = np.hstack([X_train_sc[oof_idx_arr], oof_sc]).reshape(-1, 1, X_train_sc.shape[1] + 1)
            yh_tr = y_train_sc[oof_idx_arr]
            Xh_te = np.hstack([X_test_sc, test_sc]).reshape(-1, 1, X_test_sc.shape[1] + 1)

            m = libs["Sequential"]([
                libs["LSTM"](50, activation="tanh", input_shape=(1, Xh_tr.shape[2])),
                libs["Dropout"](0.2),
                libs["Dense"](25, activation="relu"),
                libs["Dense"](1, activation="linear"),
            ])
            m.compile(optimizer=libs["Adam"](0.001), loss="mse")
            m.fit(Xh_tr, yh_tr, epochs=dl_epochs, batch_size=dl_batch_size, callbacks=[es], verbose=0)
            return scaler_y.inverse_transform(m.predict(Xh_te, verbose=0))

        for hname, base_name in [
            ("RF-LSTM", "RF"),
            ("XGBoost-LSTM", "XGBoost"),
            ("SVM-LSTM", "SVM"),
        ]:
            with stage(f"Training {hname} Hybrid..."):
                yp = _train_hybrid(base_name)
                pred_store[hname] = yp
                all_results[hname] = dict(zip(["R2", "RMSE", "MAE"], eval_regression(y_test, yp)))

    kfold_results: dict = {}
    if run_kfold:
        with stage("Running 5-Fold CV..."):
            for name in ML_MODEL_NAMES:
                r2s, rmses = [], []
                for ti, vi in cv_splitter.split(X_train):
                    model = _make_model(name, libs)
                    model.fit(X_train.iloc[ti], y_train.iloc[ti])
                    yp = model.predict(X_train.iloc[vi])
                    r2s.append(r2_score(y_train.iloc[vi], yp))
                    rmses.append(np.sqrt(mse_fn(y_train.iloc[vi], yp)))
                kfold_results[name] = {
                    "Mean R2": round(float(np.mean(r2s)), 4),
                    "Std R2": round(float(np.std(r2s, ddof=1)), 4),
                    "Mean RMSE": round(float(np.mean(rmses)), 4),
                    "Std RMSE": round(float(np.std(rmses, ddof=1)), 4),
                }

    return {
        "all_results": all_results,
        "pred_store": pred_store,
        "kfold_results": kfold_results,
        "y_test": y_test,
        "X_test_index": X_test.index.tolist(),
        "test_dates": pd.to_datetime(df_sorted["Date"]).iloc[X_test.index].values if has_date else None,
        "ran": True,
    }
