
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
import json

from pathlib import Path
from time import perf_counter

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

from src.predictor import predict_prices

DATA_PATH = "data/processed/valuation_features.parquet"

Path("benchmarks").mkdir(exist_ok=True)

start = perf_counter()

print("Starting Final Out-of-Sample Evaluation...")

with open("models/model_metadata.json") as f:
    metadata = json.load(f)

with open("models/calibration.json") as f:
    calibration = json.load(f)

FEATURES = metadata["features"]

model = xgb.XGBRegressor(n_jobs=4)

model.load_model("models/valuation_model.json")

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

columns = ", ".join(FEATURES)

print("\nLoading unseen 2025 dataset...")

total_requests = con.execute(f"""
SELECT COUNT(*)
FROM read_parquet('{DATA_PATH}')
WHERE dataset_split = 'test'
""").fetchone()[0]

test = con.execute(f"""
SELECT
    cusip_id,
    valuation_date,
    {columns},
    target_price,
    liquidity_group
FROM read_parquet('{DATA_PATH}')
WHERE
    dataset_split = 'test'
    AND last_price IS NOT NULL
    AND remaining_maturity > 0
""").df()

con.close()

print("Total test requests:", f"{total_requests:,}")
print("Supported valuations:", f"{len(test):,}")

abstentions = total_requests - len(test)

print("Unsupported valuations:", abstentions)

print("Abstention rate:",
      round(100 * abstentions / total_requests, 4),
      "%")

print("\nGenerating final predictions...")

prediction_start = perf_counter()

predictions, methods = predict_prices(
    model,
    test,
    FEATURES
)

prediction_time = perf_counter() - prediction_start

test["predicted_price"] = predictions
test["prediction_method"] = methods

test["absolute_error"] = np.abs(
    test["target_price"] - predictions
)

actual = test["target_price"].to_numpy(
    dtype=np.float64
)

baseline = test["last_price"].to_numpy(
    dtype=np.float64
)

if not np.isfinite(actual).all() or (actual <= 0).any():
    raise ValueError("Invalid test targets")


def pricing_metrics(actual, predicted):

    return {
        "mae": float(
            mean_absolute_error(actual, predicted)
        ),
        "rmse": float(
            np.sqrt(
                mean_squared_error(actual, predicted)
            )
        ),
        "r2": float(
            r2_score(actual, predicted)
        )
    }


baseline_metrics = pricing_metrics(
    actual, baseline
)

model_metrics = pricing_metrics(
    actual, predictions
)

print("\n" + "=" * 60)
print("FINAL OUT-OF-SAMPLE EVALUATION REPORT")
print("=" * 60)

print("\n1. Overall pricing performance:")

comparison = pd.DataFrame([
    {
        "model": "Last-price baseline",
        **baseline_metrics
    },
    {
        "model": "Adaptive valuation",
        **model_metrics
    }
])

print(comparison.round(6).to_string(index=False))

improvement = (
    100 *
    (
        baseline_metrics["mae"]
        - model_metrics["mae"]
    ) / baseline_metrics["mae"]
)

print("\nOverall MAE improvement:",
      round(improvement, 4), "%")

print("\n2. Pricing performance by liquidity group:")

pricing_report = []

for group, subset in test.groupby("liquidity_group"):

    y = subset["target_price"]

    pred = subset["predicted_price"]

    base = subset["last_price"]

    model_mae = mean_absolute_error(y, pred)
    baseline_mae = mean_absolute_error(y, base)

    pricing_report.append({
        "liquidity_group": group,
        "records": len(subset),
        "baseline_mae": baseline_mae,
        "model_mae": model_mae,
        "model_rmse": np.sqrt(
            mean_squared_error(y, pred)
        ),
        "improvement_percent": (
            100 * (baseline_mae - model_mae)
            / baseline_mae
            if baseline_mae > 0
            else np.nan
        )
    })

pricing_results = pd.DataFrame(pricing_report)

print(pricing_results.round(6).to_string(index=False))

print("\n3. Evaluating prediction intervals...")

interval_report = []

confidence_levels = [90, 95, 99]

groups = test["liquidity_group"].to_numpy()

