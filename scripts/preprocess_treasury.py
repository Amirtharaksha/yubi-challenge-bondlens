
import pandas as pd
import numpy as np
from pathlib import Path

INPUT_PATH = "data/raw/treasury_yields.csv"
OUTPUT_PATH = "data/processed/treasury_clean.parquet"

YIELD_COLUMNS = [
    "DGS3MO", "DGS6MO", "DGS1", "DGS2",
    "DGS3", "DGS5", "DGS7", "DGS10",
    "DGS20", "DGS30"
]

df = pd.read_csv(INPUT_PATH)

df["observation_date"] = pd.to_datetime(
    df["observation_date"],
    errors="coerce"
)

df = df.dropna(subset=["observation_date"])

df = df[
    (df["observation_date"] >= "2017-01-01") &
    (df["observation_date"] <= "2025-12-31")
].copy()

df = df.sort_values("observation_date")

df[YIELD_COLUMNS] = df[YIELD_COLUMNS].apply(
    pd.to_numeric,
    errors="coerce"
)

df[YIELD_COLUMNS] = df[YIELD_COLUMNS].replace(
    [np.inf, -np.inf], np.nan
)

print("Records before cleaning:", len(df))

if df["observation_date"].duplicated().any():
    raise ValueError("Duplicate observation dates detected")

fully_missing = df[YIELD_COLUMNS].isna().all(axis=1)

partially_missing = (
    df[YIELD_COLUMNS].isna().any(axis=1) &
    ~fully_missing
)

print("Fully missing rows:", fully_missing.sum())
print("Partially missing rows:", partially_missing.sum())

df = df.loc[~fully_missing].copy()

df[YIELD_COLUMNS] = df[YIELD_COLUMNS] / 100.0

df = df.reset_index(drop=True)

Path(OUTPUT_PATH).parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_parquet(
    OUTPUT_PATH,
    index=False,
    compression="snappy"
)

print("\n" + "=" * 60)
print("TREASURY PREPROCESSING REPORT")
print("=" * 60)

print("\nFinal shape:", df.shape)

print("\nDate range:")
print("Start:", df["observation_date"].min())
print("End:", df["observation_date"].max())

print("\nRemaining missing values:")
print(df.isnull().sum())

print("\nDuplicate dates:")
print(df["observation_date"].duplicated().sum())

print("\nSample processed records:")
print(df.head().to_string())

print("\nSaved to:", OUTPUT_PATH)

print("\nPreprocessing completed successfully.")
