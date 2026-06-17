"""Unit tests for the log parsing and history compilation module."""

import json
from pathlib import Path

from token_tracker.models import ModelPricing
from token_tracker.parser import LogParser


def test_scan_directories(mock_brain_dir: Path):
    """Verify that rglob successfully finds both transcript files."""
    pricing = ModelPricing("test", 1.0, 1.0)
    parser = LogParser(mock_brain_dir, pricing)
    files = parser.scan_directories()

    assert len(files) == 2
    filenames = {f.name for f in files}
    assert filenames == {"transcript.jsonl"}


def test_parse_all_and_quadratic_history(mock_brain_dir: Path):
    """Test full log parsing and quadratic history context reconstruction."""
    pricing = ModelPricing(
        name="test-pricing",
        input_cost_per_million=1.0,
        output_cost_per_million=2.0,
    )
    # Using a 1 char per token ratio for easy testing assertion math
    parser = LogParser(mock_brain_dir, pricing, chars_per_token=1.0)

    conversations, changes = parser.parse_all()

    assert changes is True
    assert len(conversations) == 2
    assert "conv-uuid-1" in conversations
    assert "conv-uuid-2" in conversations

    # Verify conv-uuid-1 details
    conv1 = conversations["conv-uuid-1"]
    assert len(conv1.steps) == 3
    assert len(conv1.step_usages) == 1  # 1 LLM call at step 2

    # In conv-uuid-1, prompt context consists of step 0 and step 1.
    # Step 0 text: "[USER_EXPLICIT - USER_INPUT]\nHello world" (len: 40)
    # Step 1 text: "[SYSTEM - CONVERSATION_HISTORY]\nHistory summary" (len: 47)
    # prompt length: 40 + 1 (newline separator) + 47 = 88.
    # response text: "Thinking: Let's list directory\n[{\"name\": \"list_dir\", \"args\": {\"DirectoryPath\": \"d:\\\\projects\"}}]" (approx 98 chars)
    # Let's verify input tokens computed is around 88.
    step2_usage = conv1.step_usages[2]
    assert step2_usage.input_tokens == 88
    assert step2_usage.output_tokens > 0
    assert step2_usage.cost > 0


def test_incremental_parsing(mock_brain_dir: Path):
    """Verify that incremental parser reads only new lines on modification."""
    pricing = ModelPricing("test", 1.0, 1.0)
    parser = LogParser(mock_brain_dir, pricing, chars_per_token=1.0)

    # First parse
    conversations, changes = parser.parse_all()
    assert changes is True
    conv1 = conversations["conv-uuid-1"]
    initial_step_count = len(conv1.steps)
    assert initial_step_count == 3

    # Add a new step to conv1
    conv1_file = (
        mock_brain_dir
        / "conv-uuid-1"
        / ".system_generated"
        / "logs"
        / "transcript.jsonl"
    )
    new_step = {
        "step_index": 3,
        "source": "SYSTEM",
        "type": "TOOL_OUTPUT",
        "created_at": "2026-06-13T10:00:10Z",
        "content": "Directory files list",
    }
    with open(conv1_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(new_step) + "\n")

    # Second parse - should detect change incrementally
    conversations, changes = parser.parse_all()
    assert changes is True
    assert len(conv1.steps) == 4
    assert conv1.steps[-1].step_type == "TOOL_OUTPUT"
    assert conv1.steps[-1].content == "Directory files list"


def test_parser_malformed_json(tmp_path: Path):
    """Verify that JSON decoding failures are skipped gracefully without crash."""
    conv_dir = tmp_path / "conv-uuid-bad" / ".system_generated" / "logs"
    conv_dir.mkdir(parents=True)
    conv_file = conv_dir / "transcript.jsonl"

    lines = [
        json.dumps({
            "step_index": 0,
            "source": "USER",
            "type": "USER_INPUT",
            "created_at": "2026-06-13T10:00:00Z",
            "content": "Valid line 1",
        }),
        "INVALID JSON CONTENT }!!{",
        json.dumps({
            "step_index": 1,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-06-13T10:00:05Z",
            "content": "Valid line 2",
        }),
    ]
    conv_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    pricing = ModelPricing("test", 1.0, 1.0)
    parser = LogParser(tmp_path, pricing)
    conversations, changes = parser.parse_all()

    assert "conv-uuid-bad" in conversations
    conv = conversations["conv-uuid-bad"]
    # Verify that only the 2 valid JSON steps were kept, skipping the bad line
    assert len(conv.steps) == 2
    assert conv.steps[0].content == "Valid line 1"
    assert conv.steps[1].content == "Valid line 2"


