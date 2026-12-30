from pathlib import Path
from decimal import Decimal
from datetime import date, datetime

import duckdb

from fastapi import FastAPI, HTTPException


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "analytics"
    / "finops.duckdb"
)


app = FastAPI(
    title="FinOpsFlow API",
    version="1.0.0"
)


def serialize_value(value):

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    return value


def query_database(query):

    if not DATABASE_FILE.is_file():

        raise HTTPException(
            status_code=503,
            detail="Analytical warehouse is unavailable"
        )

    with duckdb.connect(
        str(DATABASE_FILE),
        read_only=True
    ) as connection:

        connection.execute("SET TimeZone = 'UTC'")

        result = connection.execute(query)

        columns = [
            column[0]
            for column in result.description
        ]

        return [
            {
                column: serialize_value(value)
                for column, value in zip(columns, row)
            }
            for row in result.fetchall()
        ]


@app.get("/api/health")
def health_check():

    result = query_database("""
        SELECT COUNT(*) AS billing_records
        FROM analytics.fct_billing
    """)

    return {
        "status": "healthy",
        "database": "DuckDB",
        "billing_records": result[0]["billing_records"]
    }


@app.get("/api/provider-summary")
def provider_summary():

    return query_database("""
        SELECT *
        FROM analytics.mart_provider_cost
        ORDER BY provider, billing_start
    """)
@app.get("/api/daily-cost")
def daily_cost():
    return query_database("""
        SELECT *
        FROM analytics.mart_daily_cost
        ORDER BY provider, billing_start, charge_date
    """)


@app.get("/api/service-cost")
def service_cost():
    return query_database("""
        SELECT *
        FROM analytics.mart_service_cost
        ORDER BY provider, billing_start,
                 total_billed_cost DESC
    """)
@app.get("/api/unit-economics")
def unit_economics():
    return query_database("""
        SELECT *
        FROM analytics.mart_unit_economics
        ORDER BY provider, billing_start, charge_date
    """)


@app.get("/api/cost-allocation")
def cost_allocation():
    return query_database("""
        SELECT *
        FROM analytics.mart_cost_allocation
        ORDER BY provider, billing_start,
                 total_billed_cost DESC
    """)


@app.get("/api/pricing-commitment")
def pricing_commitment():
    return query_database("""
        SELECT *
        FROM analytics.mart_pricing_commitment
        ORDER BY provider, billing_start,
                 pricing_category
    """)


@app.get("/api/cost-anomaly")
def cost_anomaly():
    return query_database("""
        SELECT *
        FROM analytics.mart_cost_anomaly
        ORDER BY provider, billing_start, charge_date
    """)