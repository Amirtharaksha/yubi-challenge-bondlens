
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

start = perf_counter()

DATA_PATH = "data/processed/valuation_features.parquet"
MODEL_PATH = "models/residual_model.json"

Path("models").mkdir(exist_ok=True)
Path("benchmarks").mkdir(exist_ok=True)

print("Starting Residual Valuation Experiment...")

with open("models/model_metadata.json") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

columns = ", ".join(FEATURES)


def load_dataset(start_date, end_date):

    return con.execute(f"""
    SELECT
        {columns},
        target_price,
        liquidity_group
    FROM read_parquet('{DATA_PATH}')
    WHERE valuation_date >= DATE '{start_date}'
        AND valuation_date < DATE '{end_date}'
        AND last_price IS NOT NULL
        AND remaining_maturity > 0
        AND days_since_last_trade > 7
    ORDER BY valuation_date, cusip_id
    """).df()


print("\nLoading stale bond training data...")

train = load_dataset(
    "2020-01-01",
    "2023-01-01"
)

print("Training records:", len(train))

print("\nLoading 2023 validation data...")

validation = load_dataset(
    "2023-01-01",
    "2024-01-01"
)

print("Validation records:", len(validation))

con.close()

print("\nTraining liquidity distribution:")
print(train["liquidity_group"].value_counts())

print("\nValidation liquidity distribution:")
print(validation["liquidity_group"].value_counts())


def prepare_features(frame):

    return frame[FEATURES].astype(
        np.float32
    ).replace(
        [np.inf, -np.inf],
        np.nan
    )


X_train = prepare_features(train)
X_val = prepare_features(validation)

y_train = (
    train["target_price"]
    - train["last_price"]
).astype(np.float32)

y_val = (
    validation["target_price"]
    - validation["last_price"]
).astype(np.float32)

print("\nTraining target statistics:")

print(y_train.describe().to_string())

print("\nInitializing residual XGBoost model...")

model = xgb.XGBRegressor(
    objective="reg:squarederror",
    n_estimators=500,
    max_depth=4,
    learning_rate=0.03,
    subsample=0.8,
    colsample_bytree=0.8,
    reg_alpha=0.5,
    reg_lambda=5.0,
    min_child_weight=10,
    tree_method="hist",
    eval_metric="mae",
    early_stopping_rounds=30,
    random_state=42,
    n_jobs=4
)

print("\nTraining residual model...")

training_start = perf_counter()

model.fit(
    X_train,
    y_train,
    eval_set=[(X_val, y_val)],
    verbose=25
)

training_time = perf_counter() - training_start

print("\nGenerating residual predictions...")

predicted_changes = model.predict(
    X_val
).astype(np.float64)

last_prices = validation[
    "last_price"
].to_numpy(dtype=np.float64)

actual = validation[
    "target_price"
].to_numpy(dtype=np.float64)

days = validation[
    "days_since_last_trade"
].to_numpy()

if not np.isfinite(actual).all():
    raise ValueError("Invalid target prices")

if (actual <= 0).any():
    raise ValueError("Non-positive targets")

if not np.isfinite(last_prices).all():
    raise ValueError("Invalid historical prices")

if (last_prices <= 0).any():
    raise ValueError("Non-positive historical prices")

primary_mask = days > 30

assert primary_mask.any()


def adjusted_predictions(strength):

    if strength == 0:
        return last_prices.copy(), 0

    prices = (
        last_prices
        + strength * predicted_changes
    )

    invalid = (
        ~np.isfinite(prices)
        | (prices <= 0)
    )

    prices = np.where(
        invalid,
        last_prices,
        prices
    )

    return prices, int(invalid.sum())


def calculate_metrics(y, pred):

    return {
        "mae": float(
            mean_absolute_error(y, pred)
        ),
        "rmse": float(
            np.sqrt(mean_squared_error(y, pred))
        ),
        "r2": float(
            r2_score(y, pred)
        ),
        "signed_bias": float(
            np.mean(pred - y)
        )
    }


print("\n" + "=" * 60)
print("RESIDUAL VALUATION EXPERIMENT REPORT")
print("=" * 60)

baseline_metrics = calculate_metrics(
    actual,
    last_prices
)

primary_baseline = mean_absolute_error(
    actual[primary_mask],
    last_prices[primary_mask]
)

print("\n1. Evaluating adjustment strengths:")

strengths = [
    0.0,
    0.25,
    0.50,
    0.75,
    1.0
]

results = []

for strength in strengths:

    predictions, fallbacks = adjusted_predictions(
        strength
    )

    metrics = calculate_metrics(
        actual,
        predictions
    )

    primary_mae = mean_absolute_error(
        actual[primary_mask],
        predictions[primary_mask]
    )

    improvement = (
        100 * (primary_baseline - primary_mae)
        / primary_baseline
    )

    results.append({
        "adjustment_strength": strength,
        **metrics,
        "primary_illiquid_mae": primary_mae,
        "primary_improvement_percent": improvement,
        "fallbacks": fallbacks
    })

