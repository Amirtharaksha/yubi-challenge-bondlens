
import json
import numpy as np

from time import perf_counter
from src.valuation_service import ValuationService


print("=" * 65)
print("FULL VS DEMO DATASET EQUIVALENCE TEST")
print("=" * 65)

with open("data/demo/manifest.json", encoding="utf-8") as file:
    manifest = json.load(file)

cases = [
    (
        record["cusip_id"],
        record["valuation_date"][:10]
    )
    for record in manifest["sample_cases"]
]

cases.extend([
    ("53117CAT9", "2025-04-01"),
    ("53117CAT9", "2025-04-02")
])

start = perf_counter()

full = ValuationService(data_mode="full")
demo = None

try:

    demo = ValuationService(data_mode="demo")

    assert full.features == demo.features

    successful = 0
    maximum_feature_difference = 0.0
    maximum_price_difference = 0.0

    full_latencies = []
    demo_latencies = []

    print("\nComparing valuation cases...\n")

    for cusip, valuation_date in cases:

        full_features = full.feature_engine.get_features(
            cusip,
            valuation_date
        )

        demo_features = demo.feature_engine.get_features(
            cusip,
            valuation_date
        )

        for feature in full.features:

            expected = full_features[feature].to_numpy(
                dtype=np.float64
            )

            observed = demo_features[feature].to_numpy(
                dtype=np.float64
            )

            np.testing.assert_allclose(
                expected,
                observed,
                rtol=1e-5,
                atol=1e-7,
                equal_nan=True,
                err_msg=f"{cusip} {valuation_date}: {feature}"
            )

            finite = (
                np.isfinite(expected)
                & np.isfinite(observed)
            )

            if finite.any():

                difference = float(
                    np.max(
                        np.abs(
                            expected[finite] - observed[finite]
                        )
                    )
                )

                maximum_feature_difference = max(
                    maximum_feature_difference,
                    difference
                )

        for confidence in [90, 95, 99]:

            full_result = full.value_bond(
                cusip,
                valuation_date,
                confidence
            )

            demo_result = demo.value_bond(
                cusip,
                valuation_date,
                confidence
            )

            assert full_result["status"] == "success"
            assert demo_result["status"] == "success"

            full_price = full_result["estimated_price"]
            demo_price = demo_result["estimated_price"]

            difference = abs(full_price - demo_price)

            maximum_price_difference = max(
                maximum_price_difference,
                difference
            )

            assert difference <= 0.0001

            assert (
                full_result["prediction_method"]
                == demo_result["prediction_method"]
            )

            full_interval = full_result["prediction_interval"]
            demo_interval = demo_result["prediction_interval"]

            for key in [
                "lower_bound",
                "upper_bound",
                "interval_width",
                "conformal_threshold"
            ]:

                np.testing.assert_allclose(
                    full_interval[key],
                    demo_interval[key],
                    atol=0.0001,
                    rtol=0
                )

            assert (
                full_interval["calibration_samples"]
                == demo_interval["calibration_samples"]
            )

            assert (
                full_interval["nominal_coverage"]
                == demo_interval["nominal_coverage"]
            )

            assert (
                full_result["historical_information"]["liquidity_group"]
                == demo_result["historical_information"]["liquidity_group"]
            )

            assert (
                full_result["comparable_information"]["peer_count"]
                == demo_result["comparable_information"]["peer_count"]
            )

            full_latencies.append(
                full_result["performance"]["total_latency_ms"]
            )

            demo_latencies.append(
                demo_result["performance"]["total_latency_ms"]
            )

            successful += 1

        print(
            f"{cusip} | "
            f"{valuation_date} | "
            f"Price: {demo_price:.6f} | "
            f"All {len(full.features)} features matched | PASSED"
        )

    print("\nChecking unsupported demo requests...")

    peer_bonds = demo.feature_engine.con.execute("""
        SELECT DISTINCT cusip_id
        FROM features
        ORDER BY cusip_id
    """).fetchall()

    unsupported_bond = next(
        row[0]
        for row in peer_bonds
        if row[0] not in
        demo.feature_engine.data_config.supported_bonds
    )

    result = demo.value_bond(
        unsupported_bond,
        "2025-04-01",
        95
    )

    assert result["status"] == "insufficient_data"
    assert result["estimated_price"] is None

    print("Unsupported peer bond rejection: PASSED")

    result = demo.value_bond(
        "53117CAT9",
        "2025-04-07",
        95
    )

    assert result["status"] == "insufficient_data"

    print("Unsupported demo date rejection: PASSED")

    print("\n" + "=" * 65)
    print("EQUIVALENCE TEST SUMMARY")
    print("=" * 65)

    print("Valuation cases:", len(cases))

    print("Features compared per case:", len(full.features))

    print("Confidence levels: 90%, 95%, 99%")

    print("Successful valuation comparisons:", successful)

    print(
        "Maximum absolute feature difference:",
        maximum_feature_difference
    )

    print(
        "Maximum price difference:",
        maximum_price_difference
    )

    print(
        "Mean full-mode latency (ms):",
        round(float(np.mean(full_latencies)), 4)
    )

    print(
        "Mean demo-mode latency (ms):",
        round(float(np.mean(demo_latencies)), 4)
    )

    print(
        "Total test time:",
        round(perf_counter() - start, 2),
        "seconds"
    )

    print("\nALL DEMO EQUIVALENCE TESTS PASSED")

finally:

    full.close()

    if demo is not None:
        demo.close()
