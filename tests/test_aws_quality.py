import pandas as pd
import pytest
from decimal import Decimal
import pyarrow as pa
from src.validation.aws_quality import validate_required_non_null
from src.validation.aws_quality import validate_data_types
from src.validation.aws_quality import validate_primary_key_uniqueness
from src.validation.aws_quality import calculate_financial_totals
import logging
from src.validation.aws_quality import validate_financial_reconciliation

from src.validation.aws_quality import validate_temporal_consistency
from src.validation.aws_quality import validate_domain_values

from src.validation.aws_quality import (
    DataQualityError,
    validate_structural_integrity,
    validate_financial_integrity,
)

EXPECTED_COLUMNS = [
    "ResourceId",
    "ServiceName",
    "BilledCost"
]


@pytest.fixture
def valid_df():
    """Create a reusable valid billing dataset."""

    return pd.DataFrame({
        "ResourceId": ["R001", "R002"],
        "ServiceName": ["EC2", "S3"],
        "BilledCost": [10, 20]
    })


# Test 1: Valid dataset
def test_valid_dataset(valid_df):

    validate_structural_integrity(
        valid_df,
        expected_row_count=2,
        expected_columns=EXPECTED_COLUMNS
    )


# Test 2: Empty dataset
def test_empty_dataset():

    df = pd.DataFrame(
        columns=EXPECTED_COLUMNS
    )

    with pytest.raises(
        DataQualityError,
        match="Dataset is empty"
    ):

        validate_structural_integrity(
            df,
            expected_row_count=0,
            expected_columns=EXPECTED_COLUMNS
        )


# Test 3: Row count mismatch
def test_row_count_mismatch(valid_df):

    with pytest.raises(
        DataQualityError,
        match="Row count mismatch"
    ):

        validate_structural_integrity(
            valid_df,
            expected_row_count=3,
            expected_columns=EXPECTED_COLUMNS
        )


# Test 4: Missing column
def test_missing_column(valid_df):

    df = valid_df.drop(
        columns=["BilledCost"]
    )

    with pytest.raises(
        DataQualityError,
        match="Missing columns"
    ):

        validate_structural_integrity(
            df,
            expected_row_count=2,
            expected_columns=EXPECTED_COLUMNS
        )


# Test 5: Unexpected column
def test_unexpected_column(valid_df):

    df = valid_df.assign(
        Region="us-east-1"
    )

    with pytest.raises(
        DataQualityError,
        match="Unexpected columns"
    ):

        validate_structural_integrity(
            df,
            expected_row_count=2,
            expected_columns=EXPECTED_COLUMNS
        )


# Test 6: Duplicate column
def test_duplicate_column(valid_df):

    df = pd.concat(
        [valid_df, valid_df[["BilledCost"]]],
        axis=1
    )

    with pytest.raises(
        DataQualityError,
        match="Duplicate columns"
    ):

        validate_structural_integrity(
            df,
            expected_row_count=2,
            expected_columns=EXPECTED_COLUMNS
        )


# Test 7: Different column order
def test_column_order_warning(valid_df, caplog):

    df = valid_df[
        [
            "BilledCost",
            "ServiceName",
            "ResourceId"
        ]
    ]

    validate_structural_integrity(
        df,
        expected_row_count=2,
        expected_columns=EXPECTED_COLUMNS
    )

    assert (
        "Column order differs from configuration"
        in caplog.text
    )


@pytest.fixture
def typed_df():
    """Create correctly typed AWS billing records."""

    return pd.DataFrame({

        "BilledCost": pd.Series(
            [
                Decimal("10.25"),
                Decimal("20.75")
            ],
            dtype=pd.ArrowDtype(
                pa.decimal128(28, 12)
            )
        ),

        "UsageStart": pd.Series(
            pd.to_datetime(
                [
                    "2018-12-01 00:00:00",
                    "2018-12-01 01:00:00"
                ],
                utc=True
            ),
            dtype=pd.ArrowDtype(
                pa.timestamp("us", tz="UTC")
            )
        ),

        "ResourceId": pd.Series(
            ["R001", "R002"],
            dtype=pd.ArrowDtype(pa.string())
        )
    })


