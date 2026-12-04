
import duckdb
from pathlib import Path
from time import perf_counter

FEATURE_PATH = "data/processed/bond_features.parquet"
MARKET_PATH = "data/processed/bonds_merged.parquet"
OUTPUT_PATH = "data/processed/valuation_features.parquet"

MIN_PEERS = 5

Path("data/temp").mkdir(parents=True, exist_ok=True)

start = perf_counter()

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

print("Starting Comparable Bond Engine...")

con.execute(f"""
CREATE VIEW features AS
SELECT *
FROM read_parquet('{FEATURE_PATH}')
""")

con.execute(f"""
CREATE VIEW market AS
SELECT
    cusip_id,
    trade_date,
    benchmark_spread
FROM read_parquet('{MARKET_PATH}')
""")

print("Calculating robust spread limits...")

lower, upper = con.execute("""
SELECT
    APPROX_QUANTILE(benchmark_spread, 0.001),
    APPROX_QUANTILE(benchmark_spread, 0.999)
FROM market
WHERE trade_date >= DATE '2020-01-01'
    AND trade_date < DATE '2023-01-01'
    AND isfinite(benchmark_spread)
""").fetchone()

if lower is None or upper is None or lower >= upper:
    raise ValueError("Invalid spread limits")

print("Lower spread limit:", lower)
print("Upper spread limit:", upper)

print("Constructing comparable bond groups...")

con.execute("""
CREATE VIEW grouped_features AS
SELECT
    *,

    CASE
        WHEN remaining_maturity IS NULL
            OR remaining_maturity <= 0
            THEN NULL
        WHEN remaining_maturity <= 2 THEN 1
        WHEN remaining_maturity <= 5 THEN 2
        WHEN remaining_maturity <= 10 THEN 3
        ELSE 4
    END AS maturity_group,

    CASE
        WHEN last_spread IS NULL THEN NULL
        WHEN last_spread <= 0.02 THEN 1
        WHEN last_spread <= 0.05 THEN 2
        WHEN last_spread <= 0.10 THEN 3
        ELSE 4
    END AS spread_group

FROM features
""")

print("Aligning current market observations...")

con.execute(f"""
CREATE TABLE peer_observations AS
SELECT
    f.cusip_id,
    f.valuation_date,
    f.industry,
    f.maturity_group,
    f.spread_group,

    CASE
        WHEN m.benchmark_spread IS NOT NULL
            AND isfinite(m.benchmark_spread)
        THEN LEAST(
            {upper},
            GREATEST({lower}, m.benchmark_spread)
        )
        ELSE NULL
    END AS robust_spread

FROM grouped_features f

LEFT JOIN market m
ON f.cusip_id = m.cusip_id
AND f.valuation_date = m.trade_date
""")

print("Calculating comparable group statistics...")

con.execute("""
CREATE TABLE peer_statistics AS
SELECT
    valuation_date,
    industry,
    maturity_group,
    spread_group,

    COUNT(robust_spread) AS group_count,

    SUM(robust_spread) AS group_sum,

    SUM(
        robust_spread * robust_spread
    ) AS group_sum_sq

FROM peer_observations

WHERE industry IS NOT NULL
    AND maturity_group IS NOT NULL
    AND spread_group IS NOT NULL
    AND robust_spread IS NOT NULL

GROUP BY
    valuation_date,
    industry,
    maturity_group,
    spread_group
""")

print("Excluding target bond observations...")

con.execute("""
CREATE VIEW excluded_target AS
SELECT
    p.cusip_id,
    p.valuation_date,

    COALESCE(s.group_count, 0)
    - CASE
        WHEN s.group_count IS NOT NULL
            AND p.robust_spread IS NOT NULL
        THEN 1
        ELSE 0
      END AS peer_count,

    COALESCE(s.group_sum, 0)
    - CASE
        WHEN s.group_count IS NOT NULL
            AND p.robust_spread IS NOT NULL
        THEN p.robust_spread
        ELSE 0
      END AS peer_sum,

    COALESCE(s.group_sum_sq, 0)
    - CASE
        WHEN s.group_count IS NOT NULL
            AND p.robust_spread IS NOT NULL
        THEN p.robust_spread * p.robust_spread
        ELSE 0
      END AS peer_sum_sq

FROM peer_observations p

LEFT JOIN peer_statistics s
ON p.valuation_date = s.valuation_date
AND p.industry = s.industry
AND p.maturity_group = s.maturity_group
AND p.spread_group = s.spread_group
""")

