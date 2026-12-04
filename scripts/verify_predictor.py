
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
import json

from time import perf_counter
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

from src.predictor import predict_prices

start = perf_counter()

print("Starting Prediction Policy Verification...")

with open("models/model_metadata.json", "r") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]

model = xgb.XGBRegressor(n_jobs=4)

model.load_model("models/valuation_model.json")

print("Model loaded successfully.")

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

columns = ", ".join(FEATURES)

print("\nLoading 2023 validation dataset...")

validation = con.execute(f"""
SELECT
    {columns},
    target_price,
    liquidity_group
FROM read_parquet(
    'data/processed/valuation_features.parquet'
)
WHERE
    valuation_date >= DATE '2023-01-01'
    AND valuation_date < DATE '2024-01-01'
    AND last_price IS NOT NULL
    AND remaining_maturity > 0
    AND (
        liquidity_group <> 'recent'
        OR HASH(cusip_id, valuation_date) % 100 < 10
    )
ORDER BY valuation_date, cusip_id
""").df()

con.close()

print("Validation records:", f"{len(validation):,}")

X = validation[FEATURES].astype(np.float32)

X = X.replace(
    [np.inf, -np.inf], np.nan
)

actual = validation["target_price"].to_numpy()

baseline = validation["last_price"].to_numpy()

print("\nGenerating original XGBoost predictions...")

original_predictions = model.predict(X)

print("Generating adaptive predictions...")

prediction_start = perf_counter()

adaptive_predictions, methods = predict_prices(
    model,
    validation,
    FEATURES
)

prediction_time = perf_counter() - prediction_start

validation["baseline"] = baseline
validation["original_prediction"] = original_predictions
validation["adaptive_prediction"] = adaptive_predictions
validation["method"] = methods


def metrics(actual, predicted):

    return {
        "MAE": mean_absolute_error(
            actual, predicted
        ),
        "RMSE": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "R2": r2_score(
            actual, predicted
        )
    }


print("\n" + "=" * 60)
print("PREDICTION POLICY VERIFICATION REPORT")
print("=" * 60)

results = pd.DataFrame([
    {
        "model": "Last-price baseline",
        **metrics(actual, baseline)
    },
    {
        "model": "Original XGBoost",
        **metrics(actual, original_predictions)
    },
    {
        "model": "Adaptive predictor",
        **metrics(actual, adaptive_predictions)
    }
])

print("\n1. Overall model comparison:")

print(results.round(6).to_string(index=False))

baseline_mae = mean_absolute_error(
    actual, baseline
)

adaptive_mae = mean_absolute_error(
    actual, adaptive_predictions
)

improvement = (
    100 * (baseline_mae - adaptive_mae)
    / baseline_mae
)

print("\nMAE improvement over baseline:",
      round(improvement, 2), "%")

print("\n2. Performance by liquidity group:")

group_results = []

for group, subset in validation.groupby(
    "liquidity_group"
):

    y = subset["target_price"]

    b_mae = mean_absolute_error(
        y, subset["baseline"]
    )

    x_mae = mean_absolute_error(
        y, subset["original_prediction"]
    )

    a_mae = mean_absolute_error(
        y, subset["adaptive_prediction"]
    )

    group_results.append({
        "liquidity_group": group,
        "records": len(subset),
        "baseline_mae": b_mae,
        "xgboost_mae": x_mae,
        "adaptive_mae": a_mae,
        "improvement_percent": (
            100 * (b_mae - a_mae) / b_mae
            if b_mae > 0 else np.nan
        )
    })

group_report = pd.DataFrame(group_results)

print(group_report.round(6).to_string(index=False))

print("\n3. Prediction method distribution:")

print(validation["method"].value_counts())

print("\n4. Financial validity checks:")

original_invalid = int((
    ~np.isfinite(original_predictions)
    | (original_predictions <= 0)
).sum())

adaptive_invalid = int((
    ~np.isfinite(adaptive_predictions)
    | (adaptive_predictions <= 0)
).sum())

print("Original invalid predictions:",
      original_invalid)

print("Adaptive invalid predictions:",
      adaptive_invalid)

print("Negative final predictions:",
      int((adaptive_predictions < 0).sum()))

print("Zero final predictions:",
      int((adaptive_predictions == 0).sum()))

print("Non-finite final predictions:",
      int((~np.isfinite(adaptive_predictions)).sum()))

print("\n5. Verifying prediction policy invariants:")

recent = (
    validation["days_since_last_trade"]
    .to_numpy() <= 7
)

invalid = (
    ~np.isfinite(original_predictions)
    | (original_predictions <= 0)
)

valid_stale = ~recent & ~invalid

assert adaptive_invalid == 0, \
    "Invalid final predictions detected"

assert np.array_equal(
    adaptive_predictions[recent],
    baseline[recent]
), "Recent bond policy failed"

assert np.array_equal(
    adaptive_predictions[valid_stale],
    original_predictions[valid_stale]
), "Stale bond policy failed"

assert np.array_equal(
    adaptive_predictions[invalid],
    baseline[invalid]
), "Fallback policy failed"

print("Positive price invariant: PASSED")
print("Recent bond policy: PASSED")
print("Stale bond policy: PASSED")
print("Fallback policy: PASSED")

print("\n6. Controlled fallback test:")


class InvalidModel:

    def predict(self, X):
        return np.full(len(X), -5.0)


sample = validation.loc[
    validation["days_since_last_trade"] > 7
].head(3)

fallback_prices, fallback_methods = predict_prices(
    InvalidModel(),
    sample,
    FEATURES
)

assert len(sample) == 3

assert np.array_equal(
    fallback_prices,
    sample["last_price"].to_numpy()
)

assert (fallback_methods == "fallback").all()

print("Forced negative prediction test: PASSED")

print("\n7. Performance statistics:")

print("Prediction time (seconds):",
      round(prediction_time, 4))

print("Batch throughput:",
      round(len(validation) / prediction_time, 2))

results.to_csv(
    "benchmarks/predictor_comparison.csv",
    index=False
)

group_report.to_csv(
    "benchmarks/predictor_group_metrics.csv",
    index=False
)

print("\nTotal execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nPrediction policy verification completed.")
