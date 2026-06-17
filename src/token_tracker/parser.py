"""Log parsing module to scan, parse, and analyze Antigravity transcript files."""

from datetime import datetime
import json
import logging
from pathlib import Path
from typing import Dict, Generator, List, Optional, Set, Tuple

from token_tracker.estimator import calculate_usage, estimate_tokens
from token_tracker.models import ConversationStep, ModelPricing, TokenUsage

logger = logging.getLogger(__name__)


def parse_timestamp(ts_str: str) -> datetime:
    """Parses ISO timestamp strings into datetime objects.

    Handles Z suffix and timezone offsets.
    """
    # Replace 'Z' with UTC offset if present
    if ts_str.endswith("Z"):
        ts_str = ts_str[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(ts_str)
    except ValueError:
        # Fallback to current time if parsing fails
        return datetime.utcnow()


def format_step_text(step: ConversationStep) -> str:
    """Formats a conversation step into its text representation for history concatenation."""
    parts = []
    # Include source and type metadata as it would be formatted in context
    parts.append(f"[{step.source} - {step.step_type}]")
    if step.thinking:
        parts.append(f"Thinking: {step.thinking}")
    if step.content:
        parts.append(step.content)
    if step.tool_calls:
        parts.append(json.dumps(step.tool_calls))
    return "\n".join(parts)


class ConversationLogState:
    """Tracks the state of a single conversation log file for incremental parsing.

    Attributes:
        file_path: Path to the transcript.jsonl file.
        last_modified: Last modified time of the file.
        last_size: Last size of the file in bytes.
        last_offset: Byte offset in the file where parsing last stopped.
        steps: Chronologically sorted list of steps parsed so far.
        token_usage: Cumulative token usage of LLM calls in this conversation.
        step_usages: Mapping of step_index to TokenUsage.
    """

    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.last_modified: float = 0.0
        self.last_size: int = 0
        self.last_offset: int = 0
        self.steps: List[ConversationStep] = []
        self.step_usages: Dict[int, TokenUsage] = {}
        self.token_usage: TokenUsage = TokenUsage()

    def reset(self):
        """Resets the state of the conversation log."""
        self.last_modified = 0.0
        self.last_size = 0
        self.last_offset = 0
        self.steps.clear()
        self.step_usages.clear()
        self.token_usage = TokenUsage()

    def parse_new_lines(self, pricing: ModelPricing, chars_per_token: float = 3.5) -> bool:
        """Parses new lines in the file incrementally, updates steps and usage.

        Returns:
            True if new steps were parsed/updated, False otherwise.
        """
        if not self.file_path.exists():
            self.reset()
            return False

        stat = self.file_path.stat()
        mtime = stat.st_mtime
        size = stat.st_size

        # If file truncated, reset and parse from start
        if size < self.last_size:
            self.reset()

        # If size and mtime haven't changed, no new data
        if size == self.last_size and mtime == self.last_modified and self.last_size > 0:
            return False

        new_steps: List[ConversationStep] = []
        bytes_read = self.last_offset

        try:
            with open(self.file_path, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(self.last_offset)
                line = f.readline()
                while line:
                    bytes_read += len(line.encode("utf-8"))
                    line_str = line.strip()
                    if line_str:
                        try:
                            data = json.loads(line_str)
                            step = ConversationStep(
                                step_index=data.get("step_index", 0),
                                source=data.get("source", "UNKNOWN"),
                                step_type=data.get("type", "UNKNOWN"),
                                created_at=parse_timestamp(data.get("created_at", "")),
                                content=data.get("content", ""),
                                thinking=data.get("thinking"),
                                tool_calls=data.get("tool_calls", []),
                                raw_size_bytes=len(line.encode("utf-8")),
                            )
                            new_steps.append(step)
                        except json.JSONDecodeError:
                            # Skip malformed json lines
                            pass
                    line = f.readline()
        except OSError:
            # Handle Windows file locks / read errors gracefully
            return False

        if not new_steps:
            self.last_modified = mtime
            self.last_size = size
            self.last_offset = bytes_read
            return False

        # Add new steps and sort by index
        self.steps.extend(new_steps)
        self.steps.sort(key=lambda s: s.step_index)

        # Update file state pointers
        self.last_modified = mtime
        self.last_size = size
        self.last_offset = bytes_read

        # Re-evaluate the token usage of this conversation
        self._recalculate_usage(pricing, chars_per_token)
        return True

    def _recalculate_usage(self, pricing: ModelPricing, chars_per_token: float):
        """Recalculates the token usage for all PLANNER_RESPONSE steps chronologically."""
        self.step_usages.clear()
        self.token_usage = TokenUsage()

        history_texts: List[str] = []

        for step in self.steps:
            step_text = format_step_text(step)

            if step.step_type == "PLANNER_RESPONSE":
                # Prompt context is the concatenation of all previous steps
                prompt_text = "\n".join(history_texts)
                # Output text is the model response
                response_text = ""
                if step.thinking:
                    response_text += f"Thinking: {step.thinking}\n"
                if step.content:
                    response_text += step.content
                if step.tool_calls:
                    response_text += "\n" + json.dumps(step.tool_calls)

                usage = calculate_usage(
                    prompt_text, response_text, pricing, chars_per_token
                )
                self.step_usages[step.step_index] = usage
                self.token_usage += usage

            # Add this step's full text to the history for subsequent steps
            history_texts.append(step_text)


class LogParser:
    """Manages parsing of logs from a workspace/brain directory.

    Attributes:
        brain_dir: Directory containing conversation subfolders.
        pricing: Model pricing configuration.
        chars_per_token: Heuristic ratio of characters per token.
        conversations: Dictionary mapping conversation folder name to state.
    """

    def __init__(
        self,
        brain_dir: Path,
        pricing: ModelPricing,
        chars_per_token: float = 3.5,
    ):
        self.brain_dir = Path(brain_dir)
        self.pricing = pricing
        self.chars_per_token = chars_per_token
        self.conversations: Dict[str, ConversationLogState] = {}

    def scan_directories(self) -> Set[Path]:
        """Finds all transcript.jsonl log files recursively under brain_dir."""
        found_files: Set[Path] = set()
        if not self.brain_dir.exists():
            return found_files

        try:
            # Look for *.jsonl files named transcript.jsonl under the brain_dir
            for p in self.brain_dir.rglob("transcript.jsonl"):
                if p.is_file():
                    found_files.add(p)
        except OSError:
            # Handle permissions errors gracefully
            pass

        return found_files

    def parse_all(self) -> Tuple[Dict[str, ConversationLogState], bool]:
        """Scans directories and processes all new changes.

        Returns:
            A tuple of (conversations dict, whether any changes occurred).
        """
        log_files = self.scan_directories()
        changes_detected = False

        # Remove conversations whose files no longer exist
        existing_keys = list(self.conversations.keys())
        for key in existing_keys:
            state = self.conversations[key]
            if state.file_path not in log_files:
                del self.conversations[key]
                changes_detected = True

        # Process log files
        for filepath in log_files:
            # Conversation ID is typically the folder name (three levels up from the log file)
            conv_id = filepath.parent.parent.parent.name
            if conv_id not in self.conversations:
                self.conversations[conv_id] = ConversationLogState(filepath)
                changes_detected = True

            state = self.conversations[conv_id]
            updated = state.parse_new_lines(self.pricing, self.chars_per_token)
            if updated:
                changes_detected = True

        return self.conversations, changes_detected
