
import pandas as pd

df = pd.read_csv("data/raw/treasury_yields.csv")

df["observation_date"] = pd.to_datetime(
    df["observation_date"], errors="coerce"
)

print("Original dataset shape:", df.shape)

print("\nOriginal date range:")
print("Start:", df["observation_date"].min())
print("End:", df["observation_date"].max())

filtered = df[
    (df["observation_date"] >= "2017-01-01") &
    (df["observation_date"] <= "2025-12-31")
].copy()

print("\nFiltered dataset shape:", filtered.shape)

print("\nFiltered date range:")
print("Start:", filtered["observation_date"].min())
print("End:", filtered["observation_date"].max())

print("\nSample records:")
print(filtered.head(10).to_string())

print("\nMissing values:")
print(filtered.isnull().sum())

print("\nMissing value percentages:")
print((filtered.isnull().mean() * 100).round(2))

print("\nDuplicate dates:")
print(filtered["observation_date"].duplicated().sum())

print("\nStatistical summary:")
print(filtered.describe().to_string())
