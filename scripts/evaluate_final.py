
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

from src.residual_predictor import predict_prices


DATA_PATH = "data/processed/valuation_features.parquet"
MODEL_PATH = "models/residual_model.json"
METADATA_PATH = "models/residual_metadata.json"
CALIBRATION_PATH = "models/residual_calibration.json"

Path("benchmarks").mkdir(exist_ok=True)

start = perf_counter()

print("Starting Final Residual Model Evaluation...")

with open(METADATA_PATH) as f:
    metadata = json.load(f)

with open(CALIBRATION_PATH) as f:
    calibration = json.load(f)

FEATURES = metadata["features"]
STRENGTH = metadata["adjustment_strength"]

if calibration["prediction_policy"]["adjustment_strength"] != STRENGTH:
    raise ValueError("Model and calibration policy mismatch")

model = xgb.XGBRegressor(n_jobs=4)
model.load_model(MODEL_PATH)

print("Residual model loaded.")
print("Adjustment strength:", STRENGTH)

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

columns = ", ".join(FEATURES)

print("\nLoading 2025 retrospective evaluation dataset...")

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
WHERE dataset_split = 'test'
    AND last_price IS NOT NULL
    AND remaining_maturity > 0
""").df()

con.close()

abstentions = total_requests - len(test)

print("Total valuation requests:",
      f"{total_requests:,}")

print("Supported valuations:",
      f"{len(test):,}")

print("Unsupported valuations:",
      abstentions)

print("Abstention rate:",
      round(100 * abstentions / total_requests, 4),
      "%")

print("\nGenerating final residual predictions...")

prediction_start = perf_counter()

predictions, methods = predict_prices(
    model,
    test,
    FEATURES,
    adjustment_strength=STRENGTH
)

prediction_time = (
    perf_counter() - prediction_start
)

actual = test["target_price"].to_numpy(
    dtype=np.float64
)

baseline = test["last_price"].to_numpy(
    dtype=np.float64
)

if not np.isfinite(actual).all():
    raise ValueError("Invalid test targets")

if (actual <= 0).any():
    raise ValueError("Non-positive test targets")

test["predicted_price"] = predictions
test["prediction_method"] = methods


def metrics(y, pred):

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


baseline_metrics = metrics(
    actual,
    baseline
)

model_metrics = metrics(
    actual,
    predictions
)

print("\n" + "=" * 60)
print("FINAL RESIDUAL MODEL EVALUATION REPORT")
print("=" * 60)

print("\n1. Overall pricing performance:")

comparison = pd.DataFrame([
    {
        "model": "Last-price baseline",
        **baseline_metrics
    },
    {
        "model": "Residual valuation",
        **model_metrics
    }
])

print(comparison.round(6).to_string(index=False))

overall_improvement = (
    100 *
    (
        baseline_metrics["mae"]
        - model_metrics["mae"]
    ) / baseline_metrics["mae"]
)

print("\nOverall MAE improvement:",
      round(overall_improvement, 4), "%")

print("\n2. Pricing performance by liquidity group:")

pricing_report = []

for group, subset in test.groupby(
    "liquidity_group"
):

    y = subset["target_price"].to_numpy(
        dtype=np.float64
    )

    pred = subset["predicted_price"].to_numpy(
        dtype=np.float64
    )

    base = subset["last_price"].to_numpy(
        dtype=np.float64
    )

    b_metrics = metrics(y, base)
    m_metrics = metrics(y, pred)

    improvement = (
        100 *
        (
            b_metrics["mae"]
            - m_metrics["mae"]
        ) / b_metrics["mae"]
        if b_metrics["mae"] > 0
        else np.nan
    )

    pricing_report.append({
        "liquidity_group": group,
        "records": len(subset),
        "baseline_mae": b_metrics["mae"],
        "model_mae": m_metrics["mae"],
        "model_rmse": m_metrics["rmse"],
        "signed_bias": m_metrics["signed_bias"],
        "improvement_percent": improvement
    })

pricing_results = pd.DataFrame(
    pricing_report
)

print(
    pricing_results.round(6)
    .to_string(index=False)
)

print("\n3. Prediction interval evaluation:")

interval_report = []

groups = test["liquidity_group"].to_numpy()

interval_start = perf_counter()

for confidence in [90, 95, 99]:

    alpha = 1 - confidence / 100

    thresholds = test["liquidity_group"].map({
        group: info["thresholds"][str(confidence)]
        for group, info
        in calibration["groups"].items()
    }).to_numpy(dtype=np.float64)

    if not np.isfinite(thresholds).all():
        raise ValueError(
            "Missing or invalid calibration threshold"
        )

    if (thresholds < 0).any():
        raise ValueError(
            "Negative calibration threshold"
        )

    lower = np.maximum(
        0.0,
        predictions - thresholds
    )

    upper = predictions + thresholds

    covered = (
        (actual >= lower)
        & (actual <= upper)
    )

    width = upper - lower

    winkler = (
        width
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
        "empirical_coverage": (
            covered.mean() * 100
        ),
        "coverage_gap": (
            covered.mean() * 100 - confidence
        ),
        "mean_interval_width": width.mean(),
        "winkler_score": winkler.mean()
    })

    for group in np.unique(groups):

        mask = groups == group

        coverage = (
            covered[mask].mean() * 100
        )

        interval_report.append({
            "liquidity_group": group,
            "records": int(mask.sum()),
            "nominal_coverage": confidence,
            "empirical_coverage": coverage,
            "coverage_gap": (
                coverage - confidence
            ),
            "mean_interval_width": (
                width[mask].mean()
            ),
            "winkler_score": (
                winkler[mask].mean()
            )
        })

interval_time = (
    perf_counter() - interval_start
)

interval_results = pd.DataFrame(
    interval_report
)

print(
    interval_results.round(6)
    .to_string(index=False)
)

print("\n4. Primary illiquid bond evaluation (31+ days):")

illiquid = test[
    test["days_since_last_trade"] > 30
]

illiquid_actual = illiquid[
    "target_price"
].to_numpy(dtype=np.float64)

illiquid_pred = illiquid[
    "predicted_price"
].to_numpy(dtype=np.float64)

illiquid_base = illiquid[
    "last_price"
].to_numpy(dtype=np.float64)

illiquid_metrics = metrics(
    illiquid_actual,
    illiquid_pred
)

illiquid_baseline_metrics = metrics(
    illiquid_actual,
    illiquid_base
)

illiquid_improvement = (
    100 *
    (
        illiquid_baseline_metrics["mae"]
        - illiquid_metrics["mae"]
    ) / illiquid_baseline_metrics["mae"]
)

print("Illiquid observations:",
      len(illiquid))

print("Baseline MAE:",
      round(
          illiquid_baseline_metrics["mae"],
          6
      ))

print("Residual model MAE:",
      round(
          illiquid_metrics["mae"],
          6
      ))

print("MAE improvement:",
      round(illiquid_improvement, 4),
      "%")

print("Signed pricing bias:",
      round(
          illiquid_metrics["signed_bias"],
          6
      ))

primary_intervals = []

for confidence in [90, 95, 99]:

    coverage = float(
        illiquid[
            f"covered_{confidence}"
        ].mean() * 100
    )

    mean_width = float((
        illiquid[f"upper_{confidence}"]
        - illiquid[f"lower_{confidence}"]
    ).mean())

    primary_intervals.append({
        "nominal_coverage": confidence,
        "empirical_coverage": coverage,
        "mean_interval_width": mean_width
    })

primary_interval_results = pd.DataFrame(
    primary_intervals
)

print("\nIlliquid bond interval performance:")

print(
    primary_interval_results.round(6)
    .to_string(index=False)
)

print("\n5. Financial and statistical invariants:")

invalid_predictions = int((
    ~np.isfinite(predictions)
    | (predictions <= 0)
).sum())

assert invalid_predictions == 0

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

recent = (
    test["days_since_last_trade"]
    .to_numpy() <= 7
)

assert np.array_equal(
    predictions[recent],
    baseline[recent]
)

print("Invalid final predictions:",
      invalid_predictions)

print("Positive price invariant: PASSED")
print("Interval ordering invariant: PASSED")
print("Nested interval invariant: PASSED")
print("Recent bond policy invariant: PASSED")

print("\n6. Prediction method distribution:")

print(
    test["prediction_method"]
    .value_counts()
)

print("\n7. Performance benchmarks:")

throughput = len(test) / prediction_time

print("Prediction time (seconds):",
      round(prediction_time, 4))

print("Interval evaluation time (seconds):",
      round(interval_time, 4))

print("Batch predictions per second:",
      round(throughput, 2))

print("\n8. Comparison with original uncertainty engine:")

old_path = Path(
    "benchmarks/final_interval_metrics.csv"
)

if old_path.exists():

    old = pd.read_csv(old_path)

    new = interval_results.copy()

    comparison_intervals = old.merge(
        new,
        on=[
            "liquidity_group",
            "nominal_coverage"
        ],
        suffixes=("_original", "_residual")
    )

    comparison_intervals[
        "width_reduction_percent"
    ] = (
        100 *
        (
            comparison_intervals[
                "mean_interval_width_original"
            ]
            - comparison_intervals[
                "mean_interval_width_residual"
            ]
        )
        / comparison_intervals[
            "mean_interval_width_original"
        ]
    )

    report95 = comparison_intervals[
        comparison_intervals[
            "nominal_coverage"
        ] == 95
    ][[
        "liquidity_group",
        "empirical_coverage_original",
        "empirical_coverage_residual",
        "mean_interval_width_original",
        "mean_interval_width_residual",
        "width_reduction_percent",
        "winkler_score_original",
        "winkler_score_residual"
    ]]

    print(
        report95.round(6)
        .to_string(index=False)
    )

    comparison_intervals.to_csv(
        "benchmarks/final_uncertainty_comparison.csv",
        index=False
    )

print("\n9. Sample illiquid bond valuations:")

sample = illiquid[[
    "cusip_id",
    "valuation_date",
    "days_since_last_trade",
    "last_price",
    "target_price",
    "predicted_price",
    "lower_95",
    "upper_95",
    "covered_95"
]].head(10).copy()

numeric_columns = sample.select_dtypes(
    include=[np.number]
).columns

sample[numeric_columns] = (
    sample[numeric_columns].round(4)
)

print(sample.to_string(index=False))

comparison.to_csv(
    "benchmarks/residual_final_comparison.csv",
    index=False
)

pricing_results.to_csv(
    "benchmarks/residual_final_pricing.csv",
    index=False
)

interval_results.to_csv(
    "benchmarks/residual_final_intervals.csv",
    index=False
)

primary_interval_results.to_csv(
    "benchmarks/residual_primary_intervals.csv",
    index=False
)

summary = {
    "evaluation_period": "2025",
    "evaluation_type": "retrospective",
    "model": "residual_xgboost",
    "adjustment_strength": STRENGTH,
    "total_requests": int(total_requests),
    "supported_valuations": int(len(test)),
    "unsupported_valuations": int(abstentions),
    "abstention_rate": (
        abstentions / total_requests
    ),
    "baseline_metrics": baseline_metrics,
    "model_metrics": model_metrics,
    "overall_improvement_percent": (
        overall_improvement
    ),
    "illiquid_records": int(len(illiquid)),
    "illiquid_metrics": illiquid_metrics,
    "illiquid_baseline_metrics": (
        illiquid_baseline_metrics
    ),
    "illiquid_improvement_percent": (
        illiquid_improvement
    ),
    "illiquid_intervals": primary_intervals,
    "invalid_predictions": invalid_predictions,
    "prediction_time_seconds": prediction_time,
    "interval_evaluation_time_seconds": interval_time,
    "batch_throughput": throughput
}

with open(
    "benchmarks/residual_final_evaluation.json",
    "w"
) as f:

    json.dump(
        summary,
        f,
        indent=4,
        allow_nan=False
    )

print("\nTotal execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nFinal benchmark reports saved.")

print("Production model unchanged.")
print("Calibration thresholds unchanged.")

print("\nFinal residual evaluation completed.")
