
import json
import numpy as np

from time import perf_counter
from src.feature_engine import FeatureEngine

with open("models/residual_metadata.json") as f:
    metadata = json.load(f)

FEATURES = metadata["features"]

engine = FeatureEngine()

try:

    print("=" * 60)
    print("DYNAMIC FEATURE ENGINE TEST")
    print("=" * 60)

    cusip_id = "53117CAT9"
    valuation_date = "2025-04-02"

    start = perf_counter()

    dynamic = engine.get_features(
        cusip_id,
        valuation_date
    )

    elapsed = perf_counter() - start

    print("\n1. Dynamic feature construction:")

    print(
        dynamic[[
            "cusip_id",
            "valuation_date",
            "last_trade_date",
            "last_price",
            "days_since_last_trade",
            "liquidity_group",
            "peer_count",
            "peer_mean_spread"
        ]].to_string(index=False)
    )

    print("\n2. Comparing with precomputed features...")

    reference = engine.con.execute("""
    SELECT *
    FROM features
    WHERE cusip_id = ?
        AND valuation_date = CAST(? AS DATE)
    """, [
        cusip_id,
        valuation_date
    ]).df()

    assert len(reference) == 1

    mismatches = []

    for feature in FEATURES:

        expected = reference[feature].to_numpy(
            dtype=np.float64
        )

        observed = dynamic[feature].to_numpy(
            dtype=np.float64
        )

        passed = np.allclose(
            expected,
            observed,
            rtol=1e-5,
            atol=1e-7,
            equal_nan=True
        )

        if not passed:

            mismatches.append(feature)

            print(
                feature,
                "Expected:", expected,
                "Observed:", observed
            )

    print("Total model features:", len(FEATURES))

    print(
        "Matching features:",
        len(FEATURES) - len(mismatches)
    )

    print("Mismatched features:", len(mismatches))

    assert not mismatches, \
        "Dynamic feature consistency failed"

    print("Feature consistency test: PASSED")

    print("\n3. Non-trading date inference test:")

    non_trade_date = "2025-04-01"

    trade_count = engine.con.execute("""
    SELECT COUNT(*)
    FROM market
    WHERE cusip_id = ?
        AND trade_date = CAST(? AS DATE)
    """, [
        cusip_id,
        non_trade_date
    ]).fetchone()[0]

    assert trade_count == 0, \
        "Target traded on selected test date"

    non_trade_features = engine.get_features(
        cusip_id,
        non_trade_date
    )

    print(
        non_trade_features[[
            "cusip_id",
            "valuation_date",
            "last_trade_date",
            "last_price",
            "days_since_last_trade",
            "peer_count",
            "peer_mean_spread"
        ]].to_string(index=False)
    )

    assert all(
        feature in non_trade_features.columns
        for feature in FEATURES
    )

    print("Target observations on date:", trade_count)
    print("Non-trading date feature test: PASSED")

    print("\nFeature extraction time (seconds):",
          round(elapsed, 4))

    print("\nAll feature engine tests passed.")

finally:

    engine.close()
