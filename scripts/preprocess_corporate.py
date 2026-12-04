
import duckdb
from pathlib import Path
from time import perf_counter

INPUT_PATH = "data/raw/corporate_bonds.parquet"
OUTPUT_PATH = "data/processed/corporate_clean.parquet"

Path("data/processed").mkdir(
    parents=True, exist_ok=True
)

Path("data/temp").mkdir(
    parents=True, exist_ok=True
)

start = perf_counter()

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")
con.execute("SET temp_directory = 'data/temp'")

print("Starting Corporate Bond Preprocessing...")

con.execute(f"""
CREATE VIEW raw_bonds AS
SELECT *
FROM read_parquet('{INPUT_PATH}')
""")

total_rows = con.execute("""
SELECT COUNT(*) FROM raw_bonds
""").fetchone()[0]

print("Original records:", f"{total_rows:,}")

con.execute("""
CREATE VIEW valid_bonds AS
SELECT
    cusip_id,
    CAST(trd_exctn_dt AS DATE) AS trade_date,
    pr,
    prfull,
    accall,
    ytm,
    mod_dur,
    convexity,
    bond_maturity,
    credit_spread,
    trade_count,
    qvolume,
    dvolume,
    prc_bid,
    prc_ask,
    ff12num,
    bond_age,
    bond_amt_outstanding,
    db_type
FROM raw_bonds
WHERE
    cusip_id IS NOT NULL
    AND TRIM(cusip_id) <> ''
    AND trd_exctn_dt IS NOT NULL
    AND CAST(trd_exctn_dt AS DATE)
        BETWEEN DATE '2017-01-01'
        AND DATE '2025-12-31'
    AND pr IS NOT NULL
    AND isfinite(pr)
    AND pr > 0
    AND bond_maturity IS NOT NULL
    AND isfinite(bond_maturity)
    AND bond_maturity > 0
""")

valid_rows = con.execute("""
SELECT COUNT(*) FROM valid_bonds
""").fetchone()[0]

print("Valid records:", f"{valid_rows:,}")
print("Invalid records removed:", total_rows - valid_rows)

print("\nChecking duplicate bond-date records...")

duplicate_groups, duplicate_rows = con.execute("""
SELECT
    COUNT(*),
    COALESCE(SUM(record_count - 1), 0)
FROM (
    SELECT
        cusip_id,
        trade_date,
        COUNT(*) AS record_count
    FROM valid_bonds
    GROUP BY cusip_id, trade_date
    HAVING COUNT(*) > 1
)
""").fetchone()

print("Duplicate bond-date groups:", duplicate_groups)
print("Extra duplicate records:", duplicate_rows)

if duplicate_groups > 0:
    print("\nSample duplicate keys:")

    print(con.execute("""
        SELECT
            cusip_id,
            trade_date,
            COUNT(*) AS record_count
        FROM valid_bonds
        GROUP BY cusip_id, trade_date
        HAVING COUNT(*) > 1
        LIMIT 10
    """).df().to_string(index=False))

    con.close()

    raise SystemExit(
        "Duplicate keys detected. "
        "Resolve duplicates before continuing."
    )

print("\nSaving cleaned corporate bond dataset...")

con.execute(f"""
COPY (
    SELECT *
    FROM valid_bonds
    ORDER BY cusip_id, trade_date
)
TO '{OUTPUT_PATH}'
(FORMAT PARQUET, COMPRESSION ZSTD)
""")

con.execute(f"""
CREATE VIEW clean_bonds AS
SELECT *
FROM read_parquet('{OUTPUT_PATH}')
""")

print("\n" + "=" * 60)
print("CORPORATE BOND PREPROCESSING REPORT")
print("=" * 60)

summary = con.execute("""
SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT cusip_id) AS unique_bonds,
    MIN(trade_date) AS start_date,
    MAX(trade_date) AS end_date,
    COUNT(*) FILTER (
        WHERE ytm IS NULL
    ) AS missing_yields,
    COUNT(*) FILTER (
        WHERE pr IS NULL
    ) AS missing_prices,
    COUNT(*) FILTER (
        WHERE ytm < 0
    ) AS negative_yields
FROM clean_bonds
""").df()

print(summary.to_string(index=False))

print("\nYear-wise records:")

print(con.execute("""
SELECT
    YEAR(trade_date) AS year,
    COUNT(*) AS records
FROM clean_bonds
GROUP BY year
ORDER BY year
""").df().to_string(index=False))

print("\nSample processed records:")

print(con.execute("""
SELECT *
FROM clean_bonds
ORDER BY cusip_id, trade_date
LIMIT 5
""").df().to_string(index=False))

print("\nOriginal file size (MB):",
      round(Path(INPUT_PATH).stat().st_size / 1024**2, 2))

print("Processed file size (MB):",
      round(Path(OUTPUT_PATH).stat().st_size / 1024**2, 2))

print("Execution time (seconds):",
      round(perf_counter() - start, 2))

print("\nSaved to:", OUTPUT_PATH)

con.close()

print("\nPreprocessing completed successfully.")