def run_type_validation(df):
    """Execute validation using the test schema."""

    validate_data_types(
        df=df,
        decimal_columns=["BilledCost"],
        timestamp_columns=["UsageStart"],
        string_columns=["ResourceId"],
        precision=28,
        scale=12
    )


def test_valid_data_types(typed_df):

    run_type_validation(typed_df)


@pytest.mark.parametrize(
    "column, invalid_dtype",
    [
        pytest.param(
            "BilledCost",
            "float64",
            id="float-instead-of-decimal"
        ),

        pytest.param(
            "BilledCost",
            pd.ArrowDtype(
                pa.decimal128(18, 12)
            ),
            id="incorrect-decimal-precision"
        ),

        pytest.param(
            "BilledCost",
            pd.ArrowDtype(
                pa.decimal128(28, 2)
            ),
            id="incorrect-decimal-scale"
        ),

        pytest.param(
            "UsageStart",
            pd.ArrowDtype(
                pa.timestamp("us")
            ),
            id="missing-timezone"
        ),

        pytest.param(
            "UsageStart",
            pd.ArrowDtype(
                pa.timestamp("ms", tz="UTC")
            ),
            id="incorrect-timestamp-resolution"
        ),

        pytest.param(
            "ResourceId",
            pd.StringDtype(storage="python"),
            id="python-backed-string"
        )
    ]
)
def test_invalid_data_types(
    typed_df,
    column,
    invalid_dtype
):

    typed_df[column] = (
        typed_df[column].astype(invalid_dtype)
    )

    with pytest.raises(
        DataQualityError,
        match=f"Data type mismatch: {column}"
    ):

        run_type_validation(typed_df)


def test_missing_type_column(typed_df):

    df = typed_df.drop(
        columns=["BilledCost"]
    )

    with pytest.raises(
        DataQualityError,
        match="Column not found: BilledCost"
    ):

        run_type_validation(df)


def run_completeness_validation(df):
    """Validate required fields using the test schema."""

    validate_required_non_null(
        df=df,
        required_columns=[
            "ResourceId",
            "BilledCost",
            "UsageStart"
        ]
    )


def test_complete_required_fields(typed_df):

    run_completeness_validation(typed_df)


@pytest.mark.parametrize(
    "column, missing_value",
    [
        pytest.param(
            "ResourceId",
            pd.NA,
            id="null-string"
        ),

        pytest.param(
            "ResourceId",
            "",
            id="empty-string"
        ),

        pytest.param(
            "ResourceId",
            "   ",
            id="whitespace-string"
        ),

        pytest.param(
            "BilledCost",
            pd.NA,
            id="null-decimal"
        ),

        pytest.param(
            "UsageStart",
            pd.NaT,
            id="null-timestamp"
        )
    ]
)
def test_missing_required_values(
    typed_df,
    column,
    missing_value
):

    typed_df.loc[0, column] = missing_value

    with pytest.raises(
        DataQualityError,
        match=(
            "Required column contains "
            f"missing values: {column}"
        )
    ):

        run_completeness_validation(typed_df)


def test_zero_financial_cost(typed_df):

    typed_df.loc[0, "BilledCost"] = Decimal("0")

    run_completeness_validation(typed_df)


def test_optional_missing_values(typed_df):

    typed_df["CostCenter"] = pd.Series(
        [pd.NA, pd.NA],
        dtype=pd.StringDtype(
            storage="pyarrow"
        )
    )

    run_completeness_validation(typed_df)


def test_missing_required_column(typed_df):

    df = typed_df.drop(
        columns=["ResourceId"]
    )

    with pytest.raises(
        DataQualityError,
        match="Required column not found: ResourceId"
    ):

        run_completeness_validation(df)


