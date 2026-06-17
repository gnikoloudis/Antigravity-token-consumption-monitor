"""Command Line Interface for the Token Consumption Tracker."""

import argparse
from datetime import datetime
import logging
from pathlib import Path
import sys
import time

from rich.console import Console
from rich.live import Live

from token_tracker import __version__
from token_tracker.models import PRICING_PRESETS, ModelPricing
from token_tracker.parser import LogParser
from token_tracker.reporter import (
    aggregate_daily_metrics,
    create_metrics_table,
    generate_csv_report,
    generate_markdown_report,
    make_live_dashboard,
)


def valid_date(s: str) -> datetime.date:
    """Parses date string YYYY-MM-DD for argparse validation."""
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        msg = f"Not a valid date: '{s}'. Use YYYY-MM-DD format."
        raise argparse.ArgumentTypeError(msg)


def setup_args() -> argparse.ArgumentParser:
    """Configures the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Track token consumption and costs of the Antigravity IDE agent.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )

    # Core log directory
    parser.add_argument(
        "--logs-dir",
        type=str,
        default=r"C:\Users\georg\.gemini\antigravity-ide\brain",
        help="Path to the Antigravity brain logs directory.",
    )

    # Date range filters
    parser.add_argument(
        "--start-date",
        type=valid_date,
        help="Filter logs starting from date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--end-date",
        type=valid_date,
        help="Filter logs up to date (YYYY-MM-DD).",
    )

    # Estimation config
    parser.add_argument(
        "--chars-per-token",
        type=float,
        default=3.5,
        help="Heuristic ratio of characters per token.",
    )

    # Pricing config
    parser.add_argument(
        "--pricing",
        type=str,
        choices=list(PRICING_PRESETS.keys()),
        default="gemini-flash",
        help="Model pricing template preset.",
    )
    parser.add_argument(
        "--input-rate",
        type=float,
        help="Custom input pricing (USD per 1,000,000 tokens) - overrides preset.",
    )
    parser.add_argument(
        "--output-rate",
        type=float,
        help="Custom output pricing (USD per 1,000,000 tokens) - overrides preset.",
    )

    # Output formatting
    parser.add_argument(
        "--format",
        type=str,
        choices=["table", "markdown", "csv"],
        default="table",
        help="Output format for static reports.",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Save report to this file path instead of displaying to stdout.",
    )

    # Live monitoring
    parser.add_argument(
        "--watch",
        "-w",
        action="store_true",
        help="Enable continuous watch mode with a live console dashboard.",
    )

    return parser


def main():
    """CLI execution entry point."""
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except AttributeError:
            pass  # Fallback for old python versions without reconfigure

    parser = setup_args()
    args = parser.parse_args()

    console = Console()
    error_console = Console(stderr=True)

    # Determine paths and check existence
    logs_path = Path(args.logs_dir)
    if not logs_path.exists():
        # Fallback to local 'brain' directory if default does not exist
        local_fallback = Path("brain")
        if local_fallback.exists():
            logs_path = local_fallback
        else:
            error_console.print(
                f"[bold red]Error:[/bold red] Target logs directory does not exist: {logs_path}"
            )
            sys.exit(1)

    # Build model pricing
    preset = PRICING_PRESETS[args.pricing]
    input_rate = args.input_rate if args.input_rate is not None else preset.input_cost_per_million
    output_rate = args.output_rate if args.output_rate is not None else preset.output_cost_per_million
    pricing = ModelPricing(preset.name, input_rate, output_rate)

    # Initialize parser
    log_parser = LogParser(
        brain_dir=logs_path,
        pricing=pricing,
        chars_per_token=args.chars_per_token,
    )

    # Setup filters helper
    def get_filtered_metrics(conversations):
        daily_metrics = aggregate_daily_metrics(conversations)

        # Apply date range filters if provided
        filtered = []
        for m in daily_metrics:
            if args.start_date and m.date < args.start_date:
                continue
            if args.end_date and m.date > args.end_date:
                continue
            filtered.append(m)
        return filtered

    # Run in Continuous Watch mode
    if args.watch:
        if not sys.stdout.isatty():
            error_console.print(
                "[bold red]Error:[/bold red] Watch mode requires an interactive TTY console."
            )
            sys.exit(1)

        console.print("[yellow]Initializing Watch Mode... Scanning logs.[/yellow]")

        # Perform initial scan
        conversations, _ = log_parser.parse_all()
        filtered_metrics = get_filtered_metrics(conversations)
        dashboard_panel = make_live_dashboard(
            conversations, filtered_metrics, str(logs_path.absolute())
        )

        try:
            with Live(dashboard_panel, refresh_per_second=1, screen=True) as live:
                while True:
                    time.sleep(1)
                    conversations, changed = log_parser.parse_all()
                    if changed:
                        filtered_metrics = get_filtered_metrics(conversations)
                        new_panel = make_live_dashboard(
                            conversations, filtered_metrics, str(logs_path.absolute())
                        )
                        live.update(new_panel)
        except KeyboardInterrupt:
            # Clear watch screen on Ctrl+C and exit cleanly
            console.print("[yellow]Exited watch mode.[/yellow]")
            sys.exit(0)

    # Run in static report generation mode
    else:
        with console.status("[cyan]Scanning and parsing log files...[/cyan]") as status:
            conversations, _ = log_parser.parse_all()
            filtered_metrics = get_filtered_metrics(conversations)

        if not filtered_metrics:
            console.print("[yellow]No log data found or matches filters.[/yellow]")
            sys.exit(0)

        # Format output
        report_str = ""
        if args.format == "table":
            table = create_metrics_table(filtered_metrics)
            if args.output:
                # Capture Rich table text to write to file
                with console.capture() as capture:
                    console.print(table)
                report_str = capture.get()
            else:
                console.print(table)
                sys.exit(0)

        elif args.format == "markdown":
            report_str = generate_markdown_report(filtered_metrics)

        elif args.format == "csv":
            report_str = generate_csv_report(filtered_metrics)

        # Write or print
        if args.output:
            try:
                output_path = Path(args.output)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(report_str, encoding="utf-8")
                console.print(
                    f"[bold green]Success:[/bold green] Report saved to [underline]{output_path}[/underline]"
                )
            except OSError as e:
                error_console.print(
                    f"[bold red]Error saving report file:[/bold red] {e}"
                )
                sys.exit(1)
        else:
            print(report_str)


if __name__ == "__main__":
    main()
