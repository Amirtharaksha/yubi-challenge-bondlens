
import duckdb
import numpy as np
import pandas as pd
import json
import xgboost as xgb

from pathlib import Path
from time import perf_counter
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

DATA_PATH = "data/processed/valuation_features.parquet"
MODEL_PATH = "models/valuation_model.json"
METADATA_PATH = "models/model_metadata.json"

Path("models").mkdir(exist_ok=True)
Path("benchmarks").mkdir(exist_ok=True)

start = perf_counter()

FEATURES = [
    "last_price",
    "last_ytm",
    "last_spread",
    "last_benchmark_yield",
    "last_duration",
    "last_convexity",
    "avg_price_30d",
    "avg_price_90d",
    "price_volatility_90d",
    "days_since_last_trade",
    "trading_days_30d",
    "trading_days_90d",
    "avg_volume_30d",
    "avg_trade_count_30d",
    "remaining_maturity",
    "bond_age_years",
    "industry",
    "issue_size",
    "treasury_age_days",
    "market_benchmark_yield",
    "benchmark_yield_change",
    "curve_slope",
    "DGS3MO",
    "DGS6MO",
    "DGS1",
    "DGS2",
    "DGS3",
    "DGS5",
    "DGS7",
    "DGS10",
    "DGS20",
    "DGS30",
    "peer_count",
    "peer_mean_spread",
    "peer_spread_std",
    "peer_estimated_yield",
    "peer_spread_change"
]

TARGET = "target_price"

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

con.execute(f"""
CREATE VIEW features AS
SELECT *
FROM read_parquet('{DATA_PATH}')
""")

columns = ", ".join(FEATURES)

print("Starting ML Valuation Engine...")
print("Number of model features:", len(FEATURES))

print("\nLoading training dataset...")

train = con.execute(f"""
SELECT
    {columns},
    target_price,
    liquidity_group
FROM features
WHERE
    valuation_date >= DATE '2020-01-01'
    AND valuation_date < DATE '2023-01-01'
    AND last_price IS NOT NULL
    AND remaining_maturity > 0
    AND (
        liquidity_group <> 'recent'
        OR HASH(cusip_id, valuation_date) % 100 < 10
    )
ORDER BY valuation_date, cusip_id
""").df()

print("Training records:", f"{len(train):,}")

print("\nLoading validation dataset...")

validation = con.execute(f"""
SELECT
    {columns},
    target_price,
    liquidity_group
FROM features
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

print("Validation records:", f"{len(validation):,}")

con.close()

print("\nTraining liquidity distribution:")
print(train["liquidity_group"].value_counts())

print("\nValidation liquidity distribution:")
print(validation["liquidity_group"].value_counts())

X_train = train[FEATURES].astype(np.float32)
y_train = train[TARGET].astype(np.float32)

X_val = validation[FEATURES].astype(np.float32)
y_val = validation[TARGET].astype(np.float32)

X_train = X_train.replace(
    [np.inf, -np.inf], np.nan
)

X_val = X_val.replace(
    [np.inf, -np.inf], np.nan
)

print("\nInitializing XGBoost model...")

model = xgb.XGBRegressor(
    objective="reg:squarederror",
    n_estimators=500,
    max_depth=6,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    reg_alpha=0.1,
    reg_lambda=1.0,
    tree_method="hist",
    eval_metric="mae",
    early_stopping_rounds=30,
    random_state=42,
    n_jobs=4
)

print("\nTraining model...")

training_start = perf_counter()

model.fit(
    X_train,
    y_train,
    eval_set=[(X_val, y_val)],
    verbose=25
)

training_time = perf_counter() - training_start

print("\nGenerating validation predictions...")

prediction_start = perf_counter()

predictions = model.predict(X_val)

prediction_time = perf_counter() - prediction_start

if not np.isfinite(predictions).all():
    raise ValueError("Non-finite model predictions")

if (predictions <= 0).any():
    print("WARNING: Non-positive predictions detected")

validation["predicted_price"] = predictions

validation["baseline_price"] = (
    validation["last_price"]
)

def calculate_metrics(actual, predicted):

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

ml_metrics = calculate_metrics(
    y_val,
    predictions
)

baseline_metrics = calculate_metrics(
    y_val,
    validation["baseline_price"]
)

print("\n" + "=" * 60)
print("ML VALUATION ENGINE REPORT")
print("=" * 60)

print("\nOverall model performance:")

print("MAE:", round(ml_metrics["mae"], 6))
print("RMSE:", round(ml_metrics["rmse"], 6))
print("R2:", round(ml_metrics["r2"], 6))

print("\nLast-price baseline performance:")

print("MAE:", round(baseline_metrics["mae"], 6))
print("RMSE:", round(baseline_metrics["rmse"], 6))
print("R2:", round(baseline_metrics["r2"], 6))

improvement = 100 * (
    baseline_metrics["mae"] - ml_metrics["mae"]
) / baseline_metrics["mae"]

print("\nMAE improvement over baseline:",
      round(improvement, 2), "%")

print("\nPerformance by liquidity group:")

group_results = []

for group, subset in validation.groupby(
    "liquidity_group"
):

    actual = subset["target_price"]

    predicted = subset["predicted_price"]

    baseline = subset["baseline_price"]

    group_mae = mean_absolute_error(
        actual, predicted
    )

    baseline_mae = mean_absolute_error(
        actual, baseline
    )

    group_results.append({
        "liquidity_group": group,
        "records": len(subset),
        "model_mae": group_mae,
        "baseline_mae": baseline_mae,
        "model_rmse": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "improvement_percent": (
            100 * (baseline_mae - group_mae)
            / baseline_mae
            if baseline_mae > 0
            else np.nan
        )
    })

results = pd.DataFrame(group_results)

print(results.to_string(index=False))

print("\nTop 10 model features:")

importance = pd.DataFrame({
    "feature": FEATURES,
    "importance": model.feature_importances_
}).sort_values(
    "importance",
    ascending=False
)

print(importance.head(10).to_string(index=False))

model.save_model(MODEL_PATH)

metadata = {
    "features": FEATURES,
    "target": TARGET,
    "price_unit": "USD per 100 face value",
    "training_period": "2020-2022",
    "validation_period": "2023",
    "training_records": len(train),
    "validation_records": len(validation),
    "best_iteration": int(model.best_iteration),
    "training_time_seconds": training_time,
    "model_metrics": ml_metrics,
    "baseline_metrics": baseline_metrics,
    "xgboost_version": xgb.__version__
}

with open(METADATA_PATH, "w") as f:
    json.dump(metadata, f, indent=4)

results.to_csv(
    "benchmarks/validation_metrics.csv",
    index=False
)

importance.to_csv(
    "benchmarks/feature_importance.csv",
    index=False
)

print("\nTraining time (seconds):",
      round(training_time, 2))

print("Validation prediction time (seconds):",
      round(prediction_time, 4))

print("Batch throughput (predictions/sec):",
      round(len(validation) / prediction_time, 2))

print("Best boosting iteration:",
      model.best_iteration)

print("Non-positive predictions:",
      int((predictions <= 0).sum()))

print("\nModel saved to:", MODEL_PATH)

print("Metadata saved to:", METADATA_PATH)

print("Total execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nML model training completed successfully.")