for confidence in confidence_levels:

    alpha = 1 - confidence / 100

    thresholds = test["liquidity_group"].map({
        group: info["thresholds"][str(confidence)]
        for group, info in calibration["groups"].items()
    }).to_numpy(dtype=np.float64)

    if not np.isfinite(thresholds).all():
        raise ValueError("Missing calibration threshold")

    if (thresholds < 0).any():
        raise ValueError("Negative calibration threshold")

    lower = np.maximum(
        0.0,
        predictions - thresholds
    )

    upper = predictions + thresholds

    covered = (
        (actual >= lower)
        & (actual <= upper)
    )

    widths = upper - lower

    winkler = (
        widths
        + (2 / alpha)
        * np.maximum(lower - actual, 0)
        + (2 / alpha)
        * np.maximum(actual - upper, 0)
    )

    assert np.isfinite(lower).all()
    assert np.isfinite(upper).all()
    assert (lower >= 0).all()
    assert (lower <= predictions).all()
    assert (upper >= predictions).all()
    assert (lower <= upper).all()

    test[f"lower_{confidence}"] = lower
    test[f"upper_{confidence}"] = upper
    test[f"covered_{confidence}"] = covered

    interval_report.append({
        "liquidity_group": "overall",
        "records": len(test),
        "nominal_coverage": confidence,
        "empirical_coverage": covered.mean() * 100,
        "coverage_gap": (
            covered.mean() * 100 - confidence
        ),
        "mean_interval_width": widths.mean(),
        "winkler_score": winkler.mean()
    })

    for group in np.unique(groups):

        mask = groups == group

        coverage = covered[mask].mean() * 100

        interval_report.append({
            "liquidity_group": group,
            "records": int(mask.sum()),
            "nominal_coverage": confidence,
            "empirical_coverage": coverage,
            "coverage_gap": coverage - confidence,
            "mean_interval_width": widths[mask].mean(),
            "winkler_score": winkler[mask].mean()
        })

interval_results = pd.DataFrame(interval_report)

print(interval_results.round(6).to_string(index=False))

print("\n4. Detailed 95% interval evaluation:")

print(
    interval_results[
        interval_results["nominal_coverage"] == 95
    ].round(6).to_string(index=False)
)

print("\n5. Primary illiquid-bond evaluation (31+ days):")

illiquid = test[
    test["days_since_last_trade"] > 30
]

illiquid_metrics = pricing_metrics(
    illiquid["target_price"],
    illiquid["predicted_price"]
)

illiquid_baseline = pricing_metrics(
    illiquid["target_price"],
    illiquid["last_price"]
)

illiquid_improvement = (
    100 *
    (
        illiquid_baseline["mae"]
        - illiquid_metrics["mae"]
    ) / illiquid_baseline["mae"]
)

print("Illiquid observations:", len(illiquid))

print("Model MAE:",
      round(illiquid_metrics["mae"], 6))

print("Baseline MAE:",
      round(illiquid_baseline["mae"], 6))

print("MAE improvement:",
      round(illiquid_improvement, 4), "%")

print("95% interval coverage:",
      round(illiquid["covered_95"].mean() * 100, 4),
      "%")

print("\n6. Financial validity and interval invariants:")

invalid = int((
    ~np.isfinite(predictions)
    | (predictions <= 0)
).sum())

assert invalid == 0

assert (
    test["lower_99"] <= test["lower_95"]
).all()

assert (
    test["lower_95"] <= test["lower_90"]
).all()

assert (
    test["upper_99"] >= test["upper_95"]
).all()

assert (
    test["upper_95"] >= test["upper_90"]
).all()

print("Invalid predictions:", invalid)
print("Positive price invariant: PASSED")
print("Interval ordering invariant: PASSED")
print("Nested interval invariant: PASSED")

print("\n7. Prediction method distribution:")

print(test["prediction_method"].value_counts())

print("\n8. Performance benchmarks:")

throughput = len(test) / prediction_time

print("Prediction time (seconds):",
      round(prediction_time, 4))

print("Batch predictions per second:",
      round(throughput, 2))

print("\n9. Sample illiquid bond valuations:")

print(illiquid[[
    "cusip_id",
    "valuation_date",
    "days_since_last_trade",
    "last_price",
    "target_price",
    "predicted_price",
    "lower_95",
    "upper_95",
    "covered_95"
]].head(10).round(4).to_string(index=False))

comparison.to_csv(
    "benchmarks/final_model_comparison.csv",
    index=False
)

pricing_results.to_csv(
    "benchmarks/final_pricing_metrics.csv",
    index=False
)

interval_results.to_csv(
    "benchmarks/final_interval_metrics.csv",
    index=False
)

summary = {
    "test_period": "2025",
    "total_requests": int(total_requests),
    "supported_valuations": int(len(test)),
    "unsupported_valuations": int(abstentions),
    "abstention_rate": abstentions / total_requests,
    "model_metrics": model_metrics,
    "baseline_metrics": baseline_metrics,
    "mae_improvement_percent": improvement,
    "illiquid_metrics": illiquid_metrics,
    "illiquid_baseline_metrics": illiquid_baseline,
    "illiquid_improvement_percent": illiquid_improvement,
    "illiquid_95_coverage": float(
        illiquid["covered_95"].mean()
    ),
    "invalid_predictions": invalid,
    "prediction_time_seconds": prediction_time,
    "batch_throughput": throughput
}

with open("benchmarks/final_evaluation.json", "w") as f:
    json.dump(summary, f, indent=4)

print("\nTotal execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nEvaluation reports saved to benchmarks/")

print("\nFinal evaluation completed successfully.")
