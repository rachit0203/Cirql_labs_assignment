# Stock Market Data Service

A minimal, production-ready Python service that fetches stock market OHLCV data from Yahoo Finance, stores it locally, and exposes it via a REST API.

## Quick Start

### Prerequisites
- Python 3.8+
- pip

### Setup

```bash
# Clone the repository
git clone <repository-url>
cd cirql_Assignment

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Run the Server

```bash
python app.py
```

Server will start on `http://127.0.0.1:8000` by default.

### Configuration

Set environment variables to customize behavior:

```bash
export HOST=0.0.0.0
export PORT=8000
export DB_PATH=market_data.db
export DEFAULT_TICKER=AAPL
export HISTORICAL_DAYS=30
export YFINANCE_TIMEOUT=10
```

Or on Windows:
```powershell
$env:HOST="0.0.0.0"
$env:PORT=8000
# ... etc
```

---

## API Endpoints

### 1. Health Check
```
GET /health
```

Quick liveness check. Always returns `200 OK`.

**Response:**
```json
{
  "status": "ok",
  "timestamp": "2025-01-14T10:30:45.123456"
}
```

---

### 2. Fetch & Store Data
```
POST /fetch?ticker=TSLA
```

Fetches market data for the given ticker from Yahoo Finance and stores it locally. Duplicates are silently skipped.

**Parameters:**
- `ticker` (required): Stock ticker symbol (e.g., `AAPL`, `TSLA`, `BRK.B`)

**Response:**
```json
{
  "success": true,
  "ticker": "TSLA",
  "records_fetched": 30,
  "records_stored": 28,
  "message": "Fetched 30 records, stored 28 (duplicates skipped)"
}
```

**Error Cases:**
- `400 Bad Request`: Invalid ticker format
- `503 Service Unavailable`: Yahoo Finance API error or no data found
- `500 Internal Server Error`: Database error

---

### 3. Get Latest Data Point
```
GET /last?ticker=AAPL
```

Returns the most recent OHLCV data point for a ticker.

**Parameters:**
- `ticker` (required): Stock ticker symbol

**Response (Success):**
```json
{
  "success": true,
  "data": {
    "ticker": "AAPL",
    "date": "2025-01-13",
    "open": 150.25,
    "high": 152.75,
    "low": 150.10,
    "close": 151.50,
    "volume": 52345000,
    "fetched_at": "2025-01-14T10:30:45.123456"
  },
  "message": "Latest data retrieved successfully"
}
```

**Response (Not Found):**
```json
{
  "success": false,
  "data": null,
  "message": "No data found for ticker: INVALID"
}
```

---

### 4. Get Historical Data
```
GET /history?ticker=AAPL&limit=100
```

Returns historical OHLCV data for a ticker, ordered by date (newest first).

**Parameters:**
- `ticker` (required): Stock ticker symbol
- `limit` (optional, default=1000, max=10000): Maximum records to return

**Response:**
```json
{
  "success": true,
  "ticker": "AAPL",
  "count": 30,
  "data": [
    {
      "ticker": "AAPL",
      "date": "2025-01-13",
      "open": 150.25,
      "high": 152.75,
      "low": 150.10,
      "close": 151.50,
      "volume": 52345000,
      "fetched_at": "2025-01-14T10:30:45.123456"
    },
    ...
  ]
}
```

---

## Project Structure

```
cirql_Assignment/
├── app.py                 # FastAPI server & endpoints
├── config.py              # Configuration management
├── fetcher.py             # Yahoo Finance data fetching
├── storage.py             # SQLite storage layer
├── test_fetcher.py        # Tests for fetcher module
├── test_storage.py        # Tests for storage module
├── requirements.txt       # Python dependencies
├── market_data.db         # SQLite database (auto-created)
└── README.md              # This file
```

---

## Design Decisions & Trade-offs

### 1. **Separation of Concerns**

The code is split into three logical layers:

- **`config.py`**: Handles all configuration from environment variables. Makes the service portable and testable.
- **`fetcher.py`**: Pure data fetching logic. Decoupled from storage and HTTP concerns.
- **`storage.py`**: Database operations. Can be swapped out for PostgreSQL/CSV without touching other code.
- **`app.py`**: HTTP API layer. Only orchestrates between fetcher and storage.

**Why?** Easier to test, maintain, and extend. If the project grows to 3x size, you can add caching, queuing, or multiple storage backends without refactoring everything.

---

### 2. **On-Demand Fetching (Not Scheduled)**

This implementation uses **on-demand fetch via `/fetch` endpoint**, not background scheduling.

