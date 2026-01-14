"""
Data storage layer using SQLite.
Handles OHLCV data persistence and retrieval.
"""

import sqlite3
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pathlib import Path

from config import Config


class StorageError(Exception):
    """Custom exception for storage operations."""
    pass


class MarketDataStorage:
    """SQLite-based storage for OHLCV market data."""

    def __init__(self, db_path: str = None):
        """Initialize storage with database path."""
        self.db_path = db_path or Config.DB_PATH
        self._init_db()

    def _init_db(self) -> None:
        """Create database schema if it doesn't exist."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS market_data (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        ticker TEXT NOT NULL,
                        date TEXT NOT NULL,
                        open REAL NOT NULL,
                        high REAL NOT NULL,
                        low REAL NOT NULL,
                        close REAL NOT NULL,
                        volume INTEGER NOT NULL,
                        fetched_at TEXT NOT NULL,
                        UNIQUE(ticker, date)
                    )
                """)
                conn.commit()
        except sqlite3.Error as e:
            raise StorageError(f"Failed to initialize database: {e}")

    def store(self, ticker: str, data: List[Dict[str, Any]]) -> int:
        """
        Store OHLCV data. Handles duplicates gracefully.

        Args:
            ticker: Stock ticker symbol
            data: List of dicts with keys: date, open, high, low, close, volume

        Returns:
            Number of records inserted

        Raises:
            StorageError: If database operation fails
            ValueError: If data is malformed
        """
        if not data:
            return 0

        if not isinstance(data, list):
            raise ValueError("Data must be a list of dictionaries")

        inserted = 0
        now = datetime.now(timezone.utc).isoformat()

        try:
            with sqlite3.connect(self.db_path) as conn:
                for record in data:
                    try:
                        conn.execute("""
                            INSERT INTO market_data 
                            (ticker, date, open, high, low, close, volume, fetched_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            ticker.upper(),
                            record["date"],
                            float(record["open"]),
                            float(record["high"]),
                            float(record["low"]),
                            float(record["close"]),
                            int(record["volume"]),
                            now
                        ))
                        inserted += 1
                    except sqlite3.IntegrityError:
                        # Duplicate (ticker, date) - skip silently
                        pass
                    except (KeyError, ValueError, TypeError) as e:
                        raise ValueError(f"Invalid data format in record: {e}")

                conn.commit()
        except sqlite3.Error as e:
            raise StorageError(f"Failed to store data: {e}")

        return inserted

    def get_latest(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Get the most recent data point for a ticker."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute("""
                    SELECT ticker, date, open, high, low, close, volume, fetched_at
                    FROM market_data
                    WHERE ticker = ?
                    ORDER BY date DESC
                    LIMIT 1
                """, (ticker.upper(),))
                row = cursor.fetchone()
                return dict(row) if row else None
        except sqlite3.Error as e:
            raise StorageError(f"Failed to retrieve latest data: {e}")

    def get_history(self, ticker: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all historical data for a ticker, ordered by date (desc)."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute("""
                    SELECT ticker, date, open, high, low, close, volume, fetched_at
                    FROM market_data
                    WHERE ticker = ?
                    ORDER BY date DESC
                    LIMIT ?
                """, (ticker.upper(), limit))
                return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise StorageError(f"Failed to retrieve history: {e}")

    def ticker_exists(self, ticker: str) -> bool:
        """Check if a ticker has any stored data."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT COUNT(*) as count FROM market_data WHERE ticker = ?",
                    (ticker.upper(),)
                )
                return cursor.fetchone()[0] > 0
        except sqlite3.Error as e:
            raise StorageError(f"Failed to check ticker existence: {e}")
