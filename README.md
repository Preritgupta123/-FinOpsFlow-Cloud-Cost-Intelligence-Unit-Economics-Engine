# FinOpsFlow
### Cloud Cost Intelligence & Unit Economics Engine

FinOpsFlow is an end-to-end multi-cloud cost analytics platform that
standardizes AWS and Azure billing datasets, builds a unified analytical
warehouse, and delivers interactive financial intelligence through a
React dashboard.

## Project Overview

Cloud providers generate billing data with different schemas,
pricing models, commitment structures and cost allocation metadata.

FinOpsFlow addresses this challenge by transforming heterogeneous
billing records into a common FOCUS-aligned schema and providing
consistent financial and business-level analytics.

## Key Features

- Configuration-driven AWS and Azure billing ingestion
- Automated data quality and financial reconciliation checks
- FOCUS 1.0-aligned billing standardization
- High-precision decimal financial processing
- Columnar data storage using Apache Parquet
- Unified multi-cloud analytical warehouse using DuckDB
- dbt staging, dimensional and analytical models
- Interactive provider and billing period filtering
- Cloud expenditure and service-level analysis
- Business unit economics
- Cost allocation Sankey visualization
- Pricing and commitment cost waterfall
- Statistical cost anomaly detection
- FastAPI REST API with interactive Swagger documentation
- React and Plotly interactive dashboard

## System Architecture

```mermaid
flowchart TD
    A[AWS Billing CSV] --> C[Python Ingestion]
    B[Azure Billing CSV] --> C
    C --> D[Data Quality Validation]
    D --> E[Staging Parquet Files]
    E --> F[FOCUS-Aligned Standardization]
    F --> G[Unified Billing Parquet]
    G --> H[DuckDB Warehouse]
    H --> I[dbt Analytical Models]
    T[Synthetic Business Telemetry] --> I
    I --> J[FastAPI REST API]
    J --> K[React Dashboard]
    K --> L[Interactive Plotly Visualizations]
```

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Data pipeline and backend development |
| Pandas | Data inspection and ingestion |
| PyArrow | Schema enforcement and decimal processing |
| Apache Parquet | Efficient columnar storage |
| DuckDB | Embedded analytical database |
| SQL | Financial transformations and aggregations |
| dbt | Analytical modeling, testing and lineage |
| FastAPI | REST API |
| Uvicorn | ASGI application server |
| React | Interactive dashboard |
| Vite | Frontend development and build tooling |
| Plotly.js | Financial visualizations |
| Pytest | Automated Python testing |
| Git and GitHub | Version control |

## Dataset Information

| Attribute | AWS | Azure |
|---|---:|---:|
| Raw records | 91,264 | 135,253 |
| Original columns | 127 | 55 |
| Selected ingestion columns | 45 | 41 |
| Standardized records | 91,267 | 135,253 |
| Observed billing dates | 31 | 19 |
| Billing period | December 2018 | June 2024 |
| Currency | USD | USD |

### Data Sources

- AWS Well-Architected Labs workshop Cost and Usage Report
  - https://github.com/awslabs/aws-well-architected-labs
- Microsoft FinOps Toolkit open data
  - https://learn.microsoft.com/en-us/cloud-computing/finops/toolkit/open-data

The raw datasets are not included in version control.
Users must obtain the appropriate source files separately.

AWS standardization produces three additional records to represent
unused reservation commitment cost separately.

## Data Pipeline Results

| Metric | Result |
|---|---:|
| Unified billing records | 226,520 |
| Standardized schema columns | 52 |
| Unified Parquet size | 6.39 MiB |
| Financial decimal precision | DECIMAL(38,23) |
| Cloud providers | 2 |
| dbt models | 12 |
| dbt data tests | 11 |
| REST API endpoints | 8 |
| Automated API tests | 10 |
| Python tests passed | 110 |


## Financial Summary

| Metric | AWS | Azure |
|---|---:|---:|
| Billed cost | $408.38 | $35,445.86 |
| Known effective cost subtotal | $539.85 | $35,425.22 |
| Complete effective cost | $539.85 | Unavailable |
| Unresolved effective cost records | 0 | 683 |
| Effective cost record coverage | 100% | 99.50% |

