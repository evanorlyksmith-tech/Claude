# Mythos Wall Street Analyst

A dark, Bloomberg-terminal-style stock dashboard with a Claude-powered analyst.

- **Backend:** Python + FastAPI (`main.py`)
- **Frontend:** single `index.html` (vanilla JS + TradingView lightweight-charts via CDN)
- **Data:** [yfinance](https://github.com/ranaroussi/yfinance) for prices, fundamentals & news; [fredapi](https://github.com/mortada/fredapi) for Fed macro data
- **Brain:** Anthropic API (`claude-fable-5`) — writes ruthless analyst memos and answers questions about any ticker

## Features

- **Watchlist + 1-year candlestick chart** with MA50 / MA200 overlays and volume.
- **Key metrics** — P/E, P/S, margins, revenue growth, debt/equity, short interest, 52-week range.
- **Macro box** — Fed funds rate, 10-year yield, CPI YoY, unemployment (via FRED).
- **News wire** — recent headlines per ticker.
- **Memo tab** — one-click analyst report: rating, bull case, three red flags, verdict.
- **Chat tab** — argue with the analyst; it answers from the loaded ticker's live data, not from memory.

## Quick start

Requires Python 3.10+.

```bash
# 1. Install dependencies
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Configure API keys
cp .env.example .env
# then edit .env and fill in ANTHROPIC_API_KEY (and optionally FRED_API_KEY)

# 3. Launch
.venv/bin/uvicorn main:app --port 8000
```

Open http://127.0.0.1:8000 in your browser.

## API keys

| Key | Required | Powers | Where to get it |
| --- | --- | --- | --- |
| `ANTHROPIC_API_KEY` | Yes (for Memo/Chat) | Memo + Chat tabs | https://platform.claude.com → API Keys |
| `FRED_API_KEY` | Optional | Macro box | https://fred.stlouisfed.org/docs/api/api_key.html |

The app degrades gracefully: charts, metrics, and news work without FRED — only the macro box shows an error.

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| GET | `/` | Serves the dashboard |
| GET | `/api/stock/{ticker}` | Fundamentals + 1y candles, volume, MA50/MA200 |
| GET | `/api/news/{ticker}` | Recent headlines |
| GET | `/api/macro` | Fed funds / 10Y / CPI YoY / unemployment |
| POST | `/api/analyze` | Generate the analyst memo |
| POST | `/api/chat` | Chat with the analyst about a ticker |

## Troubleshooting

- **Port 8000 busy:** run with `--port 8001` and open that instead.
- **Memo/Chat returns 503:** `ANTHROPIC_API_KEY` missing or empty in `.env`.
- **Macro box error:** `FRED_API_KEY` missing or invalid.
- **Empty chart / 404:** ticker has no Yahoo Finance data — try the exchange suffix (e.g. `ASML.AS`).