# ==========================================
# PRIMARY KEY UNIQUENESS TESTS
# ==========================================

PRIMARY_KEY = [
    "identity_line_item_id",
    "identity_time_interval"
]


@pytest.fixture
def key_df():
    """Create a dataset with unique composite keys."""

    return pd.DataFrame({

        "identity_line_item_id": pd.Series(
            ["ID001", "ID002", "ID003"],
            dtype=pd.StringDtype(storage="pyarrow")
        ),

        "identity_time_interval": pd.Series(
            ["Interval-A", "Interval-B", "Interval-C"],
            dtype=pd.StringDtype(storage="pyarrow")
        ),

        "line_item_unblended_cost": pd.Series(
            [
                Decimal("10.25"),
                Decimal("20.75"),
                Decimal("30.00")
            ],
            dtype=pd.ArrowDtype(
                pa.decimal128(28, 12)
            )
        )
    })


def run_key_validation(df):
    """Execute validation using the test primary key."""

    validate_primary_key_uniqueness(
        df=df,
        primary_key=PRIMARY_KEY
    )


# Test 1: Unique composite keys
def test_unique_composite_keys(key_df):

    run_key_validation(key_df)


# Test 2: Repeated individual key component
def test_repeated_key_component(key_df):

    key_df.loc[1, "identity_line_item_id"] = "ID001"

    run_key_validation(key_df)


# Test 3: Duplicate composite keys
def test_duplicate_composite_keys(key_df):

    df = pd.concat(
        [key_df, key_df.iloc[[0]]],
        ignore_index=True
    )

    with pytest.raises(
        DataQualityError,
        match="Duplicate primary keys detected"
    ):

        run_key_validation(df)


# Test 4: Duplicate key with different costs
def test_duplicate_key_different_cost(key_df):

    key_df.loc[1, PRIMARY_KEY] = [
        "ID001",
        "Interval-A"
    ]

    with pytest.raises(
        DataQualityError,
        match="Duplicate primary keys detected"
    ):

        run_key_validation(key_df)


# Tests 5-6: Missing primary key values
@pytest.mark.parametrize(
    "missing_value",
    [
        pytest.param(pd.NA, id="null-key"),
        pytest.param("   ", id="blank-key")
    ]
)
def test_missing_primary_key_value(
    key_df,
    missing_value
):

    key_df.loc[
        0, "identity_line_item_id"
    ] = missing_value

    with pytest.raises(
        DataQualityError,
        match="Required column contains missing values"
    ):

        run_key_validation(key_df)


# Test 7: Missing primary key column
def test_missing_primary_key_column(key_df):

    df = key_df.drop(
        columns=["identity_time_interval"]
    )

    with pytest.raises(
        DataQualityError,
        match="Primary key columns not found"
    ):

        run_key_validation(df)


# Test 8: Empty primary key configuration
def test_empty_primary_key_configuration(key_df):

    with pytest.raises(
        DataQualityError,
        match="Primary key configuration is empty"
    ):

        validate_primary_key_uniqueness(
            df=key_df,
            primary_key=[]
        )


# Test 9: Repeated configuration column
def test_duplicate_primary_key_configuration(key_df):

    with pytest.raises(
        DataQualityError,
        match="Primary key configuration contains duplicate columns"
    ):

        validate_primary_key_uniqueness(
            df=key_df,
            primary_key=[
                "identity_line_item_id",
                "identity_line_item_id"
            ]
        )

# ==========================================
# TEMPORAL CONSISTENCY TESTS
# ==========================================

BILLING_START = "bill_billing_period_start_date"
BILLING_END = "bill_billing_period_end_date"
USAGE_START = "line_item_usage_start_date"
USAGE_END = "line_item_usage_end_date"


