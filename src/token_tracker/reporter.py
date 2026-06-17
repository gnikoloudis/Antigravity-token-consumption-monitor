"""Report generation and formatting module for console, markdown, CSV, and live CLI views."""

from collections import defaultdict
import csv
from datetime import date, datetime
from io import StringIO
from typing import Dict, List, Tuple

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from token_tracker.models import DailyMetrics, TokenUsage
from token_tracker.parser import ConversationLogState


def aggregate_daily_metrics(
    conversations: Dict[str, ConversationLogState]
) -> List[DailyMetrics]:
    """Aggregates chronological conversation data into daily summaries.

    Args:
        conversations: Dictionary mapping conversation IDs to their log states.

    Returns:
        List of DailyMetrics objects sorted chronologically by date.
    """
    # Group steps and calculations by calendar date
    day_calls = defaultdict(int)
    day_usage = defaultdict(TokenUsage)
    day_convs = defaultdict(set)

    for conv_id, state in conversations.items():
        # First, track active days. A conversation is active on a day if it has any step on that day.
        for step in state.steps:
            step_date = step.created_at.date()
            day_convs[step_date].add(conv_id)

        # Second, sum up LLM calls and usage
        for step_idx, usage in state.step_usages.items():
            # Find the step corresponding to this usage
            step = next((s for s in state.steps if s.step_index == step_idx), None)
            if step:
                step_date = step.created_at.date()
                day_calls[step_date] += 1
                day_usage[step_date] += usage

    # Compile into DailyMetrics objects
    metrics_list = []
    all_dates = set(day_convs.keys()) | set(day_calls.keys()) | set(day_usage.keys())

    for d in sorted(all_dates):
        metrics_list.append(
            DailyMetrics(
                date=d,
                conversations_count=len(day_convs[d]),
                call_count=day_calls[d],
                usage=day_usage[d],
            )
        )

    return metrics_list


def create_metrics_table(
    metrics: List[DailyMetrics], title: str = "Daily Token Consumption"
) -> Table:
    """Creates a formatted Rich Table of the daily metrics.

    Args:
        metrics: Sorted list of daily metrics.
        title: Title of the table.

    Returns:
        A rich.table.Table instance.
    """
    table = Table(title=title, show_footer=True, header_style="bold cyan")

    # Add columns
    table.add_column("Date", footer="TOTAL", style="dim")
    table.add_column("Active Convs", justify="right")
    table.add_column("API Calls", justify="right")
    table.add_column("Input Tokens", justify="right")
    table.add_column("Output Tokens", justify="right")
    table.add_column("Total Tokens", justify="right")
    table.add_column("Est. Cost ($)", justify="right")

    # Calculate totals
    total_convs = len(
        set().union(
            *[
                [d.date]  # Placeholder, not used but for typing
                for d in metrics
            ]
        )
    )  # Note: unique active convs overall needs separate tracking, so we'll show sum/max as appropriate.
    # To keep it simple, we show total LLM calls, total tokens, total cost.
    total_calls = sum(m.call_count for m in metrics)
    total_input = sum(m.usage.input_tokens for m in metrics)
    total_output = sum(m.usage.output_tokens for m in metrics)
    total_total = sum(m.usage.total_tokens for m in metrics)
    total_cost = sum(m.usage.cost for m in metrics)

    # Populate rows
    for m in metrics:
        table.add_row(
            m.date.isoformat(),
            f"{m.conversations_count:,}",
            f"{m.call_count:,}",
            f"{m.usage.input_tokens:,}",
            f"{m.usage.output_tokens:,}",
            f"{m.usage.total_tokens:,}",
            f"${m.usage.cost:.4f}",
        )

    # Add footers
    table.columns[1].footer = "-"  # Distinct count over time isn't simple sum
    table.columns[2].footer = f"{total_calls:,}"
    table.columns[3].footer = f"{total_input:,}"
    table.columns[4].footer = f"{total_output:,}"
    table.columns[5].footer = f"{total_total:,}"
    table.columns[6].footer = f"${total_cost:.4f}"

    return table


