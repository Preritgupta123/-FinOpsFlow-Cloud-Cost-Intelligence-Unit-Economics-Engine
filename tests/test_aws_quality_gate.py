
import pandas as pd
import pytest

from decimal import Decimal
from unittest.mock import Mock

from src.validation import aws_quality
from src.validation.aws_quality import (
    DataQualityError,
    run_aws_quality_gate
)


# ============================================================
# VALIDATION EXECUTION ORDER
# ============================================================

VALIDATION_ORDER = [
    "validate_structural_integrity",
    "validate_data_types",
    "validate_required_non_null",
    "validate_primary_key_uniqueness",
    "validate_temporal_consistency",
    "validate_financial_integrity",
    "validate_domain_values",
    "calculate_financial_totals",
    "validate_financial_reconciliation"
]


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def gate_df():
    """
    Create a minimal sample AWS billing DataFrame
    for quality gate orchestration testing.
    """

    return pd.DataFrame({
        "identity_line_item_id": [
            "item-001",
            "item-002"
        ],
        "line_item_currency_code": [
            "USD",
            "USD"
        ],
        "line_item_unblended_cost": [
            Decimal("100.50"),
            Decimal("49.50")
        ]
    })


@pytest.fixture
def gate_kwargs(gate_df):
    """
    Prepare the arguments required by the
    integrated AWS quality gate.
    """

    return {
        "df": gate_df,
        "expected_row_count": 2,
        "expected_columns": list(gate_df.columns),
        "decimal_columns": [
            "line_item_unblended_cost"
        ],
        "timestamp_columns": [],
        "string_columns": [
            "identity_line_item_id",
            "line_item_currency_code"
        ],
        "precision": 28,
        "scale": 12,
        "required_columns": list(gate_df.columns),
        "primary_key": [
            "identity_line_item_id"
        ],
        "source_totals": {
            "USD": Decimal("150.00")
        }
    }


@pytest.fixture
def mock_validators(monkeypatch):
    """
    Replace the real validation functions with mocks
    and track their execution order.
    """

    manager = Mock()

    for function_name in VALIDATION_ORDER:

        mocked_function = Mock(return_value=None)

        if function_name == "calculate_financial_totals":

            mocked_function.return_value = {
                "USD": Decimal("150.00")
            }

        manager.attach_mock(
            mocked_function,
            function_name
        )

        monkeypatch.setattr(
            aws_quality,
            function_name,
            mocked_function
        )

    return manager


# ============================================================
# ESSENTIAL QUALITY GATE TESTS
# ============================================================

# Test 1: Successful execution and correct order

def test_quality_gate_success(
    gate_kwargs,
    mock_validators
):
    result = run_aws_quality_gate(**gate_kwargs)

    assert result == {
        "USD": Decimal("150.00")
    }

    actual_order = [
        call[0]
        for call in mock_validators.mock_calls
    ]

    assert actual_order == VALIDATION_ORDER


# Test 2: Fail-fast behaviour

def test_quality_gate_fail_fast(
    gate_kwargs,
    mock_validators
):
    mock_validators.validate_data_types.side_effect = (
        DataQualityError("Invalid data types")
    )

    with pytest.raises(
        DataQualityError,
        match="Invalid data types"
    ):
        run_aws_quality_gate(**gate_kwargs)

    actual_order = [
        call[0]
        for call in mock_validators.mock_calls
    ]

    assert actual_order == VALIDATION_ORDER[:2]


# Test 3: Financial reconciliation failure

def test_quality_gate_reconciliation_failure(
    gate_kwargs,
    mock_validators
):
    mock_validators.validate_financial_reconciliation.side_effect = (
        DataQualityError("Financial reconciliation mismatch")
    )

    with pytest.raises(
        DataQualityError,
        match="Financial reconciliation mismatch"
    ):
        run_aws_quality_gate(**gate_kwargs)

    mock_validators.validate_financial_reconciliation.assert_called_once()
