
# AWS Standardization Engine

## 1. Objective

Transform AWS Cost and Usage Report staging data
into the FinOpsFlow common schema based on FOCUS
version 1.0.

## 2. Standardization Results

| Metric | Value |
|---|---:|
| Original records | 91,264 |
| Standardized records | 91,267 |
| Source columns | 45 |
| Target columns | 52 |
| Service categories | 7 |
| AWS services classified | 16 |
| Additional unused commitment records | 3 |
| Standardized Parquet size | 2.46 MiB |

## 3. Financial Results

| Metric | USD |
|---|---:|
| BilledCost | 408.375992435400 |
| EffectiveCost | 539.849966735400 |
| Reservation separation difference | 0 |
| Source billing reconciliation difference | 0 |

## 4. Implemented Transformations

- Direct and constant column mappings
- Decimal precision harmonization
- Billed and effective cost calculation
- Pricing and usage metrics
- Charge classification
- Service categorization
- Resource metadata extraction
- Business tag standardization
- Source record lineage
- Reservation fee separation
- Parquet export

## 5. Validation Results

- Target schema validation: Passed
- Essential field validation: Passed
- Source lineage validation: Passed
- Financial reconciliation: Passed
- Parquet round-trip validation: Passed

## 6. Data Quality Observations

Before reservation fee separation:

- 19,436 records contain missing pricing metrics.
- 14,105 list price consistency differences were identified.
- 18,533 pricing categories remain unknown.
- 75,381 records have no populated business tags.

## 7. Outstanding Limitations

- Contracted pricing metrics remain unresolved.
- Some account, region, resource and SKU metadata
  are unavailable.
- Invoice issuer mapping is provisional.
- List pricing metrics require further validation.
- Consumption and pricing quantity mappings require
  additional semantic verification.
- Full FOCUS 1.0 compliance has not been established.
- Dedicated standardization unit tests are deferred.

## 8. Configuration Files

- config/focus_schema.json
- config/aws_to_focus_mapping.json
- config/aws_service_mapping.json

## 9. Execution

python src/standardization/aws_standardization.py

## 10. Output

data/processed/standardized/aws/aws_billing_standardized.parquet