@pytest.fixture
def temporal_df():
    """Create valid AWS billing timestamps."""

    timestamp_type = pd.ArrowDtype(
        pa.timestamp("us", tz="UTC")
    )

    values = {
        BILLING_START: "2018-12-01 00:00:00",
        BILLING_END: "2019-01-01 00:00:00",
        USAGE_START: "2018-12-10 10:00:00",
        USAGE_END: "2018-12-10 11:00:00"
    }

    return pd.DataFrame({
        column: pd.Series(
            [pd.Timestamp(value, tz="UTC")],
            dtype=timestamp_type
        )
        for column, value in values.items()
    })


# Test 1: Valid usage interval
def test_valid_temporal_interval(temporal_df):

    validate_temporal_consistency(temporal_df)


# Test 2: Entire billing period
def test_usage_covers_billing_period(temporal_df):

    temporal_df.loc[0, USAGE_START] = (
        temporal_df.loc[0, BILLING_START]
    )

    temporal_df.loc[0, USAGE_END] = (
        temporal_df.loc[0, BILLING_END]
    )

    validate_temporal_consistency(temporal_df)


# Tests 3-4: Invalid billing periods
@pytest.mark.parametrize(
    "end_date",
    [
        pytest.param(
            "2018-11-30",
            id="reversed-billing-period"
        ),
        pytest.param(
            "2018-12-01",
            id="zero-duration-billing-period"
        )
    ]
)
def test_invalid_billing_period(
    temporal_df,
    end_date
):

    temporal_df.loc[0, BILLING_END] = (
        pd.Timestamp(end_date, tz="UTC")
    )

    with pytest.raises(
        DataQualityError,
        match="Invalid billing periods detected"
    ):

        validate_temporal_consistency(temporal_df)


# Test 5: Reversed usage interval
def test_reversed_usage_interval(temporal_df):

    temporal_df.loc[0, USAGE_END] = pd.Timestamp(
        "2018-12-10 09:00:00",
        tz="UTC"
    )

    with pytest.raises(
        DataQualityError,
        match="Invalid usage intervals detected"
    ):

        validate_temporal_consistency(temporal_df)


# Test 6: Zero-duration usage warning
def test_zero_duration_usage(
    temporal_df,
    caplog
):

    temporal_df.loc[0, USAGE_END] = (
        temporal_df.loc[0, USAGE_START]
    )

    with caplog.at_level(logging.WARNING):

        validate_temporal_consistency(temporal_df)

    assert (
        "Zero-duration usage intervals detected"
        in caplog.text
    )


# Test 7: Usage before billing period
def test_usage_before_billing_period(
    temporal_df,
    caplog
):

    temporal_df.loc[0, USAGE_START] = pd.Timestamp(
        "2018-11-30 23:00:00",
        tz="UTC"
    )

    with caplog.at_level(logging.WARNING):

        validate_temporal_consistency(temporal_df)

    assert (
        "Usage starts before billing period"
        in caplog.text
    )


# Test 8: Usage after billing period
def test_usage_after_billing_period(
    temporal_df,
    caplog
):

    temporal_df.loc[0, USAGE_END] = pd.Timestamp(
        "2019-01-01 01:00:00",
        tz="UTC"
    )

    with caplog.at_level(logging.WARNING):

        validate_temporal_consistency(temporal_df)

    assert (
        "Usage ends after billing period"
        in caplog.text
    )


# Test 9: Missing timestamp value
def test_missing_timestamp_value(temporal_df):

    temporal_df.loc[0, USAGE_START] = pd.NaT

    with pytest.raises(
        DataQualityError,
        match="Required column contains missing values"
    ):

        validate_temporal_consistency(temporal_df)


# Test 10: Missing timestamp column
def test_missing_timestamp_column(temporal_df):

    df = temporal_df.drop(
        columns=[USAGE_END]
    )

    with pytest.raises(
        DataQualityError,
        match="Required column not found"
    ):

        validate_temporal_consistency(df)


