# Golu Bhai Connector — API / MCP Documentation

A Muse connector that provides forex market analysis: next-candle analysis
and trading signal history. **Analysis only — no trade execution, no broker
connection, no financial advice, no profit guarantee.**

## Connection type
Existing MCP — Streamable HTTP transport (Model Context Protocol).

## Endpoint
After deployment, the hosted MCP endpoint is:

```
https://<your-host>/mcp
```

Local run:

```bash
pip install -r requirements.txt
python server.py            # serves on port 8000 (or $PORT)
```

## Tools

### `analyze_next_candle`
Analyse the latest closed 1-minute candles of a forex pair and return a
CALL / PUT / NO TRADE view for the next candle.

- Input: `pair` (string, default `EURUSD`)
- Output: signal, 0–100 setup score, strength label, last close, reasons
  (EMA20/EMA50 trend, RSI(14), candle pattern), and a risk disclaimer.
- Example prompt: *"Analyze the next 1-minute candle."*

### `signal_history`
Show the most recent signals this connector produced, newest first.

- Input: `limit` (integer, default 10, max 50)
- Example prompt: *"Show my trading signal history."*

### `list_pairs`
List the supported pairs: EURUSD, GBPUSD, USDJPY, GBPJPY, EURJPY, AUDUSD,
USDCHF, USDCAD, EURGBP (1-minute timeframe).

## Access requirements
- No account, login, or payment is required to use this connector.
- Market data comes from a public read-only feed; results are best when the
  forex market is open (Mon–Fri). When the market is closed, the tool says so
  instead of inventing a signal.
- Rate: please keep usage reasonable (a few requests per minute).

## Data & privacy
See [privacy.md](../privacy.md). Terms: see [terms.md](../terms.md).
Contact: gb3994044@gmail.com
