
import logging
import pandas as pd
import pyarrow as pa
import re
from decimal import Decimal, InvalidOperation, localcontext



class DataQualityError(Exception):
    """Raised when a critical data quality check fails."""
    pass


def validate_structural_integrity(
    df: pd.DataFrame,
    expected_row_count: int,
    expected_columns: list[str]
) -> None:

    """Validate the structure of the processed DataFrame."""

    logging.info("=" * 60)
    logging.info("STRUCTURAL INTEGRITY VALIDATION")
    logging.info("=" * 60)

    errors = []

    actual_row_count = len(df)
    actual_columns = df.columns.tolist()

    expected_column_count = len(expected_columns)
    actual_column_count = len(actual_columns)

    # 1. Empty dataset validation
    if df.empty:
        errors.append("Dataset is empty")

    # 2. Record count validation
    if actual_row_count != expected_row_count:
        errors.append(
            f"Row count mismatch: "
            f"expected {expected_row_count:,}, "
            f"received {actual_row_count:,}"
        )

    # 3. Column count validation
    if actual_column_count != expected_column_count:
        errors.append(
            f"Column count mismatch: "
            f"expected {expected_column_count}, "
            f"received {actual_column_count}"
        )

    # 4. Missing column validation
    missing_columns = sorted(
        set(expected_columns) - set(actual_columns)
    )

    if missing_columns:
        errors.append(
            f"Missing columns: {missing_columns}"
        )

    # 5. Unexpected column validation
    unexpected_columns = sorted(
        set(actual_columns) - set(expected_columns)
    )

    if unexpected_columns:
        errors.append(
            f"Unexpected columns: {unexpected_columns}"
        )

    # 6. Duplicate column validation
    duplicate_columns = (
        df.columns[df.columns.duplicated()]
        .unique()
        .tolist()
    )

    if duplicate_columns:
        errors.append(
            f"Duplicate columns: {duplicate_columns}"
        )

    # 7. Column order validation
    if not errors and actual_columns != expected_columns:
        logging.warning(
            "Column order differs from configuration"
        )

    # Validation summary
    logging.info(
        "Expected records: %s",
        f"{expected_row_count:,}"
    )

    logging.info(
        "Actual records: %s",
        f"{actual_row_count:,}"
    )

    logging.info(
        "Expected columns: %d",
        expected_column_count
    )

    logging.info(
        "Actual columns: %d",
        actual_column_count
    )

    logging.info(
        "Missing columns: %d",
        len(missing_columns)
    )

    logging.info(
        "Unexpected columns: %d",
        len(unexpected_columns)
    )

    logging.info(
        "Duplicate column names: %d",
        len(duplicate_columns)
    )

    # Fail the pipeline if critical errors exist
    if errors:

        for error in errors:
            logging.error(error)

        raise DataQualityError(
            "Structural integrity validation failed: "
            + "; ".join(errors)
        )

    logging.info(
        "Structural integrity validation passed"
    )


def validate_data_types(
    df: pd.DataFrame,
    decimal_columns: list[str],
    timestamp_columns: list[str],
    string_columns: list[str],
    precision: int,
    scale: int
) -> None:

    """Validate configured AWS billing data types."""

    logging.info("=" * 60)
    logging.info("DATA TYPE INTEGRITY VALIDATION")
    logging.info("=" * 60)

    errors = []

    # Define expected data types
    decimal_dtype = pd.ArrowDtype(
        pa.decimal128(precision, scale)
    )

    timestamp_dtype = pd.ArrowDtype(
        pa.timestamp("us", tz="UTC")
    )

    string_dtype = pd.ArrowDtype(
    pa.string()
    )

    # Group columns by expected type
    type_groups = [
        (decimal_columns, decimal_dtype),
        (timestamp_columns, timestamp_dtype),
        (string_columns, string_dtype)
    ]

    validated_columns = 0

    # Validate each configured column
    for columns, expected_dtype in type_groups:

        for column in columns:

            if column not in df.columns:

                errors.append(
                    f"Column not found: {column}"
                )

                continue

            actual_dtype = df[column].dtype

            if actual_dtype != expected_dtype:

                errors.append(
                    f"Data type mismatch: {column} | "
                    f"Expected: {expected_dtype} | "
                    f"Actual: {actual_dtype}"
                )

            else:

                validated_columns += 1

    logging.info(
        "Configured decimal columns: %d",
        len(decimal_columns)
    )

    logging.info(
        "Configured timestamp columns: %d",
        len(timestamp_columns)
    )

    logging.info(
        "Configured string columns: %d",
        len(string_columns)
    )

    logging.info(
        "Successfully validated columns: %d",
        validated_columns
    )

    logging.info(
        "Data type validation errors: %d",
        len(errors)
    )

    if errors:

        for error in errors:
            logging.error(error)

        raise DataQualityError(
            "Data type integrity validation failed: "
            + "; ".join(errors)
        )

    logging.info(
        "Data type integrity validation passed"
    )