# ============================================================
# FINANCIAL INTEGRITY TESTS
# ============================================================

@pytest.fixture
def financial_df():
    return pd.DataFrame({
        "line_item_unblended_cost": [
            Decimal("100.50"),
            Decimal("25.75"),
            Decimal("10.00")
        ],
        "line_item_currency_code": [
            "USD",
            "USD",
            "USD"
        ]
    })

@pytest.mark.parametrize(
    "cost",
    [
        Decimal("100.50"),
        Decimal("-25.00"),
        Decimal("0")
    ],
    ids=[
        "positive-cost",
        "negative-cost",
        "zero-cost"
    ]
)
def test_valid_financial_costs(financial_df, cost):

    financial_df.loc[0, "line_item_unblended_cost"] = cost

    validate_financial_integrity(financial_df)

def test_multiple_currencies(financial_df, caplog):

    financial_df.loc[0, "line_item_currency_code"] = "EUR"

    with caplog.at_level(logging.WARNING):
        validate_financial_integrity(financial_df)

    assert "Multiple billing currencies detected" in caplog.text


@pytest.mark.parametrize(
    "invalid_cost",
    [
        None,
        100.50,
        Decimal("Infinity")
    ],
    ids=[
        "missing-cost",
        "float-instead-of-decimal",
        "infinite-cost"
    ]
)
def test_invalid_financial_costs(financial_df, invalid_cost):

    financial_df.loc[
        0, "line_item_unblended_cost"
    ] = invalid_cost

    with pytest.raises(DataQualityError):
        validate_financial_integrity(financial_df)


@pytest.mark.parametrize(
    "invalid_currency",
    [
        None,
        "usd",
        "US",
        ""
    ],
    ids=[
        "missing-currency",
        "lowercase-currency",
        "invalid-currency-length",
        "empty-currency"
    ]
)
def test_invalid_currency_codes(
    financial_df,
    invalid_currency
):

    financial_df.loc[
        0, "line_item_currency_code"
    ] = invalid_currency

    with pytest.raises(DataQualityError):
        validate_financial_integrity(financial_df)


def test_missing_financial_column(financial_df):

    financial_df = financial_df.drop(
        columns=["line_item_unblended_cost"]
    )

    with pytest.raises(DataQualityError):
        validate_financial_integrity(financial_df)



# ============================================================
# DOMAIN VALUE VALIDATION TESTS
# ============================================================

@pytest.fixture
def domain_df():

    return pd.DataFrame({
        "line_item_line_item_type": pd.Series(
            ["Usage", "DiscountedUsage", "Fee"],
            dtype="string[pyarrow]"
        ),

        "line_item_usage_amount": pd.Series(
            [
                Decimal("10.50"),
                Decimal("5.00"),
                Decimal("0")
            ],
            dtype=pd.ArrowDtype(
                pa.decimal128(28, 12)
            )
        )
    })



def test_recognized_line_item_types(domain_df):

    validate_domain_values(domain_df)

def test_unknown_line_item_type(domain_df, caplog):

    domain_df.loc[
        0, "line_item_line_item_type"
    ] = "UnknownCharge"

    with caplog.at_level(logging.WARNING):
        validate_domain_values(domain_df)

    assert "Unrecognized AWS line item types" in caplog.text
    assert "UnknownCharge" in caplog.text


@pytest.mark.parametrize(
    "usage",
    [
        Decimal("100.50"),
        Decimal("0")
    ],
    ids=[
        "positive-usage",
        "zero-usage"
    ]
)
def test_valid_usage_quantities(
    domain_df,
    usage,
    caplog
):

    domain_df.loc[
        0, "line_item_usage_amount"
    ] = usage

    with caplog.at_level(logging.WARNING):
        validate_domain_values(domain_df)

    assert "Negative usage quantities detected" not in caplog.text


