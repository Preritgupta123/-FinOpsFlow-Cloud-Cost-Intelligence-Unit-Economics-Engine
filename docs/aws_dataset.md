# AWS Cost and Usage Report — Dataset Documentation

## 1. Dataset Overview

The AWS Cost and Usage Report (CUR) is the initial billing data source for FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine.

The dataset contains detailed cloud resource usage, billing charges, pricing information, reservation details and resource allocation tags.

## 2. Data Source

- Provider: Amazon Web Services (AWS)
- Source: AWS Well-Architected Labs
- Dataset: Dec2018-WorkshopCUR-00001.csv
- Format: CSV
- Source repository: https://github.com/awslabs/aws-well-architected-labs
- Dataset type: AWS workshop sample billing dataset
- Billing currency: USD

## 3. Dataset Statistics

| Metric | Value |
|---|---:|
| Total records | 91,264 |
| Original columns | 127 |
| Selected columns | 45 |
| Excluded columns | 82 |
| Column reduction | 64.57% |
| File size | 101.39 MiB |
| AWS services | 16 |
| Billing period | December 2018 |
| Billing duration | 31 days |
| Completely empty columns | 8 |

## 4. Financial Summary

| Metric | Value |
|---|---:|
| Total unblended cost | $408.375992 |
| Average daily unblended cost | $13.17 |
| Positive-cost records | 28,933 |
| Zero-cost records | 62,331 |
| Negative-cost records | 0 |
| Reserved Instance fees | $152.296800 |
| Standard usage charges | $256.079192 |

## 5. Major Cost Drivers

| AWS service | Unblended cost |
|---|---:|
| Amazon EC2 | $364.691525 |
| Amazon QuickSight | $40.580645 |
| AWS Config | $2.111000 |
| Amazon GuardDuty | $0.493463 |
| Amazon S3 | $0.271320 |
| Amazon RDS | $0.224512 |
| Amazon Athena | $0.002950 |
| AWS Events | $0.000577 |

Amazon EC2 accounts for approximately 89.30% of total unblended expenditure, making it the primary candidate for further cost optimization analysis.

## 6. Billing Charge Types

| Charge type | Records |
|---|---:|
| Usage | 84,488 |
| DiscountedUsage | 6,767 |
| RIFee | 9 |

Reservation-covered usage and reservation fees require special handling during effective cost calculation to prevent double counting.

## 7. Data Quality Assessment

| Validation check | Issues detected |
|---|---:|
| Missing or invalid costs | 0 |
| Missing or invalid usage quantities | 0 |
| Missing or invalid start dates | 0 |
| Missing or invalid end dates | 0 |
| Missing currencies | 0 |
| Missing line item identifiers | 0 |
| Exact duplicate records | 0 |
| End date before start date | 0 |
| Composite key collisions | 0 |

## 8. Record Identification

The dataset contains 770 distinct line item identifiers across 91,264 billing records.

The following composite key uniquely identifies every record in the current dataset:

- identity_line_item_id
- identity_time_interval

No records were removed during duplicate analysis.

The composite key must be revalidated when additional billing files are introduced.

## 9. Column Selection Strategy

A configuration-driven approach is used to select 45 columns from the original 127 columns.

The selected columns are organized into five categories:

| Category | Columns |
|---|---:|
| Identity and billing | 9 |
| Usage and resources | 12 |
| Cost and pricing | 10 |
| Reservation information | 8 |
| Cost allocation and product | 6 |
| Total | 45 |

Configuration file: `config/aws_columns.json`

## 10. Engineering Decisions

- Preserve the original raw dataset.
- Use chunk-based processing for structural profiling.
- Use column projection to reduce memory consumption.
- Preserve zero-cost billing records.
- Validate composite keys before deduplication.
- Aggregate financial metrics by billing currency.
- Centralize column definitions using JSON configuration.
- Exclude raw billing files from Git version control.
- Retain reservation-related fields for future effective cost calculations.

## 11. Validation Scripts

| Script | Responsibility |
|---|---|
| explore_aws_data.py | Schema and sample exploration |
| profile_aws_data.py | Full structural profiling |
| profile_aws_financials.py | Financial data profiling |
| audit_aws_duplicates.py | Duplicate and composite key analysis |
| validate_aws_schema.py | Configuration and source schema validation |

## 12. Dataset Limitations

- The dataset covers only one month of historical billing information.
- The source is an AWS workshop sample; original organizational provenance has not been independently verified.
- Some product attributes and resource tags contain missing values.
- Unblended cost is not necessarily equivalent to effective cost.
- Reservation cost allocation requires further validation.
- The selected schema has not yet been validated for complete FOCUS 1.0 compliance.
- Matching application telemetry is not currently available.

## 13. Next Steps

- Develop the AWS ingestion pipeline.
- Convert selected billing data into Parquet format.
- Implement financial reconciliation checks.
- Normalize AWS billing data toward FOCUS 1.0.
- Integrate Azure billing data.
- Develop unit economics and cost allocation pipelines.

## 14. Current Status

Initial AWS dataset exploration, structural profiling, financial profiling, duplicate auditing and source schema validation have been completed.

The dataset is ready for initial ingestion development.