**Why?**
- Simpler to start: no need for background workers, threading, or third-party task queues.
- More flexible: caller controls when to fetch (can batch requests, avoid rate limits).
- Easier to test: no race conditions with scheduled jobs.

**Trade-off:** If you need real-time updates, you'd need to call `/fetch` regularly (via cron, scheduler, or frontend polling).

---

### 3. **SQLite for Storage**

Chose **SQLite** over CSV because:
- **Atomic writes**: No partial writes on crash.
- **UNIQUE constraint**: Naturally handles duplicate detection (`UNIQUE(ticker, date)`).
- **Query flexibility**: Can easily add filtering, aggregations, or range queries later.
- **Portability**: Single `.db` file, no external database required.

**Trade-off:** SQLite has concurrency limits. For >100 concurrent writes, you'd move to PostgreSQL. For this MVP, it's overkill.

---

### 4. **Duplicate Handling**

When storing data, duplicates (same ticker + date) are:
- **Silently skipped** (caught by SQLite's UNIQUE constraint).
- **Counted** in the response (`records_stored` vs `records_fetched`).

**Why?** Real-world data often has duplicates. Silent skipping is safer than crashing or overwriting. The API tells you how many were skipped.

---

### 5. **Data Validation in Fetcher**

The `fetcher.py` module:
- Validates ticker format (alphabetic only).
- Validates OHLC relationships (Low ≤ Open/Close ≤ High).
- Filters out negative prices and volumes.
- Skips malformed records gracefully.

**Why?** Yahoo Finance data is usually clean, but edge cases happen (weekends, market holidays, API quirks). Failing fast and loudly helps debug issues early.

---

### 6. **Minimal Dependencies**

Only uses:
- **FastAPI**: Lightweight, modern, automatic OpenAPI docs.
- **Uvicorn**: ASGI server for FastAPI.
- **Pydantic**: Request/response validation.
- **yfinance**: Yahoo Finance data fetching.
- **pytest**: Testing.

No ORM, no async workers, no heavy frameworks. Keeps the codebase lean and easy to understand.

---

## Testing

Run all tests:

```bash
pytest
```

Run with coverage:

```bash
pytest --cov=. --cov-report=html
```

Run specific test file:

```bash
pytest test_storage.py -v
pytest test_fetcher.py -v
```

### Test Coverage

- **`test_storage.py`** (15 tests):
  - Database initialization
  - Data insertion & duplicate handling
  - Data retrieval & filtering
  - Data integrity (types, timestamps)

- **`test_fetcher.py`** (14 tests):
  - Ticker validation
  - API error handling
  - Data transformation & filtering
  - Edge cases (negative prices, zero volume, malformed data)

**Approach:** All external APIs (yfinance, database) are mocked. Tests run in isolation with temporary databases. No internet required.

---

## Assumptions & Limitations

### Assumptions

1. **Ticker symbols** are standard (e.g., `AAPL`, `TSLA`, `BRK.B`). Extended formats may fail.
2. **Data freshness**: Daily closing prices are sufficient; real-time quotes are not needed.
3. **Single process**: No multi-process or multi-server setup.
4. **Stateless API**: Each request is independent; no session management.
5. **Yahoo Finance availability**: The API is reachable and returns data for valid tickers.

### Limitations

1. **No rate limiting**: If you hammer `/fetch`, you'll hit Yahoo Finance rate limits and get `503` errors.
2. **No caching**: Every `/fetch` call re-downloads data. Implement caching for production.
3. **No authentication**: No API key or authorization. Add for production.
4. **No pagination**: `/history` returns up to 10k records. Large datasets need pagination.
5. **SQLite concurrency**: Limited to ~100 writes/second. Move to PostgreSQL for higher throughput.
6. **No data updates**: Once stored, prices are never updated. Add update logic if prices change.

---

## Usage Examples

### Example 1: Fetch Data for Tesla

```bash
curl -X POST "http://localhost:8000/fetch?ticker=TSLA"
```

Response:
```json
{
  "success": true,
  "ticker": "TSLA",
  "records_fetched": 30,
  "records_stored": 30,
  "message": "Fetched 30 records, stored 30 (duplicates skipped)"
}
```

---

### Example 2: Get Latest Apple Price

```bash
curl "http://localhost:8000/last?ticker=AAPL"
```

Response:
```json
{
  "success": true,
  "data": {
    "ticker": "AAPL",
    "date": "2025-01-13",
    "open": 150.25,
    "high": 152.75,
    "low": 150.10,
    "close": 151.50,
    "volume": 52345000,
    "fetched_at": "2025-01-14T10:30:45.123456"
  },
  "message": "Latest data retrieved successfully"
}
```

---

### Example 3: Get Last 50 Days of History

```bash
curl "http://localhost:8000/history?ticker=AAPL&limit=50"
```

---

## Extension Questions (Optional)

### Q1: How would this scale to handle 10 tickers concurrently?

**A:** The current design handles 10 tickers easily:

1. **Frontend/Orchestrator**: Call `/fetch?ticker=TSLA`, `/fetch?ticker=AAPL`, etc. in parallel (10 HTTP requests).
2. **Bottleneck**: SQLite writes. With concurrent requests, writes become serialized (locks).
3. **Solution for production**:
   - Switch to PostgreSQL for concurrent writes.
   - Use async/await in FastAPI for I/O efficiency.
   - Add a message queue (Redis/RabbitMQ) to decouple fetching from storage.
   - Use worker processes for parallel fetching.

Example async architecture:
```
Frontend → [API Server] → [Task Queue] → [Worker Pool] → [PostgreSQL]
```

---

### Q2: How would you avoid API rate limits?

**A:** Yahoo Finance doesn't document strict rate limits, but they exist. Strategies:

1. **Request batching**: Fetch multiple tickers in one API call (yfinance supports `yf.download(['AAPL', 'TSLA', ...])`) instead of looping.
2. **Caching**: Cache responses for 5-15 minutes. Don't re-fetch the same ticker twice in a minute.
3. **Exponential backoff**: On `503` errors, retry with increasing delays (1s, 2s, 4s, ...).
4. **Data providers**: Switch to Finnhub, IEX Cloud, or Alpha Vantage (better rate limit documentation).
5. **Request spacing**: Add delays between requests (e.g., 0.5s between tickers).

Implementation:
```python
from functools import lru_cache
import time

@lru_cache(maxsize=100)
def fetch_with_cache(ticker, ttl=600):
    # Cache for 10 minutes
    if time.time() - last_fetch_time[ticker] < ttl:
        return cached_data[ticker]
    data = fetcher.fetch(ticker)
    cached_data[ticker] = data
    last_fetch_time[ticker] = time.time()
    return data
```

---

### Q3: What's the first architectural change for production?

**A:** **Add a message queue (Redis + Celery or similar)**:

**Why?** Currently, `/fetch` is synchronous. If fetching takes 5 seconds, the HTTP request blocks. With 10 concurrent requests, they queue up.

**Solution**:
```
POST /fetch?ticker=AAPL
↓
[FastAPI] → [Redis Queue] → [Worker] → [Storage]
↓
Return immediately with job ID
↓
Client polls GET /fetch-status/{job_id} for progress
```

**Benefits**:
- Non-blocking: Fetch returns instantly.
- Retry-able: Failed fetches are automatically retried.
- Scalable: Add 10 workers without code changes.
- Monitoring: Track job progress and failures.

---

### Q4: What's a trading-related pitfall of using this setup?

**A:** **Survivorship bias and stale data**:

1. **Survivorship bias**: Yahoo Finance only has data for currently-listed tickers. If a company went bankrupt and was delisted, you won't find it. For backtesting, you miss failed investments.

2. **Adjusted prices**: Stock data is adjusted for splits/dividends. If you fetch data on different days, the same historical date may have *different* adjusted close prices. Your database will have stale values.

3. **Time zones**: Prices are in the stock's local exchange time. If you mix timezones, calculations fail.

4. **Market hours**: This service fetches daily closes. Intraday strategies (10am opens, 3pm rallies) aren't visible.

5. **No volume weighting**: For technical analysis, you need VWAP (volume-weighted average price). This service only stores closing prices.

**For production trading:**
- Use a proper time series database (InfluxDB, TimescaleDB).
- Store metadata (splits, dividends, delistings).
- Use multiple data sources for validation.
- Implement strong schema validation.
- Audit price changes over time.

---

## Running in Docker (Bonus)

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "app.py"]
```

Build and run:

```bash
docker build -t stock-service .
docker run -p 8000:8000 -e HOST=0.0.0.0 stock-service
```

---

## Future Enhancements

- [ ] Add PostgreSQL backend for production scale.
- [ ] Implement Redis caching for 5-min price freshness.
- [ ] Add scheduled fetching with APScheduler.
- [ ] Support intraday data (hourly, minute-level).
- [ ] Add data validation alerts (sudden price spikes, volume anomalies).
- [ ] Add price comparison across data sources.
- [ ] Support stock portfolios and watchlists.
- [ ] Add technical indicators (moving averages, RSI, MACD).

---

## License

MIT

---

## Author Notes

Built as a minimal, thoughtful service that prioritizes clarity and maintainability over features. The codebase is structured so that a junior developer can understand it in an hour and extend it confidently.

If you find bugs or have suggestions, feel free to open an issue or PR.