def test_negative_usage_quantity(domain_df, caplog):

    domain_df.loc[
        0, "line_item_usage_amount"
    ] = Decimal("-10.50")

    with caplog.at_level(logging.WARNING):
        validate_domain_values(domain_df)

    assert "Negative usage quantities detected" in caplog.text


@pytest.mark.parametrize(
    "column, invalid_value",
    [
        ("line_item_line_item_type", None),
        ("line_item_line_item_type", ""),
        ("line_item_line_item_type", "   "),
        ("line_item_usage_amount", None)
    ],
    ids=[
        "null-line-item-type",
        "empty-line-item-type",
        "whitespace-line-item-type",
        "null-usage-quantity"
    ]
)
def test_missing_domain_values(
    domain_df,
    column,
    invalid_value
):

    domain_df.loc[0, column] = invalid_value

    with pytest.raises(DataQualityError):
        validate_domain_values(domain_df)


@pytest.mark.parametrize(
    "column",
    [
        "line_item_line_item_type",
        "line_item_usage_amount"
    ],
    ids=[
        "missing-line-item-type-column",
        "missing-usage-amount-column"
    ]
)
def test_missing_domain_columns(domain_df, column):

    domain_df = domain_df.drop(
        columns=[column]
    )

    with pytest.raises(DataQualityError):
        validate_domain_values(domain_df)


def test_multiple_unknown_line_item_types(
    domain_df,
    caplog
):

    domain_df.loc[
        0, "line_item_line_item_type"
    ] = "UnknownChargeA"

    domain_df.loc[
        1, "line_item_line_item_type"
    ] = "UnknownChargeB"

    with caplog.at_level(logging.WARNING):
        validate_domain_values(domain_df)

    assert "Unrecognized AWS line item types" in caplog.text
    assert "UnknownChargeA" in caplog.text
    assert "UnknownChargeB" in caplog.text

# ============================================================
# FINANCIAL TOTAL CALCULATION TESTS
# ============================================================

@pytest.fixture
def reconciliation_df():

    return pd.DataFrame({
        "line_item_currency_code": pd.Series(
            ["USD", "USD", "USD"],
            dtype="string[pyarrow]"
        ),
        "line_item_unblended_cost": pd.Series(
            ["100.50", "50.25", "25.25"],
            dtype="string[pyarrow]"
        )
    })


def test_financial_totals_raw_strings(
    reconciliation_df
):

    totals = calculate_financial_totals(
        reconciliation_df
    )

    assert totals == {
        "USD": Decimal("176.00")
    }


def test_financial_totals_arrow_decimals(
    reconciliation_df
):

    reconciliation_df[
        "line_item_unblended_cost"
    ] = pd.Series(
        [
            Decimal("100.50"),
            Decimal("50.25"),
            Decimal("25.25")
        ],
        dtype=pd.ArrowDtype(
            pa.decimal128(28, 12)
        )
    )

    totals = calculate_financial_totals(
        reconciliation_df
    )

    assert totals == {
        "USD": Decimal("176.00")
    }


def test_financial_totals_multiple_currencies(
    reconciliation_df
):

    reconciliation_df[
        "line_item_currency_code"
    ] = pd.Series(
        ["USD", "EUR", "USD"],
        dtype="string[pyarrow]"
    )

    totals = calculate_financial_totals(
        reconciliation_df
    )

    assert totals == {
        "USD": Decimal("125.75"),
        "EUR": Decimal("50.25")
    }


@pytest.mark.parametrize(
    "costs, expected_total",
    [
        (
            ["100.00", "-50.00", "-25.00"],
            Decimal("25.00")
        ),
        (
            ["0", "0", "0"],
            Decimal("0")
        )
    ],
    ids=[
        "negative-costs",
        "zero-costs"
    ]
)
def test_financial_totals_signed_costs(
    reconciliation_df,
    costs,
    expected_total
):

    reconciliation_df[
        "line_item_unblended_cost"
    ] = pd.Series(
        costs,
        dtype="string[pyarrow]"
    )

    totals = calculate_financial_totals(
        reconciliation_df
    )

    assert totals == {
        "USD": expected_total
    }