def validate_required_non_null(
    df: pd.DataFrame,
    required_columns: list[str]
) -> None:

    """Validate completeness of required billing fields."""

    logging.info("=" * 60)
    logging.info("REQUIRED NON-NULL VALIDATION")
    logging.info("=" * 60)

    errors = []
    total_missing_cells = 0
    validated_columns = 0

    for column in required_columns:

        # 1. Check column existence
        if column not in df.columns:

            errors.append(
                f"Required column not found: {column}"
            )

            continue

        series = df[column]

        # 2. Detect missing values
        missing_mask = series.isna()

        # 3. Detect empty or whitespace-only strings
        if pd.api.types.is_string_dtype(series.dtype):

            blank_mask = (
                series.str.strip()
                .eq("")
                .fillna(False)
            )

            missing_mask = missing_mask | blank_mask

        # 4. Count missing values
        missing_count = int(missing_mask.sum())

        total_missing_cells += missing_count

        logging.info(
            "Column: %s | Missing values: %s",
            column,
            f"{missing_count:,}"
        )

        # 5. Record validation failures
        if missing_count > 0:

            errors.append(
                f"Required column contains missing values: "
                f"{column} | Count: {missing_count:,}"
            )

        else:

            validated_columns += 1

    # 6. Validation summary
    logging.info(
        "Required columns: %d",
        len(required_columns)
    )

    logging.info(
        "Successfully validated columns: %d",
        validated_columns
    )

    logging.info(
        "Total missing required cells: %s",
        f"{total_missing_cells:,}"
    )

    logging.info(
        "Completeness validation errors: %d",
        len(errors)
    )

    # 7. Stop pipeline on critical failures
    if errors:

        for error in errors:
            logging.error(error)

        raise DataQualityError(
            "Required non-null validation failed: "
            + "; ".join(errors)
        )

    logging.info(
        "Required non-null validation passed"
    )


def validate_primary_key_uniqueness(
    df: pd.DataFrame,
    primary_key: list[str]
) -> None:

    """Validate composite primary key integrity."""

    logging.info("=" * 60)
    logging.info("PRIMARY KEY UNIQUENESS VALIDATION")
    logging.info("=" * 60)

    # 1. Validate primary key configuration
    if not primary_key:

        raise DataQualityError(
            "Primary key configuration is empty"
        )

    if len(primary_key) != len(set(primary_key)):

        raise DataQualityError(
            "Primary key configuration contains "
            "duplicate columns"
        )

    logging.info(
        "Primary key columns: %s",
        primary_key
    )

    # 2. Validate primary key column existence
    missing_columns = [
        column
        for column in primary_key
        if column not in df.columns
    ]

    if missing_columns:

        raise DataQualityError(
            f"Primary key columns not found: "
            f"{missing_columns}"
        )

    # 3. Validate primary key completeness
    validate_required_non_null(
        df=df,
        required_columns=primary_key
    )

    # 4. Identify duplicate primary keys
    duplicate_mask = df.duplicated(
        subset=primary_key,
        keep=False
    )

    duplicate_row_count = int(
        duplicate_mask.sum()
    )

    # 5. Count distinct duplicate key groups
    duplicate_key_count = len(
        df.loc[duplicate_mask, primary_key]
        .drop_duplicates()
    )

    # 6. Count excess duplicate records
    excess_duplicate_count = int(
        df.duplicated(
            subset=primary_key,
            keep="first"
        ).sum()
    )

    # 7. Validation summary
    logging.info(
        "Total records: %s",
        f"{len(df):,}"
    )

    logging.info(
        "Duplicate primary key groups: %s",
        f"{duplicate_key_count:,}"
    )

    logging.info(
        "Rows involved in duplicate keys: %s",
        f"{duplicate_row_count:,}"
    )

    logging.info(
        "Excess duplicate records: %s",
        f"{excess_duplicate_count:,}"
    )

    # 8. Reject duplicate primary keys
    if duplicate_row_count > 0:

        raise DataQualityError(
            "Duplicate primary keys detected: "
            f"{duplicate_key_count:,} key groups, "
            f"{duplicate_row_count:,} affected rows, "
            f"{excess_duplicate_count:,} excess records"
        )

    logging.info(
        "Primary key uniqueness validation passed"
    )

