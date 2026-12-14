
from decimal import Decimal, InvalidOperation, localcontext

from ingestion.aws_ingestion import (
    setup_logging,
    validate_paths,
    load_config,
    validate_source_schema,
    read_source_data
)


def identify_numeric_columns(columns):
    """Identify candidate numerical billing columns."""

    numeric_keywords = (
        "cost",
        "rate",
        "amount",
        "quantity",
        "fee",
        "units",
        "normalized_usage"
    )

    return [
        column
        for column in columns
        if any(
            keyword in column.lower()
            for keyword in numeric_keywords
        )
    ]


def profile_decimal_column(series):
    """Profile decimal precision and source values."""

    max_integer_digits = 0
    max_scale = 0

    valid_count = 0
    missing_count = 0
    invalid_count = 0

    total = Decimal("0")

    with localcontext() as context:

        context.prec = 100

        for raw_value in series:

            value = str(raw_value).strip()

            if not value:
                missing_count += 1
                continue

            try:
                number = Decimal(value)

                if not number.is_finite():
                    invalid_count += 1
                    continue

            except InvalidOperation:
                invalid_count += 1
                continue

            decimal_tuple = number.as_tuple()

            digits = len(decimal_tuple.digits)
            exponent = decimal_tuple.exponent

            integer_digits = (
                0 if number.is_zero()
                else max(digits + exponent, 0)
            )

            scale = max(-exponent, 0)

            max_integer_digits = max(
                max_integer_digits,
                integer_digits
            )

            max_scale = max(max_scale, scale)

            valid_count += 1
            total += number

    required_precision = max(
        1,
        max_integer_digits + max_scale
    )

    return {
        "valid": valid_count,
        "missing": missing_count,
        "invalid": invalid_count,
        "integer_digits": max_integer_digits,
        "scale": max_scale,
        "precision": required_precision,
        "total": total
    }


def main():

    setup_logging()

    validate_paths()

    selected_columns, primary_key = load_config()

    validate_source_schema(selected_columns)

    df = read_source_data(selected_columns)

    numeric_columns = identify_numeric_columns(
        selected_columns
    )

    print("\n" + "=" * 70)
    print("FINOPSFLOW - AWS DECIMAL PRECISION PROFILE")
    print("=" * 70)

    print(
        f"\nCandidate numeric columns: "
        f"{len(numeric_columns)}"
    )

    for column in numeric_columns:

        result = profile_decimal_column(df[column])

        print("\n" + "-" * 70)
        print(f"Column: {column}")
        print(f"Valid values: {result['valid']:,}")
        print(f"Missing values: {result['missing']:,}")
        print(f"Invalid values: {result['invalid']:,}")

        print(
            f"Maximum integer digits: "
            f"{result['integer_digits']}"
        )

        print(f"Maximum scale: {result['scale']}")

        print(
            f"Required precision: "
            f"{result['precision']}"
        )

        print(
            f"Suggested minimum type: "
            f"DECIMAL({result['precision']}, "
            f"{result['scale']})"
        )

        print(f"Numeric total: {result['total']}")

        if result["precision"] > 38:
            print("WARNING: Exceeds Decimal128 precision")

        if result["invalid"] > 0:
            print("WARNING: Non-numeric values detected")

        if result["valid"] == 0:
            print("WARNING: No valid numeric values")

    print("\n" + "=" * 70)
    print("PRECISION PROFILING COMPLETED")
    print("=" * 70)


if __name__ == "__main__":
    main()
