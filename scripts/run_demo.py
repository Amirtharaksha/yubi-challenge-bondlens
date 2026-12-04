
import json
import math
import time
from pathlib import Path

from src.valuation_service import ValuationService


CONFIDENCE_LEVELS = [90, 95, 99]

LIQUIDITY_GROUPS = [
    "recent",
    "moderately_stale",
    "illiquid",
    "highly_stale"
]


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def load_sample_cases():

    manifest_path = Path(
        "data/demo/manifest.json"
    )

    with manifest_path.open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)

    selected = {}

    for case in manifest["sample_cases"]:

        group = case["liquidity_group"]

        if group not in selected:
            selected[group] = case

    require(
        all(group in selected for group in LIQUIDITY_GROUPS),
        "Missing required liquidity groups"
    )

    return [
        selected[group]
        for group in LIQUIDITY_GROUPS
    ]


def validate_result(result, confidence):

    require(
        result["status"] == "success",
        f"Valuation failed: {result}"
    )

    price = result["estimated_price"]

    interval = result["prediction_interval"]

    lower = interval["lower_bound"]
    upper = interval["upper_bound"]

    require(
        math.isfinite(price) and price > 0,
        "Invalid estimated price"
    )

    require(
        math.isfinite(lower) and math.isfinite(upper),
        "Non-finite interval bounds"
    )

    require(
        0 <= lower <= price <= upper,
        "Invalid prediction interval ordering"
    )

    require(
        interval["nominal_coverage"] == confidence,
        "Incorrect confidence level"
    )

    require(
        interval["calibration_samples"] > 0,
        "Missing calibration observations"
    )


def main():

    start = time.perf_counter()

    print("=" * 72)
    print("ILLIQUID ASSET VALUATION ENGINE")
    print("YUBI ENGINEERING CHALLENGE")
    print("=" * 72)

    cases = load_sample_cases()

    print("\nInitializing valuation service...")

    service = ValuationService(
        threads=2,
        memory_limit="1GB",
        data_mode="demo"
    )

    completed = 0

    try:

        for case in cases:

            cusip = case["cusip_id"]

            valuation_date = (
                case["valuation_date"][:10]
            )

            group = case["liquidity_group"]

            print("\n" + "-" * 72)
            print(f"Bond: {cusip}")
            print(f"Valuation date: {valuation_date}")
            print(f"Liquidity group: {group}")

            previous_lower = None
            previous_upper = None
            reference_price = None

            for confidence in CONFIDENCE_LEVELS:

                result = service.value_bond(
                    cusip_id=cusip,
                    valuation_date=valuation_date,
                    confidence=confidence
                )

                validate_result(
                    result,
                    confidence
                )

                price = result["estimated_price"]

                interval = result["prediction_interval"]

                lower = interval["lower_bound"]
                upper = interval["upper_bound"]

                history = result["historical_information"]

                require(
                    history["liquidity_group"] == group,
                    "Incorrect liquidity classification"
                )

                if reference_price is None:

                    reference_price = price

                    print(
                        f"Last traded price: "
                        f"${history['last_price']:.6f}"
                    )

                    print(
                        f"Days since last trade: "
                        f"{history['days_since_last_trade']}"
                    )

                    print(
                        f"Prediction method: "
                        f"{result['prediction_method']}"
                    )

                    print(
                        f"Comparable bonds: "
                        f"{result['comparable_information']['peer_count']}"
                    )

                    print(
                        f"Estimated price: ${price:.6f}"
                    )

                else:

                    require(
                        math.isclose(
                            price,
                            reference_price,
                            rel_tol=0,
                            abs_tol=1e-6
                        ),
                        "Price changed with confidence level"
                    )

                    require(
                        lower <= previous_lower + 1e-6,
                        "Lower intervals are not nested"
                    )

                    require(
                        upper >= previous_upper - 1e-6,
                        "Upper intervals are not nested"
                    )

                print(
                    f"{confidence}% prediction interval: "
                    f"[${lower:.6f}, ${upper:.6f}]"
                )

                previous_lower = lower
                previous_upper = upper

                completed += 1

            print("Invariant checks: PASSED")

        elapsed = time.perf_counter() - start

        print("\n" + "=" * 72)
        print("DEMONSTRATION SUMMARY")
        print("=" * 72)

        print("Dataset mode: demo")
        print(f"Liquidity groups: {len(cases)}")
        print(f"Valuations completed: {completed}")
        print("Failed validations: 0")
        print("All mathematical invariants: PASSED")
        print(f"Total execution time: {elapsed:.3f} seconds")

        print(
            "\nNote: Prediction intervals represent nominal "
            "coverage, not guaranteed future coverage."
        )

        print("\nDEMONSTRATION COMPLETED SUCCESSFULLY")

    finally:

        service.close()


if __name__ == "__main__":
    main()
