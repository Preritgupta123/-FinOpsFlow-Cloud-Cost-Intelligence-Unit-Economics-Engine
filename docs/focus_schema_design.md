
# FinOpsFlow - FOCUS Schema Design

## 1. Objective

Standardize AWS and Azure billing datasets into a
common schema based on the FinOps Open Cost and
Usage Specification (FOCUS) version 1.0.

## 2. Source Datasets

| Provider | Records | Staging Columns |
|---|---:|---:|
| AWS | 91,264 | 45 |
| Azure | 135,253 | 41 |
| Total | 226,517 | - |

## 3. Target Schema

- FOCUS version: 1.0
- Standard FOCUS columns: 43
- FinOpsFlow extension columns: 9
- Total target columns: 52
- Common decimal type: DECIMAL(38,23)
- Common timestamp type: UTC, microsecond precision

## 4. Mapping Strategy

| Mapping Type | AWS | Azure |
|---|---:|---:|
| Direct | 16 | 11 |
| Constant | 1 | 2 |
| Derived | 29 | 35 |
| Unavailable | 6 | 4 |
| Total | 52 | 52 |

## 5. AWS Charge Types

| Charge Type | Records |
|---|---:|
| Usage | 84,488 |
| DiscountedUsage | 6,767 |
| RIFee | 9 |

## 6. Azure Charge Types

| Charge Type | Records |
|---|---:|
| Usage | 135,252 |
| Purchase | 1 |

### Azure Pricing Models

| Pricing Model | Records |
|---|---:|
| OnDemand | 134,547 |
| Reservation | 618 |
| SavingsPlan | 66 |
| Spot | 22 |

## 7. Financial Integrity Rules

- Preserve original reported billing costs.
- Do not use floating-point arithmetic for billing.
- Validate decimal capacity before conversion.
- Account for commitment amortization.
- Prevent double counting of reservation costs.
- Preserve original currency and billing periods.

## 8. Mapping Validation

The mapping validation engine verifies:

- FOCUS version consistency
- Target column coverage
- Duplicate mapping detection
- Source column availability

Validation status: Passed for both providers.

## 9. Current Limitations

- Provider-specific transformation rules are pending.
- Azure amortized cost data requires investigation.
- Some FOCUS fields require additional source metadata.
- Full FOCUS compliance has not yet been established.
- AWS and Azure cover different historical periods.

## 10. Configuration Files

- config/focus_schema.json
- config/aws_to_focus_mapping.json
- config/azure_to_focus_mapping.json

## 11. Reproduce Validation

python src/validate_focus_mappings.py

## 12. Reference

https://focus.finops.org/docs/specification/v1-0/