AWS and Azure represent different historical billing periods.
The figures should not be interpreted as a time-aligned comparison
between cloud providers.

## Dashboard Modules

### Executive Cost Overview

- Total billed cost
- Total effective cost
- Billing record count
- Financial data completeness
- Provider and billing period filters

### Cost Analysis

- Daily billed and effective cost trends
- Top services by billed expenditure

### Unit Economics

- Cost per transaction
- Cost per API request
- Cost per 1,000 API requests
- Daily cost per active user

Business telemetry is generated deterministically and explicitly
labelled SYNTHETIC_DEMO. These metrics demonstrate the methodology
rather than actual business performance.

### Cost Allocation

An interactive Sankey diagram shows how positive aggregated billing
costs are distributed across allocation statuses and cost centers.
Negative allocation groups are reported separately.

Missing ownership information is retained as Unallocated.

### Pricing and Commitments

A waterfall chart shows pricing category contributions to net billed
cost, including Standard, Committed, Dynamic and Unclassified pricing.

Commitment analysis also distinguishes reported usage, purchases and
unused commitment costs.

### Anomaly Detection

The anomaly detection engine uses a seven-day historical baseline
and Z-score thresholds of positive and negative three.

| Classification | AWS | Azure | Total |
|---|---:|---:|---:|
| High cost spikes | 4 | 1 | 5 |
| Low cost drops | 2 | 2 | 4 |
| Normal days | 18 | 9 | 27 |
| Insufficient history | 7 | 7 | 14 |
| Total | 31 | 19 | 50 |

Anomalies represent investigation alerts, not confirmed waste
or savings.

## Project Structure

```text
FinOps/
├── config/
│   ├── aws_columns.json
│   ├── aws_types.json
│   ├── azure_columns.json
│   ├── azure_types.json
│   ├── focus_schema.json
│   └── Provider mapping configurations
├── data/
│   ├── raw/                 # Local source datasets
│   └── processed/           # Generated analytical data
├── src/
│   ├── ingestion/
│   ├── validation/
│   ├── standardization/
│   ├── warehouse/
│   └── telemetry/
├── models/
│   ├── staging/
│   ├── core/
│   └── marts/
├── dbt_tests/
├── seeds/
├── sql/
├── dashboard/
│   ├── api.py
│   └── frontend/
│       ├── src/
│       │   ├── components/
│       │   └── hooks/
│       └── package.json
├── docs/
├── tests/
├── dbt_project.yml
├── profiles.yml
├── requirements.txt
└── README.md
```
## Dashboard Preview

### AWS Executive Dashboard

![AWS Overview](docs/screenshots/aws_overview.png)

### Azure Executive Dashboard
![Azure Overview](docs/screenshots/azure_overview.png)

### Unit Economics
![Unit Economics](docs/screenshots/unit_economics.png)

### Pricing and Commitment Waterfall
![Pricing Waterfall](docs/screenshots/pricing_waterfall.png)

### Cost Anomaly Detection
![Anomaly Detection](docs/screenshots/anomaly_detection.png)

## Installation and Execution

### Prerequisites

The project was developed using:

- Python 3.11.4
- Node.js 24.13.0
- npm 11.6.2
- Git

The following commands use Windows PowerShell.

### 1. Clone the repository

```powershell
git clone https://github.com/Preritgupta123/-FinOpsFlow-Cloud-Cost-Intelligence-Unit-Economics-Engine.git FinOps
cd FinOps
```

### 2. Create a Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

### 3. Prepare the source datasets

Place the source CSV files at the following paths:

```text
data/raw/aws/Dec2018-WorkshopCUR-00001.csv
data/raw/azure/EA-Cost-Actual.csv
```

### 4. Execute the ingestion pipeline

```powershell
python -m src.ingestion.aws_ingestion
python -m src.ingestion.azure_ingestion
```

### 5. Standardize the billing datasets

```powershell
python -m src.standardization.aws_standardization
python -m src.standardization.azure_standardization
```

### 6. Unify multi-cloud data

```powershell
python -m src.standardization.unify_billing
```

### 7. Initialize the DuckDB warehouse

```powershell
python -m src.warehouse.init_warehouse
```

Database location:

```text
data/processed/analytics/finops.duckdb
```

