import duckdb
import numpy as np
import pandas as pd
from src.data_config import DataConfig
from datetime import date


MIN_PEERS = 5

# Fitted spread limits from build_comparables.py
LOWER_SPREAD = -0.00025814728986811624
UPPER_SPREAD = 0.527733988459836

TENORS = [
    0.25, 0.5, 1, 2, 3, 5, 7, 10, 20, 30
]

TREASURY_COLUMNS = [
    "DGS3MO", "DGS6MO", "DGS1",
    "DGS2", "DGS3", "DGS5",
    "DGS7", "DGS10", "DGS20",
    "DGS30"
]


class InsufficientDataError(ValueError):
    pass


def get_liquidity_group(days):

    if days <= 7:
        return "recent"

    if days <= 30:
        return "moderately_stale"

    if days <= 90:
        return "illiquid"

    return "highly_stale"


def maturity_group(maturity):

    if pd.isna(maturity) or maturity <= 0:
        return None

    if maturity <= 2:
        return 1

    if maturity <= 5:
        return 2

    if maturity <= 10:
        return 3

    return 4


def spread_group(spread):

    if pd.isna(spread):
        return None

    if spread <= 0.02:
        return 1

    if spread <= 0.05:
        return 2

    if spread <= 0.10:
        return 3

    return 4


def interpolate_yield(maturity, treasury):

    if not 0.25 <= maturity <= 30:
        return np.nan

    yields = [
        treasury[column]
        for column in TREASURY_COLUMNS
    ]

    if not np.isfinite(yields).all():
        return np.nan

    return float(
        np.interp(maturity, TENORS, yields)
    )