def validate_temporal_consistency(
    df: pd.DataFrame
) -> None:

    """Validate AWS billing and usage time intervals."""

    logging.info("=" * 60)
    logging.info("TEMPORAL CONSISTENCY VALIDATION")
    logging.info("=" * 60)

    errors = []

    timestamp_columns = [
        "bill_billing_period_start_date",
        "bill_billing_period_end_date",
        "line_item_usage_start_date",
        "line_item_usage_end_date"
    ]

    # 1. Validate timestamp completeness
    validate_required_non_null(
        df=df,
        required_columns=timestamp_columns
    )

    # 2. Extract timestamp columns
    billing_start = df[
        "bill_billing_period_start_date"
    ]

    billing_end = df[
        "bill_billing_period_end_date"
    ]

    usage_start = df[
        "line_item_usage_start_date"
    ]

    usage_end = df[
        "line_item_usage_end_date"
    ]

    # 3. Invalid billing periods
    invalid_billing_count = int(
        (billing_end <= billing_start).sum()
    )

    # 4. Invalid usage intervals
    invalid_usage_count = int(
        (usage_end < usage_start).sum()
    )

    # 5. Zero-duration usage intervals
    zero_duration_count = int(
        (usage_end == usage_start).sum()
    )

    # 6. Usage before billing period
    early_usage_count = int(
        (usage_start < billing_start).sum()
    )

    # 7. Usage after billing period
    late_usage_count = int(
        (usage_end > billing_end).sum()
    )

    # 8. Validation summary
    logging.info(
        "Total records: %s",
        f"{len(df):,}"
    )

    logging.info(
        "Invalid billing periods: %s",
        f"{invalid_billing_count:,}"
    )

    logging.info(
        "Invalid usage intervals: %s",
        f"{invalid_usage_count:,}"
    )

    logging.info(
        "Zero-duration usage intervals: %s",
        f"{zero_duration_count:,}"
    )

    logging.info(
        "Usage before billing period: %s",
        f"{early_usage_count:,}"
    )

    logging.info(
        "Usage after billing period: %s",
        f"{late_usage_count:,}"
    )

    # 9. Record critical errors
    if invalid_billing_count > 0:

        errors.append(
            "Invalid billing periods detected: "
            f"{invalid_billing_count:,}"
        )

    if invalid_usage_count > 0:

        errors.append(
            "Invalid usage intervals detected: "
            f"{invalid_usage_count:,}"
        )

    # 10. Report non-critical warnings
    if zero_duration_count > 0:

        logging.warning(
            "Zero-duration usage intervals detected: %s",
            f"{zero_duration_count:,}"
        )

    if early_usage_count > 0:

        logging.warning(
            "Usage starts before billing period: %s",
            f"{early_usage_count:,}"
        )

    if late_usage_count > 0:

        logging.warning(
            "Usage ends after billing period: %s",
            f"{late_usage_count:,}"
        )

    # 11. Reject critical temporal errors
    if errors:

        for error in errors:
            logging.error(error)

        raise DataQualityError(
            "Temporal consistency validation failed: "
            + "; ".join(errors)
        )

    logging.info(
        "Temporal consistency validation passed"
    )


