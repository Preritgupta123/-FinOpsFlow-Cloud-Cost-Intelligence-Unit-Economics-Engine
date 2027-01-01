
from datetime import date
from decimal import Decimal

import duckdb
import pytest

from fastapi.testclient import TestClient
from dashboard import api


@pytest.fixture
def client(tmp_path, monkeypatch):

    database_file = tmp_path / "test_finops.duckdb"

    with duckdb.connect(str(database_file)) as connection:

        connection.execute("""
            CREATE SCHEMA analytics
        """)

        connection.execute("""
            CREATE TABLE analytics.fct_billing (
                record_id INTEGER
            )
        """)

        connection.execute("""
            INSERT INTO analytics.fct_billing
            VALUES (1), (2), (3)
        """)

        connection.execute("""
            CREATE TABLE analytics.mart_provider_cost (
                provider VARCHAR,
                billing_currency VARCHAR,
                billing_start DATE,
                total_records INTEGER,
                total_billed_cost DECIMAL(18, 2),
                total_effective_cost DECIMAL(18, 2)
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_provider_cost
            VALUES
                ('AWS', 'USD', '2018-12-01', 1, 10.00, 12.00),
                ('Azure', 'USD', '2024-06-01', 2, 30.00, NULL)
        """)

        connection.execute("""
            CREATE TABLE analytics.mart_daily_cost (
                provider VARCHAR,
                billing_currency VARCHAR,
                billing_start DATE,
                billing_end DATE,
                charge_date DATE,
                total_billed_cost DECIMAL(18, 2),
                total_effective_cost DECIMAL(18, 2)
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_daily_cost
            VALUES
                ('AWS', 'USD', '2018-12-01', '2019-01-01',
                 '2018-12-01', 10.00, 12.00),

                ('Azure', 'USD', '2024-06-01', '2024-07-01',
                 '2024-06-02', 20.00, NULL),

                ('Azure', 'USD', '2024-06-01', '2024-07-01',
                 '2024-06-01', 10.00, 10.00)
        """)

        connection.execute("""
            CREATE TABLE analytics.mart_service_cost (
                provider VARCHAR,
                billing_currency VARCHAR,
                billing_start DATE,
                billing_end DATE,
                service_name VARCHAR,
                service_category VARCHAR,
                total_billed_cost DECIMAL(18, 2)
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_service_cost
            VALUES
                ('AWS', 'USD', '2018-12-01', '2019-01-01',
                 'Amazon EC2', 'Compute', 10.00),

                ('Azure', 'USD', '2024-06-01', '2024-07-01',
                 'Storage', 'Storage', 10.00),

                ('Azure', 'USD', '2024-06-01', '2024-07-01',
                 'Virtual Machines', 'Compute', 20.00)
        """)
        
        connection.execute("""
            CREATE TABLE analytics.mart_unit_economics (
                provider VARCHAR,
                billing_start DATE,
                charge_date DATE,
                total_billed_cost DECIMAL(18, 2),
                transactions BIGINT,
                api_requests BIGINT,
                cost_per_transaction DOUBLE,
                cost_per_api_request DOUBLE
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_unit_economics
            VALUES
                ('AWS', '2018-12-01', '2018-12-01',
                 10.00, 100, 1000, 0.10, 0.01),

                ('Azure', '2024-06-01', '2024-06-01',
                 10.00, 0, 1000, NULL, 0.01)
        """)

        connection.execute("""
            CREATE TABLE analytics.mart_cost_allocation (
                provider VARCHAR,
                billing_start DATE,
                allocation_target VARCHAR,
                allocation_status VARCHAR,
                total_billed_cost DECIMAL(18, 2)
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_cost_allocation
            VALUES
                ('AWS', '2018-12-01',
                 'Unallocated', 'UNALLOCATED', 10.00),

                ('Azure', '2024-06-01',
                 'Cost Center: CC001', 'ATTRIBUTED', 30.00)
        """)

        connection.execute("""
            CREATE TABLE analytics.mart_pricing_commitment (
                provider VARCHAR,
                billing_start DATE,
                pricing_category VARCHAR,
                charge_category VARCHAR,
                commitment_type VARCHAR,
                commitment_status VARCHAR,
                total_billed_cost DECIMAL(18, 2),
                total_effective_cost DECIMAL(18, 2)
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_pricing_commitment
            VALUES
                ('AWS', '2018-12-01', 'Standard',
                 'Usage', 'Not reported', 'Not reported',
                 10.00, 10.00),

                ('Azure', '2024-06-01', 'Committed',
                 'Usage', 'Reservation', 'Used',
                 0.00, NULL)
        """)

        connection.execute("""
            CREATE TABLE analytics.mart_cost_anomaly (
                provider VARCHAR,
                billing_start DATE,
                charge_date DATE,
                total_billed_cost DECIMAL(18, 2),
                rolling_mean DOUBLE,
                z_score DOUBLE,
                anomaly_status VARCHAR
            )
        """)

        connection.execute("""
            INSERT INTO analytics.mart_cost_anomaly
            VALUES
                ('AWS', '2018-12-01', '2018-12-01',
                 10.00, NULL, NULL, 'INSUFFICIENT_HISTORY'),

                ('Azure', '2024-06-01', '2024-06-08',
                 30.00, 10.00, 4.00, 'HIGH_COST_SPIKE')
        """)

    monkeypatch.setattr(api, "DATABASE_FILE", database_file)

    with TestClient(api.app) as test_client:
        yield test_client