class FeatureEngine:

    def __init__(
        self,
        threads=4,
        memory_limit="2GB",
        data_mode=None
    ):

        self.data_config = DataConfig(data_mode)
        self.data_mode = self.data_config.mode

        self.con = duckdb.connect()

        self.con.execute(
            "SET memory_limit = ?",
            [memory_limit]
        )

        self.con.execute(
            "SET threads = ?",
            [threads]
        )

        self.con.execute(
            "SET temp_directory = 'data/temp'"
        )

        self.con.read_parquet(
            str(self.data_config.market_path)
        ).create_view("market", replace=True)

        self.con.read_parquet(
            str(self.data_config.treasury_path)
        ).create_view("treasury_source", replace=True)

        self.con.execute("""
        CREATE VIEW treasury AS
        SELECT
            CAST(observation_date AS DATE)
                AS treasury_date,
            * EXCLUDE (observation_date)
        FROM treasury_source
        """)

        self.con.read_parquet(
            str(self.data_config.features_path)
        ).create_view("features", replace=True)

        self.start_date, self.end_date = (
            self.con.execute("""
            SELECT
                MIN(valuation_date),
                MAX(valuation_date)
            FROM features
            """).fetchone()
        )

    def close(self):

        self.con.close()

    def get_features(self, cusip_id, valuation_date):

        cusip_id = cusip_id.strip().upper()
        valuation_date = date.fromisoformat(
            str(valuation_date)
        )

        if len(cusip_id) != 9:
            raise ValueError("Invalid CUSIP length")

        if not self.data_config.supports_bond(cusip_id):
            raise InsufficientDataError(
                "Bond is not supported by the demo dataset"
            )

        if not self.data_config.supports_date(valuation_date):
            raise InsufficientDataError(
                "Date outside supported demo period"
            )

        if not self.start_date <= valuation_date <= self.end_date:
            raise InsufficientDataError(
                "Date outside supported dataset period"
            )

        market_available = self.con.execute("""
        SELECT EXISTS (
            SELECT 1
            FROM market
            WHERE trade_date = ?
        )
        """, [valuation_date]).fetchone()[0]

        if not market_available:
            raise InsufficientDataError(
                "No corporate market observations "
                "available on valuation date"
            )

        last = self.con.execute("""
        SELECT
            trade_date AS last_trade_date,
            pr AS last_price,
            ytm AS last_ytm,
            benchmark_spread AS last_spread,
            benchmark_yield AS last_benchmark_yield,
            mod_dur AS last_duration,
            convexity AS last_convexity,
            bond_maturity AS last_maturity,
            bond_age AS last_bond_age,
            ff12num AS industry,
            bond_amt_outstanding AS issue_size
        FROM market
        WHERE cusip_id = ?
            AND trade_date < ?
        ORDER BY trade_date DESC
        LIMIT 1
        """, [
            cusip_id,
            valuation_date
        ]).df()

        if last.empty:
            raise InsufficientDataError(
                "No historical bond observations"
            )

        record = last.iloc[0].to_dict()

        last_date = pd.Timestamp(
            record["last_trade_date"]
        ).date()

        days = (
            valuation_date - last_date
        ).days

        if days <= 0:
            raise ValueError(
                "Historical date invariant failed"
            )

        record["days_since_last_trade"] = days

        record["remaining_maturity"] = (
            record["last_maturity"]
            - days / 365.25
        )

        record["bond_age_years"] = (
            record["last_bond_age"]
            + days / 365.25
        )

        if not np.isfinite(record["last_price"]) \
                or record["last_price"] <= 0:
            raise InsufficientDataError(
                "Invalid historical price"
            )

        if not np.isfinite(record["remaining_maturity"]) \
                or record["remaining_maturity"] <= 0:
            raise InsufficientDataError(
                "Bond maturity unavailable or expired"
            )

        rolling = self.con.execute("""
        WITH history AS (
            SELECT
                *,
                DATE_DIFF(
                    'day', trade_date,
                    CAST(? AS DATE)
                ) AS age_days
            FROM market
            WHERE cusip_id = ?
                AND trade_date < ?
                AND trade_date >=
                    CAST(? AS DATE) - INTERVAL 90 DAY
        )
        SELECT
            AVG(pr) FILTER (
                WHERE age_days <= 30
            ) AS avg_price_30d,

            AVG(pr) AS avg_price_90d,

            STDDEV_SAMP(pr)
                AS price_volatility_90d,

            COUNT(*) FILTER (
                WHERE age_days <= 30
            ) AS trading_days_30d,

            COUNT(*) AS trading_days_90d,

            AVG(qvolume) FILTER (
                WHERE age_days <= 30
            ) AS avg_volume_30d,

            AVG(trade_count) FILTER (
                WHERE age_days <= 30
            ) AS avg_trade_count_30d

        FROM history
        """, [
            valuation_date,
            cusip_id,
            valuation_date,
            valuation_date
        ]).df()

        record.update(
            rolling.iloc[0].to_dict()
        )

        treasury = self.con.execute("""
        SELECT *
        FROM treasury
        WHERE treasury_date <= ?
        ORDER BY treasury_date DESC
        LIMIT 1
        """, [valuation_date]).df()

        if treasury.empty:
            raise InsufficientDataError(
                "No Treasury market data"
            )

        treasury_record = (
            treasury.iloc[0].to_dict()
        )

        treasury_date = pd.Timestamp(
            treasury_record["treasury_date"]
        ).date()

        treasury_age = (
            valuation_date - treasury_date
        ).days

        if treasury_age < 0:
            raise ValueError(
                "Future Treasury observation detected"
            )

        if treasury_age > 7:
            raise InsufficientDataError(
                "Treasury market data is stale"
            )

        for column in TREASURY_COLUMNS:

            record[column] = (
                treasury_record[column]
            )

        record["treasury_date"] = treasury_date
        record["treasury_age_days"] = treasury_age

        record["curve_slope"] = (
            record["DGS10"] - record["DGS2"]
        )

        record["market_benchmark_yield"] = (
            interpolate_yield(
                record["remaining_maturity"],
                treasury_record
            )
        )

        record["benchmark_yield_change"] = (
            record["market_benchmark_yield"]
            - record["last_benchmark_yield"]
        )

        record.update(
            self.get_peer_features(
                cusip_id,
                valuation_date,
                record
            )
        )

        record["cusip_id"] = cusip_id
        record["valuation_date"] = valuation_date

        record["liquidity_group"] = (
            get_liquidity_group(days)
        )

        return pd.DataFrame([record])

    def get_peer_features(
        self,
        cusip_id,
        valuation_date,
        record
    ):

        result = {
            "peer_count": 0,
            "peer_mean_spread": np.nan,
            "peer_spread_std": np.nan,
            "peer_estimated_yield": np.nan,
            "peer_spread_change": np.nan
        }

        maturity = maturity_group(
            record["remaining_maturity"]
        )

        risk = spread_group(
            record["last_spread"]
        )

        industry = record["industry"]

        if (
            pd.isna(industry)
            or maturity is None
            or risk is None
        ):
            return result

        count, mean, std = self.con.execute("""
        WITH eligible AS (
            SELECT
                f.cusip_id,

                LEAST(
                    ?,
                    GREATEST(
                        ?,
                        m.benchmark_spread
                    )
                ) AS robust_spread

            FROM features f

            JOIN market m
                ON f.cusip_id = m.cusip_id
                AND f.valuation_date = m.trade_date

            WHERE f.valuation_date = ?
                AND f.cusip_id <> ?
                AND f.industry = ?
                AND f.remaining_maturity > 0
                AND f.last_spread IS NOT NULL
                AND m.benchmark_spread IS NOT NULL
                AND isfinite(m.benchmark_spread)

                AND (
                    CASE
                        WHEN f.remaining_maturity <= 2
                            THEN 1
                        WHEN f.remaining_maturity <= 5
                            THEN 2
                        WHEN f.remaining_maturity <= 10
                            THEN 3
                        ELSE 4
                    END
                ) = ?

                AND (
                    CASE
                        WHEN f.last_spread <= 0.02
                            THEN 1
                        WHEN f.last_spread <= 0.05
                            THEN 2
                        WHEN f.last_spread <= 0.10
                            THEN 3
                        ELSE 4
                    END
                ) = ?
        )
        SELECT
            COUNT(*),
            AVG(robust_spread),
            STDDEV_SAMP(robust_spread)
        FROM eligible
        """, [
            UPPER_SPREAD,
            LOWER_SPREAD,
            valuation_date,
            cusip_id,
            float(industry),
            maturity,
            risk
        ]).fetchone()

        result["peer_count"] = int(count)

        if count >= MIN_PEERS:

            result["peer_mean_spread"] = mean

            result["peer_spread_std"] = std

            result["peer_estimated_yield"] = (
                mean
                + record["market_benchmark_yield"]
            )

            result["peer_spread_change"] = (
                mean - record["last_spread"]
            )

        return result