def validate_financial_integrity(
    df: pd.DataFrame
) -> None:
    """
    Validate AWS financial values and billing currencies.

    Negative and zero costs are permitted because AWS
    billing records may contain credits and refunds.

    Raises:
        DataQualityError: If financial integrity checks fail.
    """

    logging.info("=" * 60)
    logging.info("FINANCIAL INTEGRITY VALIDATION")
    logging.info("=" * 60)

    errors = []

    required_columns = [
        "line_item_unblended_cost",
        "line_item_currency_code"
    ]

    # 1. Validate required columns
    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise DataQualityError(
            f"Missing financial columns: {missing_columns}"
        )

    # 2. Validate unblended cost
    cost_column = "line_item_unblended_cost"
    costs = df[cost_column]

    missing_costs = int(costs.isna().sum())

    if missing_costs > 0:
        errors.append(
            f"Missing unblended costs: {missing_costs}"
        )

    invalid_costs = 0

    for value in costs.dropna():
        if not isinstance(value, Decimal):
            invalid_costs += 1
        elif not value.is_finite():
            invalid_costs += 1

    if invalid_costs > 0:
        errors.append(
            f"Invalid financial values: {invalid_costs}"
        )

    # 3. Validate currency codes
    currency_column = "line_item_currency_code"
    currencies = df[currency_column]

    missing_currencies = int(currencies.isna().sum())

    if missing_currencies > 0:
        errors.append(
            f"Missing currency codes: {missing_currencies}"
        )

    invalid_currencies = [
        value
        for value in currencies.dropna().unique()
        if not isinstance(value, str)
        or re.fullmatch(r"[A-Z]{3}", value) is None
    ]

    if invalid_currencies:
        errors.append(
            f"Invalid currency codes: {invalid_currencies}"
        )

    # 4. Raise errors before financial aggregation
    if errors:
        raise DataQualityError(
            "Financial integrity validation failed:\n"
            + "\n".join(errors)
        )

    # 5. Identify valid financial categories
    negative_costs = int((costs < Decimal("0")).sum())
    zero_costs = int((costs == Decimal("0")).sum())
    positive_costs = int((costs > Decimal("0")).sum())

    logging.info("Negative cost records: %s", negative_costs)
    logging.info("Zero cost records: %s", zero_costs)
    logging.info("Positive cost records: %s", positive_costs)

    # 6. Check currency diversity
    unique_currencies = sorted(
        currencies.dropna().unique().tolist()
    )

    logging.info("Billing currencies: %s", unique_currencies)

    if len(unique_currencies) > 1:
        logging.warning(
            "Multiple billing currencies detected. "
            "Costs must be aggregated separately by currency."
        )

    # 7. Report financial totals by currency
    for currency in unique_currencies:
        currency_costs = costs[currencies == currency]

        logging.info(
            "Total unblended cost (%s): %s",
            currency,
            currency_costs.sum()
        )

    logging.info("Financial integrity validation passed")


