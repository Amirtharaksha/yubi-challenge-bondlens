
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
import json

from src.predictor import predict_prices

with open("models/model_metadata.json") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]

model = xgb.XGBRegressor(n_jobs=4)
model.load_model("models/valuation_model.json")

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")

columns = ", ".join(FEATURES)

print("Loading stale bond observations...")

df = con.execute(f"""
SELECT
    {columns},
    YEAR(valuation_date) AS year,
    target_price,
    liquidity_group
FROM read_parquet(
    'data/processed/valuation_features.parquet'
)
WHERE YEAR(valuation_date) IN (2023, 2025)
    AND days_since_last_trade > 7
    AND last_price IS NOT NULL
    AND remaining_maturity > 0
""").df()

con.close()

predictions, methods = predict_prices(
    model,
    df,
    FEATURES
)

df["predicted_price"] = predictions

df["actual_change"] = (
    df["target_price"] - df["last_price"]
)

df["predicted_change"] = (
    df["predicted_price"] - df["last_price"]
)

df["prediction_error"] = (
    df["predicted_price"] - df["target_price"]
)

df["absolute_error"] = (
    df["prediction_error"].abs()
)

df["baseline_error"] = (
    df["actual_change"].abs()
)

df["absolute_predicted_change"] = (
    df["predicted_change"].abs()
)

df["direction_correct"] = (
    np.sign(df["actual_change"]) ==
    np.sign(df["predicted_change"])
)

df["beats_baseline"] = (
    df["absolute_error"] <
    df["baseline_error"]
)

print("\n" + "=" * 60)
print("MODEL GENERALIZATION DIAGNOSTIC REPORT")
print("=" * 60)

print("\n1. Pricing error and adjustment analysis:")

report = df.groupby(
    ["year", "liquidity_group"]
).agg(
    records=("target_price", "size"),
    actual_mean_change=("actual_change", "mean"),
    predicted_mean_change=("predicted_change", "mean"),
    signed_bias=("prediction_error", "mean"),
    model_mae=("absolute_error", "mean"),
    baseline_mae=("baseline_error", "mean"),
    avg_actual_movement=("baseline_error", "mean"),
    avg_predicted_movement=(
        "absolute_predicted_change", "mean"
    ),
    direction_accuracy=("direction_correct", "mean"),
    baseline_win_rate=("beats_baseline", "mean")
).reset_index()

report["direction_accuracy"] *= 100
report["baseline_win_rate"] *= 100

print(report.round(4).to_string(index=False))

print("\n2. Market condition comparison:")

market_report = df.groupby("year").agg(
    avg_treasury_2y=("DGS2", "mean"),
    avg_treasury_10y=("DGS10", "mean"),
    avg_historical_spread=("last_spread", "mean"),
    avg_peer_spread=("peer_mean_spread", "mean"),
    avg_staleness=("days_since_last_trade", "mean")
)

print(market_report.round(6).to_string())

print("\n3. Largest pricing errors:")

print(
    df.nlargest(10, "absolute_error")[[
        "year",
        "liquidity_group",
        "last_price",
        "target_price",
        "predicted_price",
        "actual_change",
        "predicted_change",
        "prediction_error"
    ]].round(4).to_string(index=False)
)

report.to_csv(
    "benchmarks/model_diagnostics.csv",
    index=False
)

print("\nDiagnostic report saved successfully.")
