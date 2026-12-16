
import csv
import json
import logging
from decimal import Decimal, DecimalException, localcontext

import pyarrow as pa
import pyarrow.parquet as pq
from pathlib import Path

import pandas as pd


# Project paths

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT / "data" / "raw" / "azure"
    / "EA-Cost-Actual.csv"
)

COLUMN_CONFIG_FILE = (
    PROJECT_ROOT / "config" / "azure_columns.json"
)

TYPE_CONFIG_FILE = (
    PROJECT_ROOT / "config" / "azure_types.json"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed"
    / "staging" / "azure"
)
OUTPUT_FILE = (
    OUTPUT_DIR / "azure_billing_staging.parquet"
)


# Logging configuration

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)


def verify_input_files():

    for file_path in [
        INPUT_FILE,
        COLUMN_CONFIG_FILE,
        TYPE_CONFIG_FILE
    ]:

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required file not found: {file_path}"
            )

        logging.info(
            "Input file verified: %s",
            file_path.name
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    logging.info(
        "Output directory ready: %s",
        OUTPUT_DIR
    )


def load_configuration(file_path):

    with file_path.open(encoding="utf-8") as file:
        return json.load(file)

def validate_source_schema(selected_columns):

    logging.info("Validating Azure source schema")

    with INPUT_FILE.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.reader(file)
        source_columns = next(reader)

    if len(source_columns) != len(set(source_columns)):
        raise ValueError(
            "Duplicate columns found in source CSV"
        )

    if len(selected_columns) != len(set(selected_columns)):
        raise ValueError(
            "Duplicate columns found in configuration"
        )

    missing_columns = (
        set(selected_columns) - set(source_columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing source columns: {sorted(missing_columns)}"
        )

    logging.info(
        "Original source columns: %d",
        len(source_columns)
    )

    logging.info(
        "Selected source columns: %d",
        len(selected_columns)
    )

    logging.info(
        "Excluded source columns: %d",
        len(source_columns) - len(selected_columns)
    )

    logging.info("Source schema validation passed")

def validate_type_configuration(
    selected_columns,
    type_config
):

    decimal_columns = type_config["decimal_columns"]
    date_columns = type_config["date_columns"]
    string_columns = type_config["string_columns"]

    configured_columns = (
        decimal_columns
        + date_columns
        + string_columns
    )

    if len(configured_columns) != len(set(configured_columns)):
        raise ValueError(
            "Duplicate data type assignments found"
        )

    if set(configured_columns) != set(selected_columns):
        raise ValueError(
            "Data type configuration does not match "
            "selected columns"
        )

    logging.info(
        "Decimal columns: %d",
        len(decimal_columns)
    )

    logging.info(
        "Date columns: %d",
        len(date_columns)
    )

    logging.info(
        "String columns: %d",
        len(string_columns)
    )

    logging.info("Data type configuration validation passed")

def load_azure_data(selected_columns):

    logging.info("Reading Azure billing records")

    df = pd.read_csv(
        INPUT_FILE,
        usecols=selected_columns,
        dtype="string",
        keep_default_na=False,
        encoding="utf-8-sig"
    )

    # Preserve configured column order
    df = df[selected_columns]

    logging.info(
        "Records loaded: %s",
        f"{len(df):,}"
    )

    logging.info(
        "Columns loaded: %d",
        len(df.columns)
    )

    logging.info(
        "DataFrame memory usage: %.2f MiB",
        df.memory_usage(deep=True).sum() / (1024 ** 2)
    )

    return df


def convert_decimal_columns(df, type_config):

    logging.info("=" * 60)
    logging.info("STARTING DECIMAL TYPE CONVERSION")
    logging.info("=" * 60)

    precision = type_config["decimal_type"]["precision"]
    scale = type_config["decimal_type"]["scale"]

    decimal_columns = type_config["decimal_columns"]

    nullable_columns = set(
        type_config["nullable_decimal_columns"]
    )

    arrow_dtype = pd.ArrowDtype(
        pa.decimal128(precision, scale)
    )

    # Defines the required number of decimal places
    quantizer = Decimal(1).scaleb(-scale)

    with localcontext() as context:

        context.prec = 100

        for column in decimal_columns:

            logging.info(
                "Converting column: %s",
                column
            )

            converted_values = []

            for index, value in df[column].items():

                # Handle missing values
                if pd.isna(value) or not value.strip():

                    if column not in nullable_columns:
                        raise ValueError(
                            f"Unexpected null: {column} "
                            f"at row {index}"
                        )

                    converted_values.append(None)
                    continue

                try:

                    decimal_value = Decimal(value.strip())

                    if not decimal_value.is_finite():
                        raise ValueError(
                            f"Non-finite decimal: {value}"
                        )

                    converted_value = decimal_value.quantize(
                        quantizer
                    )

                    # Reject precision loss
                    if converted_value != decimal_value:
                        raise ValueError(
                            f"Precision loss detected: {value}"
                        )

                    # Validate integer digit capacity
                    if converted_value.adjusted() >= precision - scale:
                        raise ValueError(
                            f"Decimal overflow detected: {value}"
                        )

                    converted_values.append(converted_value)

                except (DecimalException, ValueError) as error:

                    raise ValueError(
                        f"Decimal conversion failed | "
                        f"Column: {column} | "
                        f"Row: {index} | "
                        f"Value: {value}"
                    ) from error

            df[column] = pd.Series(
                converted_values,
                index=df.index,
                dtype=arrow_dtype
            )

            logging.info(
                "Conversion successful | Column: %s | Nulls: %d",
                column,
                df[column].isna().sum()
            )

    logging.info(
        "Successfully converted %d decimal columns",
        len(decimal_columns)
    )

    return df


def convert_date_columns(df, type_config):

    logging.info("=" * 60)
    logging.info("STARTING DATE TYPE CONVERSION")
    logging.info("=" * 60)

    date_columns = type_config["date_columns"]

    date_format = type_config["date_type"]["format"]

    date_dtype = pd.ArrowDtype(pa.date32())

    for column in date_columns:

        logging.info(
            "Converting column: %s",
            column
        )

        source_values = df[column].str.strip()

        # Convert empty values into nulls
        source_values = source_values.mask(
            source_values.eq(""),
            pd.NA
        )

        # Parse dates strictly
        converted_dates = pd.to_datetime(
            source_values,
            format=date_format,
            errors="raise"
        )

        # Convert to Arrow Date32
        df[column] = (
            converted_dates.dt.date.astype(date_dtype)
        )

        logging.info(
            "Conversion successful | Column: %s | Nulls: %d",
            column,
            df[column].isna().sum()
        )

        logging.info(
            "Minimum date: %s",
            df[column].min()
        )

        logging.info(
            "Maximum date: %s",
            df[column].max()
        )

    logging.info(
        "Successfully converted %d date columns",
        len(date_columns)
    )

    return df


def convert_string_columns(df, type_config):

    logging.info("=" * 60)
    logging.info("STARTING STRING TYPE CONVERSION")
    logging.info("=" * 60)

    string_columns = type_config["string_columns"]

    string_dtype = pd.StringDtype(
        storage="pyarrow"
    )

    for column in string_columns:

        source_values = df[column]

        # Identify empty or whitespace-only values
        missing_mask = source_values.str.strip().eq("")

        # Preserve non-empty original text
        df[column] = source_values.mask(
            missing_mask,
            pd.NA
        ).astype(string_dtype)

    logging.info(
        "Successfully converted %d string columns",
        len(string_columns)
    )

    return df

def calculate_billing_totals(df):

    totals = {}

    with localcontext() as context:

        context.prec = 100

        for currency, group in df.groupby(
            "BillingCurrencyCode",
            dropna=False
        ):

            totals[currency] = sum(
                (
                    Decimal(str(value))
                    for value in group["CostInBillingCurrency"]
                ),
                Decimal("0")
            )

    return totals


def validate_azure_quality(
    df,
    selected_columns,
    type_config,
    original_row_count,
    original_billing_totals
):

    logging.info("=" * 60)
    logging.info("AZURE DATA QUALITY VALIDATION")
    logging.info("=" * 60)

    # Check 1: Structural integrity

    if df.empty or len(df) != original_row_count:
        raise ValueError("Row count validation failed")

    if df.columns.tolist() != selected_columns:
        raise ValueError("Column validation failed")

    logging.info("Structural integrity passed")


    # Check 2: Data type integrity

    decimal_dtype = pd.ArrowDtype(
        pa.decimal128(
            type_config["decimal_type"]["precision"],
            type_config["decimal_type"]["scale"]
        )
    )

    date_dtype = pd.ArrowDtype(pa.date32())

    string_dtype = pd.StringDtype(storage="pyarrow")

    type_groups = [
        (type_config["decimal_columns"], decimal_dtype),
        (type_config["date_columns"], date_dtype),
        (type_config["string_columns"], string_dtype)
    ]

    for columns, expected_dtype in type_groups:

        for column in columns:

            if df[column].dtype != expected_dtype:

                raise ValueError(
                    f"Data type mismatch: {column}"
                )

    logging.info("Data type integrity passed")


    # Check 3: Required non-null fields

    required_columns = type_config[
        "required_non_null_columns"
    ]

    for column in required_columns:

        null_count = df[column].isna().sum()

        if null_count > 0:

            raise ValueError(
                f"Required column {column} "
                f"contains {null_count} null values"
            )

    logging.info("Null integrity passed")


    # Check 4: Temporal integrity

    invalid_periods = (
        df["BillingPeriodStartDate"]
        > df["BillingPeriodEndDate"]
    )

    if invalid_periods.any():
        raise ValueError("Invalid billing periods found")

    invalid_usage_dates = (
        (df["Date"] < df["BillingPeriodStartDate"])
        |
        (df["Date"] > df["BillingPeriodEndDate"])
    )

    if invalid_usage_dates.any():
        raise ValueError(
            "Usage dates outside billing period"
        )

    logging.info("Temporal integrity passed")


    # Check 5: Financial reconciliation

    converted_totals = calculate_billing_totals(df)

    if converted_totals != original_billing_totals:
        raise ValueError("Financial reconciliation failed")

    for currency, total in converted_totals.items():

        logging.info(
            "Reconciled billing cost (%s): %s",
            currency,
            total
        )

    logging.info("Financial reconciliation passed")

    logging.info("=" * 60)
    logging.info("ALL AZURE QUALITY CHECKS PASSED")
    logging.info("=" * 60)


def export_azure_parquet(df):

    logging.info("=" * 60)
    logging.info("AZURE PARQUET EXPORT")
    logging.info("=" * 60)

    temporary_file = OUTPUT_FILE.with_suffix(
        ".parquet.tmp"
    )

    try:

        # Convert DataFrame to Arrow Table
        original_table = pa.Table.from_pandas(
            df,
            preserve_index=False
        )

        # Write temporary Parquet file
        pq.write_table(
            original_table,
            temporary_file,
            compression="snappy"
        )

        logging.info("Temporary Parquet file created")

        # Read the exported file
        restored_table = pq.read_table(temporary_file)

        # Validate record count
        if restored_table.num_rows != len(df):
            raise ValueError(
                "Parquet row count mismatch"
            )

        # Validate schema
        if not original_table.schema.equals(
            restored_table.schema
        ):
            raise ValueError(
                "Parquet schema mismatch"
            )

        # Validate all stored values
        if not original_table.equals(restored_table):
            raise ValueError(
                "Parquet data reconciliation failed"
            )

        logging.info("Parquet row count validation passed")
        logging.info("Parquet schema validation passed")
        logging.info("Parquet data reconciliation passed")

        # Publish validated staging file
        temporary_file.replace(OUTPUT_FILE)

        raw_size = INPUT_FILE.stat().st_size
        parquet_size = OUTPUT_FILE.stat().st_size

        reduction = (
            1 - parquet_size / raw_size
        ) * 100

        logging.info(
            "Original CSV size: %.2f MiB",
            raw_size / (1024 ** 2)
        )

        logging.info(
            "Parquet file size: %.2f MiB",
            parquet_size / (1024 ** 2)
        )

        logging.info(
            "Storage reduction: %.2f%%",
            reduction
        )

        logging.info(
            "Output file: %s",
            OUTPUT_FILE
        )

    finally:

        # Remove temporary file if it still exists
        temporary_file.unlink(missing_ok=True)

    logging.info("Azure Parquet export completed successfully")

def main():

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - AZURE INGESTION ENGINE")
    logging.info("=" * 60)

    verify_input_files()

    column_config = load_configuration(
        COLUMN_CONFIG_FILE
    )

    type_config = load_configuration(
        TYPE_CONFIG_FILE
    )

    selected_columns = []

    for group_name, columns in (
        column_config["column_groups"].items()
    ):

        selected_columns.extend(columns)

        logging.info(
            "Column group: %s | Columns: %d",
            group_name,
            len(columns)
        )

    logging.info(
        "Total configured columns: %d",
        len(selected_columns)
    )

    logging.info(
        "Decimal configuration: DECIMAL(%d, %d)",
        type_config["decimal_type"]["precision"],
        type_config["decimal_type"]["scale"]
    )

    logging.info(
        "Azure configuration loaded successfully"
    )
    validate_source_schema(selected_columns)

    validate_type_configuration(
        selected_columns,
        type_config
    )

    df = load_azure_data(selected_columns)
    original_row_count = len(df)

    original_billing_totals = calculate_billing_totals(df)

    logging.info(
        "Original billing totals: %s",
        original_billing_totals
    )

    logging.info(
        "DataFrame shape: %s",
        df.shape
    )

    logging.info(
        "Azure data loading completed successfully"
    )
    df = convert_decimal_columns(
        df,
        type_config
    )

    logging.info("=" * 60)
    logging.info("DECIMAL CONVERSION SUMMARY")
    logging.info("=" * 60)

    logging.info(
        "DataFrame shape: %s",
        df.shape
    )

    logging.info(
        "Current data type distribution:\n%s",
        df.dtypes.value_counts()
    )

    with localcontext() as context:

        context.prec = 100

        for currency, group in df.groupby("BillingCurrencyCode"):

            total_cost = sum(
                group["CostInBillingCurrency"].tolist(),
                Decimal("0")
            )

            logging.info(
                "Converted billed cost (%s): %s",
                currency,
                total_cost
            )

    logging.info(
        "Decimal conversion completed successfully"
    )
    df = convert_date_columns(
        df,
        type_config
    )

    df = convert_string_columns(
        df,
        type_config
    )

    logging.info("=" * 60)
    logging.info("FINAL DATA TYPE CONVERSION SUMMARY")
    logging.info("=" * 60)

    logging.info(
        "DataFrame shape: %s",
        df.shape
    )

    logging.info(
        "Final data type distribution:\n%s",
        df.dtypes.value_counts()
    )

    logging.info(
        "Final DataFrame memory usage: %.2f MiB",
        df.memory_usage(deep=True).sum() / (1024 ** 2)
    )

    logging.info(
        "All Azure data type conversions completed successfully"
    )

    validate_azure_quality(
        df,
        selected_columns,
        type_config,
        original_row_count,
        original_billing_totals
    )
    export_azure_parquet(df)

    logging.info("=" * 60)
    logging.info("AZURE INGESTION COMPLETED SUCCESSFULLY")
    logging.info("=" * 60)

if __name__ == "__main__":
    main()
