
# Azure Cost and Usage Dataset Profile

## 1. Dataset Information

- Provider: Microsoft Azure
- Dataset: EA Actual Cost Details
- Source: Microsoft FinOps Toolkit
- File: EA-Cost-Actual.csv
- Dataset type: Official demonstration dataset
- Format: CSV
- File size: 134.78 MiB

Source:
https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data

## 2. Dataset Statistics

| Metric | Value |
|---|---|
| Total records | 135,253 |
| Original columns | 55 |
| Selected columns | 41 |
| Excluded columns | 14 |
| Billing currency | USD |
| Usage start date | 2024-06-01 |
| Usage end date | 2024-06-19 |
| Total billed cost | 35445.85903000457400500169864 USD |

## 3. Selected Column Groups

| Group | Columns |
|---|---:|
| Identity and billing | 10 |
| Usage and resources | 14 |
| Cost and pricing | 8 |
| Commitment information | 6 |
| Cost allocation | 3 |
| Total | 41 |

## 4. Data Type Configuration

| Data Type | Columns |
|---|---:|
| DECIMAL(38,23) | 5 |
| Date32 | 3 |
| String | 33 |

## 5. Financial Precision

The maximum observed billing cost decimal scale is 23.

DECIMAL(38,23) was selected to preserve original
financial precision during Azure ingestion.

Financial values must not be converted to floating-point
numbers during ingestion.

## 6. Data Quality Findings

- No missing values observed in selected decimal columns.
- Optional reservation and resource metadata contain nulls.
- Negative costs and usage quantities are present.
- No obvious unique billing record identifier is available.
- ResourceId must not be considered a unique primary key.

## 7. Project Limitations

- The dataset contains demonstration billing records.
- AWS and Azure datasets cover different historical periods.
- Direct time-aligned cost comparisons are not appropriate.
- Azure ingestion and quality validation are pending.

## 8. Configuration Files

- config/azure_columns.json
- config/azure_types.json

## 9. Reproduce Data Profiling

Run the following command from the project root:

python src/explore_azure_data.py


## 10. Azure Ingestion Results

- Ingestion status: Completed
- Records processed: 135,253
- Columns retained: 41
- Decimal columns: 5
- Date columns: 3
- String columns: 33
- Runtime data quality checks: 5 passed
- Parquet round-trip validation: Passed
- Original CSV size: 134.78 MiB
- Parquet file size: 2.64 MiB
- Storage reduction: 98.04%
- Financial reconciliation difference: 0 USD

Output:
data/processed/staging/azure/azure_billing_staging.parquet

An extensive Azure unit test suite is deferred.
