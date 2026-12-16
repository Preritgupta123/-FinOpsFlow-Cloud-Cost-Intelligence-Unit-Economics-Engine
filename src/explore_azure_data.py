
import csv
from pathlib import Path
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from datetime import datetime


PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    PROJECT_ROOT / "data" / "raw" / "azure"
    / "EA-Cost-Actual.csv"
)


def main():

    row_count = 0
    null_counts = Counter()
    currencies = Counter()
    total_costs = defaultdict(Decimal)
    usage_dates = set()
    max_scale = 0

    with localcontext() as context:

        context.prec = 100

        with INPUT_FILE.open(
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)
            columns = reader.fieldnames

            for row in reader:

                row_count += 1

                # Missing value analysis
                for column in columns:
                    if not (row[column] or "").strip():
                        null_counts[column] += 1

                # Currency analysis
                currency = row["BillingCurrencyCode"]
                currencies[currency] += 1

                # Date analysis
                usage_date = datetime.strptime(
                    row["Date"], "%m/%d/%Y"
                ).date()

                usage_dates.add(usage_date)

                # Financial analysis
                cost = Decimal(row["CostInBillingCurrency"])
                total_costs[currency] += cost

                scale = max(0, -cost.as_tuple().exponent)
                max_scale = max(max_scale, scale)

    print("=" * 60)
    print("FINOPSFLOW - AZURE DATA PROFILE")
    print("=" * 60)

    print(f"Total records: {row_count:,}")
    print(f"Total columns: {len(columns)}")

    print("\nCOLUMN NAMES")

    for index, column in enumerate(columns, start=1):
        print(f"{index}. {column}")

    print("\nMISSING VALUE SUMMARY")

    for column, count in null_counts.most_common():
        percentage = count / row_count * 100
        print(f"{column}: {count:,} ({percentage:.2f}%)")

    print("\nBILLING SUMMARY")

    print(f"Currencies: {dict(currencies)}")
    print(f"Minimum usage date: {min(usage_dates)}")
    print(f"Maximum usage date: {max(usage_dates)}")

    for currency, total in total_costs.items():
        print(f"Total billed cost ({currency}): {total}")

    print(f"Maximum cost decimal scale: {max_scale}")

    print("\nAzure data profiling completed successfully")


if __name__ == "__main__":
    main()
