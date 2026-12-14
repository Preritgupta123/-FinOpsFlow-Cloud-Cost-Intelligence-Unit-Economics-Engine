
from pathlib import Path
from decimal import Decimal, InvalidOperation
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent

AWS_FILE = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "aws"
    / "Dec2018-WorkshopCUR-00001.csv"
)

COLUMN = "reservation_upfront_value"

df = pd.read_csv(
    AWS_FILE,
    usecols=[COLUMN],
    dtype=str,
    keep_default_na=False
)

valid_count = 0
missing_count = 0
invalid_count = 0

max_scale = 0
max_integer_digits = 0

invalid_samples = []

for raw_value in df[COLUMN]:

    value = raw_value.strip()

    if not value:
        missing_count += 1
        continue

    try:
        number = Decimal(value)

        if not number.is_finite():
            raise InvalidOperation

    except InvalidOperation:
        invalid_count += 1

        if len(invalid_samples) < 5:
            invalid_samples.append(value)

        continue

    valid_count += 1

    exponent = number.as_tuple().exponent

    scale = max(0, -exponent)

    integer_digits = (
        max(0, number.adjusted() + 1)
        if number != 0 else 0
    )

    max_scale = max(max_scale, scale)

    max_integer_digits = max(
        max_integer_digits,
        integer_digits
    )

print("=" * 60)
print("AWS RESERVATION UPFRONT VALUE AUDIT")
print("=" * 60)

print(f"Column: {COLUMN}")
print(f"Total records: {len(df):,}")
print(f"Valid numerical values: {valid_count:,}")
print(f"Missing values: {missing_count:,}")
print(f"Invalid values: {invalid_count:,}")

print(f"Maximum scale: {max_scale}")
print(f"Maximum integer digits: {max_integer_digits}")

print(
    "Minimum decimal precision: "
    f"{max(1, max_integer_digits + max_scale)}"
)

print("\nMost frequent source values:")

print(df[COLUMN].value_counts().head(10))

print("\nInvalid samples:", invalid_samples)
