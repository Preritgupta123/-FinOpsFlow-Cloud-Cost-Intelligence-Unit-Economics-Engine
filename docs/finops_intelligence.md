# FinOps Intelligence and Unit Economics Engine

## Overview

The FinOps intelligence layer combines standardized multi-cloud billing data with business telemetry to provide cost efficiency, allocation, commitment analytics and anomaly detection.

## Implemented Models

| Model | Purpose |
|---|---|
| mart_unit_economics | Business-level cost efficiency metrics |
| mart_cost_allocation | Cost center and departmental attribution |
| mart_pricing_commitment | Pricing and commitment analysis |
| mart_cost_anomaly | Rolling statistical anomaly detection |

## Business Telemetry

- Total records: 50
- AWS observations: 31 days
- Azure observations: 19 days
- Metrics: API requests, transactions and daily active users
- Generation method: Deterministic random seed
- Data source: SYNTHETIC_DEMO

## Unit Economics KPIs

- Cost per transaction
- Cost per API request
- Cost per 1,000 requests
- Daily cost per active user

## Anomaly Detection Results

| Classification | AWS | Azure | Total |
|---|---:|---:|---:|
| High cost spike | 4 | 1 | 5 |
| Low cost drop | 2 | 2 | 4 |
| Normal | 18 | 9 | 27 |
| Insufficient history | 7 | 7 | 14 |
| Total | 31 | 19 | 50 |

## Known Limitations

- Business telemetry is synthetic and does not represent actual business performance.
- Azure has 683 unresolved EffectiveCost records.
- Missing allocation tags are retained as unallocated costs.
- Pricing reconciliation differences prevent reliable calculation of complete realized savings.
- The AWS and Azure datasets cover different historical periods.
- Anomaly detection uses a demonstration seven-day rolling Z-score with a threshold of three.
- Low historical variance may create statistically significant but financially immaterial anomalies.

## Validation

- dbt models: 12
- dbt data tests: 7
- dbt seeds: 1
- Successful build operations: 20
- Financial reconciliation: Passed

## Execution

`python -m src.telemetry.generate_telemetry`

`dbt build --profiles-dir .`

## Status

Core FinOps analytical backend implemented and validated.