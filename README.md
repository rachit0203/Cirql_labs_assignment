# Stock Market Data Service

A clean Python service that fetches stock data from Yahoo Finance, stores it in SQLite, and serves it via a REST API.

## Quick Start

```bash
# Setup
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run
python app.py
```

Server runs on `http://127.0.0.1:8000`

**Config via environment variables:**

```bash
export HOST=0.0.0.0
export PORT=8000
export DB_PATH=market_data.db
export HISTORICAL_DAYS=30
```

## API Endpoints

**POST /fetch?ticker=TSLA** - Fetch & store data

```json
{
  "success": true,
  "ticker": "TSLA",
  "records_fetched": 30,
  "records_stored": 28
}
```

**GET /last?ticker=AAPL** - Latest price

```json
{
  "success": true,
  "data": {
    "ticker": "AAPL",
    "date": "2025-01-13",
    "open": 150.25,
    "high": 152.75,
    "low": 150.1,
    "close": 151.5,
    "volume": 52345000
  }
}
```

**GET /history?ticker=AAPL&limit=100** - Price history

**GET /health** - Status check

## Testing

Run tests:

```bash
pytest test_storage.py test_fetcher.py -v
```

**31 tests** covering:

- Storage (init, read/write, duplicates, data types)
- Fetcher (validation, error handling, edge cases)
- All mocked - no internet required

## Project Structure

```
├── app.py          # FastAPI endpoints
├── config.py       # Configuration
├── fetcher.py      # Yahoo Finance fetching
├── storage.py      # SQLite database layer
├── test_*.py       # Unit tests
└── requirements.txt
```

## Why This Design?

- **Separated concerns** - config, fetching, storage, API are independent
- **Easy to test** - each component tested in isolation
- **On-demand fetching** - simpler than scheduling, more flexible
- **SQLite** - atomic writes, handles duplicates naturally, no external DB
- **Minimal deps** - FastAPI, Pydantic, yfinance, pytest only

## Limitations & Notes

- **No caching** - every fetch re-downloads. Add Redis caching for production.
- **SQLite concurrency** - ~100 writes/sec max. Use PostgreSQL for scale.
- **No rate limiting** - hammer the API and you'll hit Yahoo Finance limits.
- **Duplicates silently skipped** - intentional, API tells you how many.
- **Standard tickers only** - AAPL, TSLA, BRK.B work fine. Exotic formats may fail.
