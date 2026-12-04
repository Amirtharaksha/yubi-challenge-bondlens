
import numpy as np


def predict_prices(model, frame, features):

    X = frame[features].astype(np.float32)

    X = X.replace(
        [np.inf, -np.inf], np.nan
    )

    last_prices = frame["last_price"].to_numpy(
        dtype=np.float64
    )

    days = frame["days_since_last_trade"].to_numpy(
        dtype=np.float64
    )

    if (
        not np.isfinite(last_prices).all()
        or (last_prices <= 0).any()
        or not np.isfinite(days).all()
        or (days <= 0).any()
    ):
        raise ValueError(
            "Invalid historical valuation inputs"
        )

    raw_predictions = model.predict(X).astype(
        np.float64
    )

    invalid = (
        ~np.isfinite(raw_predictions)
        | (raw_predictions <= 0)
    )

    recent = days <= 7

    predictions = np.where(
        recent | invalid,
        last_prices,
        raw_predictions
    )

    methods = np.where(
        recent,
        "last_price",
        np.where(
            invalid,
            "fallback",
            "xgboost"
        )
    )

    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite valuation")

    if (predictions <= 0).any():
        raise ValueError("Non-positive valuation")

    return predictions, methods
