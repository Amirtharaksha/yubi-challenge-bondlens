
import duckdb
from time import perf_counter

start = perf_counter()

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

con.execute("""
CREATE VIEW bonds AS
SELECT *
FROM read_parquet(
    'data/processed/bonds_merged.parquet'
)
""")

con.execute("""
CREATE VIEW features AS
SELECT *
FROM read_parquet(
    'data/processed/bond_features.parquet'
)
""")

print("=" * 60)
print("FINAL DATA VALIDATION REPORT")
print("=" * 60)

print("\n1. Extreme spread statistics:")

print(con.execute("""
SELECT
    COUNT(*) FILTER (
        WHERE benchmark_spread > 0.20
    ) AS above_20_percent,

    COUNT(*) FILTER (
        WHERE benchmark_spread > 0.50
    ) AS above_50_percent,

    COUNT(*) FILTER (
        WHERE benchmark_spread > 1.00
    ) AS above_100_percent,

    COUNT(*) FILTER (
        WHERE benchmark_spread < 0
    ) AS negative_spreads

FROM bonds
WHERE trade_date < DATE '2024-01-01'
""").df().to_string(index=False))

print("\n2. Extreme spread observations:")

print(con.execute("""
SELECT
    cusip_id,
    trade_date,
    pr,
    ytm,
    benchmark_yield,
    benchmark_spread,
    bond_maturity,
    trade_count,
    mod_dur
FROM bonds
WHERE
    benchmark_spread IS NOT NULL
    AND trade_date < DATE '2024-01-01'
ORDER BY benchmark_spread DESC
LIMIT 15
""").df().to_string(index=False))

print("\n3. Training period spread percentiles:")

print(con.execute("""
SELECT
    APPROX_QUANTILE(
        benchmark_spread, 0.01
    ) AS p01,

    APPROX_QUANTILE(
        benchmark_spread, 0.50
    ) AS median,

    APPROX_QUANTILE(
        benchmark_spread, 0.95
    ) AS p95,

    APPROX_QUANTILE(
        benchmark_spread, 0.99
    ) AS p99,

    APPROX_QUANTILE(
        benchmark_spread, 0.999
    ) AS p999

FROM bonds
WHERE trade_date BETWEEN
    DATE '2020-01-01'
    AND DATE '2023-12-31'
""").df().to_string(index=False))

print("\n4. Liquidity distribution by dataset split:")

print(con.execute("""
SELECT
    dataset_split,
    liquidity_group,
    COUNT(*) AS records,
    COUNT(DISTINCT cusip_id) AS unique_bonds
FROM features
GROUP BY dataset_split, liquidity_group
ORDER BY dataset_split, liquidity_group
""").df().to_string(index=False))

print("\n5. Financial feature validity:")

print(con.execute("""
SELECT
    COUNT(*) FILTER (
        WHERE NOT isfinite(target_price)
            OR target_price <= 0
            OR target_price IS NULL
    ) AS invalid_target_prices,

    COUNT(*) FILTER (
        WHERE last_price IS NOT NULL
            AND (
                NOT isfinite(last_price)
                OR last_price <= 0
            )
    ) AS invalid_historical_prices,

    COUNT(*) FILTER (
        WHERE last_ytm IS NOT NULL
            AND NOT isfinite(last_ytm)
    ) AS invalid_historical_yields,

    COUNT(*) FILTER (
        WHERE last_spread IS NOT NULL
            AND NOT isfinite(last_spread)
    ) AS invalid_historical_spreads,

    COUNT(*) FILTER (
        WHERE trading_days_30d > 30
            OR trading_days_90d > 90
    ) AS invalid_trading_counts

FROM features
""").df().to_string(index=False))

print("\n6. Missing history and maturity:")

print(con.execute("""
SELECT
    dataset_split,

    COUNT(*) FILTER (
        WHERE last_price IS NULL
    ) AS no_price_history,

    COUNT(*) FILTER (
        WHERE last_spread IS NULL
    ) AS no_spread_history,

    COUNT(*) FILTER (
        WHERE remaining_maturity IS NULL
    ) AS missing_maturity,

    COUNT(*) FILTER (
        WHERE market_benchmark_yield IS NULL
    ) AS missing_benchmark

FROM features
GROUP BY dataset_split
ORDER BY dataset_split
""").df().to_string(index=False))

print("\nExecution time (seconds):",
      round(perf_counter() - start, 2))

con.close()

print("\nValidation completed successfully.")
