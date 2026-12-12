
import pandas as pd
from pathlib import Path

# Define project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Define AWS dataset path
AWS_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "aws"
    / "Dec2018-WorkshopCUR-00001.csv"
)

# Check whether the dataset exists
if not AWS_FILE.exists():
    raise FileNotFoundError(f"Dataset not found: {AWS_FILE}")

# Display file information
print("=" * 60)
print("FINOPSFLOW - AWS DATA EXPLORATION")
print("=" * 60)

print(f"\nFile Name: {AWS_FILE.name}")
print(f"File Size: {AWS_FILE.stat().st_size / 1024**2:.2f} MiB")

# Read only the CSV header
df_header = pd.read_csv(AWS_FILE, nrows=0)

# Display total columns
print(f"\nTotal Columns: {len(df_header.columns)}")

# Display column names
print("\nAWS Dataset Columns:")
print("-" * 60)

for index, column in enumerate(df_header.columns, start=1):
    print(f"{index}. {column}")


# Read the first 1,000 records
df_sample = pd.read_csv(AWS_FILE, nrows=1000)

print("\n" + "=" * 60)
print("AWS SAMPLE DATA EXPLORATION")
print("=" * 60)

# Sample dimensions
print("\nSample Shape:")
print(df_sample.shape)

# Data type distribution
print("\nData Type Distribution:")
print(df_sample.dtypes.value_counts())

# Sample memory consumption
memory_mb = df_sample.memory_usage(deep=True).sum() / 1024**2

print(f"\nSample Memory Usage: {memory_mb:.2f} MiB")

# Missing value percentage
missing_percentage = df_sample.isnull().mean() * 100

print("\nTop 20 Columns with Missing Values:")
print(
    missing_percentage
    .sort_values(ascending=False)
    .head(20)
    .round(2)
)

# Select important billing columns
selected_columns = [
    "line_item_usage_start_date",
    "line_item_product_code",
    "line_item_line_item_type",
    "line_item_usage_amount",
    "line_item_unblended_cost",
    "line_item_currency_code",
    "product_region",
    "pricing_unit"
]

print("\nSample Billing Records:")
print(
    df_sample[selected_columns]
    .head(10)
    .to_string(index=False)
)

# Identify services in the sample
print("\nAWS Services in Sample:")
print(df_sample["line_item_product_code"].value_counts())

# Identify billing charge types
print("\nBilling Charge Types in Sample:")
print(df_sample["line_item_line_item_type"].value_counts())

