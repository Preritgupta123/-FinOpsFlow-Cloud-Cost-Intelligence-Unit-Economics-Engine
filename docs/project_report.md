
# FinOpsFlow – Cloud Cost Intelligence & Unit Economics Engine

**Developed by:** Prerit Gupta

## 1. Executive Summary

FinOpsFlow is an end-to-end multi-cloud financial analytics platform designed to standardize, analyze and visualize AWS and Azure cloud expenditure.

The system processes 226,520 standardized billing records through a configuration-driven Python data pipeline, a DuckDB analytical warehouse, dbt transformations and an interactive React dashboard.

The platform provides financial reconciliation, cost allocation, commitment analysis, business unit economics and statistical anomaly detection.

## 2. Problem Statement

AWS and Azure generate billing reports with different column names, data types, pricing structures and commitment models.

These differences make it difficult to:

- Analyze multi-cloud expenditure consistently.
- Identify major cost contributors.
- Attribute costs to departments and cost centers.
- Calculate business-level unit economics.
- Detect unexpected spending patterns.
- Maintain financial accuracy across heterogeneous datasets.

## 3. Proposed Solution

FinOpsFlow addresses these challenges by converting provider-specific billing records into a common FOCUS-aligned schema.

The standardized records are integrated into a unified analytical warehouse, transformed into reusable financial data marts and delivered through a REST API and an interactive dashboard.

## 4. System Architecture

The application consists of seven major layers:

1. Data acquisition: AWS and Azure billing CSV files.
2. Data ingestion: Configuration-driven Python processing.
3. Data validation: Schema, data quality and financial checks.
4. Standardization: Common FOCUS-aligned billing schema.
5. Data storage: Apache Parquet and DuckDB.
6. Analytical modeling: dbt and SQL.
7. Presentation: FastAPI, React and Plotly.js.

## 5. Dataset Overview

| Metric | AWS | Azure |
|---|---:|---:|
| Raw records | 91,264 | 135,253 |
| Original columns | 127 | 55 |
| Selected columns | 45 | 41 |
| Standardized records | 91,267 | 135,253 |
| Observed days | 31 | 19 |
| Billing period | December 2018 | June 2024 |

The AWS dataset originates from a Well-Architected Labs workshop sample. The Azure dataset is an official Microsoft FinOps Toolkit demonstration dataset.

## 6. Engineering Methodology

### 6.1 Data Ingestion

Python and Pandas are used to ingest provider-specific billing data. JSON configuration files define required columns, data types and mappings.

### 6.2 Data Quality

The pipeline validates source schemas, financial values, timestamps, record integrity and exported Parquet files.

AWS record identifiers are evaluated using a composite key rather than assuming a single line item identifier is unique.

### 6.3 Financial Precision

Financial values are processed using decimal arithmetic to avoid floating-point rounding errors during ingestion and reconciliation.

The unified financial schema uses DECIMAL(38,23).

### 6.4 FOCUS Standardization

AWS and Azure billing fields are mapped into a common FOCUS-aligned schema containing 52 columns.

Provider-specific commitment pricing, billing costs, usage charges and metadata are transformed while preserving source limitations.

Full FOCUS 1.0 conformance has not been established.

### 6.5 Multi-Cloud Warehouse

The standardized provider datasets are combined into a unified Parquet file containing 226,520 records.

DuckDB provides persistent analytical storage and efficient SQL execution.

### 6.6 dbt Analytical Modeling

The analytical layer contains 12 models:

- One staging model.
- One billing fact model.
- Three dimension models.
- Seven analytical cost marts.

Automated dbt tests validate source integrity, synthetic telemetry and financial reconciliation.

### 6.7 API and Dashboard

FastAPI exposes eight read-only REST API endpoints.

React provides interactive dashboard components, while Plotly.js renders daily cost trends, service-level charts, Sankey diagrams, waterfall charts and anomaly visualizations.

## 7. Financial Results

| Metric | AWS | Azure |
|---|---:|---:|
| Billed cost | $408.38 | $35,445.86 |
| Known effective cost | $539.85 | $35,425.22 |
| Complete effective cost | $539.85 | Unavailable |
| Unresolved effective cost records | 0 | 683 |
| Effective cost record coverage | 100% | 99.50% |

Azure contains unresolved effective costs because the required amortized billing information is unavailable.

Incomplete financial values are explicitly reported instead of being replaced with zero.

## 8. Business Unit Economics

The system generates deterministic synthetic business telemetry containing API requests, transactions and daily active users.

| Metric | AWS | Azure |
|---|---:|---:|
| Transactions | 41,332 | 30,496 |
| API requests | 1,807,242 | 955,925 |
| Cost per transaction | $0.00988 | $1.16231 |
| Cost per 1,000 requests | $0.22597 | $37.08017 |

Period-level unit costs are calculated using total billed expenditure divided by total business activity rather than averaging daily ratios.

These results demonstrate the methodology and do not represent measured business performance.

## 9. Key Business Findings

- Amazon EC2 is the dominant AWS cost contributor.
- Microsoft Fabric is the dominant Azure cost contributor.
- AWS contains $52.88 in known unused Reserved Instance effective costs.
- Missing AWS allocation metadata limits cost ownership visibility.
- Azure contains 683 unresolved effective cost records, including 617 Reservation usage records and 66 Savings Plan usage records.

These findings identify areas for further investigation rather than guaranteed financial savings.

## 10. Anomaly Detection

FinOpsFlow uses a seven-day historical rolling baseline and Z-score thresholds of positive and negative three.

| Classification | AWS | Azure | Total |
|---|---:|---:|---:|
| High cost spikes | 4 | 1 | 5 |
| Low cost drops | 2 | 2 | 4 |
| Normal days | 18 | 9 | 27 |
| Insufficient history | 7 | 7 | 14 |

Nine statistical anomalies were identified across 50 observed billing dates.

Anomalies are investigation alerts, not automatically confirmed waste or savings.

## 11. Testing and Validation

| Validation | Result |
|---|---|
| Python regression tests | 100 passed |
| Cross-provider schema compatibility | Passed |
| Unified record reconciliation | Passed |
| Financial reconciliation | Passed |
| Parquet round-trip validation | Passed |
| dbt build operations | 20 previously passed |
| Dashboard visual validation | Completed |

The automated Python test suite primarily covers AWS data quality and quality-gate logic. Azure ingestion includes runtime validation checks.

## 12. Limitations

- AWS and Azure datasets cover different historical periods.
- Business telemetry is synthetic.
- Full FOCUS conformance has not been established.
- Azure amortized billing data is unavailable.
- Complete realized commitment savings cannot be reliably calculated.
- Statistical anomaly detection is not production-calibrated.
- The dashboard is a local analytical prototype.

## 13. Future Scope

- Automated cloud billing ingestion.
- Integration with real application telemetry.
- Cloud budget monitoring and forecasting.
- Additional cloud provider support.
- Production anomaly alerting.
- Cloud deployment and authentication.
- Automated cost allocation governance.

## 14. Conclusion

FinOpsFlow demonstrates an end-to-end implementation of multi-cloud financial analytics, combining data engineering, SQL, financial validation, business intelligence and interactive visualization.

The project establishes a reproducible analytical foundation for understanding cloud expenditure while explicitly preserving financial accuracy and documenting source data limitations.

## 15. Project Repository

https://github.com/Preritgupta123/-FinOpsFlow-Cloud-Cost-Intelligence-Unit-Economics-Engine
