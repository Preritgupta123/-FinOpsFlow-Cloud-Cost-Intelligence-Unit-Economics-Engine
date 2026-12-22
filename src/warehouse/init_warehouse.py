import logging
from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "standardized"
    / "unified"
    / "unified_billing.parquet"
)

DATABASE_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "analytics"
)

DATABASE_FILE = DATABASE_DIR / "finops.duckdb"


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
def initialize_warehouse():
    """Initialize the persistent FinOps analytical warehouse."""

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - DUCKDB ANALYTICAL WAREHOUSE")
    logging.info("=" * 60)

    if not INPUT_FILE.is_file():

        raise FileNotFoundError(
            f"Unified dataset not found: {INPUT_FILE}"
        )

    DATABASE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with duckdb.connect(str(DATABASE_FILE)) as connection:

        connection.execute("SET TimeZone = 'UTC'")

        logging.info("DuckDB connection established")

        connection.execute("BEGIN TRANSACTION")

        try:

            connection.execute("""
                CREATE SCHEMA IF NOT EXISTS staging
            """)

            logging.info("Staging schema ready")

            connection.execute("""
                CREATE OR REPLACE TABLE staging.billing AS
                SELECT *
                FROM read_parquet(?)
            """, [str(INPUT_FILE)])

            logging.info(
                "Unified billing table created"
            )

            source_count = connection.execute("""
                SELECT COUNT(*)
                FROM read_parquet(?)
            """, [str(INPUT_FILE)]).fetchone()[0]

            warehouse_count = connection.execute("""
                SELECT COUNT(*)
                FROM staging.billing
            """).fetchone()[0]

            if source_count != warehouse_count:

                raise ValueError(
                    "Warehouse record count mismatch"
                )

            columns = connection.execute("""
                DESCRIBE staging.billing
            """).fetchall()

            column_types = {
                row[0]: row[1]
                for row in columns
            }

            if column_types["BilledCost"] != "DECIMAL(38,23)":
                raise ValueError("BilledCost precision mismatch")

            if column_types["EffectiveCost"] != "DECIMAL(38,23)":
                raise ValueError("EffectiveCost precision mismatch")

            connection.execute("COMMIT")

        except Exception:

            connection.execute("ROLLBACK")
            raise

        logging.info(
            "Warehouse records: %s",
            f"{warehouse_count:,}"
        )

        logging.info(
            "Warehouse columns: %d",
            len(columns)
        )

        logging.info(
            "Record count validation passed"
        )

        logging.info(
            "Financial precision validation passed"
        )

    logging.info(
        "Database file: %s",
        DATABASE_FILE
    )

    logging.info("=" * 60)
    logging.info("DUCKDB WAREHOUSE INITIALIZED SUCCESSFULLY")
    logging.info("=" * 60)

if __name__ == "__main__":
    initialize_warehouse()