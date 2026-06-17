"""Unit tests for the report generation and formatting module."""

from datetime import date
from pathlib import Path

from token_tracker.models import ModelPricing
from token_tracker.parser import LogParser
from token_tracker.reporter import (
    aggregate_daily_metrics,
    generate_csv_report,
    generate_markdown_report,
)


def test_aggregate_daily_metrics(mock_brain_dir: Path):
    """Test daily metrics aggregation across conversations and days."""
    pricing = ModelPricing("test", 1.0, 2.0)
    parser = LogParser(mock_brain_dir, pricing, chars_per_token=1.0)
    conversations, _ = parser.parse_all()

    daily_metrics = aggregate_daily_metrics(conversations)

    # We expect two days of metrics: 2026-06-13 and 2026-06-14
    assert len(daily_metrics) == 2

    # Check June 13
    m13 = daily_metrics[0]
    assert m13.date == date(2026, 6, 13)
    # Both conversations were active on June 13
    assert m13.conversations_count == 2
    # conv1 has 1 call, conv2 has 1 call on June 13
    assert m13.call_count == 2
    assert m13.usage.input_tokens > 0
    assert m13.usage.cost > 0

    # Check June 14
    m14 = daily_metrics[1]
    assert m14.date == date(2026, 6, 14)
    # Only conv2 was active on June 14
    assert m14.conversations_count == 1
    # conv2 has 1 call on June 14 (step 3)
    assert m14.call_count == 1


def test_generate_markdown_report(mock_brain_dir: Path):
    """Verify Markdown report generation contains expected structure and values."""
    pricing = ModelPricing("test", 1.0, 2.0)
    parser = LogParser(mock_brain_dir, pricing, chars_per_token=1.0)
    conversations, _ = parser.parse_all()
    daily_metrics = aggregate_daily_metrics(conversations)

    markdown = generate_markdown_report(daily_metrics)

    assert "# Token Consumption & Cost Report" in markdown
    assert "Daily Breakdown" in markdown
    assert "2026-06-13" in markdown
    assert "2026-06-14" in markdown
    assert "TOTAL" in markdown


def test_generate_csv_report(mock_brain_dir: Path):
    """Verify CSV report formatting conforms to CSV structure."""
    pricing = ModelPricing("test", 1.0, 2.0)
    parser = LogParser(mock_brain_dir, pricing, chars_per_token=1.0)
    conversations, _ = parser.parse_all()
    daily_metrics = aggregate_daily_metrics(conversations)

    csv_data = generate_csv_report(daily_metrics)

    assert "Date,Active Conversations,API Calls" in csv_data
    assert "2026-06-13" in csv_data
    assert "2026-06-14" in csv_data
    assert "TOTAL" in csv_data


def test_live_dashboard_and_table(mock_brain_dir: Path):
    """Verify live dashboard panel and metrics tables are created cleanly."""
    from rich.panel import Panel
    from token_tracker.reporter import make_live_dashboard, create_metrics_table

    pricing = ModelPricing("test", 1.0, 2.0)
    parser = LogParser(mock_brain_dir, pricing, chars_per_token=1.0)
    conversations, _ = parser.parse_all()
    daily_metrics = aggregate_daily_metrics(conversations)

    table = create_metrics_table(daily_metrics)
    assert table.title == "Daily Token Consumption"

    panel = make_live_dashboard(conversations, daily_metrics, "test_dir")
    assert isinstance(panel, Panel)
    assert "Real-Time Dashboard" in str(panel.title)

