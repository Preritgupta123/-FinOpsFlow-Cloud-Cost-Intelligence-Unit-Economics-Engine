# dbt Analytical Modeling

## Overview

FinOpsFlow uses dbt Core and DuckDB to transform standardized multi-cloud billing records into reusable analytical models.

## Technology

- dbt Core: 1.12.8
- dbt DuckDB Adapter: 1.12.0
- Database: DuckDB
- Source: staging.billing
- Target Schema: analytics

## Analytical Models

| Model | Materialization | Purpose |
|---|---|---|
| stg_billing | View | Analytical staging |
| fct_billing | Table | Billing fact table |
| dim_provider | Table | Provider dimension |
| dim_service | Table | Service dimension |
| dim_date | Table | Observed charge dates |
| mart_provider_cost | View | Provider-wise cost |
| mart_daily_cost | View | Daily cost trends |
| mart_service_cost | View | Service-wise cost |

## Implementation Results

- Billing fact records: 226,520
- Provider dimension records: 2
- Service dimension records: 49
- Date dimension records: 50
- Analytical models: 8
- Data quality tests: 6
- Successful dbt build operations: 14
- Errors: 0

## Financial Validation

All analytical cost marts reconcile with the original warehouse billing table. Exact billed costs, known effective costs, billing periods, currencies and unresolved effective cost counts are preserved.

Azure has 683 unresolved EffectiveCost records. Complete effective cost totals are not reported for groups with missing effective costs.

## Execution

`dbt build --profiles-dir .`

## Documentation and Lineage

`dbt docs generate --profiles-dir .`

`dbt docs serve --profiles-dir .`

## Status

Analytical modeling, automated financial reconciliation and dbt documentation completed successfully.