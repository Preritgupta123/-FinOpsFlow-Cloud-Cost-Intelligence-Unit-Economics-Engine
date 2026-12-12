
import pandas as pd
from pathlib import Path

# Project configuration
PROJECT_ROOT = Path(__file__).resolve().parent.parent

AWS_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "aws"
    / "Dec2018-WorkshopCUR-00001.csv"
)

CHUNK_SIZE = 10000

# Validate file existence
if not AWS_FILE.is_file():
    raise FileNotFoundError(f"Dataset not found: {AWS_FILE}")

# Initialize counters
total_rows = 0
total_chunks = 0
missing_counts = None

print("=" * 60)
print("FINOPSFLOW - FULL AWS DATA PROFILING")
print("=" * 60)

# Process dataset in chunks
for chunk in pd.read_csv(
    AWS_FILE,
    chunksize=CHUNK_SIZE,
    dtype=str
):
    total_chunks += 1
    total_rows += len(chunk)

    # Count missing values in current chunk
    chunk_missing = chunk.isna().sum()

    # Aggregate missing value counts
    if missing_counts is None:
        missing_counts = chunk_missing
    else:
        missing_counts = missing_counts.add(
            chunk_missing,
            fill_value=0
        )

    print(
        f"Chunk {total_chunks}: "
        f"{len(chunk):,} rows processed"
    )

# Validate non-empty dataset
if total_rows == 0:
    raise ValueError("Dataset contains no records.")

# Calculate missing percentages
missing_percentage = (
    missing_counts / total_rows
) * 100

# Display final results
print("\n" + "=" * 60)
print("FULL DATASET SUMMARY")
print("=" * 60)

print(f"Total Rows: {total_rows:,}")
print(f"Total Columns: {len(missing_counts)}")
print(f"Total Chunks: {total_chunks}")

print("\nTop 20 Columns with Missing Values:")

print(
    missing_percentage
    .sort_values(ascending=False)
    .head(20)
    .round(2)
)

print("\nCompletely Empty Columns:")

print(
    missing_percentage[
        missing_percentage == 100
    ].index.tolist()
)
