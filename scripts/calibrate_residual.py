
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
import json
import math

from pathlib import Path
from time import perf_counter

from src.residual_predictor import predict_prices


DATA_PATH = "data/processed/valuation_features.parquet"
MODEL_PATH = "models/residual_model.json"
METADATA_PATH = "models/residual_metadata.json"
OUTPUT_PATH = "models/residual_calibration.json"

CONFIDENCE_LEVELS = [0.90, 0.95, 0.99]

start = perf_counter()

Path("models").mkdir(exist_ok=True)
Path("benchmarks").mkdir(exist_ok=True)
Path("data/temp").mkdir(parents=True, exist_ok=True)

print("Starting Residual Uncertainty Calibration Engine...")

with open(METADATA_PATH, "r") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]
STRENGTH = metadata["adjustment_strength"]

print("Number of model features:", len(FEATURES))
print("Adjustment strength:", STRENGTH)

model = xgb.XGBRegressor(n_jobs=4)
model.load_model(MODEL_PATH)

print("Residual valuation model loaded successfully.")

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

print("\nGenerating residual calibration predictions...")

prediction_start = perf_counter()

predictions, methods = predict_prices(
    model,
    calibration,
    FEATURES,
    adjustment_strength=STRENGTH
)

prediction_time = perf_counter() - prediction_start

calibration["predicted_price"] = predictions
calibration["prediction_method"] = methods

actual = calibration["target_price"].to_numpy(
    dtype=np.float64
)

if not np.isfinite(actual).all():
    raise ValueError("Non-finite calibration targets")

if (actual <= 0).any():
    raise ValueError("Non-positive calibration targets")

if not np.isfinite(predictions).all():
    raise ValueError("Non-finite calibration predictions")

if (predictions <= 0).any():
    raise ValueError("Non-positive calibration predictions")

calibration["absolute_error"] = np.abs(
    actual - predictions
)

print("\nPrediction method distribution:")
print(calibration["prediction_method"].value_counts())


def conformal_quantile(errors, confidence):

    errors = np.asarray(
        errors,
        dtype=np.float64
    )

    if not 0 < confidence < 1:
        raise ValueError("Invalid confidence level")

    if not np.isfinite(errors).all():
        raise ValueError("Invalid calibration errors")

    if (errors < 0).any():
        raise ValueError("Negative calibration errors")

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
    "model": "residual_xgboost",
    "calibration_period": "2024",
    "price_unit": "USD per 100 face value",
    "prediction_policy": {
        "recent_threshold_days": 7,
        "recent_method": "last_price",
        "stale_method": "residual_xgboost",
        "adjustment_strength": STRENGTH,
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

    errors = subset["absolute_error"].to_numpy(
        dtype=np.float64
    )

    predicted = subset["predicted_price"].to_numpy(
        dtype=np.float64
    )

    target = subset["target_price"].to_numpy(
        dtype=np.float64
    )

    group_data = {
        "records": len(subset),
        "mae": float(errors.mean()),
        "thresholds": {}
    }

    previous_threshold = -1.0

    for confidence in CONFIDENCE_LEVELS:

        q = conformal_quantile(
            errors,
            confidence
        )

        if q < previous_threshold:
            raise ValueError(
                "Conformal thresholds are not monotonic"
            )

        previous_threshold = q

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

        if (lower < 0).any():
            raise ValueError("Negative lower bound")

        if (lower > predicted).any():
            raise ValueError(
                "Lower bound exceeds prediction"
            )

        if (upper < predicted).any():
            raise ValueError(
                "Upper bound below prediction"
            )

        if (lower > upper).any():
            raise ValueError(
                "Invalid interval ordering"
            )

        key = str(round(confidence * 100))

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


expected_groups = {
    "recent",
    "moderately_stale",
    "illiquid",
    "highly_stale"
}

if set(calibration_data["groups"]) != expected_groups:
    raise ValueError("Unexpected calibration groups")


results = pd.DataFrame(report)

with open(OUTPUT_PATH, "w") as f:
    json.dump(
        calibration_data,
        f,
        indent=4,
        allow_nan=False
    )

results.to_csv(
    "benchmarks/residual_calibration_metrics.csv",
    index=False
)

print("\n" + "=" * 60)
print("RESIDUAL UNCERTAINTY CALIBRATION REPORT")
print("=" * 60)

print("\nOverall calibration MAE:",
      round(
          calibration["absolute_error"].mean(),
          6
      ))

print("\nGroup-wise calibration metrics:")

print(
    results.round(6).to_string(index=False)
)

print("\n95% prediction interval thresholds:")

print(
    results[
        results["nominal_coverage"] == 95
    ].round(6).to_string(index=False)
)


original_calibration_path = Path(
    "models/calibration.json"
)

if original_calibration_path.exists():

    print("\nComparison with original calibration:")

    with open(original_calibration_path, "r") as f:
        original_calibration = json.load(f)

    comparison = []

    for group in calibration_data["groups"]:

        old_threshold = (
            original_calibration["groups"][group]
            ["thresholds"]["95"]
        )

        new_threshold = (
            calibration_data["groups"][group]
            ["thresholds"]["95"]
        )

        reduction = (
            100 *
            (old_threshold - new_threshold)
            / old_threshold
            if old_threshold > 0
            else np.nan
        )

        comparison.append({
            "liquidity_group": group,
            "original_threshold": old_threshold,
            "residual_threshold": new_threshold,
            "threshold_reduction_percent": reduction
        })

    comparison_df = pd.DataFrame(comparison)

    print(
        comparison_df.round(6).to_string(index=False)
    )

    comparison_df.to_csv(
        "benchmarks/calibration_comparison.csv",
        index=False
    )


invalid_predictions = int((
    ~np.isfinite(predictions)
    | (predictions <= 0)
).sum())

print("\nInvalid predictions:",
      invalid_predictions)

print("Positive price invariant: PASSED")
print("Interval validity invariant: PASSED")
print("Interval ordering invariant: PASSED")
print("Monotonic threshold invariant: PASSED")

print("\nPrediction time (seconds):",
      round(prediction_time, 4))

if prediction_time > 0:

    print("Batch prediction throughput:",
          round(
              len(calibration) / prediction_time,
              2
          ))

print("\nCalibration saved to:", OUTPUT_PATH)

print("Total execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nResidual uncertainty calibration completed successfully.")
