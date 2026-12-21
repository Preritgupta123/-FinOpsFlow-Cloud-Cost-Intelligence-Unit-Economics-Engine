# Azure Billing Standardization

## Overview

The Azure standardization engine transforms validated Azure EA billing records into the FinOpsFlow common schema, designed around FOCUS 1.0.

## Input

`data/processed/staging/azure/azure_billing_staging.parquet`

## Output

`data/processed/standardized/azure/azure_billing_standardized.parquet`

## Transformation Results

| Metric | Result |
|---|---:|
| Source records | 135,253 |
| Source columns | 41 |
| Standardized records | 135,253 |
| Standardized columns | 52 |
| Standardized service names | 33 |
| Service categories | 11 |
| Unmapped services | 0 |
| Unique source record identifiers | 135,253 |
| Invalid tag records | 0 |
| Parquet size | 3.94 MiB |
| BilledCost (USD) | 35445.85903000457400500169864 |

## Implemented Transformations

- Configuration-driven column mapping
- High-precision financial cost transformation
- Partial effective cost calculation
- Pricing and commitment classification
- Azure service classification
- UTC temporal standardization
- Resource metadata extraction
- JSON tag normalization
- Source record lineage
- Essential quality validation
- Financial reconciliation
- Parquet round-trip validation

## Known Limitations

- EffectiveCost is resolved for 134,570 records.
- 683 committed usage records require amortized billing information.
- EffectiveCost record coverage is 99.50%, not financial coverage.
- 14,920 source price reconciliation differences require further investigation.
- 23 records have missing derived pricing information.
- Some resource metadata and allocation fields are unavailable.
- Service names and categories are derived using project-level mapping rules.
- Workload information is unavailable in the source tags.
- The Azure dataset covers June 1–19, 2024, whereas the AWS dataset covers December 2018. Direct same-period cost comparisons are not possible.
- Full FOCUS 1.0 compliance has not been established.

## Execution

Run from the project root:

`python -m src.standardization.azure_standardization`

## Status

Standardization and Parquet export completed successfully with documented source-data limitations.