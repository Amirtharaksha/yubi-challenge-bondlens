
import pyarrow.parquet as pq

file = pq.ParquetFile("data/raw/corporate_bonds.parquet")

print("Total rows:", file.metadata.num_rows)
print("Total columns:", file.metadata.num_columns)

print("\nColumn names:")
for column in file.schema_arrow.names:
    print(column)

print("\nSample records:")
batch = next(file.iter_batches(batch_size=5))
print(batch.to_pandas().to_string())
