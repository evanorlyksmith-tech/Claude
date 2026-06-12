---
name: mythos-wall-street-analyst
description: Install and run the Mythos Wall Street Analyst app — a dark Bloomberg-terminal-style stock dashboard with a Claude-powered analyst (memo + chat), yfinance data, FRED macro, and TradingView lightweight-charts. Use when the user says "set up mythos wall street analyst", "install the wall street analyst app", "mythos terminal", "build my bloomberg terminal", or wants the stock analyst dashboard running on their machine.
---

# Mythos Wall Street Analyst — Installer Skill

This skill installs a complete, ready-to-run web app:

- **Backend:** Python + FastAPI, single `main.py`
- **Frontend:** single `index.html` (vanilla JS + lightweight-charts from CDN)
- **Data:** yfinance (prices, fundamentals, news) + fredapi (Fed macro data)
- **Brain:** Anthropic API, model `claude-fable-5` — writes ruthless analyst memos and answers questions about any ticker

All app files ship with this skill in the `files/` directory. **Do not regenerate or rewrite them — copy them as-is.** They are tested and working.

## Installation steps

Follow these steps in order. Tell the user what you're doing at each step.

### 1. Create the project folder

Ask the user where they want the app (default: `~/Desktop/Wall Street Analyst`). Then copy everything from this skill's `files/` directory into it:

```bash
mkdir -p "<target>"
cp <skill-dir>/files/main.py <skill-dir>/files/index.html <skill-dir>/files/requirements.txt <skill-dir>/files/README.md "<target>/"
cp <skill-dir>/files/.env.example "<target>/.env"
```

### 2. Set up Python environment

```bash
cd "<target>"
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Requires Python 3.10+. If `python3` is missing, stop and tell the user to install Python first.

### 3. Collect API keys

Ask the user for two keys and write them into `<target>/.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
FRED_API_KEY=...
```

- **Anthropic API key** — https://platform.claude.com → API Keys (paid, powers the Memo + Chat tabs)
- **FRED API key** — https://fred.stlouisfed.org/docs/api/api_key.html (free, powers the macro box)

If the user only has the Anthropic key, proceed anyway — the app degrades gracefully: charts, metrics, and news work without FRED; only the macro box shows an error.

### 4. Launch

```bash
cd "<target>"
.venv/bin/uvicorn main:app --port 8000
```

Then open http://127.0.0.1:8000 in the browser (run `open http://127.0.0.1:8000` on macOS).

### 5. Verify

- The app loads with NVDA, TSLA, PLTR in the watchlist and a 1-year candlestick chart.
- `curl -s http://127.0.0.1:8000/api/macro` returns Fed funds / 10Y / CPI / unemployment numbers.
- Click **▶ RUN ANALYST** on the Memo tab — a markdown memo with a rating, bull case, three red flags, and a verdict should render in ~20 seconds.

## Usage (after install)

- Type any ticker (AMD, MSFT, ...) in the top bar → it's validated via yfinance and added to the watchlist.
- **Memo tab:** one-click analyst report. RED FLAGS render in red.
- **Chat tab:** argue with the analyst — it answers from the loaded ticker's live fundamentals, macro data, and headlines, not from memory.

## Troubleshooting

- **Port 8000 busy:** run with `--port 8001` and open that instead.
- **Memo/Chat returns 503:** `ANTHROPIC_API_KEY` missing or empty in `.env`.
- **Macro box error:** `FRED_API_KEY` missing or invalid.
- **Empty chart / 404:** ticker has no Yahoo Finance data — try the exchange suffix (e.g. `ASML.AS`).

## Reference

`PROMPT.md` next to this file contains the original one-shot build prompt that generated this entire app — included so readers can study it or rebuild from scratch.
