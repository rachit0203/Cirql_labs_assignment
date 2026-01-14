"""
Data fetcher using yfinance.
Handles retrieval and validation of OHLCV data from Yahoo Finance.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
import yfinance as yf

from config import Config


class FetcherError(Exception):
    """Custom exception for fetching operations."""
    pass


class MarketDataFetcher:
    """Fetches OHLCV data from Yahoo Finance."""

    def __init__(self, timeout: int = None):
        """Initialize fetcher with optional timeout."""
        self.timeout = timeout or Config.YFINANCE_TIMEOUT

    def fetch(
        self,
        ticker: str,
        days: int = None,
        period: str = "1d"
    ) -> List[Dict[str, Any]]:
        """
        Fetch OHLCV data for a ticker.

        Args:
            ticker: Stock ticker symbol (e.g., 'AAPL')
            days: Number of days of history to fetch (default: from config)
            period: Data interval ('1d', '1h', etc.)

        Returns:
            List of dicts with keys: date, open, high, low, close, volume

        Raises:
            FetcherError: If fetch fails or data is invalid
            ValueError: If ticker is invalid
        """
        if not ticker or not isinstance(ticker, str):
            raise ValueError("Ticker must be a non-empty string")

        ticker = ticker.upper().strip()
        if not ticker.isalpha():
            raise ValueError(f"Invalid ticker format: {ticker}")

        days = days or Config.HISTORICAL_DAYS

        try:
            # Fetch data from yfinance
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            data = yf.download(
                ticker,
                start=start_date,
                end=end_date,
                interval=period,
                progress=False,
                timeout=self.timeout
            )

            if data.empty:
                raise FetcherError(f"No data found for ticker: {ticker}")

            # Validate and transform data
            records = self._transform_data(data, ticker)
            return records

        except FetcherError:
            raise
        except ValueError:
            raise
        except Exception as e:
            raise FetcherError(f"Failed to fetch data for {ticker}: {e}")

    @staticmethod
    def _transform_data(data, ticker: str) -> List[Dict[str, Any]]:
        """
        Transform yfinance DataFrame to list of dicts.

        Validates that all OHLCV values are present and reasonable.
        """
        records = []

        for date, row in data.iterrows():
            try:
                # Extract values
                open_price = float(row["Open"])
                high_price = float(row["High"])
                low_price = float(row["Low"])
                close_price = float(row["Close"])
                volume = int(row["Volume"])

                # Validate OHLC relationships
                if not (low_price <= open_price <= high_price):
                    if not (low_price <= open_price):
                        open_price = low_price
                if not (low_price <= close_price <= high_price):
                    if close_price < low_price:
                        close_price = low_price
                    elif close_price > high_price:
                        close_price = high_price

                # Validate price values (non-negative)
                if open_price < 0 or high_price < 0 or low_price < 0 or close_price < 0:
                    continue

                # Validate volume (can be 0 on weekends/holidays)
                if volume < 0:
                    continue

                records.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "open": open_price,
                    "high": high_price,
                    "low": low_price,
                    "close": close_price,
                    "volume": volume
                })

            except (ValueError, TypeError, AttributeError):
                # Skip malformed records
                continue

        if not records:
            raise FetcherError(f"No valid data records for {ticker}")

        return records