print("Generating comparable bond features...")

con.execute(f"""
CREATE VIEW comparable_features AS
SELECT
    cusip_id,
    valuation_date,
    peer_count,

    CASE
        WHEN peer_count >= {MIN_PEERS}
        THEN peer_sum / peer_count
        ELSE NULL
    END AS peer_mean_spread,

    CASE
        WHEN peer_count >= {MIN_PEERS}
        THEN SQRT(
            GREATEST(
                0,
                (
                    peer_sum_sq -
                    peer_sum * peer_sum / peer_count
                ) / (peer_count - 1)
            )
        )
        ELSE NULL
    END AS peer_spread_std

FROM excluded_target
""")

con.execute("""
CREATE VIEW final_features AS
SELECT
    f.*,
    p.peer_count,
    p.peer_mean_spread,
    p.peer_spread_std,

    CASE
        WHEN p.peer_mean_spread IS NOT NULL
            AND f.market_benchmark_yield IS NOT NULL
        THEN p.peer_mean_spread +
            f.market_benchmark_yield
        ELSE NULL
    END AS peer_estimated_yield,

    p.peer_mean_spread -
    f.last_spread AS peer_spread_change

FROM features f

LEFT JOIN comparable_features p
ON f.cusip_id = p.cusip_id
AND f.valuation_date = p.valuation_date
""")

print("Saving enhanced valuation features...")

con.execute(f"""
COPY (
    SELECT *
    FROM final_features
)
TO '{OUTPUT_PATH}'
(FORMAT PARQUET, COMPRESSION ZSTD)
""")

con.execute(f"""
CREATE VIEW result AS
SELECT *
FROM read_parquet('{OUTPUT_PATH}')
""")

print("\n" + "=" * 60)
print("COMPARABLE BOND ENGINE REPORT")
print("=" * 60)

print("\nDataset summary:")

print(con.execute("""
SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT cusip_id) AS unique_bonds,

    COUNT(*) FILTER (
        WHERE peer_mean_spread IS NOT NULL
    ) AS records_with_peers,

    COUNT(*) FILTER (
        WHERE peer_mean_spread IS NULL
    ) AS records_without_peers,

    AVG(peer_count) AS average_peer_count,

    MAX(peer_count) AS maximum_peer_count

FROM result
""").df().to_string(index=False))

print("\nPeer availability by liquidity group:")

print(con.execute("""
SELECT
    liquidity_group,
    COUNT(*) AS records,

    COUNT(*) FILTER (
        WHERE peer_mean_spread IS NOT NULL
    ) AS records_with_peers,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE peer_mean_spread IS NOT NULL
        ) / COUNT(*), 2
    ) AS peer_coverage_percent,

    ROUND(AVG(peer_count), 2)
        AS average_peer_count

FROM result
GROUP BY liquidity_group
ORDER BY liquidity_group
""").df().to_string(index=False))

print("\nChecking invariants...")

original_count = con.execute("""
SELECT COUNT(*) FROM features
""").fetchone()[0]

result_count = con.execute("""
SELECT COUNT(*) FROM result
""").fetchone()[0]

if original_count != result_count:
    raise ValueError("Row count invariant failed")

violations = con.execute(f"""
SELECT COUNT(*)
FROM result
WHERE peer_count < 0
    OR peer_count IS NULL
    OR peer_spread_std < 0
    OR (
        peer_count < {MIN_PEERS}
        AND peer_mean_spread IS NOT NULL
    )
""").fetchone()[0]

print("Invariant violations:", violations)

if violations != 0:
    raise ValueError("Peer statistics invariant failed")

print("Row count invariant: PASSED")
print("Peer statistics invariants: PASSED")

print("\nSample comparable valuations:")

print(con.execute("""
SELECT
    cusip_id,
    valuation_date,
    days_since_last_trade,
    last_spread,
    peer_count,
    peer_mean_spread,
    peer_estimated_yield,
    peer_spread_change
FROM result
WHERE days_since_last_trade > 30
    AND peer_mean_spread IS NOT NULL
LIMIT 10
""").df().to_string(index=False))

print("\nTotal columns:", len(
    con.execute("DESCRIBE result").fetchall()
))

print("\nOutput file size (MB):",
      round(Path(OUTPUT_PATH).stat().st_size / 1024**2, 2))

print("Execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nSaved to:", OUTPUT_PATH)

con.close()

print("\nComparable bond engine completed successfully.")
