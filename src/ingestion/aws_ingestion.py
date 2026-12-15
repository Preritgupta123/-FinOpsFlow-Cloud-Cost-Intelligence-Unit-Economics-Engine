from src.validation.aws_quality import run_aws_quality_gate
from pathlib import Path
import logging
import json
import pandas as pd
from collections import Counter
from decimal import Decimal, InvalidOperation, localcontext
import pyarrow as pa

from src.validation.aws_quality import (
    calculate_financial_totals,
    run_aws_quality_gate
)

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Input paths
CONFIG_FILE = PROJECT_ROOT / "config" / "aws_columns.json"
TYPE_CONFIG_FILE = (
    PROJECT_ROOT / "config" / "aws_types.json"
)

AWS_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "aws"
    / "Dec2018-WorkshopCUR-00001.csv"
)

# Output paths
OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "staging"
    / "aws"
)

OUTPUT_FILE = OUTPUT_DIR / "aws_cur_2018_12.parquet"


def setup_logging():
    """Configure pipeline logging."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def validate_paths():
    """Validate input files and prepare output directory."""

    for file_path in [CONFIG_FILE, TYPE_CONFIG_FILE, AWS_FILE]:

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Required file not found: {file_path}"
            )

        logging.info("Input file verified: %s", file_path.name)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    logging.info("Output directory ready: %s", OUTPUT_DIR)


def load_config():
    """Load and validate AWS ingestion configuration."""

    logging.info("Loading AWS configuration")

    with CONFIG_FILE.open("r", encoding="utf-8") as file:
        config = json.load(file)

    selected_columns = []

    for group_name, columns in config["column_groups"].items():

        selected_columns.extend(columns)

        logging.info(
            "Column group: %s | Columns: %d",
            group_name,
            len(columns)
        )

    if not selected_columns:
        raise ValueError("No columns configured for ingestion")

    duplicate_columns = [
        column
        for column, count in Counter(selected_columns).items()
        if count > 1
    ]

    if duplicate_columns:
        raise ValueError(
            f"Duplicate configured columns: {duplicate_columns}"
        )

    primary_key = config["primary_key"]

    if not primary_key:
        raise ValueError("Primary key configuration is empty")

    if len(primary_key) != len(set(primary_key)):
        raise ValueError("Duplicate primary key fields")

    missing_key_columns = (
        set(primary_key) - set(selected_columns)
    )

    if missing_key_columns:
        raise ValueError(
            f"Missing primary key columns: {missing_key_columns}"
        )

    logging.info(
        "Total configured columns: %d",
        len(selected_columns)
    )

    logging.info("Primary key: %s", primary_key)

    return selected_columns, primary_key

def validate_source_schema(selected_columns):
    """Verify that configured columns exist in the source CSV."""

    logging.info("Validating AWS source schema")

    source_columns = pd.read_csv(
        AWS_FILE,
        nrows=0
    ).columns.tolist()

    missing_columns = sorted(
        set(selected_columns) - set(source_columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing source columns: {missing_columns}"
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

def read_source_data(selected_columns):
    """Read selected AWS billing columns as raw strings."""

    logging.info("Reading AWS billing records")

    df = pd.read_csv(
        AWS_FILE,
        usecols=selected_columns,
        dtype=str,
        keep_default_na=False,
        na_filter=False
    )

    # Preserve configured column order
    df = df[selected_columns]

    memory_mib = (
        df.memory_usage(deep=True).sum() / 1024**2
    )

    logging.info("Records loaded: %s", f"{len(df):,}")

    logging.info("Columns loaded: %d", len(df.columns))

    logging.info(
        "DataFrame memory usage: %.2f MiB",
        memory_mib
    )

    return df


def load_type_config(selected_columns):
    """Load and validate AWS data type configuration."""

    logging.info("Loading AWS data type configuration")

    with TYPE_CONFIG_FILE.open("r", encoding="utf-8") as file:
        config = json.load(file)

    decimal_columns = config["decimal_columns"]
    timestamp_columns = config["timestamp_columns"]
    nullable_columns = config["nullable_decimal_columns"]
    required_columns = config["required_non_null_columns"]

    decimal_settings = config["decimal_settings"]

    precision = decimal_settings["precision"]
    scale = decimal_settings["scale"]

    # Validate supported decimal precision and scale
    if type(precision) is not int or type(scale) is not int:
        raise ValueError("Precision and scale must be integers")

    if not (1 <= precision <= 38):
        raise ValueError("Decimal precision must be between 1 and 38")

    if not (0 <= scale <= precision):
        raise ValueError("Invalid decimal scale")

    if decimal_settings["allow_rounding"] is not False:
        raise ValueError("Financial rounding is not supported")

    if config["default_type"] != "string":
        raise ValueError("Unsupported default data type")

    if config["provider"] != "AWS":
        raise ValueError("Incorrect provider configuration")

    # Validate supported timestamp settings
    timestamp_settings = config["timestamp_settings"]

    if timestamp_settings["timezone"] != "UTC":
        raise ValueError("Only UTC timestamps are supported")

    if timestamp_settings["unit"] != "us":
        raise ValueError("Unsupported timestamp unit")

    # Validate column definitions
    column_lists = {
        "decimal_columns": decimal_columns,
        "timestamp_columns": timestamp_columns,
        "nullable_decimal_columns": nullable_columns,
        "required_non_null_columns": required_columns
    }

    for group_name, columns in column_lists.items():

        if not isinstance(columns, list):
            raise ValueError(f"{group_name} must be a list")

        if any(not isinstance(col, str) for col in columns):
            raise ValueError(f"Invalid column name in {group_name}")

        if len(columns) != len(set(columns)):
            raise ValueError(f"Duplicate columns in {group_name}")

        unknown_columns = set(columns) - set(selected_columns)

        if unknown_columns:
            raise ValueError(
                f"Unknown columns in {group_name}: "
                f"{sorted(unknown_columns)}"
            )

    # Prevent conflicting data types
    overlapping_columns = (
        set(decimal_columns) & set(timestamp_columns)
    )

    if overlapping_columns:
        raise ValueError(
            f"Conflicting data types: {overlapping_columns}"
        )

    # Validate nullable decimal definitions
    if not set(nullable_columns).issubset(decimal_columns):
        raise ValueError("Invalid nullable decimal configuration")

    if set(nullable_columns) & set(required_columns):
        raise ValueError("Conflicting nullability rules")

    # Determine remaining string columns
    string_columns = [
        column
        for column in selected_columns
        if column not in decimal_columns
        and column not in timestamp_columns
    ]

    logging.info(
        "Decimal type: DECIMAL(%d, %d)",
        precision,
        scale
    )

    logging.info("Decimal columns: %d", len(decimal_columns))
    logging.info("Timestamp columns: %d", len(timestamp_columns))
    logging.info("String columns: %d", len(string_columns))
    logging.info("Nullable decimal columns: %d", len(nullable_columns))
    logging.info("Required non-null columns: %d", len(required_columns))

    logging.info("Data type configuration validation passed")

    return config


def convert_decimal_value(
    raw_value,
    precision,
    scale,
    nullable
):
    """Convert a source value without financial precision loss."""

    value = str(raw_value).strip()

    # Handle missing values
    if not value:

        if nullable:
            return None

        raise ValueError("Missing required decimal value")

    # Convert directly from source text
    try:
        number = Decimal(value)

    except InvalidOperation as error:
        raise ValueError(
            "Invalid decimal value"
        ) from error

    # Reject NaN and Infinity
    if not number.is_finite():
        raise ValueError("Non-finite decimal value")

    # Define the required decimal scale
    quantum = Decimal("1").scaleb(-scale)

    with localcontext() as context:

        context.prec = max(precision + 2, 50)

        try:
            converted = number.quantize(quantum)

        except InvalidOperation as error:
            raise ValueError(
                "Decimal precision exceeded"
            ) from error

        # Reject any numerical change
        if converted != number:
            raise ValueError(
                "Decimal conversion would cause rounding"
            )

        # Check total precision
        if len(converted.as_tuple().digits) > precision:
            raise ValueError(
                "Decimal precision exceeded"
            )

    return converted

def convert_decimal_columns(df, type_config):
    """Convert configured numerical columns to Arrow decimals."""

    logging.info("=" * 60)
    logging.info("STARTING DECIMAL TYPE CONVERSION")
    logging.info("=" * 60)

    settings = type_config["decimal_settings"]

    precision = settings["precision"]
    scale = settings["scale"]

    decimal_columns = type_config["decimal_columns"]

    nullable_columns = set(
        type_config["nullable_decimal_columns"]
    )

    arrow_type = pa.decimal128(precision, scale)

    for column in decimal_columns:

        logging.info("Converting column: %s", column)

        converted_values = []

        for row_index, raw_value in df[column].items():

            try:
                converted_value = convert_decimal_value(
                    raw_value=raw_value,
                    precision=precision,
                    scale=scale,
                    nullable=column in nullable_columns
                )

                converted_values.append(converted_value)

            except ValueError as error:

                raise ValueError(
                    f"Decimal conversion failed | "
                    f"Column: {column} | "
                    f"Row index: {row_index} | "
                    f"Reason: {error}"
                ) from error

        # Create an explicitly typed Arrow array
        arrow_array = pa.array(
            converted_values,
            type=arrow_type
        )

        # Store Arrow decimal values inside Pandas
        df[column] = pd.Series(
            arrow_array,
            dtype=pd.ArrowDtype(arrow_type),
            index=df.index
        )

        logging.info(
            "Conversion successful | "
            "Column: %s | Nulls: %s",
            column,
            f"{df[column].isna().sum():,}"
        )

    logging.info(
        "Successfully converted %d decimal columns",
        len(decimal_columns)
    )

    return df


def convert_timestamp_columns(df, type_config):
    """Convert configured timestamp columns to UTC."""

    logging.info("=" * 60)
    logging.info("STARTING TIMESTAMP TYPE CONVERSION")
    logging.info("=" * 60)

    settings = type_config["timestamp_settings"]

    timezone = settings["timezone"]
    unit = settings["unit"]

    timestamp_columns = type_config["timestamp_columns"]

    required_columns = set(
        type_config["required_non_null_columns"]
    )

    arrow_type = pa.timestamp(unit, tz=timezone)

    for column in timestamp_columns:

        logging.info("Converting column: %s", column)

        raw_values = df[column].str.strip()

        # Identify missing source values
        missing_mask = (
            raw_values.isna() | raw_values.eq("")
        )

        # Parse source timestamps
        converted = pd.to_datetime(
            raw_values.mask(missing_mask),
            format="mixed",
            utc=True,
            errors="coerce"
        )

        # Identify invalid non-empty timestamps
        invalid_mask = (
            ~missing_mask & converted.isna()
        )

        if invalid_mask.any():

            invalid_indices = (
                df.index[invalid_mask].tolist()[:5]
            )

            raise ValueError(
                f"Invalid timestamps | "
                f"Column: {column} | "
                f"Count: {invalid_mask.sum()} | "
                f"Sample row indices: {invalid_indices}"
            )

        # Reject missing required timestamps
        if column in required_columns:

            if missing_mask.any():
                raise ValueError(
                    f"Missing required timestamps | "
                    f"Column: {column} | "
                    f"Count: {missing_mask.sum()}"
                )

        # Convert to Arrow without losing precision
        arrow_array = pa.array(
            converted,
            from_pandas=True
        ).cast(
            arrow_type,
            safe=True
        )

        df[column] = pd.Series(
            arrow_array,
            dtype=pd.ArrowDtype(arrow_type),
            index=df.index
        )

        logging.info(
            "Conversion successful | "
            "Column: %s | Nulls: %s",
            column,
            f"{df[column].isna().sum():,}"
        )

        logging.info(
            "Minimum timestamp: %s",
            df[column].min()
        )

        logging.info(
            "Maximum timestamp: %s",
            df[column].max()
        )

    logging.info(
        "Successfully converted %d timestamp columns",
        len(timestamp_columns)
    )

    return df


def convert_string_columns(df, type_config):
    """Convert remaining columns to Arrow strings."""

    logging.info("=" * 60)
    logging.info("STARTING STRING TYPE CONVERSION")
    logging.info("=" * 60)

    decimal_columns = set(
        type_config["decimal_columns"]
    )

    timestamp_columns = set(
        type_config["timestamp_columns"]
    )

    required_columns = set(
        type_config["required_non_null_columns"]
    )

    # Identify remaining string columns
    string_columns = [
        column
        for column in df.columns
        if column not in decimal_columns
        and column not in timestamp_columns
    ]

    arrow_type = pa.string()

    total_nulls = 0

    for column in string_columns:

        logging.info("Converting column: %s", column)

        raw_values = df[column]

        # Detect empty and whitespace-only strings
        missing_mask = (
            raw_values.isna()
            | raw_values.str.strip().eq("")
        )

        missing_count = int(missing_mask.sum())

        # Reject missing required string values
        if column in required_columns and missing_count:

            invalid_indices = (
                df.index[missing_mask].tolist()[:5]
            )

            raise ValueError(
                f"Missing required string values | "
                f"Column: {column} | "
                f"Count: {missing_count} | "
                f"Sample row indices: {invalid_indices}"
            )

        # Preserve original non-empty strings
        cleaned_values = raw_values.mask(
            missing_mask,
            None
        )

        # Create explicitly typed Arrow string array
        arrow_array = pa.array(
            cleaned_values,
            type=arrow_type,
            from_pandas=True
        )

        df[column] = pd.Series(
            arrow_array,
            dtype=pd.ArrowDtype(arrow_type),
            index=df.index
        )

        null_count = int(df[column].isna().sum())

        total_nulls += null_count

        logging.info(
            "Conversion successful | "
            "Column: %s | Nulls: %s",
            column,
            f"{null_count:,}"
        )

    logging.info(
        "Successfully converted %d string columns",
        len(string_columns)
    )

    logging.info(
        "Total null string cells: %s",
        f"{total_nulls:,}"
    )

    return df


# ============================================================
# PARQUET EXPORT
# ============================================================

def export_to_parquet(df: pd.DataFrame) -> Path:
    """Export validated AWS billing data to Parquet."""

    logging.info("=" * 60)
    logging.info("AWS PARQUET EXPORT")
    logging.info("=" * 60)

    output_file = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "processed"
        / "staging"
        / "aws"
        / "aws_billing_staging.parquet"
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_parquet(
        output_file,
        engine="pyarrow",
        compression="snappy",
        index=False
    )

    file_size = (
        output_file.stat().st_size / 1024**2
    )

    logging.info(
        "Parquet file created: %s",
        output_file
    )

    logging.info(
        "Exported records: %s",
        f"{len(df):,}"
    )

    logging.info(
        "Exported columns: %d",
        len(df.columns)
    )

    logging.info(
        "Parquet file size: %.2f MiB",
        file_size
    )

    logging.info("Parquet export completed successfully")

    return output_file

def main():
    """Main entry point for AWS ingestion."""

    setup_logging()

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - AWS INGESTION ENGINE")
    logging.info("=" * 60)

    validate_paths()

    selected_columns, primary_key = load_config()

    validate_source_schema(selected_columns)

    type_config = load_type_config(selected_columns)

    df = read_source_data(selected_columns)
        # Capture original source metrics
    expected_row_count = len(df)

    source_financial_df = df[
        [
            "line_item_currency_code",
            "line_item_unblended_cost"
        ]
    ].copy()

    source_financial_df["line_item_unblended_cost"] = (
        source_financial_df["line_item_unblended_cost"]
        .map(lambda value: Decimal(str(value)))
    )

    source_totals = calculate_financial_totals(
        source_financial_df
    )

    logging.info(
        "Original source financial totals: %s",
        source_totals
    )

    # Convert financial columns
    df = convert_decimal_columns(df, type_config)

    # Convert timestamp columns
    df = convert_timestamp_columns(df, type_config)

    # Convert string columns and handle missing values
    df = convert_string_columns(df, type_config)
    # Prepare quality gate configuration
    decimal_columns = type_config["decimal_columns"]

    timestamp_columns = type_config["timestamp_columns"]

    required_columns = type_config["required_non_null_columns"]

    precision = type_config["decimal_settings"]["precision"]

    scale = type_config["decimal_settings"]["scale"]

    string_columns = [
        column
        for column in selected_columns
        if column not in decimal_columns
        and column not in timestamp_columns
    ]
    # Execute integrated AWS quality gate
    validated_totals = run_aws_quality_gate(
        df=df,
        expected_row_count=expected_row_count,
        expected_columns=selected_columns,
        decimal_columns=decimal_columns,
        timestamp_columns=timestamp_columns,
        string_columns=string_columns,
        precision=precision,
        scale=scale,
        required_columns=required_columns,
        primary_key=primary_key,
        source_totals=source_totals
    )
    logging.info(
        "Validated financial totals: %s",
        validated_totals
    )
    
    logging.info(
        "AWS quality gate completed successfully"
    )
    # Export validated AWS billing data
    output_file = export_to_parquet(df)
    
    # ============================================================
    # PARQUET ROUND-TRIP VALIDATION
    # ============================================================
    
    logging.info("=" * 60)
    logging.info("PARQUET OUTPUT VERIFICATION")
    logging.info("=" * 60)
    
    # Read the exported Parquet file
    exported_df = pd.read_parquet(
        output_file,
        engine="pyarrow",
        dtype_backend="pyarrow"
    )
    
    # Validate the exported dataset
    exported_totals = run_aws_quality_gate(
        df=exported_df,
        expected_row_count=expected_row_count,
        expected_columns=selected_columns,
        decimal_columns=decimal_columns,
        timestamp_columns=timestamp_columns,
        string_columns=string_columns,
        precision=precision,
        scale=scale,
        required_columns=required_columns,
        primary_key=primary_key,
        source_totals=source_totals
    )
    
    logging.info(
        "Verified Parquet shape: %s",
        exported_df.shape
    )
    
    logging.info(
        "Verified Parquet financial totals: %s",
        exported_totals
    )
    
    logging.info(
        "Parquet round-trip validation passed"
    )
    
    logging.info("=" * 60)
    logging.info("DATA TYPE CONVERSION SUMMARY")
    logging.info("=" * 60)

    logging.info("DataFrame shape: %s", df.shape)

    logging.info("Current data type distribution:")

    print(df.dtypes.value_counts())

    memory_mib = (
        df.memory_usage(deep=True).sum() / 1024**2
    )

    logging.info(
        "Current DataFrame memory usage: %.2f MiB",
        memory_mib
    )

    # Preliminary financial verification
    cost_column = "line_item_unblended_cost"

    with localcontext() as context:

        context.prec = 100

        total_cost = sum(
            df[cost_column].dropna().tolist(),
            Decimal("0")
        )

    logging.info(
        "Converted unblended cost total: %s",
        total_cost
    )
    logging.info(
    "All data type conversions completed successfully"
    )

if __name__ == "__main__":
    main()