def test_financial_totals_high_precision(
    reconciliation_df
):

    reconciliation_df[
        "line_item_unblended_cost"
    ] = pd.Series(
        [
            "0.123456789012",
            "0.000000000001",
            "0.000000000001"
        ],
        dtype="string[pyarrow]"
    )

    totals = calculate_financial_totals(
        reconciliation_df
    )

    assert totals == {
        "USD": Decimal("0.123456789014")
    }

def test_financial_totals_empty_dataset(
    reconciliation_df
):

    empty_df = reconciliation_df.iloc[0:0]

    with pytest.raises(DataQualityError):
        calculate_financial_totals(empty_df)


@pytest.mark.parametrize(
    "column",
    [
        "line_item_unblended_cost",
        "line_item_currency_code"
    ],
    ids=[
        "missing-cost-column",
        "missing-currency-column"
    ]
)
def test_financial_totals_missing_columns(
    reconciliation_df,
    column
):

    invalid_df = reconciliation_df.drop(
        columns=[column]
    )

    with pytest.raises(DataQualityError):
        calculate_financial_totals(invalid_df)


@pytest.mark.parametrize(
    "column",
    [
        "line_item_unblended_cost",
        "line_item_currency_code"
    ],
    ids=[
        "missing-cost-column",
        "missing-currency-column"
    ]
)
def test_financial_totals_missing_columns(
    reconciliation_df,
    column
):

    invalid_df = reconciliation_df.drop(
        columns=[column]
    )

    with pytest.raises(DataQualityError):
        calculate_financial_totals(invalid_df)


@pytest.mark.parametrize(
    "invalid_cost",
    [
        None,
        "invalid",
        "Infinity"
    ],
    ids=[
        "null-cost",
        "invalid-numeric-string",
        "infinite-cost"
    ]
)
def test_financial_totals_invalid_costs(
    reconciliation_df,
    invalid_cost
):

    reconciliation_df.loc[
        0, "line_item_unblended_cost"
    ] = invalid_cost

    with pytest.raises(DataQualityError):
        calculate_financial_totals(
            reconciliation_df
        )

def test_financial_totals_float_cost(
    reconciliation_df
):

    reconciliation_df[
        "line_item_unblended_cost"
    ] = [100.50, 50.25, 25.25]

    with pytest.raises(DataQualityError):
        calculate_financial_totals(
            reconciliation_df
        )

@pytest.mark.parametrize(
    "invalid_currency",
    [
        None,
        "   "
    ],
    ids=[
        "null-currency",
        "blank-currency"
    ]
)
def test_financial_totals_invalid_currency(
    reconciliation_df,
    invalid_currency
):

    reconciliation_df.loc[
        0, "line_item_currency_code"
    ] = invalid_currency

    with pytest.raises(DataQualityError):
        calculate_financial_totals(
            reconciliation_df
        )




# ============================================================
# FINANCIAL RECONCILIATION COMPARISON TESTS
# ============================================================

# Tests 1-5: Valid financial reconciliation

@pytest.mark.parametrize(
    "source, target",
    [
        (
            {"USD": Decimal("100.50")},
            {"USD": Decimal("100.50")}
        ),
        (
            {
                "USD": Decimal("100.50"),
                "EUR": Decimal("50.25")
            },
            {
                "EUR": Decimal("50.25"),
                "USD": Decimal("100.50")
            }
        ),
        (
            {"USD": Decimal("-50.00")},
            {"USD": Decimal("-50.00")}
        ),
        (
            {"USD": Decimal("0")},
            {"USD": Decimal("0")}
        ),
        (
            {"USD": Decimal("100.00")},
            {"USD": Decimal("100.000000000000")}
        )
    ],
    ids=[
        "single-currency",
        "multiple-currencies",
        "negative-totals",
        "zero-totals",
        "equivalent-decimal-scales"
    ]
)
def test_valid_financial_reconciliation(source, target):

    validate_financial_reconciliation(source, target)


