
import duckdb
from pathlib import Path
from time import perf_counter

INPUT_PATH = "data/processed/bonds_merged.parquet"
OUTPUT_PATH = "data/processed/bond_features.parquet"

Path("data/temp").mkdir(parents=True, exist_ok=True)

start = perf_counter()

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

print("Starting Feature Engineering...")

con.execute(f"""
CREATE VIEW bonds AS
SELECT *
FROM read_parquet('{INPUT_PATH}')
""")

print("Calculating historical features...")

con.execute("""
CREATE VIEW historical AS
SELECT
    cusip_id,
    trade_date AS valuation_date,
    pr AS target_price,

    treasury_date,
    treasury_age_days,

    DGS3MO,
    DGS6MO,
    DGS1,
    DGS2,
    DGS3,
    DGS5,
    DGS7,
    DGS10,
    DGS20,
    DGS30,

    LAG(trade_date) OVER w AS last_trade_date,

    LAG(pr) OVER w AS last_price,

    LAG(ytm) OVER w AS last_ytm,

    LAG(benchmark_spread) OVER w AS last_spread,

    LAG(benchmark_yield) OVER w
        AS last_benchmark_yield,

    LAG(mod_dur) OVER w AS last_duration,

    LAG(convexity) OVER w AS last_convexity,

    LAG(bond_maturity) OVER w AS last_maturity,

    LAG(bond_age) OVER w AS last_bond_age,

    LAG(ff12num) OVER w AS industry,

    LAG(bond_amt_outstanding) OVER w
        AS issue_size,

    AVG(pr) OVER w30 AS avg_price_30d,

    AVG(pr) OVER w90 AS avg_price_90d,

    STDDEV_SAMP(pr) OVER w90
        AS price_volatility_90d,

    COUNT(*) OVER w30 AS trading_days_30d,

    COUNT(*) OVER w90 AS trading_days_90d,

    AVG(qvolume) OVER w30 AS avg_volume_30d,

    AVG(trade_count) OVER w30
        AS avg_trade_count_30d

FROM bonds

WINDOW
    w AS (
        PARTITION BY cusip_id
        ORDER BY trade_date
    ),

    w30 AS (
        PARTITION BY cusip_id
        ORDER BY trade_date
        RANGE BETWEEN INTERVAL 30 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    ),

    w90 AS (
        PARTITION BY cusip_id
        ORDER BY trade_date
        RANGE BETWEEN INTERVAL 90 DAY PRECEDING
        AND INTERVAL 1 DAY PRECEDING
    )
""")

print("Calculating liquidity and maturity features...")

con.execute("""
CREATE VIEW derived AS
SELECT
    *,

    DATE_DIFF(
        'day',
        last_trade_date,
        valuation_date
    ) AS days_since_last_trade,

    last_maturity -
    DATE_DIFF(
        'day',
        last_trade_date,
        valuation_date
    ) / 365.25 AS remaining_maturity,

    last_bond_age +
    DATE_DIFF(
        'day',
        last_trade_date,
        valuation_date
    ) / 365.25 AS bond_age_years,

    DGS10 - DGS2 AS curve_slope

FROM historical
""")

maturities = [
    (0.25, "DGS3MO"),
    (0.50, "DGS6MO"),
    (1.00, "DGS1"),
    (2.00, "DGS2"),
    (3.00, "DGS3"),
    (5.00, "DGS5"),
    (7.00, "DGS7"),
    (10.00, "DGS10"),
    (20.00, "DGS20"),
    (30.00, "DGS30")
]

cases = []

for i in range(len(maturities) - 1):

    t1, y1 = maturities[i]
    t2, y2 = maturities[i + 1]

    cases.append(f"""
        WHEN remaining_maturity BETWEEN {t1} AND {t2}
        THEN {y1} +
            ((remaining_maturity - {t1}) / ({t2} - {t1}))
            * ({y2} - {y1})
    """)

interpolation_sql = (
    "CASE "
    + " ".join(cases)
    + " ELSE NULL END"
)

print("Constructing market features...")

con.execute(f"""
CREATE VIEW market_features AS
SELECT
    *,
    CASE
        WHEN treasury_date IS NULL THEN NULL
        WHEN treasury_age_days > 7 THEN NULL
        ELSE {interpolation_sql}
    END AS market_benchmark_yield
FROM derived
""")