### 8. Build the analytical models

```powershell
dbt build --profiles-dir .
```

The repository includes the synthetic business telemetry seed.

To regenerate the demonstration telemetry after the daily cost
model has been built:

```powershell
python -m src.telemetry.generate_telemetry
dbt build --profiles-dir .
```

### 9. Start the backend

From the project root:

```powershell
python -m uvicorn dashboard.api:app --host 127.0.0.1 --port 8000
```

Backend:
http://127.0.0.1:8000

Swagger documentation:
http://127.0.0.1:8000/docs

### 10. Start the frontend

Open a second terminal:

```powershell
cd dashboard/frontend
npm.cmd ci
npm.cmd run dev
```

Dashboard:
http://127.0.0.1:5173

Both backend and frontend servers must remain running.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Warehouse health |
| GET | /api/provider-summary | Executive cost metrics |
| GET | /api/daily-cost | Daily expenditure |
| GET | /api/service-cost | Service cost breakdown |
| GET | /api/unit-economics | Business efficiency metrics |
| GET | /api/cost-allocation | Cost ownership |
| GET | /api/pricing-commitment | Pricing and commitment analysis |
| GET | /api/cost-anomaly | Statistical anomaly detection |

## Testing and Validation

Run Python regression tests:

```powershell
python -m pytest tests/ -q
```

Run dbt models and financial reconciliation tests:

```powershell
dbt build --profiles-dir .
```

Validate frontend code and production build:

```powershell
npm.cmd --prefix dashboard/frontend run lint
npm.cmd --prefix dashboard/frontend run build
```

Stop the API server before rebuilding the database or dbt models.

## Key Business Findings

- Amazon EC2 is the dominant AWS cost contributor.
- Microsoft Fabric is the dominant Azure cost contributor.
- AWS contains approximately $52.88 in known unused Reserved
  Instance effective costs.
- Azure has 683 unresolved effective cost records.
- Missing AWS allocation metadata limits cost ownership visibility.
- Nine daily cost anomalies were detected across both datasets.

## Limitations

- The datasets cover different historical periods.
- Business telemetry is synthetic.
- Full FOCUS 1.0 conformance has not been established.
- Azure amortized billing data is unavailable for resolving all
  effective costs.
- Incomplete pricing information prevents reliable estimation
  of realized commitment savings.
- The statistical anomaly detection method is a demonstration
  baseline and is not calibrated for production alerting.
- The application is a local analytical prototype rather than
  a deployed production service.

## Future Enhancements

- Automated cloud billing ingestion
- Integration with real application telemetry
- Complete Azure amortized billing integration
- Historical budget tracking and forecasting
- Production-calibrated anomaly alerts
- Automated cost ownership and tagging governance
- Cloud deployment and authentication

## Project Documentation

- [Final Project Report](docs/project_report.md)
- [AWS Dataset Documentation](docs/aws_dataset.md)
- [Azure Dataset Profile](docs/azure_dataset_profile.md)
- [FOCUS Schema Design](docs/focus_schema_design.md)
- [Multi-Cloud Warehouse](docs/multicloud_warehouse.md)
- [dbt Analytical Modeling](docs/dbt_analytics.md)
- [FinOps Intelligence](docs/finops_intelligence.md)


### Automated API Testing

FinOpsFlow includes automated API tests using Pytest,
FastAPI TestClient, HTTPX2 and temporary DuckDB databases.

The API test suite validates:

- Warehouse health and connectivity
- Provider-level cost summaries
- Daily and service-level cost responses
- Unit economics responses
- Cost allocation responses
- Pricing and commitment information
- Cost anomaly classifications
- Missing warehouse error handling (HTTP 503)
- Invalid endpoint error handling (HTTP 404)
- Financial data serialization and null preservation

Tests use isolated synthetic data without modifying
the original analytical warehouse.

### Latest Test Results

| Test Category | Passed |
|---|---:|
| Existing Python tests | 100 |
| Automated API tests | 10 |
| Total Python tests | 110 |
| dbt data tests | 7 |
| Total dbt build operations | 20 |

All regression checks completed successfully.

## Author

**Prerit Gupta**

FinOpsFlow - Cloud Cost Intelligence & Unit Economics Engine