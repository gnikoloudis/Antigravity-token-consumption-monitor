"""Shared test fixtures and setup for the token tracker test suite."""

import json
from pathlib import Path
import pytest


@pytest.fixture
def mock_brain_dir(tmp_path: Path) -> Path:
    """Creates a temporary mock brain logs directory with sample conversations."""
    # Conversation 1: 3 steps, 1 LLM call
    conv1_dir = tmp_path / "conv-uuid-1" / ".system_generated" / "logs"
    conv1_dir.mkdir(parents=True)
    conv1_file = conv1_dir / "transcript.jsonl"

    steps1 = [
        {
            "step_index": 0,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "created_at": "2026-06-13T10:00:00Z",
            "content": "Hello world",
        },
        {
            "step_index": 1,
            "source": "SYSTEM",
            "type": "CONVERSATION_HISTORY",
            "created_at": "2026-06-13T10:00:01Z",
            "content": "History summary",
        },
        {
            "step_index": 2,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-06-13T10:00:05Z",
            "thinking": "Let's list directory",
            "tool_calls": [
                {
                    "name": "list_dir",
                    "args": {"DirectoryPath": "d:\\projects"},
                }
            ],
        },
    ]

    with open(conv1_file, "w", encoding="utf-8") as f:
        for s in steps1:
            f.write(json.dumps(s) + "\n")

    # Conversation 2: 5 steps, 2 LLM calls, spans two days
    conv2_dir = tmp_path / "conv-uuid-2" / ".system_generated" / "logs"
    conv2_dir.mkdir(parents=True)
    conv2_file = conv2_dir / "transcript.jsonl"

    steps2 = [
        {
            "step_index": 0,
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "created_at": "2026-06-13T23:59:00Z",
            "content": "Task starts",
        },
        {
            "step_index": 1,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-06-13T23:59:10Z",
            "thinking": "Thinking step 1",
            "content": "Doing step 1",
        },
        {
            "step_index": 2,
            "source": "MODEL",
            "type": "RUN_COMMAND",
            "created_at": "2026-06-14T00:00:01Z",  # Next day
            "content": "Command output here",
        },
        {
            "step_index": 3,
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-06-14T00:00:10Z",
            "thinking": "Thinking step 2",
            "content": "Completed task",
        },
    ]

    with open(conv2_file, "w", encoding="utf-8") as f:
        for s in steps2:
            f.write(json.dumps(s) + "\n")

    return tmp_path
