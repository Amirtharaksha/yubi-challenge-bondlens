
import json
import math
import xgboost as xgb

from datetime import date
from time import perf_counter

from src.feature_engine import (
    FeatureEngine,
    InsufficientDataError
)

from src.residual_predictor import predict_prices


MODEL_PATH = "models/residual_model.json"

METADATA_PATH = "models/residual_metadata.json"

CALIBRATION_PATH = "models/residual_calibration.json"


def safe_number(value):

    try:

        value = float(value)

        return value if math.isfinite(value) else None

    except (TypeError, ValueError):

        return None


class ValuationService:

    def __init__(
    self,
    threads=4,
    memory_limit="2GB",
    data_mode=None
    ):

        with open(METADATA_PATH) as f:
            self.metadata = json.load(f)

        with open(CALIBRATION_PATH) as f:
            self.calibration = json.load(f)

        self.features = self.metadata["features"]

        self.strength = self.metadata[
            "adjustment_strength"
        ]

        policy = self.calibration["prediction_policy"]

        if policy["adjustment_strength"] != self.strength:
            raise ValueError(
                "Model and calibration mismatch"
            )

        if policy["stale_method"] != "residual_xgboost":
            raise ValueError(
                "Incorrect calibration model"
            )

        self.model = xgb.XGBRegressor(n_jobs=threads)

        self.model.load_model(MODEL_PATH)

        self.feature_engine = FeatureEngine(
        threads=threads,
        memory_limit=memory_limit,
        data_mode=data_mode
        )

    def close(self):

        self.feature_engine.close()

    def value_bond(
        self,
        cusip_id,
        valuation_date,
        confidence=95
    ):

        start = perf_counter()

        cusip_id = cusip_id.strip().upper()

        valuation_date = date.fromisoformat(
            str(valuation_date)
        )

        if confidence not in [90, 95, 99]:

            raise ValueError(
                "Supported coverage levels: 90, 95, 99"
            )

        try:

            frame = self.feature_engine.get_features(
                cusip_id,
                valuation_date
            )

        except InsufficientDataError as error:

            return {
                "status": "insufficient_data",
                "cusip_id": cusip_id,
                "valuation_date": str(valuation_date),
                "estimated_price": None,
                "prediction_interval": None,
                "reason": str(error),
                "latency_ms": round(
                    (perf_counter() - start) * 1000,
                    2
                )
            }

        feature_time = perf_counter() - start

        missing = [
            feature
            for feature in self.features
            if feature not in frame.columns
        ]

        if missing:

            raise ValueError(
                f"Missing model features: {missing}"
            )

        row = frame.iloc[0]

        predictions, methods = predict_prices(
            self.model,
            frame,
            self.features,
            adjustment_strength=self.strength
        )

        estimated_price = float(predictions[0])

        method = str(methods[0])

        liquidity_group = str(
            row["liquidity_group"]
        )

        group_calibration = self.calibration[
            "groups"
        ].get(liquidity_group)

        if group_calibration is None:

            raise ValueError(
                "No calibration for liquidity group"
            )

        threshold = float(
            group_calibration["thresholds"][
                str(confidence)
            ]
        )

        if not math.isfinite(threshold) \
                or threshold < 0:

            raise ValueError(
                "Invalid uncertainty threshold"
            )

        lower = max(
            0.0,
            estimated_price - threshold
        )

        upper = estimated_price + threshold

        if not all(
            math.isfinite(value)
            for value in [
                estimated_price,
                lower,
                upper
            ]
        ):

            raise ValueError(
                "Non-finite valuation result"
            )

        if estimated_price <= 0:

            raise ValueError(
                "Non-positive estimated price"
            )

        if not 0 <= lower <= estimated_price <= upper:

            raise ValueError(
                "Prediction interval invariant failed"
            )

        last_price = float(row["last_price"])

        days = int(
            row["days_since_last_trade"]
        )

        peer_count = int(row["peer_count"])

        warnings = []

        if days > 90:

            warnings.append(
                "Historical price is highly stale."
            )

        if peer_count < 5:

            warnings.append(
                "Insufficient comparable bond observations."
            )

        if method == "fallback":

            warnings.append(
                "Invalid ML valuation. "
                "Last observed price used as fallback."
            )

        if int(row["treasury_age_days"]) > 0:

            warnings.append(
                "Treasury data is from an earlier date."
            )

        if safe_number(
            row["market_benchmark_yield"]
        ) is None:

            warnings.append(
                "Maturity-matched Treasury yield unavailable."
            )

        warnings.append(
            "Prediction interval coverage is nominal. "
            "Future empirical coverage is not guaranteed."
        )

        result = {
            "status": "success",

            "cusip_id": cusip_id,

            "valuation_date": str(valuation_date),

            "price_unit": "USD per 100 face value",

            "estimated_price": round(
                estimated_price, 6
            ),

            "prediction_method": method,

            "prediction_interval": {
                "nominal_coverage": confidence,
                "lower_bound": round(lower, 6),
                "upper_bound": round(upper, 6),
                "interval_width": round(
                    upper - lower, 6
                ),
                "conformal_threshold": round(
                    threshold, 6
                ),
                "calibration_samples": (
                    group_calibration["records"]
                ),
                "calibration_period": (
                    self.calibration["calibration_period"]
                )
            },

            "historical_information": {
                "last_trade_date": str(
                    row["last_trade_date"].date()
                ),
                "last_price": round(last_price, 6),
                "days_since_last_trade": days,
                "price_adjustment": round(
                    estimated_price - last_price, 6
                ),
                "liquidity_group": liquidity_group,
                "trading_days_30d": int(
                    row["trading_days_30d"]
                ),
                "trading_days_90d": int(
                    row["trading_days_90d"]
                )
            },

            "market_information": {
                "remaining_maturity_years": safe_number(
                    row["remaining_maturity"]
                ),
                "benchmark_yield": safe_number(
                    row["market_benchmark_yield"]
                ),
                "last_spread": safe_number(
                    row["last_spread"]
                ),
                "treasury_date": str(
                    row["treasury_date"]
                ),
                "treasury_age_days": int(
                    row["treasury_age_days"]
                )
            },

            "comparable_information": {
                "peer_count": peer_count,
                "peer_mean_spread": safe_number(
                    row["peer_mean_spread"]
                ),
                "peer_spread_std": safe_number(
                    row["peer_spread_std"]
                ),
                "peer_estimated_yield": safe_number(
                    row["peer_estimated_yield"]
                )
            },

            "warnings": warnings,

            "performance": {
                "feature_extraction_ms": round(
                    feature_time * 1000, 2
                ),
                "total_latency_ms": round(
                    (perf_counter() - start) * 1000,
                    2
                )
            }
        }

        return result
