
import logging

from pathlib import Path
from decimal import Decimal, localcontext

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from collections import Counter
from decimal import ROUND_HALF_EVEN
from datetime import datetime, time, timedelta, timezone
import json
from tempfile import TemporaryDirectory

from .aws_standardization import (
    load_json,
    build_target_schema,
    apply_initial_mappings,
    replace_column,
    get_financial_totals
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_DIR = PROJECT_ROOT / "config"

INPUT_FILE = (
    PROJECT_ROOT / "data" / "processed"
    / "staging" / "azure"
    / "azure_billing_staging.parquet"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed"
    / "standardized" / "azure"
)

OUTPUT_FILE = (
    OUTPUT_DIR / "azure_billing_standardized.parquet"
)


def calculate_azure_billed_costs(
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AZURE BILLED COST TRANSFORMATION")
    logging.info("=" * 60)

    billed_costs = standardized_table[
        "x_SourceReportedCost"
    ]

    if billed_costs.null_count > 0:

        raise ValueError(
            "Missing Azure billed costs"
        )

    standardized_table = replace_column(
        standardized_table,
        "BilledCost",
        billed_costs
    )

    totals = {}

    with localcontext() as context:

        context.prec = 100

        for currency, cost in zip(
            standardized_table[
                "BillingCurrency"
            ].to_pylist(),
            standardized_table[
                "BilledCost"
            ].to_pylist()
        ):

            totals[currency] = (
                totals.get(currency, Decimal("0"))
                + cost
            )

    for currency, total in totals.items():

        logging.info(
            "Total BilledCost (%s): %s",
            currency,
            total
        )

    logging.info(
        "BilledCost populated successfully"
    )

    return standardized_table


def calculate_azure_effective_costs(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AZURE EFFECTIVE COST TRANSFORMATION")
    logging.info("=" * 60)

    source_columns = [
        "ChargeType",
        "PricingModel",
        "ReservationId",
        "benefitId"
    ]

    source_rows = source_table.select(
        source_columns
    ).to_pylist()

    billed_costs = standardized_table[
        "BilledCost"
    ].to_pylist()

    effective_costs = []

    unresolved_records = Counter()

    for row, billed_cost in zip(
        source_rows,
        billed_costs
    ):

        charge_type = row["ChargeType"]

        pricing_model = row["PricingModel"]

        has_commitment = bool(
            row["ReservationId"]
            or row["benefitId"]
        )

        # Ordinary non-commitment usage

        if (
            charge_type == "Usage"
            and pricing_model in ["OnDemand", "Spot"]
            and not has_commitment
        ):

            effective_cost = billed_cost

        # Confirmed commitment purchase

        elif (
            charge_type == "Purchase"
            and pricing_model in [
                "Reservation", "SavingsPlan"
            ]
            and has_commitment
        ):

            effective_cost = Decimal("0")

        # Amortized cost not established

        else:

            effective_cost = None

            unresolved_records[
                (charge_type, pricing_model)
            ] += 1

        effective_costs.append(effective_cost)

    standardized_table = replace_column(
        standardized_table,
        "EffectiveCost",
        effective_costs
    )

    missing_count = standardized_table[
        "EffectiveCost"
    ].null_count

    resolved_count = (
        standardized_table.num_rows - missing_count
    )

    coverage = (
        resolved_count / standardized_table.num_rows
    ) * 100

    logging.info(
        "Resolved effective cost records: %s",
        f"{resolved_count:,}"
    )

    logging.info(
        "Unresolved effective cost records: %s",
        f"{missing_count:,}"
    )

    logging.info(
        "Effective cost coverage: %.2f%%",
        coverage
    )

    logging.info(
        "Unresolved charge profiles: %s",
        dict(unresolved_records)
    )

    if missing_count > 0:

        logging.warning(
            "Azure EffectiveCost is incomplete. "
            "Amortized cost data is required."
        )

    logging.info(
        "Azure partial effective cost transformation completed"
    )

    return standardized_table


def transform_azure_pricing(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AZURE PRICING TRANSFORMATION")
    logging.info("=" * 60)

    source_columns = [
        "ChargeType",
        "Quantity",
        "UnitOfMeasure",
        "PayGPrice",
        "UnitPrice",
        "EffectivePrice",
        "CostInBillingCurrency"
    ]

    rows = source_table.select(
        source_columns
    ).to_pylist()

    fields = {
        "ListCost": [],
        "ListUnitPrice": [],
        "ContractedCost": [],
        "ContractedUnitPrice": [],
        "PricingQuantity": [],
        "PricingUnit": []
    }

    scale = standardized_table.schema.field(
        "ListCost"
    ).type.scale

    quantizer = Decimal(1).scaleb(-scale)

    rounding_count = 0

    reconciliation_differences = 0

    with localcontext() as context:

        context.prec = 100

        for row in rows:

            quantity = row["Quantity"]

            unit = row["UnitOfMeasure"]

            payg_price = row["PayGPrice"]

            unit_price = row["UnitPrice"]

            effective_price = row["EffectivePrice"]

            billed_cost = row["CostInBillingCurrency"]

            if (
                row["ChargeType"] == "Usage"
                and unit
                and unit.strip()
            ):

                raw_list_cost = quantity * payg_price

                raw_contracted_cost = (
                    quantity * unit_price
                )

                list_cost = raw_list_cost.quantize(
                    quantizer,
                    rounding=ROUND_HALF_EVEN
                )

                contracted_cost = (
                    raw_contracted_cost.quantize(
                        quantizer,
                        rounding=ROUND_HALF_EVEN
                    )
                )

                if list_cost != raw_list_cost:

                    rounding_count += 1

                if contracted_cost != raw_contracted_cost:

                    rounding_count += 1

                fields["ListCost"].append(list_cost)

                fields["ListUnitPrice"].append(
                    payg_price
                )

                fields["ContractedCost"].append(
                    contracted_cost
                )

                fields["ContractedUnitPrice"].append(
                    unit_price
                )

                fields["PricingQuantity"].append(
                    quantity
                )

                fields["PricingUnit"].append(unit)

            else:

                for column in fields:

                    fields[column].append(None)

            # Audit original billed cost calculation

            if row["ChargeType"] == "Usage":

                calculated_cost = (
                    quantity * effective_price
                )

                if calculated_cost != billed_cost:

                    reconciliation_differences += 1

    for column, values in fields.items():

        standardized_table = replace_column(
            standardized_table,
            column,
            values
        )

        logging.info(
            "Pricing completed: %s | Nulls: %d",
            column,
            standardized_table[column].null_count
        )

    logging.info(
        "Derived monetary values rounded to target scale: %d",
        rounding_count
    )

    logging.info(
        "Source price reconciliation differences: %d",
        reconciliation_differences
    )

    logging.info(
        "Azure pricing transformation completed"
    )

    return standardized_table


def classify_azure_charges(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AZURE CHARGE CLASSIFICATION")
    logging.info("=" * 60)

    source_columns = [
        "ChargeType",
        "PricingModel",
        "Frequency",
        "ReservationId",
        "ReservationName",
        "benefitId",
        "benefitName",
        "ProductName",
        "MeterName"
    ]

    rows = source_table.select(
        source_columns
    ).to_pylist()

    pricing_mapping = {
        "OnDemand": "Standard",
        "Spot": "Dynamic",
        "Reservation": "Committed",
        "SavingsPlan": "Committed"
    }

    frequency_mapping = {
        "UsageBased": "Usage-Based",
        "Recurring": "Recurring",
        "OneTime": "One-Time"
    }

    fields = {
        "ChargeCategory": [],
        "ChargeClass": [],
        "ChargeDescription": [],
        "ChargeFrequency": [],
        "PricingCategory": [],
        "CommitmentDiscountId": [],
        "CommitmentDiscountName": [],
        "CommitmentDiscountCategory": [],
        "CommitmentDiscountType": [],
        "CommitmentDiscountStatus": []
    }

    for row in rows:

        charge = row["ChargeType"]

        model = row["PricingModel"]

        if charge not in ["Usage", "Purchase"]:

            raise ValueError(
                f"Unsupported Azure charge type: {charge}"
            )

        fields["ChargeCategory"].append(charge)

        fields["ChargeClass"].append(None)

        description = " - ".join(
            value
            for value in [
                row["ProductName"],
                row["MeterName"]
            ]
            if value
        )

        fields["ChargeDescription"].append(
            description or None
        )

        fields["ChargeFrequency"].append(
            frequency_mapping.get(row["Frequency"])
        )

        fields["PricingCategory"].append(
            pricing_mapping.get(model)
        )

        commitment_id = None
        commitment_name = None
        commitment_category = None
        commitment_type = None
        commitment_status = None

        if model == "Reservation":

            commitment_id = row["ReservationId"]

            commitment_name = row["ReservationName"]

            commitment_category = "Usage"

            commitment_type = "Reservation"

        elif model == "SavingsPlan":

            commitment_id = row["benefitId"]

            commitment_name = row["benefitName"]

            commitment_category = "Spend"

            commitment_type = "Savings Plan"

        if commitment_id:

            if charge == "Usage":

                commitment_status = "Used"

        else:

            commitment_name = None
            commitment_category = None
            commitment_type = None

        fields["CommitmentDiscountId"].append(
            commitment_id
        )

        fields["CommitmentDiscountName"].append(
            commitment_name
        )

        fields["CommitmentDiscountCategory"].append(
            commitment_category
        )

        fields["CommitmentDiscountType"].append(
            commitment_type
        )

        fields["CommitmentDiscountStatus"].append(
            commitment_status
        )

    for column, values in fields.items():

        standardized_table = replace_column(
            standardized_table,
            column,
            values
        )

        logging.info(
            "Classification completed: %s | Nulls: %d",
            column,
            standardized_table[column].null_count
        )

    logging.info(
        "Pricing category distribution: %s",
        dict(Counter(fields["PricingCategory"]))
    )

    logging.info(
        "Azure charge classification completed"
    )

    return standardized_table

def classify_azure_services(
    source_table,
    standardized_table
):
    """Map Azure meter categories to FOCUS service categories."""

    logging.info("=" * 60)
    logging.info("AZURE SERVICE CLASSIFICATION")
    logging.info("=" * 60)

    service_mapping = load_json(
        CONFIG_DIR / "azure_service_mapping.json"
    )

    category_lookup = {}

    for category, services in service_mapping.items():

        for service in services:

            if service in category_lookup:
                raise ValueError(
                    f"Duplicate service mapping: {service}"
                )

            category_lookup[service] = category

    meter_categories = source_table[
        "MeterCategory"
    ].to_pylist()

    service_names = []
    service_categories = []
    unmapped_services = Counter()

    for meter in meter_categories:

        if meter not in category_lookup:

            unmapped_services[meter] += 1
            continue

        service_name = meter

        if meter == "Virtual Machines Licenses":
            service_name = "Virtual Machines"

        service_names.append(service_name)

        service_categories.append(
            category_lookup[meter]
        )

    if unmapped_services:

        raise ValueError(
            f"Unmapped Azure services: {dict(unmapped_services)}"
        )

    standardized_table = replace_column(
        standardized_table,
        "ServiceName",
        service_names
    )

    standardized_table = replace_column(
        standardized_table,
        "ServiceCategory",
        service_categories
    )

    logging.info(
        "Configured meter categories: %d",
        len(category_lookup)
    )

    logging.info(
        "Unique service names: %d",
        len(set(service_names))
    )

    logging.info(
        "Unmapped services: %d",
        sum(unmapped_services.values())
    )

    logging.info("SERVICE CATEGORY DISTRIBUTION")

    for category, count in Counter(
        service_categories
    ).most_common():

        logging.info(
            "%s | Records: %s",
            category,
            f"{count:,}"
        )

    logging.info(
        "Azure service classification completed"
    )

    return standardized_table

def transform_azure_temporal(
    source_table,
    standardized_table
):
    """Transform Azure daily dates into UTC timestamps."""

    logging.info("=" * 60)
    logging.info("AZURE TEMPORAL TRANSFORMATION")
    logging.info("=" * 60)

    billing_start_dates = source_table[
        "BillingPeriodStartDate"
    ].to_pylist()

    billing_end_dates = source_table[
        "BillingPeriodEndDate"
    ].to_pylist()

    usage_dates = source_table[
        "Date"
    ].to_pylist()

    def to_utc_timestamp(value):

        return datetime.combine(
            value,
            time.min,
            tzinfo=timezone.utc
        )

    billing_starts = []
    billing_ends = []
    charge_starts = []
    charge_ends = []

    for start, end, usage in zip(
        billing_start_dates,
        billing_end_dates,
        usage_dates,
        strict=True
    ):

        if start is None or end is None or usage is None:
            raise ValueError("Missing Azure date value")

        billing_start = to_utc_timestamp(start)

        billing_end = to_utc_timestamp(
            end + timedelta(days=1)
        )

        charge_start = to_utc_timestamp(usage)

        charge_end = to_utc_timestamp(
            usage + timedelta(days=1)
        )

        if not (
            billing_start <= charge_start
            < charge_end <= billing_end
        ):
            raise ValueError(
                f"Invalid Azure charge interval: {usage}"
            )

        billing_starts.append(billing_start)
        billing_ends.append(billing_end)
        charge_starts.append(charge_start)
        charge_ends.append(charge_end)

    temporal_mapping = {
        "BillingPeriodStart": billing_starts,
        "BillingPeriodEnd": billing_ends,
        "ChargePeriodStart": charge_starts,
        "ChargePeriodEnd": charge_ends
    }

    for column, values in temporal_mapping.items():

        standardized_table = replace_column(
            standardized_table,
            column,
            values
        )

        logging.info(
            "Temporal mapping completed: %s | Nulls: %d",
            column,
            standardized_table[column].null_count
        )

        logging.info("Minimum: %s", min(values))
        logging.info("Maximum: %s", max(values))

    logging.info("Temporal integrity validation passed")

    logging.info(
        "Azure temporal transformation completed"
    )

    return standardized_table

def transform_azure_metadata(
    source_table,
    standardized_table
):
    """Transform Azure resource metadata and tags."""

    logging.info("=" * 60)
    logging.info("AZURE METADATA TRANSFORMATION")
    logging.info("=" * 60)

    locations = source_table["ResourceLocation"].to_pylist()
    resource_ids = source_table["ResourceId"].to_pylist()
    raw_tags = source_table["Tags"].to_pylist()

    region_names = []
    resource_types = []
    normalized_tags = []

    departments = []
    environments = []
    workloads = []

    invalid_tags = 0

    for location in locations:

        value = location.strip() if location else ""

        if value.lower() in ("", "all regions", "global"):
            region_names.append(None)
        else:
            region_names.append(value)

    for resource_id in resource_ids:

        resource_type = None

        if resource_id:

            parts = resource_id.strip("/").split("/")

            provider_positions = [
                i for i, part in enumerate(parts)
                if part.lower() == "providers"
            ]

            if provider_positions:

                i = provider_positions[-1]
                tail = parts[i + 1:]

                if len(tail) >= 3 and len(tail) % 2 == 1:

                    resource_type = "/".join(
                        [tail[0]] + tail[1::2]
                    )

        resource_types.append(resource_type)

    for raw in raw_tags:

        tags = {}
        serialized = None

        if raw and raw.strip():

            try:

                try:
                    candidate = json.loads(raw)

                except json.JSONDecodeError:
                    candidate = json.loads(
                        "{" + raw + "}"
                    )

                if not isinstance(candidate, dict):
                    raise ValueError("Tags must be a JSON object")

                serialized = json.dumps(
                    candidate,
                    ensure_ascii=False,
                    allow_nan=False,
                    sort_keys=True
                )

                tags = candidate

            except (ValueError, TypeError):
                invalid_tags += 1

        normalized_tags.append(serialized)

        lookup = {
            key.strip().lower(): value
            for key, value in tags.items()
            if isinstance(value, str)
        }

        departments.append(
            lookup.get("department")
            or lookup.get("cost department")
        )

        environments.append(
            lookup.get("environment")
            or lookup.get("env")
        )

        workloads.append(
            lookup.get("workload")
        )

    source_record_ids = [
        f"EA-Cost-Actual.csv:{i + 1}"
        for i in range(source_table.num_rows)
    ]

    metadata_mapping = {
        "RegionName": region_names,
        "ResourceType": resource_types,
        "Tags": normalized_tags,
        "x_Department": departments,
        "x_Environment": environments,
        "x_Workload": workloads,
        "x_SourceRecordId": source_record_ids
    }

    for column, values in metadata_mapping.items():

        standardized_table = replace_column(
            standardized_table,
            column,
            values
        )

        logging.info(
            "Metadata completed: %s | Nulls: %d",
            column,
            standardized_table[column].null_count
        )

    logging.info(
        "Invalid tag records: %d",
        invalid_tags
    )

    logging.info(
        "Unique source record IDs: %d",
        len(set(source_record_ids))
    )

    logging.info(
        "Azure metadata transformation completed"
    )

    return standardized_table

def validate_azure_standardization(
    source_table,
    standardized_table,
    target_schema
):
    """Validate Azure standardized billing data."""

    logging.info("=" * 60)
    logging.info("AZURE STANDARDIZATION VALIDATION")
    logging.info("=" * 60)

    # 1. Structural integrity

    if source_table.num_rows != standardized_table.num_rows:
        raise ValueError("Azure record count mismatch")

    if not standardized_table.schema.equals(
        target_schema,
        check_metadata=False
    ):
        raise ValueError("Azure target schema mismatch")

    logging.info("Target schema validation passed")

    # 2. Essential field validation

    required_columns = [
        "Provider",
        "BillingAccountId",
        "BillingCurrency",
        "BilledCost",
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "ChargeCategory",
        "ChargeDescription",
        "ChargeFrequency",
        "ServiceName",
        "ServiceCategory",
        "x_SourceRecordId",
        "x_SourceReportedCost"
    ]

    for column in required_columns:

        if standardized_table[column].null_count > 0:

            raise ValueError(
                f"Missing values in essential column: {column}"
            )

    logging.info("Essential field validation passed")

    # 3. Source lineage validation

    source_ids = standardized_table[
        "x_SourceRecordId"
    ].to_pylist()

    if len(set(source_ids)) != len(source_ids):
        raise ValueError("Duplicate Azure source record IDs")

    logging.info("Source lineage validation passed")

    # 4. Financial reconciliation

    original_costs = source_table[
        "CostInBillingCurrency"
    ].to_pylist()

    billed_costs = standardized_table[
        "BilledCost"
    ].to_pylist()

    reported_costs = standardized_table[
        "x_SourceReportedCost"
    ].to_pylist()

    original_currencies = source_table[
        "BillingCurrencyCode"
    ].to_pylist()

    target_currencies = standardized_table[
        "BillingCurrency"
    ].to_pylist()

    if original_currencies != target_currencies:
        raise ValueError("Billing currency mismatch")

    if original_costs != billed_costs:
        raise ValueError("BilledCost reconciliation failed")

    if original_costs != reported_costs:
        raise ValueError("Source reported cost reconciliation failed")

    with localcontext() as context:

        context.prec = 100

        for currency in sorted(set(original_currencies)):

            total = sum(
                (
                    cost
                    for code, cost in zip(
                        target_currencies,
                        billed_costs
                    )
                    if code == currency
                ),
                Decimal("0")
            )

            logging.info(
                "Reconciled BilledCost (%s): %s",
                currency,
                total
            )

    logging.info("Financial reconciliation passed")

    # 5. Effective cost coverage validation

    effective_costs = standardized_table[
        "EffectiveCost"
    ].to_pylist()

    charge_types = source_table[
        "ChargeType"
    ].to_pylist()

    pricing_models = source_table[
        "PricingModel"
    ].to_pylist()

    unresolved_profiles = Counter()

    for cost, charge, model in zip(
        effective_costs,
        charge_types,
        pricing_models,
        strict=True
    ):

        expected_missing = (
            charge == "Usage"
            and model in ("Reservation", "SavingsPlan")
        )

        if (cost is None) != expected_missing:

            raise ValueError(
                f"Unexpected EffectiveCost coverage: "
                f"{charge} | {model}"
            )

        if cost is None:
            unresolved_profiles[(charge, model)] += 1

    unresolved = sum(unresolved_profiles.values())
    total_records = standardized_table.num_rows
    resolved = total_records - unresolved

    logging.info(
        "Resolved EffectiveCost records: %s",
        f"{resolved:,}"
    )

    logging.info(
        "Unresolved EffectiveCost records: %s",
        f"{unresolved:,}"
    )

    logging.info(
        "EffectiveCost record coverage: %.2f%%",
        resolved / total_records * 100
    )

    if unresolved:

        logging.warning(
            "EffectiveCost remains incomplete. "
            "Azure amortized billing data is required."
        )

    logging.info("EffectiveCost coverage validation passed")

    # 6. Identify completely unpopulated columns

    for column in standardized_table.column_names:

        if standardized_table[column].null_count == total_records:

            logging.warning(
                "Column completely unpopulated: %s",
                column
            )

    logging.info("=" * 60)
    logging.info("ESSENTIAL AZURE STANDARDIZATION CHECKS PASSED")
    logging.info("=" * 60)

def export_azure_standardized_parquet(
    standardized_table
):
    """Export and validate Azure standardized Parquet data."""

    logging.info("=" * 60)
    logging.info("AZURE STANDARDIZED PARQUET EXPORT")
    logging.info("=" * 60)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with TemporaryDirectory(
        dir=OUTPUT_FILE.parent
    ) as temp_dir:

        temp_file = Path(temp_dir) / OUTPUT_FILE.name

        # Write temporary Parquet file

        pq.write_table(
            standardized_table,
            temp_file,
            compression="snappy"
        )

        logging.info("Temporary Parquet file created")

        # Read exported file

        exported_table = pq.read_table(temp_file)

        # Validate record count

        if exported_table.num_rows != standardized_table.num_rows:

            raise ValueError("Parquet record count mismatch")

        # Validate column count

        if exported_table.num_columns != standardized_table.num_columns:

            raise ValueError("Parquet column count mismatch")

        # Validate schema

        if not exported_table.schema.equals(
            standardized_table.schema,
            check_metadata=False
        ):

            raise ValueError("Parquet schema mismatch")

        # Validate all data values

        if not exported_table.equals(
            standardized_table,
            check_metadata=False
        ):

            raise ValueError("Parquet data reconciliation failed")

        logging.info("Parquet round-trip validation passed")

        # Publish validated file

        temp_file.replace(OUTPUT_FILE)

    file_size = OUTPUT_FILE.stat().st_size / (1024 ** 2)

    logging.info(
        "Records exported: %s",
        f"{standardized_table.num_rows:,}"
    )

    logging.info(
        "Columns exported: %d",
        standardized_table.num_columns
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
    logging.info("AZURE STANDARDIZATION COMPLETED SUCCESSFULLY")
    logging.info("=" * 60)

def main():

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - AZURE STANDARDIZATION ENGINE")
    logging.info("=" * 60)

    schema_config = load_json(
        CONFIG_DIR / "focus_schema.json"
    )

    mapping = load_json(
        CONFIG_DIR / "azure_to_focus_mapping.json"
    )

    source_table = pq.read_table(INPUT_FILE)

    logging.info(
        "Source records: %s",
        f"{source_table.num_rows:,}"
    )

    logging.info(
        "Source columns: %d",
        source_table.num_columns
    )

    target_schema = build_target_schema(
        schema_config
    )

    standardized_table = apply_initial_mappings(
        source_table,
        target_schema,
        mapping
    )

    logging.info(
        "Target records: %s",
        f"{standardized_table.num_rows:,}"
    )

    logging.info(
        "Target columns: %d",
        standardized_table.num_columns
    )

    logging.info(
        "Direct mappings applied: %d",
        len(mapping["direct_mappings"])
    )

    logging.info(
        "Constant mappings applied: %d",
        len(mapping["constant_mappings"])
    )

    with localcontext() as context:

        context.prec = 100

        total_cost = sum(
            standardized_table[
                "x_SourceReportedCost"
            ].to_pylist(),
            Decimal("0")
        )

    logging.info(
        "Preserved Azure source billing cost: %s",
        total_cost
    )

    logging.info(
        "Initial Azure mappings completed successfully"
    )
    standardized_table = calculate_azure_billed_costs(
        standardized_table
    )
    standardized_table = calculate_azure_effective_costs(
        source_table,
        standardized_table
    )
    standardized_table = transform_azure_pricing(
        source_table,
        standardized_table
    )
    logging.info("=" * 60)
    logging.info("AZURE SERVICE PROFILE")
    logging.info("=" * 60)

    for column in [
        "ConsumedService",
        "ServiceFamily",
        "Frequency"
    ]:

        counts = Counter(
            source_table[column].to_pylist()
        )

        logging.info(
            "%s: %s",
            column,
            dict(counts.most_common())
        )
    standardized_table = classify_azure_charges(
        source_table,
        standardized_table
        )
    standardized_table = classify_azure_services(
        source_table,
        standardized_table
        )
    standardized_table = transform_azure_temporal(
    source_table,
    standardized_table
    )
    standardized_table = transform_azure_metadata(
    source_table,
    standardized_table
    )
    validate_azure_standardization(
    source_table,
    standardized_table,
    target_schema
)
    export_azure_standardized_parquet(
    standardized_table
)

if __name__ == "__main__":
    main()
