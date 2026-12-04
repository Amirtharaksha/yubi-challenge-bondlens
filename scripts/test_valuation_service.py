
import json
import math

from src.valuation_service import ValuationService


service = ValuationService()

try:

    print("=" * 60)
    print("END-TO-END VALUATION SERVICE TEST")
    print("=" * 60)

    print("\n1. Historical replay valuation:")

    result = service.value_bond(
        "53117CAT9",
        "2025-04-02",
        confidence=95
    )

    print(json.dumps(
        result,
        indent=4,
        allow_nan=False
    ))

    assert result["status"] == "success"

    assert math.isclose(
        result["estimated_price"],
        90.8898,
        abs_tol=0.001
    )

    assert (
        result["comparable_information"]["peer_count"]
        == 160
    )

    print("Historical replay test: PASSED")

    print("\n2. Non-trading date valuation:")

    result = service.value_bond(
        "53117CAT9",
        "2025-04-01",
        confidence=95
    )

    print(json.dumps(
        result,
        indent=4,
        allow_nan=False
    ))

    assert result["status"] == "success"

    assert result["estimated_price"] > 0

    assert (
        result["historical_information"]
        ["days_since_last_trade"] == 812
    )

    interval = result["prediction_interval"]

    assert (
        0 <= interval["lower_bound"]
        <= result["estimated_price"]
        <= interval["upper_bound"]
    )

    print("Non-trading date valuation: PASSED")

    print("\n3. Multiple confidence levels:")

    intervals = {}

    for confidence in [90, 95, 99]:

        result = service.value_bond(
            "53117CAT9",
            "2025-04-01",
            confidence=confidence
        )

        assert result["status"] == "success"

        intervals[confidence] = result[
            "prediction_interval"
        ]

        interval = intervals[confidence]

        print(
            confidence,
            "%",
            "Lower:", interval["lower_bound"],
            "Upper:", interval["upper_bound"],
            "Width:", interval["interval_width"]
        )

    assert (
        intervals[99]["lower_bound"]
        <= intervals[95]["lower_bound"]
        <= intervals[90]["lower_bound"]
    )

    assert (
        intervals[99]["upper_bound"]
        >= intervals[95]["upper_bound"]
        >= intervals[90]["upper_bound"]
    )

    print("Nested interval test: PASSED")

    print("\n4. Unknown bond test:")

    result = service.value_bond(
        "ZZZZZZZZZ",
        "2025-04-01",
        confidence=95
    )

    print(json.dumps(result, indent=4))

    assert result["status"] == "insufficient_data"

    assert result["estimated_price"] is None

    print("Unknown bond handling: PASSED")

    print("\n5. Unsupported valuation date:")

    result = service.value_bond(
        "53117CAT9",
        "2026-12-03",
        confidence=95
    )

    print(json.dumps(result, indent=4))

    assert result["status"] == "insufficient_data"

    print("Unsupported date handling: PASSED")

    print("\n6. Invalid confidence level:")

    try:

        service.value_bond(
            "53117CAT9",
            "2025-04-01",
            confidence=97
        )

    except ValueError:

        print("Invalid confidence handling: PASSED")

    else:

        raise AssertionError(
            "Invalid confidence level accepted"
        )

    print("\n7. Invalid CUSIP length:")

    try:

        service.value_bond(
            "123",
            "2025-04-01",
            confidence=95
        )

    except ValueError:

        print("Invalid CUSIP handling: PASSED")

    else:

        raise AssertionError(
            "Invalid CUSIP accepted"
        )

    print("\n" + "=" * 60)
    print("ALL END-TO-END VALUATION TESTS PASSED")
    print("=" * 60)

finally:

    service.close()
