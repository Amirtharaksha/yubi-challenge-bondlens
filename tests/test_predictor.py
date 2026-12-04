
import pytest
import numpy as np
import pandas as pd

from src.residual_predictor import predict_prices


FEATURES = [
    "last_price",
    "days_since_last_trade"
]


class MockModel:

    def __init__(self, change):

        self.change = change
        self.calls = 0

    def predict(self, X):

        self.calls += 1

        return np.full(
            len(X),
            self.change,
            dtype=np.float64
        )


def create_frame(price=100.0, days=45):

    return pd.DataFrame({
        "last_price": [price],
        "days_since_last_trade": [days]
    })


@pytest.mark.parametrize("days", [1, 3, 7])
def test_recent_bond_policy(days):

    model = MockModel(-10.0)

    predictions, methods = predict_prices(
        model,
        create_frame(days=days),
        FEATURES
    )

    assert predictions[0] == 100.0
    assert methods[0] == "last_price"

    assert model.calls == 0


@pytest.mark.parametrize("days", [8, 30, 31, 90, 91])
def test_residual_adjustment(days):

    model = MockModel(-4.0)

    predictions, methods = predict_prices(
        model,
        create_frame(days=days),
        FEATURES,
        adjustment_strength=0.75
    )

    assert predictions[0] == pytest.approx(97.0)

    assert methods[0] == "residual_xgboost"


@pytest.mark.parametrize(
    "change",
    [-200.0, np.nan, np.inf, -np.inf]
)
def test_invalid_prediction_fallback(change):

    model = MockModel(change)

    predictions, methods = predict_prices(
        model,
        create_frame(),
        FEATURES
    )

    assert predictions[0] == 100.0

    assert methods[0] == "fallback"


def test_zero_prediction_fallback():

    model = MockModel(-100.0)

    predictions, methods = predict_prices(
        model,
        create_frame(),
        FEATURES,
        adjustment_strength=1.0
    )

    assert predictions[0] == 100.0
    assert methods[0] == "fallback"


@pytest.mark.parametrize(
    "price",
    [0.0, -10.0, np.nan, np.inf]
)
def test_invalid_historical_price(price):

    with pytest.raises(ValueError):

        predict_prices(
            MockModel(1.0),
            create_frame(price=price),
            FEATURES
        )


@pytest.mark.parametrize(
    "days",
    [0, -1, np.nan, np.inf]
)
def test_invalid_staleness(days):

    with pytest.raises(ValueError):

        predict_prices(
            MockModel(1.0),
            create_frame(days=days),
            FEATURES
        )


@pytest.mark.parametrize(
    "strength",
    [-0.1, 1.1, np.nan, np.inf]
)
def test_invalid_adjustment_strength(strength):

    with pytest.raises(ValueError):

        predict_prices(
            MockModel(1.0),
            create_frame(),
            FEATURES,
            adjustment_strength=strength
        )


def test_zero_adjustment_strength():

    model = MockModel(-10.0)

    predictions, methods = predict_prices(
        model,
        create_frame(),
        FEATURES,
        adjustment_strength=0.0
    )

    assert predictions[0] == 100.0
    assert methods[0] == "last_price"
    assert model.calls == 0


def test_mixed_liquidity_batch():

    model = MockModel(-4.0)

    frame = pd.DataFrame({
        "last_price": [100.0, 95.0, 90.0],
        "days_since_last_trade": [3, 30, 100]
    })

    predictions, methods = predict_prices(
        model,
        frame,
        FEATURES,
        adjustment_strength=0.75
    )

    np.testing.assert_allclose(
        predictions,
        [100.0, 92.0, 87.0]
    )

    assert methods.tolist() == [
        "last_price",
        "residual_xgboost",
        "residual_xgboost"
    ]

    assert np.isfinite(predictions).all()
    assert (predictions > 0).all()