print("Constructing final feature dataset...")

con.execute("""
CREATE VIEW final_features AS
SELECT
    * EXCLUDE (last_maturity, last_bond_age),

    market_benchmark_yield -
    last_benchmark_yield AS benchmark_yield_change,

    CASE
        WHEN days_since_last_trade IS NULL
            THEN 'no_history'

        WHEN days_since_last_trade <= 7
            THEN 'recent'

        WHEN days_since_last_trade <= 30
            THEN 'moderately_stale'

        WHEN days_since_last_trade <= 90
            THEN 'illiquid'

        ELSE 'highly_stale'

    END AS liquidity_group,

    CASE
        WHEN YEAR(valuation_date) BETWEEN 2020 AND 2023
            THEN 'train'

        WHEN YEAR(valuation_date) = 2024
            THEN 'calibration'

        WHEN YEAR(valuation_date) = 2025
            THEN 'test'

        ELSE 'historical'

    END AS dataset_split

FROM market_features

WHERE
    valuation_date >= DATE '2020-01-01'
""")

print("Saving feature dataset...")

con.execute(f"""
COPY (
    SELECT *
    FROM final_features
)
TO '{OUTPUT_PATH}'
(FORMAT PARQUET, COMPRESSION ZSTD)
""")

con.execute(f"""
CREATE VIEW features AS
SELECT *
FROM read_parquet('{OUTPUT_PATH}')
""")

print("\n" + "=" * 60)
print("FEATURE ENGINEERING REPORT")
print("=" * 60)

print("\nDataset summary:")

print(con.execute("""
SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT cusip_id) AS unique_bonds,
    MIN(valuation_date) AS start_date,
    MAX(valuation_date) AS end_date
FROM features
""").df().to_string(index=False))

print("\nDataset split:")

print(con.execute("""
SELECT
    dataset_split,
    COUNT(*) AS records
FROM features
GROUP BY dataset_split
ORDER BY dataset_split
""").df().to_string(index=False))

print("\nLiquidity distribution:")

print(con.execute("""
SELECT
    liquidity_group,
    COUNT(*) AS records,
    COUNT(DISTINCT cusip_id) AS unique_bonds,
    AVG(days_since_last_trade) AS avg_staleness
FROM features
GROUP BY liquidity_group
ORDER BY avg_staleness NULLS LAST
""").df().to_string(index=False))

print("\nMissing historical information:")

print(con.execute("""
SELECT
    COUNT(*) FILTER (
        WHERE last_price IS NULL
    ) AS missing_last_price,

    COUNT(*) FILTER (
        WHERE last_ytm IS NULL
    ) AS missing_last_ytm,

    COUNT(*) FILTER (
        WHERE market_benchmark_yield IS NULL
    ) AS missing_benchmark,

    COUNT(*) FILTER (
        WHERE remaining_maturity <= 0
    ) AS nonpositive_estimated_maturity

FROM features
""").df().to_string(index=False))

print("\nChecking historical invariants...")

violations = con.execute("""
SELECT COUNT(*)
FROM features
WHERE
    last_trade_date >= valuation_date
    OR treasury_date > valuation_date
    OR days_since_last_trade <= 0
    OR trading_days_30d > trading_days_90d
""").fetchone()[0]

print("Invariant violations:", violations)

if violations != 0:
    raise ValueError(
        "Historical feature invariant failed"
    )

print("Historical feature invariants: PASSED")

print("\nSample illiquid bond records:")

print(con.execute("""
SELECT
    cusip_id,
    valuation_date,
    last_trade_date,
    target_price,
    last_price,
    days_since_last_trade,
    trading_days_30d,
    trading_days_90d,
    liquidity_group
FROM features
WHERE days_since_last_trade > 30
LIMIT 10
""").df().to_string(index=False))

print("\nTotal columns:", len(con.execute(
    "DESCRIBE features"
).fetchall()))

print("\nOutput file size (MB):",
      round(Path(OUTPUT_PATH).stat().st_size / 1024**2, 2))

print("Execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nSaved to:", OUTPUT_PATH)

con.close()

print("\nFeature engineering completed successfully.")