comparison = pd.DataFrame(results)

print(comparison.round(6).to_string(index=False))

best_row = comparison.sort_values(
    ["primary_illiquid_mae", "adjustment_strength"]
).iloc[0]

best_strength = float(
    best_row["adjustment_strength"]
)

print("\n2. Selected adjustment strength:",
      best_strength)

print("Selection criterion: MAE for gaps above 30 days")

predictions, fallbacks = adjusted_predictions(
    best_strength
)

validation["predicted_price"] = predictions

print("\n3. Performance by liquidity group:")

group_results = []

for group, subset in validation.groupby(
    "liquidity_group"
):

    y = subset["target_price"]

    pred = subset["predicted_price"]

    baseline = subset["last_price"]

    model_mae = mean_absolute_error(y, pred)

    baseline_mae = mean_absolute_error(
        y, baseline
    )

    group_results.append({
        "liquidity_group": group,
        "records": len(subset),
        "baseline_mae": baseline_mae,
        "residual_mae": model_mae,
        "improvement_percent": (
            100 * (baseline_mae - model_mae)
            / baseline_mae
            if baseline_mae > 0 else np.nan
        ),
        "signed_bias": np.mean(pred - y)
    })

group_report = pd.DataFrame(group_results)

print(group_report.round(6).to_string(index=False))

print("\n4. Comparing with original XGBoost...")

original_model = xgb.XGBRegressor(n_jobs=4)

original_model.load_model(
    "models/valuation_model.json"
)

original_predictions = original_model.predict(
    X_val
).astype(np.float64)

original_predictions = np.where(
    ~np.isfinite(original_predictions)
    | (original_predictions <= 0),
    last_prices,
    original_predictions
)

model_comparison = pd.DataFrame([
    {
        "model": "Last-price baseline",
        **calculate_metrics(
            actual, last_prices
        ),
        "primary_illiquid_mae": primary_baseline
    },
    {
        "model": "Original XGBoost",
        **calculate_metrics(
            actual, original_predictions
        ),
        "primary_illiquid_mae": mean_absolute_error(
            actual[primary_mask],
            original_predictions[primary_mask]
        )
    },
    {
        "model": "Residual XGBoost",
        **calculate_metrics(
            actual, predictions
        ),
        "primary_illiquid_mae": mean_absolute_error(
            actual[primary_mask],
            predictions[primary_mask]
        )
    }
])

print(model_comparison.round(6).to_string(index=False))

print("\n5. Price movement diagnostics:")

print("Average actual price movement:",
      round(np.abs(actual - last_prices).mean(), 6))

print("Average predicted price movement:",
      round(np.abs(predictions - last_prices).mean(), 6))

print("Mean signed prediction bias:",
      round(np.mean(predictions - actual), 6))

print("\n6. Financial validity checks:")

assert np.isfinite(predictions).all()
assert (predictions > 0).all()

print("Positive price invariant: PASSED")
print("Finite price invariant: PASSED")
print("Fallback predictions:", fallbacks)

print("\n7. Top 10 residual model features:")

importance = pd.DataFrame({
    "feature": FEATURES,
    "importance": model.feature_importances_
}).sort_values(
    "importance",
    ascending=False
)

print(importance.head(10).to_string(index=False))

model.save_model(MODEL_PATH)

residual_metadata = {
    "features": FEATURES,
    "prediction_target": "price_change",
    "adjustment_strength": best_strength,
    "training_period": "2020-2022",
    "validation_period": "2023",
    "minimum_staleness_days": 8,
    "training_records": len(train),
    "validation_records": len(validation),
    "best_iteration": int(model.best_iteration),
    "validation_metrics": calculate_metrics(
        actual, predictions
    ),
    "training_time_seconds": training_time,
    "xgboost_version": xgb.__version__
}

with open(
    "models/residual_metadata.json", "w"
) as f:
    json.dump(residual_metadata, f, indent=4)

comparison.to_csv(
    "benchmarks/residual_adjustment_experiment.csv",
    index=False
)

group_report.to_csv(
    "benchmarks/residual_group_metrics.csv",
    index=False
)

model_comparison.to_csv(
    "benchmarks/residual_model_comparison.csv",
    index=False
)

importance.to_csv(
    "benchmarks/residual_feature_importance.csv",
    index=False
)

print("\nTraining time (seconds):",
      round(training_time, 2))

print("Total execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nExperimental model saved to:", MODEL_PATH)

print("Existing production model unchanged.")

print("\nResidual valuation experiment completed.")
