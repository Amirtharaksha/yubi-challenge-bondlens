
import json
import shutil
import duckdb

from pathlib import Path
from time import perf_counter


SOURCE = Path("data/processed")
DESTINATION = Path("data/demo")

START_DATE = "2025-04-01"
END_DATE = "2025-04-04"

BONDS_PER_GROUP = 5

DEMO_CUSIP = "53117CAT9"


DESTINATION.mkdir(
    parents=True,
    exist_ok=True
)


start = perf_counter()

con = duckdb.connect()

con.execute("SET memory_limit = '2GB'")
con.execute("SET threads = 4")


print("=" * 65)
print("LIGHTWEIGHT DEMO DATASET BUILDER")
print("=" * 65)


try:

    required_files = [
        "bonds_merged.parquet",
        "valuation_features.parquet",
        "treasury_clean.parquet"
    ]

    for filename in required_files:

        if not (SOURCE / filename).exists():

            raise FileNotFoundError(
                SOURCE / filename
            )


    con.execute("""
        CREATE VIEW market AS
        SELECT *
        FROM read_parquet(
            'data/processed/bonds_merged.parquet'
        )
    """)


    con.execute("""
        CREATE VIEW features AS
        SELECT *
        FROM read_parquet(
            'data/processed/valuation_features.parquet'
        )
    """)


    print("\n1. Selecting representative bonds...")

    con.execute("""
        CREATE TEMP TABLE selected_samples AS

        WITH candidates AS (

            SELECT
                cusip_id,
                valuation_date,
                liquidity_group,
                days_since_last_trade,
                last_price,
                peer_count,

                ROW_NUMBER() OVER (
                    PARTITION BY
                        liquidity_group,
                        cusip_id

                    ORDER BY valuation_date
                ) AS bond_rank

            FROM features

            WHERE valuation_date BETWEEN ? AND ?

                AND liquidity_group IN (
                    'recent',
                    'moderately_stale',
                    'illiquid',
                    'highly_stale'
                )

                AND last_price > 0

                AND isfinite(last_price)

                AND remaining_maturity > 0

                AND peer_count >= 5
        )

        SELECT
            cusip_id,
            valuation_date,
            liquidity_group,
            days_since_last_trade,
            last_price,
            peer_count

        FROM candidates

        WHERE bond_rank = 1

        QUALIFY ROW_NUMBER() OVER (

            PARTITION BY liquidity_group

            ORDER BY
                HASH(cusip_id),
                cusip_id

        ) <= ?

    """, [
        START_DATE,
        END_DATE,
        BONDS_PER_GROUP
    ])


    samples = con.execute("""
        SELECT *
        FROM selected_samples

        ORDER BY
            liquidity_group,
            cusip_id
    """).df()


    print(samples.to_string(index=False))


    groups = samples.groupby(
        "liquidity_group"
    ).size()


    assert len(groups) == 4

    assert (
        groups == BONDS_PER_GROUP
    ).all()


    con.execute("""
        CREATE TEMP TABLE selected_bonds AS

        SELECT DISTINCT cusip_id
        FROM selected_samples

        UNION

        SELECT ?
    """, [DEMO_CUSIP])


    selected_bonds = con.execute("""
        SELECT cusip_id
        FROM selected_bonds
        ORDER BY cusip_id
    """).fetchall()


    bond_ids = [
        row[0]
        for row in selected_bonds
    ]


    print("\nUnique target bonds:", len(bond_ids))


    print("\n2. Extracting historical market data...")


    con.execute("""
        COPY (

            SELECT *

            FROM market

            WHERE

                trade_date BETWEEN
                    DATE '2025-04-01'
                    AND DATE '2025-04-04'

                OR (

                    cusip_id IN (
                        SELECT cusip_id
                        FROM selected_bonds
                    )

                    AND trade_date <=
                        DATE '2025-04-04'

                )

            ORDER BY
                cusip_id,
                trade_date

        )

        TO 'data/demo/bonds_merged.parquet'

        (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        )
    """)


    print("Market dataset created.")


    print("\n3. Preserving comparable bond features...")


    con.execute("""
        COPY (

            SELECT *

            FROM features

            WHERE valuation_date BETWEEN
                DATE '2025-04-01'
                AND DATE '2025-04-04'

            ORDER BY
                cusip_id,
                valuation_date

        )

        TO 'data/demo/valuation_features.parquet'

        (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        )
    """)


    print("Comparable feature dataset created.")


    print("\n4. Copying Treasury yield curves...")


    shutil.copy2(

        SOURCE / "treasury_clean.parquet",

        DESTINATION / "treasury_clean.parquet"

    )


    print("Treasury dataset created.")


    print("\n5. Verifying dataset completeness...")


    con.execute("""
        CREATE VIEW demo_market AS

        SELECT *

        FROM read_parquet(
            'data/demo/bonds_merged.parquet'
        )
    """)


    con.execute("""
        CREATE VIEW demo_features AS

        SELECT *

        FROM read_parquet(
            'data/demo/valuation_features.parquet'
        )
    """)


    full_market_count = con.execute("""
        SELECT COUNT(*)

        FROM market

        WHERE trade_date BETWEEN ? AND ?
    """, [
        START_DATE,
        END_DATE
    ]).fetchone()[0]


    demo_market_count = con.execute("""
        SELECT COUNT(*)

        FROM demo_market

        WHERE trade_date BETWEEN ? AND ?
    """, [
        START_DATE,
        END_DATE
    ]).fetchone()[0]


    assert (
        full_market_count
        == demo_market_count
    ), "Market observations were lost"


    full_feature_count = con.execute("""
        SELECT COUNT(*)

        FROM features

        WHERE valuation_date BETWEEN ? AND ?
    """, [
        START_DATE,
        END_DATE
    ]).fetchone()[0]


    demo_feature_count = con.execute("""
        SELECT COUNT(*)

        FROM demo_features
    """).fetchone()[0]


    assert (
        full_feature_count
        == demo_feature_count
    ), "Comparable features were lost"


    full_history_count = con.execute("""
        SELECT COUNT(*)

        FROM market

        WHERE cusip_id IN (
            SELECT cusip_id
            FROM selected_bonds
        )

        AND trade_date <= ?
    """, [END_DATE]).fetchone()[0]


    demo_history_count = con.execute("""
        SELECT COUNT(*)

        FROM demo_market

        WHERE cusip_id IN (
            SELECT cusip_id
            FROM selected_bonds
        )

        AND trade_date <= ?
    """, [END_DATE]).fetchone()[0]


    assert (
        full_history_count
        == demo_history_count
    ), "Target bond history was lost"


    print("Market preservation: PASSED")

    print("Comparable features preservation: PASSED")

    print("Target history preservation: PASSED")


    print("\n6. Creating demo dataset manifest...")


    sample_records = json.loads(
        samples.to_json(
            orient="records",
            date_format="iso"
        )
    )


    file_sizes = {}

    for filename in required_files:

        file_sizes[filename] = round(

            (DESTINATION / filename).stat().st_size

            / (1024 ** 2),

            4

        )


    total_size = sum(file_sizes.values())


    manifest = {

        "dataset_mode": "demo",

        "source": (
            "Historical corporate bond and Treasury data"
        ),

        "selection_method": (
            "Liquidity-stratified sampling "
            "with historical dependency preservation"
        ),

        "supported_start_date": START_DATE,

        "supported_end_date": END_DATE,

        "supported_target_bonds": bond_ids,

        "target_bond_count": len(bond_ids),

        "bonds_per_liquidity_group": (
            BONDS_PER_GROUP
        ),

        "market_period_observations": (
            full_market_count
        ),

        "comparable_feature_records": (
            demo_feature_count
        ),

        "target_history_records": (
            demo_history_count
        ),

        "sample_cases": sample_records,

        "file_sizes_mib": file_sizes,

        "total_dataset_size_mib": round(
            total_size,
            4
        ),

        "redistribution_verified": False

    }


    with open(

        DESTINATION / "manifest.json",

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(
            manifest,
            file,
            indent=4
        )


    print("\n" + "=" * 65)
    print("DEMO DATASET SUMMARY")
    print("=" * 65)


    print(
        "Supported target bonds:",
        len(bond_ids)
    )

    print(
        "Supported period:",
        START_DATE,
        "to",
        END_DATE
    )

    print(
        "Market-period observations:",
        f"{full_market_count:,}"
    )

    print(
        "Comparable feature records:",
        f"{demo_feature_count:,}"
    )

    print(
        "Preserved target historical records:",
        f"{demo_history_count:,}"
    )


    print("\nDataset file sizes:")

    for filename, size in file_sizes.items():

        print(
            f"{filename}: {size:.4f} MiB"
        )


    print(
        "\nTotal demo dataset size:",
        round(total_size, 4),
        "MiB"
    )


    print(
        "Execution time:",
        round(perf_counter() - start, 2),
        "seconds"
    )


    print("\nAll dataset preservation checks: PASSED")

    print("Demo manifest: data/demo/manifest.json")

    print(
        "Original datasets remain unchanged."
    )


finally:

    con.close()
