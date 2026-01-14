"""
FastAPI web server for market data service.
Exposes endpoints for fetching, storing, and retrieving stock market data.
"""

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

from config import Config
from fetcher import MarketDataFetcher, FetcherError
from storage import MarketDataStorage, StorageError


# Pydantic models for request/response validation
class OHLCVData(BaseModel):
    """OHLCV data model."""
    ticker: str
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    fetched_at: str


class FetchResponse(BaseModel):
    """Response for fetch operation."""
    success: bool
    ticker: str
    records_fetched: int
    records_stored: int
    message: str


class LatestResponse(BaseModel):
    """Response for latest data endpoint."""
    success: bool
    data: Optional[OHLCVData] = None
    message: str


class HistoryResponse(BaseModel):
    """Response for history endpoint."""
    success: bool
    ticker: str
    count: int
    data: List[OHLCVData]


# Initialize FastAPI app
app = FastAPI(
    title="Stock Market Data Service",
    description="Fetch, store, and serve stock market OHLCV data",
    version="1.0.0"
)

# Initialize dependencies
fetcher = MarketDataFetcher()
storage = MarketDataStorage()


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post("/fetch", response_model=FetchResponse, tags=["Operations"])
async def fetch_and_store(ticker: str = Query(..., min_length=1, max_length=10)):
    """
    Fetch market data for a ticker and store it.

    Args:
        ticker: Stock ticker symbol (e.g., TSLA, AAPL)

    Returns:
        FetchResponse with fetch and storage statistics
    """
    try:
        # Validate ticker
        if not ticker or not ticker.replace(".", "").isalnum():
            raise ValueError("Invalid ticker format")

        # Fetch data
        records = fetcher.fetch(ticker)

        # Store data
        stored_count = storage.store(ticker, records)

        return FetchResponse(
            success=True,
            ticker=ticker.upper(),
            records_fetched=len(records),
            records_stored=stored_count,
            message=f"Fetched {len(records)} records, stored {stored_count} (duplicates skipped)"
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid input: {str(e)}")
    except FetcherError as e:
        raise HTTPException(status_code=503, detail=f"Failed to fetch data: {str(e)}")
    except StorageError as e:
        raise HTTPException(status_code=500, detail=f"Failed to store data: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


@app.get("/last", response_model=LatestResponse, tags=["Data"])
async def get_latest(ticker: str = Query(..., min_length=1, max_length=10)):
    """
    Get the latest stored data point for a ticker.

    Args:
        ticker: Stock ticker symbol

    Returns:
        LatestResponse with the most recent OHLCV data
    """
    try:
        data = storage.get_latest(ticker)

        if not data:
            return LatestResponse(
                success=False,
                message=f"No data found for ticker: {ticker.upper()}"
            )

        return LatestResponse(
            success=True,
            data=OHLCVData(**data),
            message="Latest data retrieved successfully"
        )

    except StorageError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


@app.get("/history", response_model=HistoryResponse, tags=["Data"])
async def get_history(
    ticker: str = Query(..., min_length=1, max_length=10),
    limit: int = Query(1000, ge=1, le=10000)
):
    """
    Get all stored historical data for a ticker.

    Args:
        ticker: Stock ticker symbol
        limit: Maximum number of records to return (default: 1000, max: 10000)

    Returns:
        HistoryResponse with historical OHLCV data
    """
    try:
        data = storage.get_history(ticker, limit=limit)

        return HistoryResponse(
            success=True,
            ticker=ticker.upper(),
            count=len(data),
            data=[OHLCVData(**record) for record in data]
        )

    except StorageError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")


@app.exception_handler(404)
async def not_found(request, exc):
    """Handle 404 errors."""
    return {
        "success": False,
        "message": f"Endpoint not found: {request.url.path}",
        "available_endpoints": [
            "POST /fetch?ticker=AAPL",
            "GET /last?ticker=AAPL",
            "GET /history?ticker=AAPL",
            "GET /health"
        ]
    }


if __name__ == "__main__":
    import uvicorn

    Config.validate()
    uvicorn.run(
        app,
        host=Config.HOST,
        port=Config.PORT,
        log_level="info"
    )
