"""
Unit tests for storage module.
Tests database operations, data validation, and duplicate handling.
"""

import pytest
import sqlite3
import tempfile
import os
from pathlib import Path

from storage import MarketDataStorage, StorageError


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    # Create temp directory that we can control
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test.db")
    yield db_path
    # Cleanup
    try:
        if os.path.exists(db_path):
            os.remove(db_path)
        os.rmdir(temp_dir)
    except:
        pass


@pytest.fixture
def storage(temp_db):
    """Create a storage instance with temporary database."""
    return MarketDataStorage(db_path=temp_db)


@pytest.fixture
def sample_data():
    """Sample OHLCV data for testing."""
    return [
        {
            "date": "2025-01-10",
            "open": 150.0,
            "high": 155.0,
            "low": 145.0,
            "close": 152.0,
            "volume": 1000000
        },
        {
            "date": "2025-01-11",
            "open": 152.0,
            "high": 160.0,
            "low": 151.0,
            "close": 158.0,
            "volume": 1200000
        }
    ]


class TestStorageInit:
    """Test database initialization."""

    def test_database_created(self, temp_db):
        """Test that database is created on initialization."""
        storage = MarketDataStorage(db_path=temp_db)
        assert Path(temp_db).exists()

    def test_schema_created(self, temp_db):
        """Test that schema table is created."""
        storage = MarketDataStorage(db_path=temp_db)
        with sqlite3.connect(temp_db) as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='market_data'"
            )
            assert cursor.fetchone() is not None


class TestStorageWrite:
    """Test data storage operations."""

    def test_store_valid_data(self, storage, sample_data):
        """Test storing valid OHLCV data."""
        inserted = storage.store("AAPL", sample_data)
        assert inserted == 2

    def test_store_empty_data(self, storage):
        """Test storing empty data list."""
        inserted = storage.store("AAPL", [])
        assert inserted == 0

    def test_store_handles_duplicates(self, storage, sample_data):
        """Test that duplicate (ticker, date) entries are handled gracefully."""
        inserted_1 = storage.store("AAPL", sample_data)
        inserted_2 = storage.store("AAPL", sample_data)
        
        # First insert should succeed, second should skip duplicates
        assert inserted_1 == 2
        assert inserted_2 == 0

    def test_store_invalid_data_format(self, storage):
        """Test that invalid data format raises ValueError."""
        with pytest.raises(ValueError):
            storage.store("AAPL", "not a list")

    def test_store_missing_required_fields(self, storage):
        """Test that missing required fields raises ValueError."""
        bad_data = [{"date": "2025-01-10", "open": 150.0}]  # Missing other fields
        with pytest.raises(ValueError):
            storage.store("AAPL", bad_data)

    def test_store_invalid_numeric_values(self, storage):
        """Test that non-numeric OHLCV values raise ValueError."""
        bad_data = [
            {
                "date": "2025-01-10",
                "open": "invalid",
                "high": 155.0,
                "low": 145.0,
                "close": 152.0,
                "volume": 1000000
            }
        ]
        with pytest.raises(ValueError):
            storage.store("AAPL", bad_data)


class TestStorageRead:
    """Test data retrieval operations."""

    def test_get_latest_returns_most_recent(self, storage, sample_data):
        """Test that get_latest returns the most recent record."""
        storage.store("AAPL", sample_data)
        latest = storage.get_latest("AAPL")
        
        assert latest is not None
        assert latest["date"] == "2025-01-11"
        assert latest["close"] == 158.0

    def test_get_latest_nonexistent_ticker(self, storage):
        """Test get_latest with non-existent ticker."""
        latest = storage.get_latest("NONEXISTENT")
        assert latest is None

    def test_get_history_returns_all_records(self, storage, sample_data):
        """Test that get_history returns all records ordered by date (desc)."""
        storage.store("AAPL", sample_data)
        history = storage.get_history("AAPL")
        
        assert len(history) == 2
        assert history[0]["date"] == "2025-01-11"  # Most recent first
        assert history[1]["date"] == "2025-01-10"

    def test_get_history_limit(self, storage, sample_data):
        """Test that limit parameter works."""
        storage.store("AAPL", sample_data)
        history = storage.get_history("AAPL", limit=1)
        
        assert len(history) == 1
        assert history[0]["date"] == "2025-01-11"

    def test_get_history_nonexistent_ticker(self, storage):
        """Test get_history with non-existent ticker."""
        history = storage.get_history("NONEXISTENT")
        assert history == []

    def test_ticker_exists(self, storage, sample_data):
        """Test ticker_exists method."""
        assert not storage.ticker_exists("AAPL")
        storage.store("AAPL", sample_data)
        assert storage.ticker_exists("AAPL")

    def test_case_insensitive_ticker(self, storage, sample_data):
        """Test that ticker queries are case-insensitive."""
        storage.store("AAPL", sample_data)
        
        # Query with different cases
        latest_upper = storage.get_latest("AAPL")
        latest_lower = storage.get_latest("aapl")
        
        assert latest_upper == latest_lower


class TestDataIntegrity:
    """Test data validation and integrity."""

    def test_volume_stored_as_integer(self, storage):
        """Test that volume is stored as integer."""
        data = [{
            "date": "2025-01-10",
            "open": 150.0,
            "high": 155.0,
            "low": 145.0,
            "close": 152.0,
            "volume": 1000000
        }]
        storage.store("AAPL", data)
        latest = storage.get_latest("AAPL")
        assert isinstance(latest["volume"], int)
        assert latest["volume"] == 1000000

    def test_prices_stored_as_float(self, storage):
        """Test that OHLC prices are stored as floats."""
        data = [{
            "date": "2025-01-10",
            "open": 150.5,
            "high": 155.75,
            "low": 145.25,
            "close": 152.0,
            "volume": 1000000
        }]
        storage.store("AAPL", data)
        latest = storage.get_latest("AAPL")
        assert latest["open"] == 150.5
        assert latest["high"] == 155.75
        assert latest["low"] == 145.25

    def test_fetched_at_timestamp(self, storage):
        """Test that fetched_at timestamp is recorded."""
        data = [{
            "date": "2025-01-10",
            "open": 150.0,
            "high": 155.0,
            "low": 145.0,
            "close": 152.0,
            "volume": 1000000
        }]
        storage.store("AAPL", data)
        latest = storage.get_latest("AAPL")
        
        assert "fetched_at" in latest
        assert latest["fetched_at"]  # Should not be empty
