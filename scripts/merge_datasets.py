
import duckdb
from pathlib import Path
from time import perf_counter

CORPORATE_PATH = "data/processed/corporate_clean.parquet"
TREASURY_PATH = "data/processed/treasury_clean.parquet"
OUTPUT_PATH = "data/processed/bonds_merged.parquet"

MAX_TREASURY_AGE = 7

Path("data/temp").mkdir(parents=True, exist_ok=True)

start = perf_counter()

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

print("Starting Dataset Alignment...")

con.execute(f"""
CREATE VIEW corporate AS
SELECT *
FROM read_parquet('{CORPORATE_PATH}')
""")

con.execute(f"""
CREATE VIEW treasury AS
SELECT
    CAST(observation_date AS DATE) AS treasury_date,
    * EXCLUDE (observation_date)
FROM read_parquet('{TREASURY_PATH}')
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

print("Constructing yield interpolation logic...")

cases = []

for i in range(len(maturities) - 1):

    t1, y1 = maturities[i]
    t2, y2 = maturities[i + 1]

    cases.append(f"""
        WHEN bond_maturity BETWEEN {t1} AND {t2}
        THEN {y1} +
            ((bond_maturity - {t1}) / ({t2} - {t1}))
            * ({y2} - {y1})
    """)

interpolation_sql = (
    "CASE "
    + " ".join(cases)
    + " ELSE NULL END"
)

print("Aligning corporate bonds with Treasury curves...")

con.execute("""
CREATE VIEW aligned AS
SELECT
    c.*,
    t.treasury_date,
    t.DGS3MO,
    t.DGS6MO,
    t.DGS1,
    t.DGS2,
    t.DGS3,
    t.DGS5,
    t.DGS7,
    t.DGS10,
    t.DGS20,
    t.DGS30,
    DATE_DIFF(
        'day',
        t.treasury_date,
        c.trade_date
    ) AS treasury_age_days
FROM corporate c
ASOF LEFT JOIN treasury t
ON c.trade_date >= t.treasury_date
""")

print("Calculating benchmark yields...")

con.execute(f"""
CREATE VIEW benchmark_data AS
SELECT
    *,
    CASE
        WHEN treasury_date IS NULL THEN NULL
        WHEN treasury_age_days > {MAX_TREASURY_AGE}
            THEN NULL
        ELSE {interpolation_sql}
    END AS benchmark_yield
FROM aligned
""")

con.execute("""
CREATE VIEW final_data AS
SELECT
    *,
    CASE
        WHEN ytm IS NOT NULL
            AND isfinite(ytm)
            AND benchmark_yield IS NOT NULL
        THEN ytm - benchmark_yield
        ELSE NULL
    END AS benchmark_spread
FROM benchmark_data
""")

print("Saving merged dataset...")

con.execute(f"""
COPY (
    SELECT *
    FROM final_data
    ORDER BY cusip_id, trade_date
)
TO '{OUTPUT_PATH}'
(FORMAT PARQUET, COMPRESSION ZSTD)
""")

con.execute(f"""
CREATE VIEW merged AS
SELECT *
FROM read_parquet('{OUTPUT_PATH}')
""")

print("\n" + "=" * 60)
print("DATASET ALIGNMENT REPORT")
print("=" * 60)

summary = con.execute("""
SELECT
    COUNT(*) AS total_records,

    COUNT(DISTINCT cusip_id) AS unique_bonds,

    COUNT(*) FILTER (
        WHERE treasury_date IS NULL
    ) AS unmatched_dates,

    COUNT(*) FILTER (
        WHERE treasury_age_days = 0
    ) AS exact_date_matches,

    COUNT(*) FILTER (
        WHERE treasury_age_days > 0
    ) AS historical_matches,

    COUNT(*) FILTER (
        WHERE treasury_age_days > 7
    ) AS stale_treasury_records,

    COUNT(*) FILTER (
        WHERE treasury_date > trade_date
    ) AS future_data_violations,

    COUNT(*) FILTER (
        WHERE bond_maturity < 0.25
            OR bond_maturity > 30
    ) AS unsupported_maturities,

    COUNT(*) FILTER (
        WHERE benchmark_yield IS NULL
    ) AS missing_benchmark_yields,

    COUNT(*) FILTER (
        WHERE benchmark_spread IS NULL
    ) AS missing_benchmark_spreads

FROM merged
""").df()

print(summary.T.to_string(header=False))

original_count = con.execute("""
SELECT COUNT(*) FROM corporate
""").fetchone()[0]

merged_count = con.execute("""
SELECT COUNT(*) FROM merged
""").fetchone()[0]

future_violations = con.execute("""
SELECT COUNT(*)
FROM merged
WHERE treasury_date > trade_date
""").fetchone()[0]

if original_count != merged_count:
    raise ValueError("Row count mismatch after merging")

if future_violations != 0:
    raise ValueError("Future data leakage detected")

print("\nRow count invariant: PASSED")
print("Historical alignment invariant: PASSED")

print("\nBenchmark yield statistics:")

print(con.execute("""
SELECT
    MIN(benchmark_yield) AS min_yield,
    MAX(benchmark_yield) AS max_yield,
    AVG(benchmark_yield) AS avg_yield
FROM merged
""").df().to_string(index=False))

print("\nBenchmark spread statistics:")

print(con.execute("""
SELECT
    MIN(benchmark_spread) AS min_spread,
    MAX(benchmark_spread) AS max_spread,
    AVG(benchmark_spread) AS avg_spread
FROM merged
""").df().to_string(index=False))

print("\nSample merged records:")

print(con.execute("""
SELECT
    cusip_id,
    trade_date,
    treasury_date,
    treasury_age_days,
    pr,
    bond_maturity,
    ytm,
    benchmark_yield,
    benchmark_spread
FROM merged
ORDER BY cusip_id, trade_date
LIMIT 10
""").df().to_string(index=False))

print("\nTotal columns:", len(con.execute(
    "DESCRIBE merged"
).fetchall()))

print("\nMerged file size (MB):",
      round(Path(OUTPUT_PATH).stat().st_size / 1024**2, 2))

print("Execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nSaved to:", OUTPUT_PATH)

con.close()

print("\nDataset alignment completed successfully.")
