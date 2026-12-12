
import json
import pandas as pd
from pathlib import Path
from collections import Counter

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent

CONFIG_FILE = PROJECT_ROOT / "config" / "aws_columns.json"

AWS_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "aws"
    / "Dec2018-WorkshopCUR-00001.csv"
)

print("=" * 60)
print("FINOPSFLOW - AWS SCHEMA VALIDATION")
print("=" * 60)

# Validate file existence
for file_path in [CONFIG_FILE, AWS_FILE]:
    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

# Load JSON configuration
with CONFIG_FILE.open("r", encoding="utf-8") as file:
    config = json.load(file)

print("\nConfiguration Details:")
print("Provider:", config["provider"])
print("Source Format:", config["source_format"])
print("Schema Version:", config["schema_version"])

# Extract configured columns
selected_columns = []

print("\nColumn Groups:")

for group_name, columns in config["column_groups"].items():

    selected_columns.extend(columns)

    print(f"{group_name}: {len(columns)} columns")

# Read only the CSV header
source_columns = pd.read_csv(AWS_FILE, nrows=0).columns.tolist()

# Detect duplicate configuration entries
column_counts = Counter(selected_columns)

duplicate_columns = [
    column
    for column, count in column_counts.items()
    if count > 1
]

# Compare configured columns with source columns
missing_columns = sorted(
    set(selected_columns) - set(source_columns)
)

excluded_columns = sorted(
    set(source_columns) - set(selected_columns)
)

# Validate primary key configuration
primary_key = config["primary_key"]

missing_key_columns = sorted(
    set(primary_key) - set(selected_columns)
)

# Display validation summary
print("\nSchema Summary:")
print("Source Columns:", len(source_columns))
print("Configured Columns:", len(selected_columns))
print("Unique Configured Columns:", len(set(selected_columns)))
print("Excluded Columns:", len(excluded_columns))

print("\nValidation Checks:")
print("Missing Source Columns:", len(missing_columns))
print("Duplicate Configured Columns:", len(duplicate_columns))
print("Missing Primary Key Columns:", len(missing_key_columns))

# Stop execution if validation fails
if missing_columns or duplicate_columns or missing_key_columns:

    print("\nSCHEMA VALIDATION FAILED")
    print("Missing Columns:", missing_columns)
    print("Duplicate Columns:", duplicate_columns)
    print("Missing Key Columns:", missing_key_columns)

    raise ValueError("AWS schema validation failed.")

# Calculate column reduction
reduction = (
    1 - len(selected_columns) / len(source_columns)
) * 100

print(f"\nColumn Reduction: {reduction:.2f}%")

print("\nPrimary Key:")
print(primary_key)

print("\nSCHEMA VALIDATION SUCCESSFUL")
print("AWS configuration is ready for initial ingestion.")
