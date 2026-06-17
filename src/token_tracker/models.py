"""Core data models and configuration dataclasses for the Token Consumption Tracker."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional


@dataclass(frozen=True)
class ModelPricing:
    """Pricing configuration for an LLM model.

    Attributes:
        name: Name of the pricing model (e.g., 'gemini-1.5-flash').
        input_cost_per_million: Cost in USD per 1,000,000 input tokens.
        output_cost_per_million: Cost in USD per 1,000,000 output tokens.
    """

    name: str
    input_cost_per_million: float
    output_cost_per_million: float


# Default pricing presets based on standard 2026/2027 LLM costs
PRICING_PRESETS = {
    "gemini-flash": ModelPricing(
        name="gemini-flash",
        input_cost_per_million=0.075,  # $0.075 / million
        output_cost_per_million=0.30,   # $0.30 / million
    ),
    "gemini-pro": ModelPricing(
        name="gemini-pro",
        input_cost_per_million=1.25,   # $1.25 / million
        output_cost_per_million=5.00,   # $5.00 / million
    ),
    "custom": ModelPricing(
        name="custom",
        input_cost_per_million=1.00,
        output_cost_per_million=1.00,
    ),
}


@dataclass(frozen=True)
class TokenUsage:
    """Represents token usage metrics and associated costs.

    Attributes:
        input_tokens: Number of prompt/context tokens.
        output_tokens: Number of response/generated tokens.
        cost: Calculated dollar cost in USD.
    """

    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0

    @property
    def total_tokens(self) -> int:
        """Returns the sum of input and output tokens."""
        return self.input_tokens + self.output_tokens

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        """Combines two TokenUsage instances."""
        if not isinstance(other, TokenUsage):
            return NotImplemented
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cost=self.cost + other.cost,
        )


@dataclass
class ConversationStep:
    """Represents a single step in a conversation transcript.

    Attributes:
        step_index: Sequential index of the step in the conversation.
        source: Entity that generated the step (e.g., USER_EXPLICIT, MODEL, SYSTEM).
        step_type: Type of action performed (e.g., USER_INPUT, PLANNER_RESPONSE).
        created_at: Time when the step occurred.
        content: Main text content of the step.
        thinking: Model's internal reasoning process (if any).
        tool_calls: Tool calls initiated during this step.
        raw_size_bytes: Size of the raw step data in bytes.
    """

    step_index: int
    source: str
    step_type: str
    created_at: datetime
    content: str = ""
    thinking: Optional[str] = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw_size_bytes: int = 0


@dataclass
class DailyMetrics:
    """Aggregated metrics for a single day.

    Attributes:
        date: The calendar date of the metrics.
        conversations_count: Number of unique active conversations on this day.
        call_count: Number of LLM invocations (PLANNER_RESPONSE steps).
        usage: Aggregated token consumption and costs.
    """

    date: date
    conversations_count: int = 0
    call_count: int = 0
    usage: TokenUsage = field(default_factory=TokenUsage)
