# Token Consumption Tracker

A professional, high-performance command-line utility to monitor and analyze token consumption and cost metrics from Antigravity IDE brain logs.

It computes **accurate context window tokens** by simulating the chronological, quadratic growth of conversation histories sent to the LLM (where the entire transcript is re-submitted at each model step).

---

## Features

- **Quadratic History Emulation**: Computes actual LLM billing usage instead of simple static log sizing.
- **Continuous Watch Mode (`--watch`)**: Monitor your active agent conversations in real-time on a live console dashboard with auto-updating metrics.
- **Flexible Filters**: Filter by start date and end date.
- **Custom Pricing Configurations**: Use pricing presets for Gemini Flash/Pro or define your own rates.
- **Multi-Format Export**: Output structured reports to console tables, Markdown documents, or CSV sheets.
- **Zero-Flicker Rich Terminal UI**: High-fidelity box drawing tables and layout styling.
---
<img width="995" height="508" alt="image" src="https://github.com/user-attachments/assets/31c6f801-3ae2-4523-8f67-d969a73919da" />
---

## Installation

This project is configured using modern packaging standards. We recommend using `uv` to manage the environment and run the application.

1. Clone or copy the project to your workspace:
   ```powershell
   cd d:\Python_Projects\Token_consumption
   ```

2. Install the package in editable mode with development dependencies:
   ```powershell
   uv pip install -e .[dev]
   ```

---

## CLI Usage

### Static Daily Reports

Run a standard daily report against your brain logs directory:
```powershell
# Run using default settings (Gemini Flash pricing, Console Table output)
.venv\Scripts\python -m src.token_tracker.cli --logs-dir C:\Users\georg\.gemini\antigravity-ide\brain
```

### Continuous Real-Time Watch Mode

Monitor logs in real-time as the agent works:
```powershell
.venv\Scripts\python -m src.token_tracker.cli --logs-dir C:\Users\georg\.gemini\antigravity-ide\brain --watch
```
*Note: Press `Ctrl+C` to exit watch mode and return to your terminal.*

---

## Command Line Arguments

| Argument | Type | Default | Description |
| :--- | :---: | :---: | :--- |
| `--logs-dir` | Path | `C:\Users\xxxxx\.gemini\antigravity-ide\brain` | Directory containing conversation logs. |
| `--start-date` | Date | `None` | Filter logs starting from YYYY-MM-DD. |
| `--end-date` | Date | `None` | Filter logs up to YYYY-MM-DD. |
| `--chars-per-token` | Float | `3.5` | Ratio of characters per token (lower values represent higher token density). |
| `--pricing` | Choice | `gemini-flash` | Pricing preset: `gemini-flash`, `gemini-pro`, `custom`. |
| `--input-rate` | Float | Preset Rate | Price in USD per 1,000,000 input tokens. |
| `--output-rate` | Float | Preset Rate | Price in USD per 1,000,000 output tokens. |
| `--format` | Choice | `table` | Output format: `table`, `markdown`, `csv`. |
| `--output` | Path | `None` | Save the formatted report to a file path. |
| `--watch`, `-w` | Flag | `False` | Run continuously and display a live updating terminal dashboard. |

---

## Pricing Presets (Per Million Tokens)

- **`gemini-flash`**: Input: $0.075 / million | Output: $0.30 / million
- **`gemini-pro`**: Input: $1.25 / million | Output: $5.00 / million
- **`custom`**: User-defined input and output rates via `--input-rate` and `--output-rate`.

---

## Development & Testing

Run the automated test suite and check code coverage:
```powershell
# Run tests
.venv\Scripts\pytest -v

# Run tests with terminal coverage breakdown
.venv\Scripts\pytest --cov=token_tracker --cov-report=term-missing
```
The codebase targets and maintains an overall coverage above **80%**.
