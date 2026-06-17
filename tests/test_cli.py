"""Unit tests for the command line interface."""

from pathlib import Path
import sys
import pytest
from token_tracker.cli import main, setup_args


def test_setup_args():
    """Test argument parsing defaults and values."""
    parser = setup_args()

    # Default parsing
    args = parser.parse_args(["--logs-dir", "test_dir"])
    assert args.logs_dir == "test_dir"
    assert args.format == "table"
    assert args.pricing == "gemini-flash"
    assert args.watch is False

    # Custom parsing
    args = parser.parse_args(
        [
            "--pricing",
            "gemini-pro",
            "--format",
            "markdown",
            "--watch",
            "--start-date",
            "2026-06-13",
            "--end-date",
            "2026-06-14",
            "--chars-per-token",
            "4.0",
        ]
    )
    assert args.pricing == "gemini-pro"
    assert args.format == "markdown"
    assert args.watch is True
    assert str(args.start_date) == "2026-06-13"
    assert str(args.end_date) == "2026-06-14"
    assert args.chars_per_token == 4.0


def test_cli_static_table(mock_brain_dir: Path, monkeypatch, capsys):
    """Test running CLI main in static table mode."""
    # Mock sys.argv to run against mock logs
    test_args = ["token-tracker", "--logs-dir", str(mock_brain_dir), "--format", "table"]
    monkeypatch.setattr(sys, "argv", test_args)

    with pytest.raises(SystemExit) as exc:
        main()

    # The cli calls sys.exit(0) upon successful static output of tables
    assert exc.value.code == 0


def test_cli_static_markdown_file(mock_brain_dir: Path, monkeypatch, tmp_path: Path):
    """Test running CLI main in static markdown mode and saving to file."""
    output_file = tmp_path / "report.md"
    test_args = [
        "token-tracker",
        "--logs-dir",
        str(mock_brain_dir),
        "--format",
        "markdown",
        "--output",
        str(output_file),
    ]
    monkeypatch.setattr(sys, "argv", test_args)

    main()

    # File should exist and contain markdown elements
    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8")
    assert "# Token Consumption & Cost Report" in content
    assert "conv-uuid-1" not in content  # Convs are not listed in daily breakdown detail table
    assert "2026-06-13" in content


def test_cli_static_csv(mock_brain_dir: Path, monkeypatch, capsys):
    """Test running CLI main in static CSV mode to stdout."""
    test_args = ["token-tracker", "--logs-dir", str(mock_brain_dir), "--format", "csv"]
    monkeypatch.setattr(sys, "argv", test_args)

    main()

    captured = capsys.readouterr()
    assert "Date,Active Conversations" in captured.out
    assert "TOTAL" in captured.out


def test_cli_invalid_logs_dir(monkeypatch, capsys):
    """Verify that invalid logs directory raises exit error."""
    test_args = ["token-tracker", "--logs-dir", "non_existent_directory_xyz"]
    monkeypatch.setattr(sys, "argv", test_args)

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "Error: Target logs directory does not exist" in captured.err


def test_cli_custom_pricing_args(mock_brain_dir: Path, monkeypatch, capsys):
    """Verify that custom pricing rates correctly modify calculations."""
    test_args = [
        "token-tracker",
        "--logs-dir",
        str(mock_brain_dir),
        "--pricing",
        "custom",
        "--input-rate",
        "10.0",  # $10 per million input tokens
        "--output-rate",
        "20.0",  # $20 per million output tokens
        "--format",
        "csv",
    ]
    monkeypatch.setattr(sys, "argv", test_args)

    main()

    captured = capsys.readouterr()
    # Check that CSV output contains cost values computed with custom pricing
    assert "Estimated Cost (USD)" in captured.out
    assert "TOTAL" in captured.out


def test_cli_date_filters(mock_brain_dir: Path, monkeypatch, capsys):
    """Verify that start-date and end-date filters are applied correctly."""
    # Filter to only get June 14 data (June 13 data is excluded)
    test_args = [
        "token-tracker",
        "--logs-dir",
        str(mock_brain_dir),
        "--start-date",
        "2026-06-14",
        "--format",
        "csv",
    ]
    monkeypatch.setattr(sys, "argv", test_args)

    main()

    captured = capsys.readouterr()
    # CSV should contain June 14, but NOT June 13
    assert "2026-06-14" in captured.out
    assert "2026-06-13" not in captured.out


def test_cli_watch_not_tty(mock_brain_dir: Path, monkeypatch, capsys):
    """Verify watch mode fails gracefully when stdout is not a TTY."""
    test_args = ["token-tracker", "--logs-dir", str(mock_brain_dir), "--watch"]
    monkeypatch.setattr(sys, "argv", test_args)

    # Force isatty to return False to simulate non-interactive piping
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "Error: Watch mode requires an interactive TTY" in captured.err


def test_cli_no_data(tmp_path: Path, monkeypatch, capsys):
    """Verify CLI exits cleanly with warning message when no log files are found."""
    # Empty temp directory has no logs
    test_args = ["token-tracker", "--logs-dir", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", test_args)

    with pytest.raises(SystemExit) as exc:
        main()

    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "No log data found or matches filters." in captured.out

