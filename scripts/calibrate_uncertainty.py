
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
import json
import math

from pathlib import Path
from time import perf_counter
from src.predictor import predict_prices

DATA_PATH = "data/processed/valuation_features.parquet"
MODEL_PATH = "models/valuation_model.json"
METADATA_PATH = "models/model_metadata.json"
OUTPUT_PATH = "models/calibration.json"

CONFIDENCE_LEVELS = [0.90, 0.95, 0.99]

start = perf_counter()

print("Starting Uncertainty Calibration Engine...")

with open(METADATA_PATH, "r") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]

model = xgb.XGBRegressor(n_jobs=4)
model.load_model(MODEL_PATH)

print("Valuation model loaded successfully.")

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

columns = ", ".join(FEATURES)

print("\nLoading calibration dataset...")

calibration = con.execute(f"""
SELECT
    {columns},
    target_price,
    liquidity_group
FROM read_parquet('{DATA_PATH}')
WHERE
    dataset_split = 'calibration'
    AND last_price IS NOT NULL
    AND remaining_maturity > 0
""").df()

con.close()

print("Calibration records:", f"{len(calibration):,}")

print("\nLiquidity distribution:")
print(calibration["liquidity_group"].value_counts())

print("\nGenerating calibration predictions...")

prediction_start = perf_counter()

predictions, methods = predict_prices(
    model,
    calibration,
    FEATURES
)

prediction_time = perf_counter() - prediction_start

calibration["predicted_price"] = predictions
calibration["prediction_method"] = methods

actual = calibration["target_price"].to_numpy(
    dtype=np.float64
)

if not np.isfinite(actual).all() or (actual <= 0).any():
    raise ValueError("Invalid calibration targets")

calibration["absolute_error"] = np.abs(
    actual - predictions
)

print("\nPrediction method distribution:")
print(calibration["prediction_method"].value_counts())


def conformal_quantile(errors, confidence):

    errors = np.asarray(
        errors, dtype=np.float64
    )

    if not np.isfinite(errors).all():
        raise ValueError("Invalid calibration errors")

    n = len(errors)

    if n == 0:
        raise ValueError("Empty calibration group")

    k = math.ceil((n + 1) * confidence)

    if k > n:
        raise ValueError(
            "Insufficient calibration samples "
            "for requested coverage"
        )

    return float(
        np.partition(errors, k - 1)[k - 1]
    )


print("\nCalculating group-wise conformal thresholds...")

calibration_data = {
    "method": "groupwise_split_conformal",
    "calibration_period": "2024",
    "prediction_policy": {
        "recent_threshold_days": 7,
        "recent_method": "last_price",
        "stale_method": "xgboost",
        "invalid_prediction_fallback": "last_price"
    },
    "confidence_levels": CONFIDENCE_LEVELS,
    "calibration_records": len(calibration),
    "groups": {}
}

report = []

for group, subset in calibration.groupby(
    "liquidity_group"
):

    errors = subset["absolute_error"].to_numpy()

    predicted = subset["predicted_price"].to_numpy()

    target = subset["target_price"].to_numpy()

    group_data = {
        "records": len(subset),
        "mae": float(errors.mean()),
        "thresholds": {}
    }

    for confidence in CONFIDENCE_LEVELS:

        q = conformal_quantile(
            errors,
            confidence
        )

        lower = np.maximum(
            0.0,
            predicted - q
        )

        upper = predicted + q

        coverage = np.mean(
            (target >= lower)
            & (target <= upper)
        )

        interval_width = np.mean(
            upper - lower
        )

        if not np.isfinite(lower).all():
            raise ValueError("Invalid lower bound")

        if not np.isfinite(upper).all():
            raise ValueError("Invalid upper bound")

        if (lower > predicted).any():
            raise ValueError(
                "Lower bound exceeds prediction"
            )

        if (upper < predicted).any():
            raise ValueError(
                "Upper bound below prediction"
            )

        key = str(int(confidence * 100))

        group_data["thresholds"][key] = q

        report.append({
            "liquidity_group": group,
            "records": len(subset),
            "nominal_coverage": confidence * 100,
            "conformal_threshold": q,
            "calibration_coverage": coverage * 100,
            "mean_interval_width": interval_width
        })

    calibration_data["groups"][group] = group_data

results = pd.DataFrame(report)

Path("models").mkdir(exist_ok=True)
Path("benchmarks").mkdir(exist_ok=True)

with open(OUTPUT_PATH, "w") as f:
    json.dump(calibration_data, f, indent=4)

results.to_csv(
    "benchmarks/calibration_metrics.csv",
    index=False
)

print("\n" + "=" * 60)
print("UNCERTAINTY CALIBRATION REPORT")
print("=" * 60)

print("\nOverall calibration MAE:",
      round(calibration["absolute_error"].mean(), 6))

print("\nGroup-wise calibration metrics:")

print(results.round(6).to_string(index=False))

print("\n95% prediction interval thresholds:")

print(
    results[
        results["nominal_coverage"] == 95
    ].round(6).to_string(index=False)
)

print("\nPrediction time (seconds):",
      round(prediction_time, 4))

print("Interval validity invariants: PASSED")

print("\nCalibration saved to:", OUTPUT_PATH)

print("Total execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nUncertainty calibration completed successfully.")
