
import json
import pytest
import numpy as np

from src.valuation_service import ValuationService


@pytest.fixture(scope="module")
def service():

    instance = ValuationService()

    yield instance

    instance.close()


def test_historical_replay(service):

    result = service.value_bond(
        "53117CAT9",
        "2025-04-02",
        95
    )

    assert result["status"] == "success"

    assert result["estimated_price"] == pytest.approx(
        90.889795,
        abs=0.001
    )

    assert (
        result["comparable_information"]["peer_count"]
        == 160
    )


def test_non_trading_date(service):

    count = service.feature_engine.con.execute("""
        SELECT COUNT(*)
        FROM market
        WHERE cusip_id = '53117CAT9'
        AND trade_date = DATE '2025-04-01'
    """).fetchone()[0]

    assert count == 0

    result = service.value_bond(
        "53117CAT9",
        "2025-04-01",
        95
    )

    assert result["status"] == "success"

    assert result["estimated_price"] > 0

    assert (
        result["historical_information"]
        ["days_since_last_trade"] == 812
    )


@pytest.mark.parametrize(
    "confidence",
    [90, 95, 99]
)
def test_interval_validity(service, confidence):

    result = service.value_bond(
        "53117CAT9",
        "2025-04-01",
        confidence
    )

    interval = result["prediction_interval"]

    price = result["estimated_price"]

    assert np.isfinite(price)

    assert price > 0

    assert (
        0 <= interval["lower_bound"]
        <= price
        <= interval["upper_bound"]
    )

    assert (
        interval["nominal_coverage"]
        == confidence
    )

    json.dumps(result, allow_nan=False)


def test_nested_intervals(service):

    intervals = {}

    for confidence in [90, 95, 99]:

        result = service.value_bond(
            "53117CAT9",
            "2025-04-01",
            confidence
        )

        intervals[confidence] = result[
            "prediction_interval"
        ]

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


def test_unknown_bond(service):

    result = service.value_bond(
        "ZZZZZZZZZ",
        "2025-04-01",
        95
    )

    assert result["status"] == "insufficient_data"

    assert result["estimated_price"] is None


def test_unsupported_date(service):

    result = service.value_bond(
        "53117CAT9",
        "2026-12-03",
        95
    )

    assert result["status"] == "insufficient_data"


def test_invalid_confidence(service):

    with pytest.raises(ValueError):

        service.value_bond(
            "53117CAT9",
            "2025-04-01",
            97
        )


def test_invalid_cusip(service):

    with pytest.raises(ValueError):

        service.value_bond(
            "123",
            "2025-04-01",
            95
        )


def test_multiple_feature_consistency(service):

    engine = service.feature_engine

    features = service.features

    samples = engine.con.execute("""
        SELECT *
        FROM features
        WHERE valuation_date >= DATE '2025-01-01'
          AND last_price IS NOT NULL
          AND remaining_maturity > 0

        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY liquidity_group
            ORDER BY HASH(cusip_id, valuation_date),
                     cusip_id, valuation_date
        ) <= 2
    """).df()

    assert len(samples) == 8

    for _, reference in samples.iterrows():

        dynamic = engine.get_features(
            reference["cusip_id"],
            reference["valuation_date"].date()
        )

        for feature in features:

            expected = np.asarray(
                [reference[feature]],
                dtype=np.float64
            )

            observed = dynamic[feature].to_numpy(
                dtype=np.float64
            )

            np.testing.assert_allclose(
                observed,
                expected,
                rtol=1e-5,
                atol=1e-7,
                equal_nan=True,
                err_msg=(
                    f"Feature mismatch: {feature}, "
                    f"Bond: {reference['cusip_id']}, "
                    f"Date: {reference['valuation_date']}"
                )
            )


def test_target_observation_exclusion(service):

    engine = service.feature_engine
    con = engine.con

    cusip = "53117CAT9"
    valuation_date = "2025-04-02"

    original = engine.get_features(
        cusip,
        valuation_date
    )

    original_result = service.value_bond(
        cusip,
        valuation_date,
        95
    )

    try:

        con.execute("""
            CREATE OR REPLACE VIEW market AS
            SELECT *
            FROM read_parquet(
                'data/processed/bonds_merged.parquet'
            )
            WHERE NOT (
                cusip_id = '53117CAT9'
                AND trade_date = DATE '2025-04-02'
            )
        """)

        count = con.execute("""
            SELECT COUNT(*)
            FROM market
            WHERE cusip_id = '53117CAT9'
            AND trade_date = DATE '2025-04-02'
        """).fetchone()[0]

        assert count == 0

        modified = engine.get_features(
            cusip,
            valuation_date
        )

        modified_result = service.value_bond(
            cusip,
            valuation_date,
            95
        )

        for feature in service.features:

            np.testing.assert_allclose(
                original[feature].to_numpy(
                    dtype=np.float64
                ),
                modified[feature].to_numpy(
                    dtype=np.float64
                ),
                rtol=1e-5,
                atol=1e-7,
                equal_nan=True
            )

        assert (
            original_result["estimated_price"]
            == pytest.approx(
                modified_result["estimated_price"],
                abs=0.00001
            )
        )

        assert (
            original_result["prediction_interval"]
            == modified_result["prediction_interval"]
        )

    finally:

        con.execute("""
            CREATE OR REPLACE VIEW market AS
            SELECT *
            FROM read_parquet(
                'data/processed/bonds_merged.parquet'
            )
        """)
