
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

AWS_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "aws"
    / "Dec2018-WorkshopCUR-00001.csv"
)

# Read complete dataset for exact duplicate analysis
df = pd.read_csv(AWS_FILE, dtype=str)

print("=" * 60)
print("FINOPSFLOW - AWS DUPLICATE AUDIT")
print("=" * 60)

print(f"\nTotal Records: {len(df):,}")

# Check distinct line item IDs
print("\nUnique Line Item IDs:")
print(df["identity_line_item_id"].nunique())

# Check exact duplicates across all columns
print("\nExact Duplicate Records:")
print(df.duplicated().sum())

# Define candidate composite keys
candidate_keys = {
    "Line Item ID": [
        "identity_line_item_id"
    ],

    "ID + Time Interval": [
        "identity_line_item_id",
        "identity_time_interval"
    ],

    "ID + Usage Period": [
        "identity_line_item_id",
        "line_item_usage_start_date",
        "line_item_usage_end_date"
    ],

    "ID + Usage Period + Account": [
        "identity_line_item_id",
        "line_item_usage_start_date",
        "line_item_usage_end_date",
        "line_item_usage_account_id"
    ],

    "ID + Period + Account + Resource + Charge": [
        "identity_line_item_id",
        "line_item_usage_start_date",
        "line_item_usage_end_date",
        "line_item_usage_account_id",
        "line_item_resource_id",
        "line_item_line_item_type"
    ]
}

# Evaluate candidate keys
print("\nCandidate Key Analysis:")
print("-" * 60)

for name, columns in candidate_keys.items():

    duplicates = df.duplicated(subset=columns).sum()

    unique_records = len(df) - duplicates

    missing_key_rows = df[columns].isna().any(axis=1).sum()

    print(f"\nKey: {name}")
    print(f"Distinct Combinations: {unique_records:,}")
    print(f"Repeated Combinations: {duplicates:,}")
    print(f"Rows with Missing Key Fields: {missing_key_rows:,}")

# Analyze identifier repetition
id_counts = df["identity_line_item_id"].value_counts()

print("\nLine Item ID Frequency Statistics:")
print(id_counts.describe().round(2))

print("\nMaximum Occurrences of a Single ID:")
print(id_counts.max())

print("\nAudit Complete.")
print("No records were modified or deleted.")
