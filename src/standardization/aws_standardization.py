
import json
import logging
from collections import Counter

from pathlib import Path
from decimal import Decimal, localcontext

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

import re


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_DIR = PROJECT_ROOT / "config"

INPUT_FILE = (
    PROJECT_ROOT / "data" / "processed"
    / "staging" / "aws"
    / "aws_billing_staging.parquet"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed"
    / "standardized" / "aws"
)

OUTPUT_FILE = (
    OUTPUT_DIR / "aws_billing_standardized.parquet"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)


def load_json(file_path):

    with file_path.open(encoding="utf-8") as file:
        return json.load(file)


def build_target_schema(config):

    decimal_type = pa.decimal128(
        config["decimal_type"]["precision"],
        config["decimal_type"]["scale"]
    )

    timestamp_type = pa.timestamp(
        config["timestamp_type"]["unit"],
        tz=config["timestamp_type"]["timezone"]
    )

    type_groups = [
        (config["decimal_columns"], decimal_type),
        (config["timestamp_columns"], timestamp_type),
        (config["string_columns"], pa.string()),
        (config["json_columns"], pa.string()),
        (config["extension_columns"]["decimal"], decimal_type),
        (config["extension_columns"]["date"], pa.date32()),
        (config["extension_columns"]["string"], pa.string())
    ]

    fields = []

    for columns, dtype in type_groups:

        for column in columns:

            fields.append(
                pa.field(column, dtype)
            )

    return pa.schema(fields)


def apply_initial_mappings(
    source_table,
    target_schema,
    mapping
):

    row_count = source_table.num_rows

    direct_mappings = mapping["direct_mappings"]
    constant_mappings = mapping["constant_mappings"]

    arrays = []

    for field in target_schema:

        column = field.name

        if column in direct_mappings:

            source_column = direct_mappings[column]

            values = pc.cast(
                source_table[source_column],
                target_type=field.type,
                safe=True
            )

        elif column in constant_mappings:

            values = pa.array(
                [constant_mappings[column]] * row_count,
                type=field.type
            )

        else:

            # Temporary typed null column
            values = pa.nulls(
                row_count,
                type=field.type
            )

        arrays.append(values)

    return pa.Table.from_arrays(
        arrays,
        schema=target_schema
    )

def replace_column(table, column_name, values):

    column_index = table.schema.get_field_index(
        column_name
    )

    if column_index == -1:
        raise ValueError(
            f"Target column not found: {column_name}"
        )

    field = table.schema.field(column_index)

    if isinstance(values, (pa.Array, pa.ChunkedArray)):

        array = pc.cast(
            values,
            target_type=field.type,
            safe=True
        )

    else:

        array = pa.array(
            values,
            type=field.type
        )

    return table.set_column(
        column_index,
        field,
        array
    )


