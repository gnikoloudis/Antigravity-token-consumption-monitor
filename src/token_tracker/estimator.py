"""Token and cost estimation logic based on character heuristics and pricing tables."""

import math
from typing import Optional
from token_tracker.models import ModelPricing, TokenUsage


def estimate_tokens(text: Optional[str], chars_per_token: float = 3.5) -> int:
    """Estimates the number of tokens in a text block using character heuristics.

    Args:
        text: The text string to measure, or None.
        chars_per_token: Heuristic ratio of characters per token.
            For English prose, this is typically 4.0.
            For code, system messages, and JSON logs, it is lower (around 3.0 to 3.5)
            due to high syntax density and whitespace.

    Returns:
        The estimated integer token count, always >= 0.
    """
    if not text:
        return 0

    if chars_per_token <= 0:
        raise ValueError("chars_per_token ratio must be positive and greater than zero")

    # Clean text to ensure proper length calculation
    cleaned_len = len(text)
    if cleaned_len == 0:
        return 0

    # Perform ceiling division to avoid rounding down to 0 for very short strings
    return math.ceil(cleaned_len / chars_per_token)


def calculate_usage(
    input_text: str,
    output_text: str,
    pricing: ModelPricing,
    chars_per_token: float = 3.5,
) -> TokenUsage:
    """Calculates token counts and dollar cost for a model invocation.

    Args:
        input_text: The complete input context prompt.
        output_text: The generated model response text.
        pricing: The ModelPricing object to use for cost calculations.
        chars_per_token: Heuristic ratio of characters per token.

    Returns:
        A TokenUsage instance with computed tokens and costs.
    """
    input_tokens = estimate_tokens(input_text, chars_per_token)
    output_tokens = estimate_tokens(output_text, chars_per_token)

    # Cost calculation in USD (per million tokens)
    input_cost = (input_tokens / 1_000_000.0) * pricing.input_cost_per_million
    output_cost = (output_tokens / 1_000_000.0) * pricing.output_cost_per_million
    total_cost = input_cost + output_cost

    return TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost=total_cost,
    )
