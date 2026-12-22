import logging

from pathlib import Path
from collections import Counter

import pyarrow as pa
import pyarrow.parquet as pq
from decimal import Decimal, localcontext
from tempfile import TemporaryDirectory


PROJECT_ROOT = Path(__file__).resolve().parents[2]

STANDARDIZED_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "standardized"
)

AWS_INPUT_FILE = (
    STANDARDIZED_DIR
    / "aws"
    / "aws_billing_standardized.parquet"
)

AZURE_INPUT_FILE = (
    STANDARDIZED_DIR
    / "azure"
    / "azure_billing_standardized.parquet"
)

OUTPUT_DIR = STANDARDIZED_DIR / "unified"

OUTPUT_FILE = (
    OUTPUT_DIR
    / "unified_billing.parquet"
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
def load_standardized_data(
    file_path,
    expected_provider
):
    """Load and validate a standardized provider dataset."""

    if not file_path.is_file():

        raise FileNotFoundError(
            f"Input file not found: {file_path}"
        )

    table = pq.read_table(file_path)

    if table.num_rows == 0:
        raise ValueError("Empty standardized dataset")

    providers = set(
        table["Provider"].to_pylist()
    )

    if providers != {expected_provider}:

        raise ValueError(
            f"Unexpected providers: {providers}"
        )

    logging.info(
        "%s records loaded: %s",
        expected_provider,
        f"{table.num_rows:,}"
    )

    logging.info(
        "%s columns loaded: %d",
        expected_provider,
        table.num_columns
    )

    return table
def unify_billing_tables(
    aws_table,
    azure_table
):
    """Combine validated AWS and Azure billing datasets."""

    logging.info("=" * 60)
    logging.info("MULTI-CLOUD DATA UNIFICATION")
    logging.info("=" * 60)

    if not aws_table.schema.equals(
        azure_table.schema,
        check_metadata=False
    ):

        raise ValueError(
            "Cross-provider schema mismatch"
        )

    logging.info("Cross-provider schema validation passed")

    unified_table = pa.concat_tables(
        [aws_table, azure_table]
    )

    expected_rows = (
        aws_table.num_rows
        + azure_table.num_rows
    )

    if unified_table.num_rows != expected_rows:

        raise ValueError(
            "Unified record count mismatch"
        )

    if not unified_table.schema.equals(
        aws_table.schema,
        check_metadata=False
    ):

        raise ValueError(
            "Unified schema mismatch"
        )

    provider_counts = Counter(
        unified_table["Provider"].to_pylist()
    )

    expected_counts = {
        "AWS": aws_table.num_rows,
        "Azure": azure_table.num_rows
    }

    if provider_counts != expected_counts:
        raise ValueError("Provider record count mismatch")

    logging.info(
        "Unified records: %s",
        f"{unified_table.num_rows:,}"
    )

    logging.info(
        "Unified columns: %d",
        unified_table.num_columns
    )

    logging.info(
        "Memory usage: %.2f MiB",
        unified_table.nbytes / (1024 ** 2)
    )

    logging.info("PROVIDER DISTRIBUTION")

    for provider, count in provider_counts.items():

        logging.info(
            "%s | Records: %s",
            provider,
            f"{count:,}"
        )

    logging.info(
        "Multi-cloud data concatenation completed"
    )

    return unified_table

def get_financial_summary(table):
    """Calculate exact financial totals by provider and billing period."""

    summary = {}

    providers = table["Provider"].to_pylist()
    currencies = table["BillingCurrency"].to_pylist()

    period_starts = table[
        "BillingPeriodStart"
    ].to_pylist()

    period_ends = table[
        "BillingPeriodEnd"
    ].to_pylist()

    billed_costs = table["BilledCost"].to_pylist()

    effective_costs = table[
        "EffectiveCost"
    ].to_pylist()

    source_costs = table[
        "x_SourceReportedCost"
    ].to_pylist()

    with localcontext() as context:

        context.prec = 100

        for provider, currency, start, end, billed, effective, source in zip(
            providers,
            currencies,
            period_starts,
            period_ends,
            billed_costs,
            effective_costs,
            source_costs,
            strict=True
        ):

            if billed is None or source is None:
                raise ValueError("Missing essential financial value")

            key = (
                provider,
                currency,
                start,
                end
            )

            if key not in summary:

                summary[key] = {
                    "records": 0,
                    "billed_cost": Decimal("0"),
                    "known_effective_cost": Decimal("0"),
                    "source_cost": Decimal("0"),
                    "unresolved_effective_cost": 0
                }

            group = summary[key]

            group["records"] += 1
            group["billed_cost"] += billed
            group["source_cost"] += source

            if effective is None:

                group["unresolved_effective_cost"] += 1

            else:

                group["known_effective_cost"] += effective

    return summary

def reconcile_unified_financials(
    aws_table,
    azure_table,
    unified_table
):
    """Verify that financial totals are preserved after unification."""

    logging.info("=" * 60)
    logging.info("MULTI-CLOUD FINANCIAL RECONCILIATION")
    logging.info("=" * 60)

    aws_summary = get_financial_summary(
        aws_table
    )

    azure_summary = get_financial_summary(
        azure_table
    )

    unified_summary = get_financial_summary(
        unified_table
    )

    expected_summary = {
        **aws_summary,
        **azure_summary
    }

    if expected_summary != unified_summary:

        raise ValueError(
            "Unified financial reconciliation failed"
        )

    for key, metrics in unified_summary.items():

        provider, currency, start, end = key

        logging.info("-" * 60)

        logging.info("Provider: %s", provider)
        logging.info("Currency: %s", currency)

        logging.info(
            "Billing period: %s to %s (exclusive)",
            start,
            end
        )

        logging.info(
            "Records: %s",
            f"{metrics['records']:,}"
        )

        logging.info(
            "BilledCost: %s",
            metrics["billed_cost"]
        )

        logging.info(
            "Known EffectiveCost subtotal: %s",
            metrics["known_effective_cost"]
        )

        logging.info(
            "Source reported cost: %s",
            metrics["source_cost"]
        )

        unresolved = metrics[
            "unresolved_effective_cost"
        ]

        coverage = (
            (metrics["records"] - unresolved)
            / metrics["records"]
            * 100
        )

        logging.info(
            "Unresolved EffectiveCost records: %d",
            unresolved
        )

        logging.info(
            "EffectiveCost record coverage: %.2f%%",
            coverage
        )

        if unresolved > 0:

            logging.warning(
                "%s EffectiveCost subtotal is incomplete",
                provider
            )

        logging.info(
            "%s financial reconciliation passed",
            provider
        )

    logging.info("=" * 60)
    logging.info("ALL UNIFIED FINANCIAL CHECKS PASSED")
    logging.info("=" * 60)

def export_unified_parquet(unified_table):
    """Export and validate the unified multi-cloud dataset."""

    logging.info("=" * 60)
    logging.info("UNIFIED PARQUET EXPORT")
    logging.info("=" * 60)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with TemporaryDirectory(dir=OUTPUT_DIR) as temp_dir:

        temp_file = Path(temp_dir) / OUTPUT_FILE.name

        # Write temporary Parquet file

        pq.write_table(
            unified_table,
            temp_file,
            compression="snappy"
        )

        logging.info(
            "Temporary unified Parquet file created"
        )

        # Read the exported file

        exported_table = pq.read_table(temp_file)

        # Validate record count

        if exported_table.num_rows != unified_table.num_rows:

            raise ValueError(
                "Unified Parquet record count mismatch"
            )

        # Validate schema

        if not exported_table.schema.equals(
            unified_table.schema,
            check_metadata=False
        ):

            raise ValueError(
                "Unified Parquet schema mismatch"
            )

        # Validate all data values

        if not exported_table.equals(
            unified_table,
            check_metadata=False
        ):

            raise ValueError(
                "Unified Parquet data reconciliation failed"
            )

        logging.info(
            "Unified Parquet round-trip validation passed"
        )

        # Publish the validated dataset

        temp_file.replace(OUTPUT_FILE)

    file_size = OUTPUT_FILE.stat().st_size / (1024 ** 2)

    logging.info(
        "Records exported: %s",
        f"{unified_table.num_rows:,}"
    )

    logging.info(
        "Columns exported: %d",
        unified_table.num_columns
    )

    logging.info(
        "Parquet file size: %.2f MiB",
        file_size
    )

    logging.info(
        "Output file: %s",
        OUTPUT_FILE
    )

    logging.info("=" * 60)
    logging.info("MULTI-CLOUD UNIFICATION COMPLETED SUCCESSFULLY")
    logging.info("=" * 60)
def main():

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - MULTI-CLOUD UNIFICATION ENGINE")
    logging.info("=" * 60)

    aws_table = load_standardized_data(
        AWS_INPUT_FILE,
        "AWS"
    )

    azure_table = load_standardized_data(
        AZURE_INPUT_FILE,
        "Azure"
    )

    unified_table = unify_billing_tables(
        aws_table,
        azure_table
    )

    logging.info(
        "Initial multi-cloud unification successful"
    )
    reconcile_unified_financials(
    aws_table,
    azure_table,
    unified_table
    )
    export_unified_parquet(
    unified_table
    )

if __name__ == "__main__":
    main()