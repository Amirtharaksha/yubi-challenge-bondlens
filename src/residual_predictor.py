
import numpy as np


def predict_prices(
    model,
    frame,
    features,
    adjustment_strength=0.75
):

    if (
        not np.isfinite(adjustment_strength)
        or not 0 <= adjustment_strength <= 1
    ):
        raise ValueError(
            "Invalid adjustment strength"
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

    predictions = last_prices.copy()

    methods = np.full(
        len(frame),
        "last_price",
        dtype=object
    )

    stale = days > 7

    if stale.any() and adjustment_strength > 0:

        X = frame.loc[stale, features].astype(
            np.float32
        )

        X = X.replace(
            [np.inf, -np.inf], np.nan
        )

        predicted_changes = model.predict(
            X
        ).astype(np.float64)

        adjusted_prices = (
            last_prices[stale]
            + adjustment_strength
            * predicted_changes
        )

        invalid = (
            ~np.isfinite(adjusted_prices)
            | (adjusted_prices <= 0)
        )

        predictions[stale] = np.where(
            invalid,
            last_prices[stale],
            adjusted_prices
        )

        methods[stale] = np.where(
            invalid,
            "fallback",
            "residual_xgboost"
        )

    if not np.isfinite(predictions).all():
        raise ValueError(
            "Non-finite valuation detected"
        )

    if (predictions <= 0).any():
        raise ValueError(
            "Non-positive valuation detected"
        )

    return predictions, methods
