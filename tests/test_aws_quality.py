import pandas as pd
import pytest
from decimal import Decimal
import pyarrow as pa
import pyarrow as pa
from src.validation.aws_quality import validate_required_non_null
from src.validation.aws_quality import validate_data_types
from src.validation.aws_quality import validate_primary_key_uniqueness
import logging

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
            dtype=pd.StringDtype(
                storage="pyarrow"
            )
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
