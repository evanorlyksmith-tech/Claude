"""Mythos Wall Street Analyst — FastAPI backend."""
import json
import os
import time

import pandas as pd
import yfinance as yf
from anthropic import Anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fredapi import Fred
from pydantic import BaseModel

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
FRED_API_KEY = os.getenv("FRED_API_KEY")

MODEL = "claude-fable-5"

ANALYST_PROMPT = (
    "You are a ruthless senior Wall Street analyst. Using the data below, "
    "write a memo: Rating X/10, Bull Case (3 bullets), RED FLAGS (exactly 3, "
    "be specific with numbers), Macro Context (2 sentences), Verdict: "
    "Buy/Hold/Sell + one-line reason. No hedging. Recent headlines: "
    "{news_json} — factor sentiment into your red flags if relevant. "
    "Data: {fundamentals_json} {macro_json}"
)

app = FastAPI(title="Mythos Wall Street Analyst")

anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else None
fred_client = Fred(api_key=FRED_API_KEY) if FRED_API_KEY else None

_macro_cache = {"data": None, "ts": 0.0}
MACRO_TTL = 3600  # 1h


# ---------------------------------------------------------------- helpers

def _num(value):
    """Return value only if it is a usable number, else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and value == value:  # NaN-safe
        return round(float(value), 6)
    return None


def get_fundamentals(ticker: str) -> dict:
    t = yf.Ticker(ticker)
    try:
        info = t.info or {}
    except Exception:
        info = {}

    price = _num(info.get("currentPrice"))
    if price is None:
        try:
            price = _num(t.fast_info["last_price"])
        except Exception:
            price = None

    return {
        "ticker": ticker,
        "name": info.get("shortName") or info.get("longName") or ticker,
        "price": price,
        "previous_close": _num(info.get("previousClose")),
        "pe": _num(info.get("trailingPE")),
        "forward_pe": _num(info.get("forwardPE")),
        "ps": _num(info.get("priceToSalesTrailing12Months")),
        "gross_margin": _num(info.get("grossMargins")),
        "net_margin": _num(info.get("profitMargins")),
        "revenue_growth": _num(info.get("revenueGrowth")),
        "debt_to_equity": _num(info.get("debtToEquity")),
        "short_percent_of_float": _num(info.get("shortPercentOfFloat")),
        "week52_low": _num(info.get("fiftyTwoWeekLow")),
        "week52_high": _num(info.get("fiftyTwoWeekHigh")),
        "market_cap": _num(info.get("marketCap")),
    }


def get_history(ticker: str) -> dict:
    t = yf.Ticker(ticker)
    hist = t.history(period="1y", interval="1d")
    if hist is None or hist.empty:
        raise HTTPException(status_code=404, detail=f"No price data for '{ticker}'")

    hist = hist.dropna(subset=["Open", "High", "Low", "Close"])
    ma50 = hist["Close"].rolling(50).mean()
    ma200 = hist["Close"].rolling(200).mean()

    candles, volume, ma50_pts, ma200_pts = [], [], [], []
    for idx, row in hist.iterrows():
        day = idx.strftime("%Y-%m-%d")
        candles.append({
            "time": day,
            "open": round(float(row["Open"]), 4),
            "high": round(float(row["High"]), 4),
            "low": round(float(row["Low"]), 4),
            "close": round(float(row["Close"]), 4),
        })
        vol = row.get("Volume")
        volume.append({
            "time": day,
            "value": float(vol) if pd.notna(vol) else 0.0,
            "up": bool(row["Close"] >= row["Open"]),
        })
        if pd.notna(ma50.loc[idx]):
            ma50_pts.append({"time": day, "value": round(float(ma50.loc[idx]), 4)})
        if pd.notna(ma200.loc[idx]):
            ma200_pts.append({"time": day, "value": round(float(ma200.loc[idx]), 4)})

    return {"candles": candles, "volume": volume, "ma50": ma50_pts, "ma200": ma200_pts}


def get_news(ticker: str, limit: int = 8) -> list:
    t = yf.Ticker(ticker)
    try:
        raw = t.news or []
    except Exception:
        raw = []

    items = []
    for entry in raw:
        # yfinance >= 0.2.50 nests everything under "content";
        # older versions are flat. Support both.
        content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
        title = content.get("title")
        if not title:
            continue
        provider = content.get("provider")
        publisher = (
            (provider or {}).get("displayName")
            if isinstance(provider, dict)
            else content.get("publisher")
        )
        link = None
        for key in ("canonicalUrl", "clickThroughUrl"):
            url_obj = content.get(key)
            if isinstance(url_obj, dict) and url_obj.get("url"):
                link = url_obj["url"]
                break
        if not link:
            link = content.get("link")

        published = content.get("pubDate") or content.get("displayTime")
        if not published and content.get("providerPublishTime"):
            published = int(content["providerPublishTime"])

        items.append({
            "title": title,
            "publisher": publisher or "Unknown",
            "published": published,
            "link": link,
        })
        if len(items) >= limit:
            break
    return items


def get_macro() -> dict:
    now = time.time()
    if _macro_cache["data"] is not None and now - _macro_cache["ts"] < MACRO_TTL:
        return _macro_cache["data"]

    if fred_client is None:
        raise HTTPException(status_code=503, detail="FRED_API_KEY not configured")

    def latest(series_id):
        s = fred_client.get_series(series_id).dropna()
        return (round(float(s.iloc[-1]), 2), s.index[-1].strftime("%Y-%m-%d")) if len(s) else (None, None)

    fed_funds, ff_date = latest("FEDFUNDS")
    ten_year, ty_date = latest("DGS10")
    unemployment, un_date = latest("UNRATE")

    cpi_yoy, cpi_date = None, None
    try:
        cpi = fred_client.get_series("CPIAUCSL").dropna()
        if len(cpi) >= 13:
            cpi_yoy = round((float(cpi.iloc[-1]) / float(cpi.iloc[-13]) - 1) * 100, 2)
            cpi_date = cpi.index[-1].strftime("%Y-%m-%d")
    except Exception:
        pass

    data = {
        "fed_funds_rate": {"value": fed_funds, "date": ff_date, "unit": "%"},
        "ten_year_yield": {"value": ten_year, "date": ty_date, "unit": "%"},
        "cpi_yoy": {"value": cpi_yoy, "date": cpi_date, "unit": "%"},
        "unemployment": {"value": unemployment, "date": un_date, "unit": "%"},
    }
    _macro_cache["data"] = data
    _macro_cache["ts"] = now
    return data


def build_context(ticker: str) -> dict:
    fundamentals = get_fundamentals(ticker)
    try:
        macro = get_macro()
    except HTTPException:
        macro = {"error": "macro data unavailable"}
    news = [{"title": n["title"], "publisher": n["publisher"]} for n in get_news(ticker)]
    return {"fundamentals": fundamentals, "macro": macro, "news": news}


def require_anthropic():
    if anthropic_client is None:
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY not configured")


# ---------------------------------------------------------------- endpoints

class AnalyzeRequest(BaseModel):
    ticker: str


class ChatRequest(BaseModel):
    ticker: str
    messages: list[dict]


@app.get("/")
def index():
    return FileResponse(os.path.join(os.path.dirname(__file__), "index.html"))


@app.get("/api/stock/{ticker}")
def stock(ticker: str):
    ticker = ticker.strip().upper()
    history = get_history(ticker)  # raises 404 for unknown tickers
    return {"ticker": ticker, "fundamentals": get_fundamentals(ticker), **history}


@app.get("/api/news/{ticker}")
def news(ticker: str):
    return {"ticker": ticker.strip().upper(), "news": get_news(ticker.strip().upper())}


@app.get("/api/macro")
def macro():
    return get_macro()


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    require_anthropic()
    ticker = req.ticker.strip().upper()
    ctx = build_context(ticker)
    prompt = ANALYST_PROMPT.format(
        news_json=json.dumps(ctx["news"]),
        fundamentals_json=json.dumps(ctx["fundamentals"]),
        macro_json=json.dumps(ctx["macro"]),
    )
    response = anthropic_client.messages.create(
        model=MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    memo = "".join(b.text for b in response.content if b.type == "text")
    return {"ticker": ticker, "memo": memo}


@app.post("/api/chat")
def chat(req: ChatRequest):
    require_anthropic()
    ticker = req.ticker.strip().upper()
    ctx = build_context(ticker)
    system = (
        "You are a ruthless senior Wall Street analyst. No hedging. Be direct, "
        "specific, and cite numbers from the data when relevant. The user is "
        f"asking about {ticker}. Current data:\n"
        f"Fundamentals: {json.dumps(ctx['fundamentals'])}\n"
        f"Macro: {json.dumps(ctx['macro'])}\n"
        f"Recent headlines: {json.dumps(ctx['news'])}"
    )
    messages = [
        {"role": m["role"], "content": m["content"]}
        for m in req.messages
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]
    if not messages:
        raise HTTPException(status_code=400, detail="messages must contain at least one user message")

    response = anthropic_client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=system,
        messages=messages,
    )
    reply = "".join(b.text for b in response.content if b.type == "text")
    return {"ticker": ticker, "reply": reply}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