def generate_markdown_report(metrics: List[DailyMetrics]) -> str:
    """Generates a Markdown report string for the token consumption metrics.

    Args:
        metrics: Sorted list of daily metrics.

    Returns:
        Markdown-formatted string.
    """
    total_calls = sum(m.call_count for m in metrics)
    total_input = sum(m.usage.input_tokens for m in metrics)
    total_output = sum(m.usage.output_tokens for m in metrics)
    total_total = sum(m.usage.total_tokens for m in metrics)
    total_cost = sum(m.usage.cost for m in metrics)

    lines = [
        "# Token Consumption & Cost Report",
        f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Summary",
        f"- **Total LLM Calls (Planner Responses)**: {total_calls:,}",
        f"- **Total Input Tokens**: {total_input:,}",
        f"- **Total Output Tokens**: {total_output:,}",
        f"- **Total Combined Tokens**: {total_total:,}",
        f"- **Estimated Cost**: ${total_cost:.4f}",
        "",
        "## Daily Breakdown",
        "| Date | Active Conversations | API Calls | Input Tokens | Output Tokens | Total Tokens | Est. Cost ($) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for m in metrics:
        lines.append(
            f"| {m.date.isoformat()} | {m.conversations_count:,} | {m.call_count:,} | {m.usage.input_tokens:,} | {m.usage.output_tokens:,} | {m.usage.total_tokens:,} | ${m.usage.cost:.4f} |"
        )

    lines.append(
        f"| **TOTAL** | - | **{total_calls:,}** | **{total_input:,}** | **{total_output:,}** | **{total_total:,}** | **${total_cost:.4f}** |"
    )

    return "\n".join(lines)


def generate_csv_report(metrics: List[DailyMetrics]) -> str:
    """Generates a CSV report string.

    Args:
        metrics: Sorted list of daily metrics.

    Returns:
        CSV-formatted string.
    """
    output = StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(
        [
            "Date",
            "Active Conversations",
            "API Calls",
            "Input Tokens",
            "Output Tokens",
            "Total Tokens",
            "Estimated Cost (USD)",
        ]
    )

    # Rows
    for m in metrics:
        writer.writerow(
            [
                m.date.isoformat(),
                m.conversations_count,
                m.call_count,
                m.usage.input_tokens,
                m.usage.output_tokens,
                m.usage.total_tokens,
                round(m.usage.cost, 6),
            ]
        )

    # Total row
    total_calls = sum(m.call_count for m in metrics)
    total_input = sum(m.usage.input_tokens for m in metrics)
    total_output = sum(m.usage.output_tokens for m in metrics)
    total_total = sum(m.usage.total_tokens for m in metrics)
    total_cost = sum(m.usage.cost for m in metrics)

    writer.writerow(
        [
            "TOTAL",
            "",
            total_calls,
            total_input,
            total_output,
            total_total,
            round(total_cost, 6),
        ]
    )

    return output.getvalue()


def make_live_dashboard(
    conversations: Dict[str, ConversationLogState],
    metrics: List[DailyMetrics],
    target_dir: str,
) -> Panel:
    """Renders the Live terminal dashboard layout.

    Args:
        conversations: Dictionary of conversations.
        metrics: Aggregated daily metrics.
        target_dir: Target directory path string being scanned.

    Returns:
        A rich.panel.Panel representing the live screen dashboard.
    """
    # Create the daily metrics table
    metrics_table = create_metrics_table(metrics, title="")

    # Create top active conversations table
    conv_table = Table(title="", box=None)
    conv_table.add_column("Conversation ID", style="magenta")
    conv_table.add_column("Steps", justify="right", style="cyan")
    conv_table.add_column("Tokens", justify="right", style="green")
    conv_table.add_column("Cost", justify="right", style="yellow")

    # Sort conversations by token consumption descending and limit to top 5
    sorted_convs = sorted(
        conversations.items(), key=lambda x: x[1].token_usage.total_tokens, reverse=True
    )[:5]

    for cid, state in sorted_convs:
        # Truncate conversation ID if long
        display_id = cid[:12] + "..." if len(cid) > 15 else cid
        conv_table.add_row(
            display_id,
            f"{len(state.steps):,}",
            f"{state.token_usage.total_tokens:,}",
            f"${state.token_usage.cost:.4f}",
        )

    # Side-by-side or stack panel contents
    console_group = Group(
        Text(f"Target Directory: {target_dir}", style="italic dim"),
        Text(f"Total Conversations Found: {len(conversations)}", style="bold"),
        "",
        Panel(metrics_table, title="Daily Token Consumption Summary", border_style="cyan"),
        Panel(conv_table, title="Top Active Conversations (by usage)", border_style="magenta"),
        "",
        Text("Press Ctrl+C to exit. Watching for logs...", style="blink yellow"),
    )

    return Panel(
        console_group,
        title="[bold cyan]Antigravity Token Consumption - Real-Time Dashboard[/bold cyan]",
        subtitle=f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        border_style="blue",
    )
