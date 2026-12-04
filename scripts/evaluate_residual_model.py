
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
import json

from pathlib import Path
from time import perf_counter

start = perf_counter()

Path("benchmarks").mkdir(exist_ok=True)

with open("models/residual_metadata.json") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]
STRENGTH = metadata["adjustment_strength"]

print("Starting Residual Model Robustness Testing...")
print("Adjustment strength:", STRENGTH)

residual_model = xgb.XGBRegressor(n_jobs=4)

residual_model.load_model(
    "models/residual_model.json"
)

original_model = xgb.XGBRegressor(n_jobs=4)

original_model.load_model(
    "models/valuation_model.json"
)

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

columns = ", ".join(FEATURES)

reports = []
primary_reports = []
diagnostics = []


def calculate_metrics(actual, predicted):

    error = predicted - actual

    return {
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(
            np.mean(error ** 2)
        )),
        "signed_bias": float(error.mean())
    }


def ensure_valid(predictions, last_prices):

    invalid = (
        ~np.isfinite(predictions)
        | (predictions <= 0)
    )

    predictions = np.where(
        invalid,
        last_prices,
        predictions
    )

    return predictions, int(invalid.sum())


for year in [2023, 2024, 2025]:

    print("\n" + "=" * 60)
    print("EVALUATING YEAR:", year)
    print("=" * 60)

    df = con.execute(f"""
    SELECT
        cusip_id,
        valuation_date,
        {columns},
        target_price,
        liquidity_group
    FROM read_parquet(
        'data/processed/valuation_features.parquet'
    )
    WHERE YEAR(valuation_date) = {year}
        AND days_since_last_trade > 7
        AND last_price IS NOT NULL
        AND remaining_maturity > 0
    """).df()

    print("Stale observations:", len(df))

    X = df[FEATURES].astype(
        np.float32
    ).replace(
        [np.inf, -np.inf],
        np.nan
    )

    actual = df["target_price"].to_numpy(
        dtype=np.float64
    )

    last_prices = df["last_price"].to_numpy(
        dtype=np.float64
    )

    days = df["days_since_last_trade"].to_numpy()

    assert np.isfinite(actual).all()
    assert (actual > 0).all()
    assert np.isfinite(last_prices).all()
    assert (last_prices > 0).all()

    prediction_start = perf_counter()

    residual_changes = residual_model.predict(
        X
    ).astype(np.float64)

    residual_predictions = (
        last_prices
        + STRENGTH * residual_changes
    )

    residual_predictions, residual_fallbacks = (
        ensure_valid(
            residual_predictions,
            last_prices
        )
    )

    prediction_time = (
        perf_counter() - prediction_start
    )

    original_predictions = original_model.predict(
        X
    ).astype(np.float64)

    original_predictions, original_fallbacks = (
        ensure_valid(
            original_predictions,
            last_prices
        )
    )

    assert np.isfinite(
        residual_predictions
    ).all()

    assert (residual_predictions > 0).all()

    df["baseline"] = last_prices

    df["original_prediction"] = (
        original_predictions
    )

    df["residual_prediction"] = (
        residual_predictions
    )

    print("\n1. Performance by liquidity group:")

    year_report = []

    for group, subset in df.groupby(
        "liquidity_group"
    ):

        y = subset["target_price"].to_numpy(
            dtype=np.float64
        )

        baseline = calculate_metrics(
            y,
            subset["baseline"].to_numpy()
        )

        original = calculate_metrics(
            y,
            subset["original_prediction"].to_numpy()
        )

        residual = calculate_metrics(
            y,
            subset["residual_prediction"].to_numpy()
        )

        improvement = (
            100 *
            (baseline["mae"] - residual["mae"])
            / baseline["mae"]
        )

        row = {
            "year": year,
            "liquidity_group": group,
            "records": len(subset),
            "baseline_mae": baseline["mae"],
            "original_mae": original["mae"],
            "residual_mae": residual["mae"],
            "residual_rmse": residual["rmse"],
            "residual_bias": residual["signed_bias"],
            "improvement_percent": improvement
        }

        reports.append(row)
        year_report.append(row)

    print(pd.DataFrame(
        year_report
    ).round(6).to_string(index=False))

    print("\n2. Primary illiquid evaluation (31+ days):")

    mask = days > 30

    baseline_metrics = calculate_metrics(
        actual[mask],
        last_prices[mask]
    )

    original_metrics = calculate_metrics(
        actual[mask],
        original_predictions[mask]
    )

    residual_metrics = calculate_metrics(
        actual[mask],
        residual_predictions[mask]
    )

    improvement = (
        100 *
        (
            baseline_metrics["mae"]
            - residual_metrics["mae"]
        )
        / baseline_metrics["mae"]
    )

    primary_reports.append({
        "year": year,
        "records": int(mask.sum()),
        "baseline_mae": baseline_metrics["mae"],
        "original_mae": original_metrics["mae"],
        "residual_mae": residual_metrics["mae"],
        "residual_rmse": residual_metrics["rmse"],
        "original_bias": original_metrics["signed_bias"],
        "residual_bias": residual_metrics["signed_bias"],
        "improvement_percent": improvement
    })

    print("Illiquid observations:", int(mask.sum()))

    print("Baseline MAE:",
          round(baseline_metrics["mae"], 6))

    print("Original XGBoost MAE:",
          round(original_metrics["mae"], 6))

    print("Residual XGBoost MAE:",
          round(residual_metrics["mae"], 6))

    print("Improvement over baseline:",
          round(improvement, 4), "%")

    print("\n3. Price movement diagnostics:")

    actual_change = actual - last_prices

    original_change = (
        original_predictions - last_prices
    )

    residual_change = (
        residual_predictions - last_prices
    )

    print("Actual average change:",
          round(actual_change.mean(), 6))

    print("Original predicted average change:",
          round(original_change.mean(), 6))

    print("Residual predicted average change:",
          round(residual_change.mean(), 6))

    print("Original signed bias:",
          round(
              (original_predictions - actual).mean(),
              6
          ))

    print("Residual signed bias:",
          round(
              (residual_predictions - actual).mean(),
              6
          ))

    print("Average actual absolute movement:",
          round(np.abs(actual_change).mean(), 6))

    print("Average residual absolute movement:",
          round(np.abs(residual_change).mean(), 6))

    print("\n4. Financial validity:")

    print("Invalid final predictions: 0")

    print("Original fallback predictions:",
          original_fallbacks)

    print("Residual fallback predictions:",
          residual_fallbacks)

    print("Prediction time (seconds):",
          round(prediction_time, 4))

    diagnostics.append({
        "year": year,
        "actual_mean_change": float(
            actual_change.mean()
        ),
        "original_mean_change": float(
            original_change.mean()
        ),
        "residual_mean_change": float(
            residual_change.mean()
        ),
        "original_bias": float(
            (original_predictions - actual).mean()
        ),
        "residual_bias": float(
            (residual_predictions - actual).mean()
        ),
        "fallbacks": residual_fallbacks,
        "prediction_time_seconds": prediction_time
    })

con.close()

print("\n" + "=" * 60)
print("CROSS-YEAR ROBUSTNESS SUMMARY")
print("=" * 60)

primary_results = pd.DataFrame(primary_reports)

print(primary_results.round(6).to_string(index=False))

print("\nYears outperforming baseline:",
      int(
          (primary_results["improvement_percent"] > 0)
          .sum()
      ),
      "out of",
      len(primary_results))

pd.DataFrame(reports).to_csv(
    "benchmarks/residual_robustness_groups.csv",
    index=False
)

primary_results.to_csv(
    "benchmarks/residual_robustness_summary.csv",
    index=False
)

pd.DataFrame(diagnostics).to_csv(
    "benchmarks/residual_robustness_diagnostics.csv",
    index=False
)

print("\nTotal execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nExisting production model unchanged.")

print("Existing calibration unchanged.")

print("\nRobustness evaluation completed.")
