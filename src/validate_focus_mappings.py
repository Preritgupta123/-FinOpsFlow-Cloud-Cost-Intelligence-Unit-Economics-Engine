
import json
from pathlib import Path
from collections import Counter

import pyarrow.parquet as pq


PROJECT_ROOT = Path(__file__).resolve().parents[1]

CONFIG_DIR = PROJECT_ROOT / "config"

STAGING_DIR = (
    PROJECT_ROOT / "data" / "processed" / "staging"
)


def load_json(file_path):

    with file_path.open(encoding="utf-8") as file:
        return json.load(file)


def get_target_columns(schema):

    columns = (
        schema["decimal_columns"]
        + schema["timestamp_columns"]
        + schema["string_columns"]
        + schema["json_columns"]
    )

    for extension_columns in (
        schema["extension_columns"].values()
    ):
        columns.extend(extension_columns)

    if len(columns) != len(set(columns)):
        raise ValueError("Duplicate target schema columns")

    return columns


def validate_mapping(provider, target_columns, focus_version):

    mapping = load_json(
        CONFIG_DIR / f"{provider}_to_focus_mapping.json"
    )

    source_file = (
        STAGING_DIR / provider
        / f"{provider}_billing_staging.parquet"
    )

    source_columns = pq.read_schema(source_file).names

    direct = mapping["direct_mappings"]
    constants = mapping["constant_mappings"]
    derived = mapping["derived_columns"]
    unavailable = mapping["unavailable_columns"]

    mapped_columns = (
        list(direct)
        + list(constants)
        + derived
        + unavailable
    )

    if mapping["focus_version"] != focus_version:
        raise ValueError(
            f"{provider}: FOCUS version mismatch"
        )

    duplicates = [
        column
        for column, count in Counter(mapped_columns).items()
        if count > 1
    ]

    if duplicates:
        raise ValueError(
            f"Duplicate mappings: {duplicates}"
        )

    missing = set(target_columns) - set(mapped_columns)
    unexpected = set(mapped_columns) - set(target_columns)

    if missing or unexpected:
        raise ValueError(
            f"Missing: {sorted(missing)} | "
            f"Unexpected: {sorted(unexpected)}"
        )

    invalid_sources = (
        set(direct.values()) - set(source_columns)
    )

    if invalid_sources:
        raise ValueError(
            f"Invalid source columns: {sorted(invalid_sources)}"
        )

    print(f"\n{provider.upper()} MAPPING VALIDATION")
    print(f"Direct mappings: {len(direct)}")
    print(f"Constant mappings: {len(constants)}")
    print(f"Derived mappings: {len(derived)}")
    print(f"Unavailable columns: {len(unavailable)}")
    print(f"Total mapped columns: {len(mapped_columns)}")
    print("Mapping validation passed")


def main():

    schema = load_json(
        CONFIG_DIR / "focus_schema.json"
    )

    target_columns = get_target_columns(schema)

    print("=" * 60)
    print("FINOPSFLOW - FOCUS MAPPING VALIDATION")
    print("=" * 60)

    print(f"FOCUS version: {schema['focus_version']}")
    print(f"Target columns: {len(target_columns)}")

    for provider in ["aws", "azure"]:

        validate_mapping(
            provider,
            target_columns,
            schema["focus_version"]
        )

    print("\nAZURE SOURCE ANALYSIS")

    azure_file = (
        STAGING_DIR / "azure"
        / "azure_billing_staging.parquet"
    )

    table = pq.read_table(
        azure_file,
        columns=["ChargeType", "PricingModel"]
    )

    for column in ["ChargeType", "PricingModel"]:
        print(column, dict(Counter(table[column].to_pylist())))

    print("\nALL MAPPING CONFIGURATIONS VALIDATED")


if __name__ == "__main__":
    main()

