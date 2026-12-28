import csv
import random
import logging

from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "analytics"
    / "finops.duckdb"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "seeds"
    / "demo_business_telemetry.csv"
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)


def generate_telemetry():

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - BUSINESS TELEMETRY GENERATOR")
    logging.info("=" * 60)

    if not DATABASE_FILE.is_file():
        raise FileNotFoundError(DATABASE_FILE)

    rng = random.Random(42)

    with duckdb.connect(
        str(DATABASE_FILE),
        read_only=True
    ) as connection:

        billing_dates = connection.execute("""
            SELECT
                provider,
                charge_date
            FROM analytics.mart_daily_cost
            ORDER BY provider, charge_date
        """).fetchall()

    if not billing_dates:
        raise ValueError("No billing dates found")

    if len(billing_dates) != len(set(billing_dates)):
        raise ValueError(
            "Duplicate provider-date billing groups found"
        )

    records = []

    for provider, charge_date in billing_dates:

        record = {
            "provider": provider,
            "charge_date": charge_date.isoformat(),
            "api_requests": rng.randint(20000, 100000),
            "transactions": rng.randint(200, 2500),
            "active_users": rng.randint(500, 3000),
            "telemetry_source": "SYNTHETIC_DEMO"
        }

        records.append(record)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(records[0].keys())
        )

        writer.writeheader()
        writer.writerows(records)

    logging.info("Telemetry type: SYNTHETIC_DEMO")

    logging.info(
        "Telemetry records generated: %d",
        len(records)
    )

    logging.info(
        "Output file: %s",
        OUTPUT_FILE
    )

    logging.info("Telemetry generation completed successfully")


if __name__ == "__main__":
    generate_telemetry()