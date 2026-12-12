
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

# Select only required columns
SELECTED_COLUMNS = [
    "identity_line_item_id",
    "line_item_usage_start_date",
    "line_item_usage_end_date",
    "line_item_product_code",
    "line_item_line_item_type",
    "line_item_unblended_cost",
    "line_item_currency_code",
    "line_item_usage_amount",
    "product_region",
    "pricing_unit"
]

# Load selected columns
df = pd.read_csv(
    AWS_FILE,
    usecols=SELECTED_COLUMNS,
    dtype=str
)

print("=" * 60)
print("FINOPSFLOW - AWS FINANCIAL PROFILING")
print("=" * 60)

# Convert timestamps
df["line_item_usage_start_date"] = pd.to_datetime(
    df["line_item_usage_start_date"],
    errors="coerce",
    utc=True
)

df["line_item_usage_end_date"] = pd.to_datetime(
    df["line_item_usage_end_date"],
    errors="coerce",
    utc=True
)

# Convert cost and usage into numeric values
cost = pd.to_numeric(
    df["line_item_unblended_cost"],
    errors="coerce"
)

usage = pd.to_numeric(
    df["line_item_usage_amount"],
    errors="coerce"
)

df["line_item_unblended_cost"] = cost

# Dataset summary
print("\nDataset Shape:")
print(df.shape)

print("\nMemory Usage:")
print(
    f"{df.memory_usage(deep=True).sum() / 1024**2:.2f} MiB"
)

# Date range
print("\nUsage Date Range:")
print("Start:", df["line_item_usage_start_date"].min())
print("End:", df["line_item_usage_end_date"].max())

# Data quality checks
print("\nData Quality Checks:")

print("Missing or invalid costs:", cost.isna().sum())
print("Missing or invalid usage:", usage.isna().sum())

print(
    "Missing or invalid start dates:",
    df["line_item_usage_start_date"].isna().sum()
)

print(
    "Missing or invalid end dates:",
    df["line_item_usage_end_date"].isna().sum()
)

print(
    "Missing currencies:",
    df["line_item_currency_code"].isna().sum()
)

print(
    "Missing line item IDs:",
    df["identity_line_item_id"].isna().sum()
)

print(
    "Repeated non-null line item IDs:",
    df["identity_line_item_id"].dropna().duplicated().sum()
)

print(
    "End before start:",
    (
        df["line_item_usage_end_date"]
        < df["line_item_usage_start_date"]
    ).sum()
)

# Cost classification
print("\nCost Distribution:")
print("Positive Cost Records:", (cost > 0).sum())
print("Zero Cost Records:", (cost == 0).sum())
print("Negative Cost Records:", (cost < 0).sum())

# Currency distribution
print("\nBilling Currencies:")
print(
    df["line_item_currency_code"]
    .value_counts(dropna=False)
)

# Total unblended cost by currency
print("\nTotal Unblended Cost by Currency:")
print(
    df.groupby(
        "line_item_currency_code",
        dropna=False
    )["line_item_unblended_cost"]
    .sum(min_count=1)
    .round(6)
)

# AWS services
print("\nAWS Services:")
print(
    df["line_item_product_code"]
    .value_counts(dropna=False)
)

# Charge types
print("\nBilling Charge Types:")
print(
    df["line_item_line_item_type"]
    .value_counts(dropna=False)
)

# Service-wise cost
print("\nUnblended Cost by Currency and Service:")
print(
    df.groupby(
        [
            "line_item_currency_code",
            "line_item_product_code"
        ],
        dropna=False
    )["line_item_unblended_cost"]
    .sum(min_count=1)
    .sort_values(ascending=False)
    .round(6)
)

# Charge type-wise cost
print("\nUnblended Cost by Currency and Charge Type:")
print(
    df.groupby(
        [
            "line_item_currency_code",
            "line_item_line_item_type"
        ],
        dropna=False
    )["line_item_unblended_cost"]
    .sum(min_count=1)
    .round(6)
)
