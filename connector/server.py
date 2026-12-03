"""
Golu Bhai Connector — MCP server
Trading market analysis tools for Muse:
  - analyze_next_candle(pair): analyse closed 1-minute candles and give a
    CALL / PUT / NO TRADE view for the next candle, with reasons and a score.
  - signal_history(limit): show the recent signals this server produced.
  - list_pairs(): the supported forex pairs.

Data: Yahoo Finance public chart feed (read-only, no login, no broker).
Analysis is educational only — not financial advice, no profit guarantee.
No trade execution of any kind.
"""

import json
import os
import time
from datetime import datetime, timezone

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Golu Bhai", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))

PAIRS = {
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "USDJPY": "JPY=X",
    "GBPJPY": "GBPJPY=X",
    "EURJPY": "EURJPY=X",
    "AUDUSD": "AUDUSD=X",
    "USDCHF": "CHF=X",
    "USDCAD": "CAD=X",
    "EURGBP": "EURGBP=X",
}

HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "signals_log.json")
HISTORY_MAX = 200


# ---------- data ----------

def fetch_candles(symbol: str, interval: str = "1m", rng: str = "1d"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or None
    verify = os.environ.get("SSL_CERT_FILE") or True
    with httpx.Client(trust_env=False, timeout=20, proxy=proxy, verify=verify) as client:
        r = client.get(
            url,
            params={"interval": interval, "range": rng},
            headers={"User-Agent": "Mozilla/5.0"},
        )
    r.raise_for_status()
    result = r.json()["chart"]["result"][0]
    ts = result["timestamp"]
    q = result["indicators"]["quote"][0]
    candles = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        candles.append({"t": int(t), "o": o, "h": h, "l": l, "c": c})
    # Drop the still-forming last candle: keep only candles whose minute has ended.
    now = int(time.time())
    candles = [cd for cd in candles if cd["t"] + 60 <= now]
    return candles


# ---------- indicators ----------

def ema(values, period):
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    e = sum(values[:period]) / period
    for v in values[period:]:
        e = v * k + e * (1 - k)
    return e


def rsi(closes, period=14):
    if len(closes) <= period:
        return None
    gains, losses = 0.0, 0.0
    for i in range(-period, 0):
        d = closes[i] - closes[i - 1]
        if d > 0:
            gains += d
        else:
            losses -= d
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100 - 100 / (1 + rs)


def candle_pattern(candles):
    """Simple candle-psychology read on the last closed candle. Returns (name, bias)."""
    c = candles[-1]
    body = c["c"] - c["o"]
    rng = c["h"] - c["l"]
    if rng <= 0:
        return "Doji / flat", 0
    upper = c["h"] - max(c["o"], c["c"])
    lower = min(c["o"], c["c"]) - c["l"]
    if body > 0 and lower >= 2 * abs(body) and upper <= abs(body):
        return "Hammer (buyers rejected lower prices)", 1
    if body < 0 and upper >= 2 * abs(body) and lower <= abs(body):
        return "Shooting Star (sellers rejected higher prices)", -1
    if len(candles) >= 2:
        p = candles[-2]
        if body > 0 and (p["c"] - p["o"]) < 0 and c["c"] >= p["o"] and c["o"] <= p["c"]:
            return "Bullish Engulfing", 1
        if body < 0 and (p["c"] - p["o"]) > 0 and c["o"] >= p["c"] and c["c"] <= p["o"]:
            return "Bearish Engulfing", -1
    if len(candles) >= 3:
        dirs = [1 if x["c"] > x["o"] else -1 if x["c"] < x["o"] else 0 for x in candles[-3:]]
        if dirs == [1, 1, 1]:
            return "3 Green in a row (momentum up, chase risk)", 1
        if dirs == [-1, -1, -1]:
            return "3 Red in a row (momentum down, chase risk)", -1
    return ("Green candle" if body > 0 else "Red candle" if body < 0 else "Doji / flat",
            1 if body > 0 else -1 if body < 0 else 0)


# ---------- history ----------

def load_history():
    try:
        with open(HISTORY_FILE) as f:
            return json.load(f)
    except Exception:
        return []


def save_signal(entry):
    hist = load_history()
    hist.append(entry)
    hist = hist[-HISTORY_MAX:]
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(hist, f)
    except Exception:
        pass
    return hist


# ---------- tools ----------

@mcp.tool()
def list_pairs() -> dict:
    """List the forex pairs this connector can analyse."""
    return {"pairs": sorted(PAIRS.keys()), "timeframe": "1m",
            "note": "Analysis only. No trade execution."}


@mcp.tool()
def analyze_next_candle(pair: str = "EURUSD") -> dict:
    """
    Analyse the latest closed 1-minute candles of a forex pair and give a
    CALL / PUT / NO TRADE view for the next candle, with a 0-100 setup score
    and the reasons. Educational analysis only — not financial advice.
    """
    pair = pair.upper().replace("/", "").replace(" ", "")
    if pair not in PAIRS:
        return {"error": f"Unknown pair '{pair}'. Supported: {', '.join(sorted(PAIRS))}"}
    try:
        candles = fetch_candles(PAIRS[pair])
    except Exception as e:
        return {"error": f"Market data fetch failed: {e}"}
    if len(candles) < 60:
        return {"error": "Not enough candle data right now (market may be closed)."}

    closes = [c["c"] for c in candles]
    e20, e50 = ema(closes, 20), ema(closes, 50)
    r = rsi(closes)
    pat_name, pat_bias = candle_pattern(candles)

    score = 0
    reasons = []
    trend = 0
    if e20 is not None and e50 is not None:
        if e20 > e50:
            trend = 1
            score += 35
            reasons.append("Trend up: EMA20 above EMA50")
        elif e20 < e50:
            trend = -1
            score += 35
            reasons.append("Trend down: EMA20 below EMA50")
    if r is not None:
        reasons.append(f"RSI(14) = {r:.0f}")
        if trend == 1 and 50 <= r <= 70:
            score += 25
            reasons.append("RSI supports buyers (50-70 in uptrend)")
        elif trend == -1 and 30 <= r <= 50:
            score += 25
            reasons.append("RSI supports sellers (30-50 in downtrend)")
        elif r > 75:
            reasons.append("RSI overbought (>75) — chasing is risky")
        elif r < 25:
            reasons.append("RSI oversold (<25) — chasing is risky")
    reasons.append(f"Last closed candle: {pat_name}")
    if pat_bias != 0 and pat_bias == trend:
        score += 25
        reasons.append("Candle pattern agrees with trend")
    elif pat_bias != 0 and trend != 0 and pat_bias != trend:
        score += 5
        reasons.append("Candle pattern fights the trend — weak setup")

    last = candles[-1]
    if trend == 0 or score < 45:
        signal = "NO TRADE"
    elif trend == 1:
        signal = "CALL"
    else:
        signal = "PUT"
    strength = "STRONG" if score >= 75 else "MODERATE" if score >= 60 else \
        "WEAK" if score >= 45 else "NO SETUP"

    entry = {
        "time_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "pair": pair,
        "signal": signal,
        "score": score,
        "strength": strength,
        "last_close": round(last["c"], 5),
    }
    save_signal(entry)
    return {
        **entry,
        "timeframe": "1m",
        "reasons": reasons,
        "disclaimer": "Educational analysis only — not financial advice. "
                      "A score is setup quality, not a win probability. No profit guarantee.",
    }


@mcp.tool()
def signal_history(limit: int = 10) -> dict:
    """Show the most recent signals this connector produced (newest first)."""
    hist = load_history()
    if not hist:
        return {"signals": [], "note": "No signals yet in this server session."}
    return {"signals": list(reversed(hist))[: max(1, min(limit, 50))]}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
