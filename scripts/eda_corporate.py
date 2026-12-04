
import pandas as pd
import numpy as np
import pyarrow.parquet as pq
from collections import Counter

FILE_PATH = "data/raw/corporate_bonds.parquet"
BATCH_SIZE = 250000

file = pq.ParquetFile(FILE_PATH)

total_rows = 0
missing = Counter()
year_counts = Counter()
bond_counts = Counter()

min_date = None
max_date = None

invalid_prices = 0
invalid_maturity = 0
negative_yields = 0
nonfinite_prices = 0

print("Starting Corporate Bond EDA...")
print("Total rows:", file.metadata.num_rows)
print("Total columns:", file.metadata.num_columns)

print("\nDataset schema:")
print(file.schema_arrow)

for i, batch in enumerate(
    file.iter_batches(batch_size=BATCH_SIZE)
):

    df = batch.to_pandas()
    total_rows += len(df)

    missing.update(df.isnull().sum().to_dict())

    dates = pd.to_datetime(
        df["trd_exctn_dt"], errors="coerce"
    )

    batch_min = dates.min()
    batch_max = dates.max()

    if pd.notna(batch_min):
        if min_date is None or batch_min < min_date:
            min_date = batch_min

    if pd.notna(batch_max):
        if max_date is None or batch_max > max_date:
            max_date = batch_max

    year_counts.update(
        dates.dt.year.dropna().astype(int).value_counts().to_dict()
    )

    bond_counts.update(
        df["cusip_id"].dropna().value_counts().to_dict()
    )

    invalid_prices += int((df["pr"] <= 0).sum())

    invalid_maturity += int(
        (df["bond_maturity"] <= 0).sum()
    )

    negative_yields += int((df["ytm"] < 0).sum())

    nonfinite_prices += int(
        np.isinf(df["pr"]).sum()
    )

    print(f"Batch {i + 1}: {total_rows:,} rows processed")

print("\n" + "=" * 60)
print("CORPORATE BOND EDA REPORT")
print("=" * 60)

print("\nTotal records:", f"{total_rows:,}")
print("Unique bonds:", f"{len(bond_counts):,}")

print("\nDate range:")
print("Start:", min_date)
print("End:", max_date)

print("\nMissing values:")
for column, count in missing.items():
    percentage = count / total_rows * 100
    print(f"{column:25} {count:12,} {percentage:8.2f}%")

print("\nYear-wise records:")
for year, count in sorted(year_counts.items()):
    print(f"{year}: {count:,}")

print("\nFinancial data checks:")
print("Zero or negative prices:", invalid_prices)
print("Infinite prices:", nonfinite_prices)
print("Non-positive maturity:", invalid_maturity)
print("Negative yields:", negative_yields)

print("\nMost frequently observed bonds:")
for bond, count in bond_counts.most_common(10):
    print(bond, count)

counts = pd.Series(list(bond_counts.values()))

print("\nBond observation statistics:")
print(counts.describe())

print("\nBonds grouped by observation count:")
print("1-10:", ((counts >= 1) & (counts <= 10)).sum())
print("11-50:", ((counts > 10) & (counts <= 50)).sum())
print("51-100:", ((counts > 50) & (counts <= 100)).sum())
print("101-500:", ((counts > 100) & (counts <= 500)).sum())
print("Above 500:", (counts > 500).sum())

print("\nEDA completed successfully.")