# Tests 6-8: Financial discrepancies

@pytest.mark.parametrize(
    "source_cost, target_cost",
    [
        (
            Decimal("100.00"),
            Decimal("90.00")
        ),
        (
            Decimal("100.00"),
            Decimal("110.00")
        ),
        (
            Decimal("408.375992435400"),
            Decimal("408.375992435401")
        )
    ],
    ids=[
        "target-cost-lower",
        "target-cost-higher",
        "precision-discrepancy"
    ]
)
def test_financial_reconciliation_mismatch(
    source_cost,
    target_cost
):

    source = {"USD": source_cost}
    target = {"USD": target_cost}

    with pytest.raises(
        DataQualityError,
        match="Financial reconciliation mismatch"
    ):
        validate_financial_reconciliation(source, target)


# Test 9: Missing target currency

def test_reconciliation_missing_currency():

    source = {
        "USD": Decimal("100"),
        "EUR": Decimal("50")
    }

    target = {
        "USD": Decimal("100")
    }

    with pytest.raises(
        DataQualityError,
        match="Missing target currencies"
    ):
        validate_financial_reconciliation(source, target)


# Test 10: Unexpected target currency

def test_reconciliation_unexpected_currency():

    source = {
        "USD": Decimal("100")
    }

    target = {
        "USD": Decimal("100"),
        "GBP": Decimal("25")
    }

    with pytest.raises(
        DataQualityError,
        match="Unexpected target currencies"
    ):
        validate_financial_reconciliation(source, target)


# Tests 11-12: Empty financial totals

@pytest.mark.parametrize(
    "source, target, expected_error",
    [
        (
            {},
            {"USD": Decimal("100")},
            "Source financial totals cannot be empty"
        ),
        (
            {"USD": Decimal("100")},
            {},
            "Target financial totals cannot be empty"
        )
    ],
    ids=[
        "empty-source",
        "empty-target"
    ]
)
def test_reconciliation_empty_totals(
    source,
    target,
    expected_error
):

    with pytest.raises(
        DataQualityError,
        match=expected_error
    ):
        validate_financial_reconciliation(source, target)


# Test 13: Invalid financial data type

def test_reconciliation_invalid_total_type():

    source = {
        "USD": Decimal("100.50")
    }

    target = {
        "USD": 100.50
    }

    with pytest.raises(
        DataQualityError,
        match="Invalid financial total type"
    ):
        validate_financial_reconciliation(source, target)


# Test 14: Non-finite financial total

def test_reconciliation_non_finite_total():

    source = {
        "USD": Decimal("100")
    }

    target = {
        "USD": Decimal("Infinity")
    }

    with pytest.raises(
        DataQualityError,
        match="Non-finite financial total"
    ):
        validate_financial_reconciliation(source, target)


# Test 15: Multiple simultaneous discrepancies

def test_reconciliation_multiple_discrepancies():

    source = {
        "USD": Decimal("100"),
        "EUR": Decimal("50"),
        "INR": Decimal("500")
    }

    target = {
        "USD": Decimal("90"),
        "EUR": Decimal("60"),
        "GBP": Decimal("25")
    }

    with pytest.raises(DataQualityError) as exc_info:

        validate_financial_reconciliation(source, target)

    error_message = str(exc_info.value)

    assert "Missing target currencies" in error_message
    assert "INR" in error_message

    assert "Unexpected target currencies" in error_message
    assert "GBP" in error_message

    assert (
        "Financial reconciliation mismatch for USD"
        in error_message
    )

    assert (
        "Financial reconciliation mismatch for EUR"
        in error_message
    )