def test_parser_out_of_order_steps(tmp_path: Path):
    """Verify that steps logged out-of-order are sorted chronologically by step_index."""
    conv_dir = tmp_path / "conv-uuid-sort" / ".system_generated" / "logs"
    conv_dir.mkdir(parents=True)
    conv_file = conv_dir / "transcript.jsonl"

    steps = [
        {
            "step_index": 2,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-06-13T10:00:10Z",
            "content": "Step index 2 (written first)",
        },
        {
            "step_index": 1,
            "source": "USER",
            "type": "USER_INPUT",
            "created_at": "2026-06-13T10:00:00Z",
            "content": "Step index 1 (written second)",
        },
    ]

    with open(conv_file, "w", encoding="utf-8") as f:
        for s in steps:
            f.write(json.dumps(s) + "\n")

    pricing = ModelPricing("test", 1.0, 1.0)
    parser = LogParser(tmp_path, pricing)
    conversations, _ = parser.parse_all()

    conv = conversations["conv-uuid-sort"]
    assert len(conv.steps) == 2
    # Ensure they were sorted by step_index: step_index 1 first, then step_index 2
    assert conv.steps[0].step_index == 1
    assert conv.steps[1].step_index == 2


def test_parser_file_truncation(tmp_path: Path):
    """Verify that file truncation (shrink in size) resets parser offset and re-reads."""
    conv_dir = tmp_path / "conv-uuid-trunc" / ".system_generated" / "logs"
    conv_dir.mkdir(parents=True)
    conv_file = conv_dir / "transcript.jsonl"

    step0 = {"step_index": 0, "source": "U", "type": "UI", "created_at": "2026-06-13T10:00:00Z", "content": "Line 0"}
    step1 = {"step_index": 1, "source": "M", "type": "PR", "created_at": "2026-06-13T10:00:01Z", "content": "Line 1"}

    # Write initially
    conv_file.write_text(json.dumps(step0) + "\n" + json.dumps(step1) + "\n", encoding="utf-8")

    pricing = ModelPricing("test", 1.0, 1.0)
    parser = LogParser(tmp_path, pricing)
    parser.parse_all()

    conv = parser.conversations["conv-uuid-trunc"]
    assert len(conv.steps) == 2

    # Truncate file - rewrite to only contain step0
    conv_file.write_text(json.dumps(step0) + "\n", encoding="utf-8")

    # Re-parse - should detect truncation, reset offsets, and have only 1 step
    parser.parse_all()
    assert len(conv.steps) == 1
    assert conv.steps[0].content == "Line 0"


def test_parser_file_read_error(tmp_path: Path, monkeypatch):
    """Verify that file read OSError is caught and returns False gracefully."""
    conv_dir = tmp_path / "conv-uuid-err" / ".system_generated" / "logs"
    conv_dir.mkdir(parents=True)
    conv_file = conv_dir / "transcript.jsonl"
    conv_file.write_text(json.dumps({"step_index": 0}), encoding="utf-8")

    pricing = ModelPricing("test", 1.0, 1.0)
    parser = LogParser(tmp_path, pricing)

    # Mock builtins.open to raise PermissionError/OSError
    def mock_open_raise(*args, **kwargs):
        raise OSError("Permission denied / Locked file")

    import builtins
    monkeypatch.setattr(builtins, "open", mock_open_raise)

    conversations, changes = parser.parse_all()
    # Should complete without raising exception
    assert "conv-uuid-err" in conversations
    assert len(conversations["conv-uuid-err"].steps) == 0

