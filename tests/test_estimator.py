"""Unit tests for the token and pricing estimation logic."""

from token_tracker.estimator import calculate_usage, estimate_tokens
from token_tracker.models import ModelPricing


def test_estimate_tokens_empty():
    """Verify that empty or None text returns 0 tokens."""
    assert estimate_tokens("") == 0
    assert estimate_tokens(None) == 0


def test_estimate_tokens_heuristics():
    """Test token estimation with various text lengths and ratios."""
    # 7 characters with 3.5 ratio = 2 tokens
    assert estimate_tokens("1234567", chars_per_token=3.5) == 2
    # 8 characters with 3.5 ratio = 3 tokens (ceiling)
    assert estimate_tokens("12345678", chars_per_token=3.5) == 3


def test_calculate_usage():
    """Test cost and usage calculations with custom pricing model."""
    pricing = ModelPricing(
        name="test-model",
        input_cost_per_million=2.00,  # $2 per million
        output_cost_per_million=10.00,  # $10 per million
    )

    # Inputs: 35 chars / 3.5 ratio = 10 tokens
    # Outputs: 70 chars / 3.5 ratio = 20 tokens
    input_text = "a" * 35
    output_text = "b" * 70

    usage = calculate_usage(
        input_text, output_text, pricing, chars_per_token=3.5
    )

    assert usage.input_tokens == 10
    assert usage.output_tokens == 20
    assert usage.total_tokens == 30

    # Cost calculation:
    # input_cost = (10 / 1,000,000) * 2 = 0.00002
    # output_cost = (20 / 1,000,000) * 10 = 0.0002
    # total = 0.00022
    assert usage.cost == 0.00022


import pytest


@pytest.mark.parametrize(
    "text,ratio,expected_tokens",
    [
        ("hello", 4.0, 2),  # 5 chars / 4 = 1.25 -> 2
        ("hello world", 3.0, 4),  # 11 chars / 3 = 3.67 -> 4
        ("a", 1.0, 1),  # 1 char / 1 = 1 -> 1
        ("abc", 0.5, 6),  # 3 chars / 0.5 = 6 -> 6
        ("", 3.5, 0),  # Empty -> 0
        (None, 3.5, 0),  # None -> 0
    ],
)
def test_estimate_tokens_parametrized(text, ratio, expected_tokens):
    """Verify various string lengths and ratios map to expected tokens."""
    assert estimate_tokens(text, ratio) == expected_tokens


def test_estimate_tokens_invalid_ratio():
    """Verify that division by non-positive ratios raises ValueError."""
    with pytest.raises(ValueError, match="must be positive"):
        estimate_tokens("test", chars_per_token=0)

    with pytest.raises(ValueError, match="must be positive"):
        estimate_tokens("test", chars_per_token=-1.5)