def validate_domain_values(
    df: pd.DataFrame
) -> None:
    """
    Validate AWS billing domain values.

    Unknown line item types and negative usage
    quantities generate warnings rather than
    stopping the ingestion pipeline.
    """

    logging.info("=" * 60)
    logging.info("DOMAIN VALUE VALIDATION")
    logging.info("=" * 60)

    # 1. Define required domain columns
    required_columns = [
        "line_item_line_item_type",
        "line_item_usage_amount"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise DataQualityError(
            f"Missing domain columns: {missing_columns}"
        )

    # 2. Validate required domain values
    validate_required_non_null(
        df=df,
        required_columns=required_columns
    )

    # 3. Define recognized AWS line item types
    known_line_item_types = {
        "Usage",
        "DiscountedUsage",
        "Fee",
        "RIFee",
        "Credit",
        "Refund",
        "Tax",
        "Discount",
        "BundledDiscount",
        "SavingsPlanCoveredUsage",
        "SavingsPlanNegation",
        "SavingsPlanRecurringFee",
        "SavingsPlanUpfrontFee"
    }

    # 4. Extract line item types
    line_item_types = df[
        "line_item_line_item_type"
    ]

    observed_types = set(
        line_item_types.unique().tolist()
    )

    # 5. Identify unfamiliar categories
    unknown_types = (
        observed_types - known_line_item_types
    )

    logging.info(
        "Observed line item types: %s",
        sorted(observed_types)
    )

    logging.info(
        "Unique line item types: %s",
        len(observed_types)
    )

    if unknown_types:

        logging.warning(
            "Unrecognized AWS line item types: %s",
            sorted(unknown_types)
        )

        unknown_count = int(
            line_item_types.isin(unknown_types).sum()
        )

        logging.warning(
            "Records with unrecognized line item types: %s",
            f"{unknown_count:,}"
        )

    # 6. Report line item distribution
    logging.info("Line item type distribution:")

    for item_type, count in (
        line_item_types.value_counts().items()
    ):

        logging.info(
            "%s: %s",
            item_type,
            f"{count:,}"
        )

    # 7. Validate usage quantities
    usage_amounts = df[
        "line_item_usage_amount"
    ]

    negative_usage_count = int(
        (usage_amounts < Decimal("0")).sum()
    )

    zero_usage_count = int(
        (usage_amounts == Decimal("0")).sum()
    )

    positive_usage_count = int(
        (usage_amounts > Decimal("0")).sum()
    )

    # 8. Report usage distribution
    logging.info(
        "Positive usage records: %s",
        f"{positive_usage_count:,}"
    )

    logging.info(
        "Zero usage records: %s",
        f"{zero_usage_count:,}"
    )

    logging.info(
        "Negative usage records: %s",
        f"{negative_usage_count:,}"
    )

    if negative_usage_count > 0:

        logging.warning(
            "Negative usage quantities detected: %s",
            f"{negative_usage_count:,}"
        )

    logging.info("Domain value validation passed")


def calculate_financial_totals(
    df: pd.DataFrame,
    cost_column: str = "line_item_unblended_cost",
    currency_column: str = "line_item_currency_code"
) -> dict[str, Decimal]:
    """
    Calculate exact financial totals grouped by currency.

    Supports raw string values and converted Decimal values.
    Rejects missing, invalid and non-finite financial values.
    """

    logging.info("Calculating financial totals")

    # 1. Validate required columns
    required_columns = [
        cost_column,
        currency_column
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise DataQualityError(
            f"Missing financial columns: {missing_columns}"
        )

    # 2. Reject empty datasets
    if df.empty:
        raise DataQualityError(
            "Cannot calculate totals for an empty dataset"
        )

    # 3. Initialize currency totals
    totals = {}

    # 4. Calculate totals using Decimal arithmetic
    with localcontext() as context:

        context.prec = 50

        for row_number, (currency, cost) in enumerate(
            zip(df[currency_column], df[cost_column]),
            start=1
        ):

            # Validate currency
            if (
                pd.isna(currency)
                or not isinstance(currency, str)
                or not currency.strip()
            ):
                raise DataQualityError(
                    f"Invalid currency at row {row_number}"
                )

            # Validate missing cost
            if pd.isna(cost):
                raise DataQualityError(
                    f"Missing cost at row {row_number}"
                )

            # Accept only raw strings or Decimal values
            if not isinstance(cost, (str, Decimal)):
                raise DataQualityError(
                    f"Unsupported cost type at row {row_number}"
                )

            # Convert source value to Decimal
            try:
                decimal_cost = Decimal(cost)

            except (InvalidOperation, ValueError) as error:
                raise DataQualityError(
                    f"Invalid cost at row {row_number}: {cost}"
                ) from error

            # Reject NaN and Infinity
            if not decimal_cost.is_finite():
                raise DataQualityError(
                    f"Non-finite cost at row {row_number}"
                )

            # Aggregate separately by currency
            totals[currency] = (
                totals.get(currency, Decimal("0"))
                + decimal_cost
            )

    # 5. Log financial totals
    for currency, total in sorted(totals.items()):

        logging.info(
            "Financial total (%s): %s",
            currency,
            total
        )

    return totals


def validate_financial_reconciliation(
    source_totals: dict[str, Decimal],
    target_totals: dict[str, Decimal]
) -> None:
    """
    Compare source and target financial totals by currency.

    Raises DataQualityError when financial discrepancies
    or currency mismatches are detected.
    """

    logging.info("=" * 60)
    logging.info("FINANCIAL RECONCILIATION")
    logging.info("=" * 60)

    errors = []

    # 1. Validate financial totals
    if not source_totals:
        raise DataQualityError(
            "Source financial totals cannot be empty"
        )

    if not target_totals:
        raise DataQualityError(
            "Target financial totals cannot be empty"
        )

    # 2. Identify currency sets
    source_currencies = set(source_totals)
    target_currencies = set(target_totals)

    # 3. Detect missing currencies
    missing_currencies = (
        source_currencies - target_currencies
    )

    if missing_currencies:
        errors.append(
            f"Missing target currencies: "
            f"{sorted(missing_currencies)}"
        )

    # 4. Detect unexpected currencies
    unexpected_currencies = (
        target_currencies - source_currencies
    )

    if unexpected_currencies:
        errors.append(
            f"Unexpected target currencies: "
            f"{sorted(unexpected_currencies)}"
        )

    # 5. Identify common currencies
    common_currencies = (
        source_currencies & target_currencies
    )

    # 6. Compare financial totals
    with localcontext() as context:

        context.prec = 50

        for currency in sorted(common_currencies):

            source_cost = source_totals[currency]
            target_cost = target_totals[currency]

            # Validate financial data types
            if (
                not isinstance(source_cost, Decimal)
                or not isinstance(target_cost, Decimal)
            ):
                errors.append(
                    f"Invalid financial total type "
                    f"for {currency}"
                )
                continue

            # Reject non-finite values
            if (
                not source_cost.is_finite()
                or not target_cost.is_finite()
            ):
                errors.append(
                    f"Non-finite financial total "
                    f"for {currency}"
                )
                continue

            difference = target_cost - source_cost

            logging.info("Currency: %s", currency)
            logging.info("Source total: %s", source_cost)
            logging.info("Target total: %s", target_cost)
            logging.info("Difference: %s", difference)

            if source_cost != target_cost:

                errors.append(
                    f"Financial reconciliation mismatch "
                    f"for {currency}: "
                    f"source={source_cost}, "
                    f"target={target_cost}, "
                    f"difference={difference}"
                )

            else:
                logging.info(
                    "Reconciliation passed for %s",
                    currency
                )

    # 7. Raise consolidated validation error
    if errors:

        for error in errors:
            logging.error(error)

        raise DataQualityError(
            "Financial reconciliation failed:\n"
            + "\n".join(errors)
        )

    logging.info(
        "Financial reconciliation passed for "
        "%d currencies",
        len(common_currencies)
    )


def run_aws_quality_gate(
    df: pd.DataFrame,
    expected_row_count: int,
    expected_columns: list[str],
    decimal_columns: list[str],
    timestamp_columns: list[str],
    string_columns: list[str],
    precision: int,
    scale: int,
    required_columns: list[str],
    primary_key: list[str],
    source_totals: dict[str, Decimal]
) -> dict[str, Decimal]:
    """
    Execute all AWS data quality validations in sequence.

    Stop execution if any validation fails.

    Return the reconciled financial totals when all
    validations pass.
    """

    logging.info("=" * 60)
    logging.info("STARTING AWS DATA QUALITY GATE")
    logging.info("=" * 60)

    # 1. Structural integrity
    validate_structural_integrity(
        df=df,
        expected_row_count=expected_row_count,
        expected_columns=expected_columns
    )

    # 2. Data type validation
    validate_data_types(
        df=df,
        decimal_columns=decimal_columns,
        timestamp_columns=timestamp_columns,
        string_columns=string_columns,
        precision=precision,
        scale=scale
    )

    # 3. Required non-null validation
    validate_required_non_null(
        df=df,
        required_columns=required_columns
    )

    # 4. Primary key uniqueness
    validate_primary_key_uniqueness(
        df=df,
        primary_key=primary_key
    )

    # 5. Temporal consistency
    validate_temporal_consistency(df=df)

    # 6. Financial integrity
    validate_financial_integrity(df=df)

    # 7. Domain value validation
    validate_domain_values(df=df)

    # 8. Calculate target financial totals
    target_totals = calculate_financial_totals(df=df)

    # 9. Financial reconciliation
    validate_financial_reconciliation(
        source_totals=source_totals,
        target_totals=target_totals
    )

    logging.info("=" * 60)
    logging.info("AWS DATA QUALITY GATE PASSED")
    logging.info("=" * 60)

    return target_totals