def test_health_endpoint(client):

    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["database"] == "DuckDB"
    assert data["billing_records"] == 3


def test_provider_summary_endpoint(client):

    response = client.get("/api/provider-summary")

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data, list)
    assert len(data) == 2

    assert data[0]["provider"] == "AWS"
    assert data[1]["provider"] == "Azure"

    assert data[0]["billing_currency"] == "USD"
    assert data[0]["billing_start"] == "2018-12-01"

    assert Decimal(data[0]["total_billed_cost"]) == Decimal("10.00")

    assert data[1]["total_effective_cost"] is None

    assert sum(row["total_records"] for row in data) == 3


def test_missing_warehouse(tmp_path, monkeypatch):

    missing_database = tmp_path / "missing.duckdb"

    monkeypatch.setattr(api, "DATABASE_FILE", missing_database)

    with TestClient(api.app) as client:

        response = client.get("/api/health")

        assert response.status_code == 503

        assert response.json()["detail"] == (
            "Analytical warehouse is unavailable"
        )


def test_unknown_endpoint(client):

    response = client.get("/api/unknown")

    assert response.status_code == 404


def test_daily_cost_endpoint(client):

    response = client.get("/api/daily-cost")

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data, list)
    assert len(data) == 3

    azure = [
        row for row in data
        if row["provider"] == "Azure"
    ]

    assert len(azure) == 2

    assert azure[0]["charge_date"] == "2024-06-01"
    assert azure[1]["charge_date"] == "2024-06-02"

    assert azure[1]["total_effective_cost"] is None

    total = sum(
        Decimal(row["total_billed_cost"])
        for row in data
    )

    assert total == Decimal("40.00")


def test_service_cost_endpoint(client):

    response = client.get("/api/service-cost")

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data, list)
    assert len(data) == 3

    azure = [
        row for row in data
        if row["provider"] == "Azure"
    ]

    assert len(azure) == 2

    assert azure[0]["service_name"] == "Virtual Machines"
    assert azure[1]["service_name"] == "Storage"

    assert Decimal(
        azure[0]["total_billed_cost"]
    ) == Decimal("20.00")

    total = sum(
        Decimal(row["total_billed_cost"])
        for row in data
    )

    assert total == Decimal("40.00")


def test_unit_economics_endpoint(client):

    response = client.get("/api/unit-economics")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    aws = data[0]
    azure = data[1]

    assert aws["transactions"] == 100

    assert aws["cost_per_transaction"] == pytest.approx(0.10)

    assert aws["cost_per_api_request"] == pytest.approx(0.01)

    assert azure["transactions"] == 0
    assert azure["cost_per_transaction"] is None


def test_cost_allocation_endpoint(client):

    response = client.get("/api/cost-allocation")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert data[0]["allocation_status"] == "UNALLOCATED"

    assert data[1]["allocation_status"] == "ATTRIBUTED"

    assert data[1]["allocation_target"] == "Cost Center: CC001"

    total = sum(
        Decimal(row["total_billed_cost"])
        for row in data
    )

    assert total == Decimal("40.00")


def test_pricing_commitment_endpoint(client):

    response = client.get("/api/pricing-commitment")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert data[0]["pricing_category"] == "Standard"

    assert data[1]["pricing_category"] == "Committed"

    assert data[1]["commitment_type"] == "Reservation"

    assert data[1]["commitment_status"] == "Used"

    assert data[1]["total_effective_cost"] is None


def test_cost_anomaly_endpoint(client):

    response = client.get("/api/cost-anomaly")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert data[0]["anomaly_status"] == "INSUFFICIENT_HISTORY"

    assert data[0]["z_score"] is None

    assert data[1]["anomaly_status"] == "HIGH_COST_SPIKE"

    assert data[1]["z_score"] == pytest.approx(4.0)

    assert data[1]["rolling_mean"] == pytest.approx(10.0)