def calculate_aws_costs(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AWS FINANCIAL COST TRANSFORMATION")
    logging.info("=" * 60)

    billed_costs = standardized_table[
        "x_SourceReportedCost"
    ].to_pylist()

    charge_types = source_table[
        "line_item_line_item_type"
    ].to_pylist()

    reservation_costs = source_table[
        "reservation_effective_cost"
    ].to_pylist()

    unused_upfront = source_table[
        "reservation_unused_amortized_upfront_fee_for_billing_period"
    ].to_pylist()

    unused_recurring = source_table[
        "reservation_unused_recurring_fee"
    ].to_pylist()

    effective_costs = []

    with localcontext() as context:

        context.prec = 100

        for index, charge_type in enumerate(charge_types):

            billed_cost = billed_costs[index]

            if billed_cost is None:
                raise ValueError(
                    f"Missing billed cost at row {index}"
                )

            if charge_type == "Usage":

                effective_cost = billed_cost

            elif charge_type == "DiscountedUsage":

                effective_cost = reservation_costs[index]

            elif charge_type == "RIFee":

                if (
                    unused_upfront[index] is None
                    or unused_recurring[index] is None
                ):
                    raise ValueError(
                        f"Missing reservation fee at row {index}"
                    )

                effective_cost = (
                    unused_upfront[index]
                    + unused_recurring[index]
                )

            else:

                raise ValueError(
                    f"Unsupported AWS charge type: "
                    f"{charge_type}"
                )

            if effective_cost is None:

                raise ValueError(
                    f"Missing effective cost at row {index}"
                )

            effective_costs.append(effective_cost)

    standardized_table = replace_column(
        standardized_table,
        "BilledCost",
        billed_costs
    )

    standardized_table = replace_column(
        standardized_table,
        "EffectiveCost",
        effective_costs
    )

    logging.info("BilledCost populated successfully")
    logging.info("EffectiveCost populated successfully")

    return standardized_table


def log_financial_summary(table):

    currencies = table["BillingCurrency"].to_pylist()
    billed_costs = table["BilledCost"].to_pylist()
    effective_costs = table["EffectiveCost"].to_pylist()

    totals = {}

    with localcontext() as context:

        context.prec = 100

        for currency, billed, effective in zip(
            currencies,
            billed_costs,
            effective_costs
        ):

            if currency not in totals:

                totals[currency] = [
                    Decimal("0"),
                    Decimal("0")
                ]

            totals[currency][0] += billed
            totals[currency][1] += effective

    logging.info("=" * 60)
    logging.info("AWS FINANCIAL SUMMARY")
    logging.info("=" * 60)

    for currency, values in totals.items():

        logging.info(
            "Total BilledCost (%s): %s",
            currency,
            values[0]
        )

        logging.info(
            "Total EffectiveCost (%s): %s",
            currency,
            values[1]
        )


def transform_aws_pricing(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AWS PRICING TRANSFORMATION")
    logging.info("=" * 60)

    charge_types = source_table[
        "line_item_line_item_type"
    ].to_pylist()

    quantities = source_table[
        "line_item_usage_amount"
    ].to_pylist()

    units = source_table[
        "pricing_unit"
    ].to_pylist()

    public_costs = source_table[
        "pricing_public_on_demand_cost"
    ].to_pylist()

    public_rates = source_table[
        "pricing_public_on_demand_rate"
    ].to_pylist()

    metrics = {
        "ListCost": [],
        "ListUnitPrice": [],
        "PricingQuantity": [],
        "PricingUnit": [],
        "ConsumedQuantity": [],
        "ConsumedUnit": []
    }

    price_mismatches = 0

    with localcontext() as context:

        context.prec = 100

        for charge, quantity, unit, cost, rate in zip(
            charge_types,
            quantities,
            units,
            public_costs,
            public_rates
        ):

            is_usage = charge in [
                "Usage",
                "DiscountedUsage"
            ]

            if is_usage and unit and unit.strip():

                metrics["PricingQuantity"].append(quantity)
                metrics["PricingUnit"].append(unit)

                metrics["ConsumedQuantity"].append(quantity)
                metrics["ConsumedUnit"].append(unit)

                metrics["ListCost"].append(
                    cost if rate is not None else None
                )

                metrics["ListUnitPrice"].append(rate)

                # Audit pricing consistency
                if (
                    rate is not None
                    and quantity is not None
                    and cost is not None
                ):

                    if quantity * rate != cost:
                        price_mismatches += 1

            else:

                for column in metrics:
                    metrics[column].append(None)

    for column, values in metrics.items():

        standardized_table = replace_column(
            standardized_table,
            column,
            values
        )

        logging.info(
            "Pricing mapping completed: %s | Nulls: %d",
            column,
            standardized_table[column].null_count
        )

    logging.info(
        "List price reconciliation differences: %d",
        price_mismatches
    )

    logging.info("AWS pricing transformation completed")

    return standardized_table


def classify_aws_charges(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AWS CHARGE CLASSIFICATION")
    logging.info("=" * 60)

    charge_types = source_table[
        "line_item_line_item_type"
    ].to_pylist()

    reservation_ids = source_table[
        "reservation_reservation_a_r_n"
    ].to_pylist()

    categories = {
        "Usage": "Usage",
        "DiscountedUsage": "Usage",
        "RIFee": "Purchase"
    }

    fields = {
        "ChargeCategory": [],
        "ChargeClass": [],
        "CommitmentDiscountId": [],
        "CommitmentDiscountCategory": [],
        "CommitmentDiscountType": [],
        "CommitmentDiscountStatus": []
    }

    for charge_type, reservation_id in zip(
        charge_types,
        reservation_ids
    ):

        if charge_type not in categories:

            raise ValueError(
                f"Unsupported charge type: {charge_type}"
            )

        fields["ChargeCategory"].append(
            categories[charge_type]
        )

        # No correction charge identified
        fields["ChargeClass"].append(None)

        is_reservation = charge_type in [
            "DiscountedUsage",
            "RIFee"
        ]

        if (
            is_reservation
            and reservation_id
            and reservation_id.strip()
        ):

            fields["CommitmentDiscountId"].append(
                reservation_id
            )

            fields["CommitmentDiscountCategory"].append(
                "Usage"
            )

            fields["CommitmentDiscountType"].append(
                "Reserved Instance"
            )

            fields["CommitmentDiscountStatus"].append(
                "Used"
                if charge_type == "DiscountedUsage"
                else None
            )

        else:

            fields["CommitmentDiscountId"].append(None)
            fields["CommitmentDiscountCategory"].append(None)
            fields["CommitmentDiscountType"].append(None)
            fields["CommitmentDiscountStatus"].append(None)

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

    logging.info("AWS charge classification completed")

    return standardized_table


def classify_aws_services(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AWS SERVICE CLASSIFICATION")
    logging.info("=" * 60)

    service_mapping = load_json(
        CONFIG_DIR / "aws_service_mapping.json"
    )

    product_codes = source_table[
        "line_item_product_code"
    ].to_pylist()

    pricing_terms = source_table[
        "pricing_term"
    ].to_pylist()

    charge_types = source_table[
        "line_item_line_item_type"
    ].to_pylist()

    usage_types = source_table[
        "line_item_usage_type"
    ].to_pylist()

    commitment_ids = standardized_table[
        "CommitmentDiscountId"
    ].to_pylist()

    fields = {
        "ServiceName": [],
        "ServiceCategory": [],
        "PricingCategory": [],
        "ChargeFrequency": []
    }

    for code, term, charge, usage_type, commitment_id in zip(
        product_codes,
        pricing_terms,
        charge_types,
        usage_types,
        commitment_ids
    ):

        # Service classification

        if code not in service_mapping:

            raise ValueError(
                f"Unmapped AWS service: {code}"
            )

        service_name, service_category = (
            service_mapping[code]
        )

        fields["ServiceName"].append(service_name)

        fields["ServiceCategory"].append(
            service_category
        )

        # Pricing classification

        if commitment_id:

            pricing_category = "Committed"

        elif "spotusage" in (usage_type or "").lower():

            pricing_category = "Dynamic"

        elif term == "OnDemand":

            pricing_category = "Standard"

        else:

            pricing_category = None

        fields["PricingCategory"].append(
            pricing_category
        )

        # Charge frequency

        if charge == "RIFee":

            frequency = "Recurring"

        else:

            frequency = "Usage-Based"

        fields["ChargeFrequency"].append(frequency)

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

    logging.info("\nSERVICE CATEGORY DISTRIBUTION")

    for category, count in Counter(
        fields["ServiceCategory"]
    ).most_common():

        logging.info(
            "%s | Records: %s",
            category,
            f"{count:,}"
        )

    logging.info(
        "Pricing category distribution: %s",
        dict(Counter(fields["PricingCategory"]))
    )

    logging.info("AWS service classification completed")

    return standardized_table


def transform_aws_metadata(
    source_table,
    standardized_table
):

    logging.info("=" * 60)
    logging.info("AWS METADATA TRANSFORMATION")
    logging.info("=" * 60)

    source_columns = [
        "identity_line_item_id",
        "identity_time_interval",
        "line_item_usage_start_date",
        "line_item_usage_end_date",
        "product_region",
        "line_item_availability_zone",
        "line_item_resource_id",
        "line_item_product_code",
        "bill_billing_entity",
        "resource_tags_user_cost_center",
        "resource_tags_user_department",
        "resource_tags_user_environment",
        "resource_tags_user_workload"
    ]

    rows = source_table.select(
        source_columns
    ).to_pylist()

    fields = {
        "RegionId": [],
        "RegionName": [],
        "ResourceType": [],
        "Publisher": [],
        "Tags": [],
        "x_SourceRecordId": [],
        "x_SourceGranularity": [],
        "x_UsageDate": []
    }

    region_pattern = r"[a-z]{2}(?:-[a-z]+)+-\d+"

    for row in rows:

        # Region classification

        region = (
            row["product_region"] or ""
        ).strip()

        zone = (
            row["line_item_availability_zone"] or ""
        ).strip()

        region_id = None
        region_name = None

        if re.fullmatch(region_pattern, region):

            region_id = region

        elif region and region.lower() != "global":

            region_name = region

        if region_id is None:

            zone_match = re.fullmatch(
                f"({region_pattern})[a-z]",
                zone
            )

            if zone_match:

                region_id = zone_match.group(1)

        fields["RegionId"].append(region_id)
        fields["RegionName"].append(region_name)


        # Resource type classification

        resource_id = (
            row["line_item_resource_id"] or ""
        )

        resource_type = None

        if row["line_item_product_code"] == "AmazonEC2":

            if resource_id.startswith("i-"):

                resource_type = "EC2 Instance"

            elif resource_id.startswith("vol-"):

                resource_type = "EBS Volume"

            elif resource_id.startswith("snap-"):

                resource_type = "EBS Snapshot"

        fields["ResourceType"].append(resource_type)


        # Publisher

        publisher = (
            "AWS"
            if row["bill_billing_entity"] == "AWS"
            else None
        )

        fields["Publisher"].append(publisher)


        # Business tags

        tags = {
            "CostCenter": row["resource_tags_user_cost_center"],
            "Department": row["resource_tags_user_department"],
            "Environment": row["resource_tags_user_environment"],
            "Workload": row["resource_tags_user_workload"]
        }

        tags = {
            key: value
            for key, value in tags.items()
            if value and value.strip()
        }

        fields["Tags"].append(
            json.dumps(tags) if tags else None
        )


        # Source lineage

        source_record_id = json.dumps(
            [
                row["identity_line_item_id"],
                row["identity_time_interval"]
            ],
            separators=(",", ":")
        )

        fields["x_SourceRecordId"].append(
            source_record_id
        )


        # Usage date and source granularity

        start = row["line_item_usage_start_date"]
        end = row["line_item_usage_end_date"]

        fields["x_UsageDate"].append(
            start.date() if start else None
        )

        granularity = None

        if start is not None and end is not None:

            duration = (end - start).total_seconds()

            if duration == 3600:

                granularity = "Hourly"

            elif duration == 86400:

                granularity = "Daily"

            elif duration > 86400:

                granularity = "Multi-day"

            else:

                granularity = "Other"

        fields["x_SourceGranularity"].append(
            granularity
        )

    for column, values in fields.items():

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

    logging.info("AWS metadata transformation completed")

    return standardized_table

def get_financial_totals(table):

    totals = {}

    columns = [
        "BillingCurrency",
        "BilledCost",
        "EffectiveCost",
        "x_SourceReportedCost"
    ]

    with localcontext() as context:

        context.prec = 100

        for row in table.select(columns).to_pylist():

            currency = row["BillingCurrency"]

            if currency not in totals:

                totals[currency] = [
                    Decimal("0"),
                    Decimal("0"),
                    Decimal("0")
                ]

            totals[currency][0] += row["BilledCost"]
            totals[currency][1] += row["EffectiveCost"]
            totals[currency][2] += row["x_SourceReportedCost"]

    return totals


def separate_reservation_fees(table):

    logging.info("=" * 60)
    logging.info("AWS RESERVATION FEE SEPARATION")
    logging.info("=" * 60)

    original_totals = get_financial_totals(table)

    fee_mask = pc.equal(
        table["x_SourceChargeType"],
        "RIFee"
    )

    fee_table = table.filter(fee_mask)

    other_records = table.filter(
        pc.invert(fee_mask)
    )

    transformed_records = []

    unused_record_count = 0

    for row in fee_table.to_pylist():

        reservation_id = row["CommitmentDiscountId"]

        if not reservation_id:

            raise ValueError(
                "Missing reservation identifier"
            )

        unused_cost = row["EffectiveCost"]

        # Purchase record

        purchase = row.copy()

        purchase["ChargeCategory"] = "Purchase"

        purchase["EffectiveCost"] = Decimal("0")

        purchase["CommitmentDiscountStatus"] = None

        purchase["ResourceId"] = reservation_id

        purchase["ResourceType"] = None

        transformed_records.append(purchase)


        # Separate unused commitment record

        if unused_cost != Decimal("0"):

            unused = row.copy()

            unused["ChargeCategory"] = "Usage"

            unused["CommitmentDiscountStatus"] = "Unused"

            unused["BilledCost"] = Decimal("0")

            unused["EffectiveCost"] = unused_cost

            unused["x_SourceReportedCost"] = Decimal("0")

            unused["ResourceId"] = reservation_id

            unused["ResourceType"] = None

            unused["ChargeDescription"] = (
                "Unused reservation commitment"
            )

            source_id = json.loads(
                row["x_SourceRecordId"]
            )

            source_id.append("unused")

            unused["x_SourceRecordId"] = json.dumps(
                source_id,
                separators=(",", ":")
            )

            transformed_records.append(unused)

            unused_record_count += 1

    separated_table = pa.Table.from_pylist(
        transformed_records,
        schema=table.schema
    )

    result = pa.concat_tables([
        other_records,
        separated_table
    ])

    final_totals = get_financial_totals(result)

    if original_totals != final_totals:

        raise ValueError(
            "Reservation cost reconciliation failed"
        )

    logging.info(
        "Original reservation fee records: %d",
        fee_table.num_rows
    )

    logging.info(
        "Additional unused commitment records: %d",
        unused_record_count
    )

    logging.info(
        "Original record count: %s",
        f"{table.num_rows:,}"
    )

    logging.info(
        "Final record count: %s",
        f"{result.num_rows:,}"
    )

    logging.info("BilledCost reconciliation passed")
    logging.info("EffectiveCost reconciliation passed")
    logging.info("Source reported cost reconciliation passed")

    logging.info(
        "Reservation fee separation completed successfully"
    )

    return result

def validate_aws_standardization(
    source_table,
    table,
    target_schema
):

    logging.info("=" * 60)
    logging.info("AWS STANDARDIZATION VALIDATION")
    logging.info("=" * 60)

    # Check 1: Schema validation

    if not table.schema.equals(target_schema):

        raise ValueError(
            "Target schema validation failed"
        )

    logging.info("Target schema validation passed")


    # Check 2: Essential analytical columns

    required_columns = [
        "Provider",
        "BillingAccountId",
        "BillingCurrency",
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "ChargeCategory",
        "BilledCost",
        "EffectiveCost",
        "ServiceName",
        "ServiceCategory",
        "x_SourceRecordId",
        "x_SourceReportedCost",
        "x_UsageDate"
    ]

    for column in required_columns:

        if table[column].null_count > 0:

            raise ValueError(
                f"Required column contains nulls: {column}"
            )

    logging.info("Essential field validation passed")


    # Check 3: Source lineage validation

    source_ids = {
        (item_id, interval)
        for item_id, interval in zip(
            source_table["identity_line_item_id"].to_pylist(),
            source_table["identity_time_interval"].to_pylist()
        )
    }

    original_ids = set()
    standardized_ids = set()

    for value in table["x_SourceRecordId"].to_pylist():

        record_id = tuple(json.loads(value))

        if record_id in standardized_ids:

            raise ValueError(
                "Duplicate standardized record ID"
            )

        standardized_ids.add(record_id)

        if record_id[:2] not in source_ids:

            raise ValueError(
                "Unrecognized source record ID"
            )

        if len(record_id) == 2:

            original_ids.add(record_id)

        elif len(record_id) != 3 or record_id[2] != "unused":

            raise ValueError(
                "Unexpected generated record ID"
            )

    if original_ids != source_ids:

        raise ValueError(
            "Original source records missing"
        )

    logging.info("Source lineage validation passed")


    # Check 4: Financial reconciliation by currency

    original_costs = {}

    with localcontext() as context:

        context.prec = 100

        for currency, cost in zip(
            source_table["line_item_currency_code"].to_pylist(),
            source_table["line_item_unblended_cost"].to_pylist()
        ):

            original_costs[currency] = (
                original_costs.get(
                    currency, Decimal("0")
                ) + cost
            )

    final_totals = get_financial_totals(table)

    if set(original_costs) != set(final_totals):

        raise ValueError(
            "Billing currency reconciliation failed"
        )

    for currency, cost in original_costs.items():

        if final_totals[currency][0] != cost:

            raise ValueError(
                f"BilledCost reconciliation failed: {currency}"
            )

        if final_totals[currency][2] != cost:

            raise ValueError(
                f"Source cost reconciliation failed: {currency}"
            )

    logging.info("Financial reconciliation passed")


    # Report remaining data gaps

    for column in table.column_names:

        if table[column].null_count == table.num_rows:

            logging.warning(
                "Column completely unpopulated: %s",
                column
            )

    logging.info(
        "ESSENTIAL AWS STANDARDIZATION CHECKS PASSED"
    )


def export_standardized_aws(table):

    logging.info("=" * 60)
    logging.info("AWS STANDARDIZED PARQUET EXPORT")
    logging.info("=" * 60)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_file = OUTPUT_FILE.with_suffix(
        ".parquet.tmp"
    )

    try:

        pq.write_table(
            table,
            temporary_file,
            compression="snappy"
        )

        restored_table = pq.read_table(
            temporary_file
        )

        if not table.schema.equals(
            restored_table.schema
        ):

            raise ValueError(
                "Parquet schema mismatch"
            )

        if not table.equals(restored_table):

            raise ValueError(
                "Parquet round-trip validation failed"
            )

        temporary_file.replace(OUTPUT_FILE)

        logging.info(
            "Records exported: %s",
            f"{table.num_rows:,}"
        )

        logging.info(
            "Columns exported: %d",
            table.num_columns
        )

        logging.info(
            "Parquet file size: %.2f MiB",
            OUTPUT_FILE.stat().st_size / (1024 ** 2)
        )

        logging.info(
            "Output file: %s",
            OUTPUT_FILE
        )

        logging.info(
            "Parquet round-trip validation passed"
        )

    finally:

        temporary_file.unlink(missing_ok=True)

    logging.info(
        "AWS STANDARDIZATION COMPLETED SUCCESSFULLY"
    )

def main():

    logging.info("=" * 60)
    logging.info("FINOPSFLOW - AWS STANDARDIZATION ENGINE")
    logging.info("=" * 60)

    schema_config = load_json(
        CONFIG_DIR / "focus_schema.json"
    )

    mapping = load_json(
        CONFIG_DIR / "aws_to_focus_mapping.json"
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
        "Preserved source billing cost: %s",
        total_cost
    )

    logging.info(
        "Initial AWS mappings completed successfully"
    )
    standardized_table = calculate_aws_costs(
        source_table,
        standardized_table
    )

    log_financial_summary(
        standardized_table
    )

    logging.info(
        "AWS financial transformation completed successfully"
    )
    standardized_table = transform_aws_pricing(
        source_table,
        standardized_table
    )
    standardized_table = classify_aws_charges(
        source_table,
        standardized_table
    )
    logging.info("=" * 60)
    logging.info("AWS SERVICE PROFILE")
    logging.info("=" * 60)

    service_counts = Counter(
        source_table["line_item_product_code"].to_pylist()
    )

    for service, count in service_counts.most_common():

        logging.info(
            "%s | Records: %s",
            service,
            f"{count:,}"
        )

    logging.info(
        "Pricing terms: %s",
        dict(Counter(
            source_table["pricing_term"].to_pylist()
        ))
    )

    logging.info(
        "Purchase options: %s",
        dict(Counter(
            source_table["pricing_purchase_option"].to_pylist()
        ))
    )
    standardized_table = classify_aws_services(
        source_table,
        standardized_table
    )
    standardized_table = transform_aws_metadata(
        source_table,
        standardized_table
    )

    logging.info(
        "Billing entities: %s",
        dict(Counter(
            source_table["bill_billing_entity"].to_pylist()
        ))
    )

    logging.info(
        "Legal entities: %s",
        dict(Counter(
            source_table["line_item_legal_entity"].to_pylist()
        ))
    )
    invoice_issuers = source_table[
        "line_item_legal_entity"
    ]

    standardized_table = replace_column(
        standardized_table,
        "InvoiceIssuer",
        invoice_issuers
    )
    standardized_table = separate_reservation_fees(
        standardized_table
    )

    log_financial_summary(
        standardized_table
    )
    validate_aws_standardization(
        source_table,
        standardized_table,
        target_schema
    )

    export_standardized_aws(
        standardized_table
    )

if __name__ == "__main__":
    main()
