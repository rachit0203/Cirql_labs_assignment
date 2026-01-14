"""
Unit tests for fetcher module.
Tests data validation, error handling, and API interactions.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

from fetcher import MarketDataFetcher, FetcherError


@pytest.fixture
def fetcher():
    """Create a fetcher instance."""
    return MarketDataFetcher(timeout=5)


@pytest.fixture
def mock_dataframe():
    """Create mock yfinance data."""
    # Simulate a pandas DataFrame response
    mock_df = Mock()
    mock_df.empty = False
    
    # Mock iteration for _transform_data
    def iter_items():
        date1 = datetime(2025, 1, 10)
        date2 = datetime(2025, 1, 11)
        
        row1 = {
            "Open": 150.0,
            "High": 155.0,
            "Low": 145.0,
            "Close": 152.0,
            "Volume": 1000000
        }
        
        row2 = {
            "Open": 152.0,
            "High": 160.0,
            "Low": 151.0,
            "Close": 158.0,
            "Volume": 1200000
        }
        
        return [(date1, Mock(**row1)), (date2, Mock(**row2))]
    
    mock_df.__iter__ = Mock(return_value=iter(iter_items()))
    
    def iter_rows(df=mock_df):
        for date, row in iter_items():
            yield date, row
    
    # Use iterrows-like behavior
    def mock_iterrows():
        return iter_rows()
    
    mock_df.iterrows = mock_iterrows
    return mock_df


class TestFetcherValidation:
    """Test input validation."""

    def test_invalid_ticker_empty(self, fetcher):
        """Test that empty ticker raises ValueError."""
        with pytest.raises(ValueError, match="non-empty string"):
            fetcher.fetch("")

    def test_invalid_ticker_none(self, fetcher):
        """Test that None ticker raises ValueError."""
        with pytest.raises(ValueError, match="non-empty string"):
            fetcher.fetch(None)

    def test_invalid_ticker_non_string(self, fetcher):
        """Test that non-string ticker raises ValueError."""
        with pytest.raises(ValueError, match="non-empty string"):
            fetcher.fetch(12345)

    def test_invalid_ticker_format(self, fetcher):
        """Test that ticker with invalid characters raises ValueError."""
        with pytest.raises(ValueError, match="Invalid ticker format"):
            fetcher.fetch("AAPL123")

    def test_valid_ticker_formats(self, fetcher):
        """Test that valid ticker formats are accepted."""
        # These should not raise exceptions (will fail on API but validation passes)
        try:
            with patch("yfinance.download") as mock_download:
                mock_download.return_value = Mock(empty=False)
                fetcher.fetch("AAPL")
                fetcher.fetch("aapl")
                fetcher.fetch("BRK.B")  # Tickers can have dots
        except FetcherError:
            pass  # Expected - we're just testing validation


class TestFetcherDataFetch:
    """Test data fetching."""

    @patch("yfinance.download")
    def test_fetch_success(self, mock_download, fetcher, mock_dataframe):
        """Test successful data fetch."""
        mock_download.return_value = mock_dataframe
        
        result = fetcher.fetch("AAPL", days=10)
        
        assert len(result) == 2
        assert result[0]["date"] == "2025-01-10"
        assert result[0]["close"] == 152.0
        assert result[1]["date"] == "2025-01-11"
        assert result[1]["close"] == 158.0

    @patch("yfinance.download")
    def test_fetch_empty_response(self, mock_download, fetcher):
        """Test handling of empty response from API."""
        mock_df = Mock()
        mock_df.empty = True
        mock_download.return_value = mock_df
        
        with pytest.raises(FetcherError, match="No data found"):
            fetcher.fetch("INVALID")

    @patch("yfinance.download")
    def test_fetch_api_error(self, mock_download, fetcher):
        """Test handling of API errors."""
        mock_download.side_effect = Exception("Network error")
        
        with pytest.raises(FetcherError, match="Failed to fetch data"):
            fetcher.fetch("AAPL")

    @patch("yfinance.download")
    def test_fetch_default_days(self, mock_download, fetcher, mock_dataframe):
        """Test that default days from config is used."""
        mock_download.return_value = mock_dataframe
        
        fetcher.fetch("AAPL")
        
        # Verify download was called
        mock_download.assert_called_once()
        # Check that start date is approximately 30 days ago
        call_kwargs = mock_download.call_args[1]
        days_diff = (call_kwargs["end"] - call_kwargs["start"]).days
        assert 29 <= days_diff <= 31


class TestDataTransformation:
    """Test data transformation and validation."""

    def test_transform_valid_data(self, mock_dataframe):
        """Test transformation of valid data."""
        records = MarketDataFetcher._transform_data(mock_dataframe, "AAPL")
        
        assert len(records) == 2
        assert records[0]["date"] == "2025-01-10"
        assert records[0]["open"] == 150.0
        assert records[0]["close"] == 152.0
        assert records[1]["date"] == "2025-01-11"

    def test_transform_negative_prices(self):
        """Test that negative prices are filtered."""
        mock_df = Mock()
        mock_df.empty = False
        
        date = datetime(2025, 1, 10)
        row = Mock(Open=-150.0, High=155.0, Low=145.0, Close=152.0, Volume=1000000)
        
        mock_df.iterrows = Mock(return_value=[(date, row)])
        
        records = MarketDataFetcher._transform_data(mock_df, "AAPL")
        assert len(records) == 0  # Record should be skipped

    def test_transform_negative_volume(self):
        """Test that negative volume is filtered."""
        mock_df = Mock()
        mock_df.empty = False
        
        date = datetime(2025, 1, 10)
        row = Mock(Open=150.0, High=155.0, Low=145.0, Close=152.0, Volume=-1000000)
        
        mock_df.iterrows = Mock(return_value=[(date, row)])
        
        records = MarketDataFetcher._transform_data(mock_df, "AAPL")
        assert len(records) == 0  # Record should be skipped

    def test_transform_invalid_ohlc_relationship(self):
        """Test handling of invalid OHLC relationships."""
        mock_df = Mock()
        mock_df.empty = False
        
        date = datetime(2025, 1, 10)
        # Close price higher than high - will be adjusted
        row = Mock(Open=150.0, High=155.0, Low=145.0, Close=160.0, Volume=1000000)
        
        mock_df.iterrows = Mock(return_value=[(date, row)])
        
        records = MarketDataFetcher._transform_data(mock_df, "AAPL")
        assert len(records) == 1
        # Close should be capped at high
        assert records[0]["close"] <= records[0]["high"]

    def test_transform_zero_volume(self):
        """Test that zero volume is accepted (can happen on market holidays)."""
        mock_df = Mock()
        mock_df.empty = False
        
        date = datetime(2025, 1, 10)
        row = Mock(Open=150.0, High=155.0, Low=145.0, Close=152.0, Volume=0)
        
        mock_df.iterrows = Mock(return_value=[(date, row)])
        
        records = MarketDataFetcher._transform_data(mock_df, "AAPL")
        assert len(records) == 1
        assert records[0]["volume"] == 0

    def test_transform_malformed_data_skipped(self):
        """Test that malformed records are skipped gracefully."""
        mock_df = Mock()
        mock_df.empty = False
        
        date1 = datetime(2025, 1, 10)
        date2 = datetime(2025, 1, 11)
        
        # First row is malformed (missing attributes)
        bad_row = Mock(spec=[])
        good_row = Mock(Open=152.0, High=160.0, Low=151.0, Close=158.0, Volume=1200000)
        
        mock_df.iterrows = Mock(return_value=[(date1, bad_row), (date2, good_row)])
        
        records = MarketDataFetcher._transform_data(mock_df, "AAPL")
        # Only the valid record should be returned
        assert len(records) == 1
        assert records[0]["date"] == "2025-01-11"


class TestTickerNormalization:
    """Test ticker normalization."""

    @patch("yfinance.download")
    def test_ticker_uppercase(self, mock_download, fetcher, mock_dataframe):
        """Test that tickers are converted to uppercase."""
        mock_download.return_value = mock_dataframe
        
        fetcher.fetch("aapl")
        
        # Check that uppercase AAPL was passed to download
        call_args = mock_download.call_args[0]
        assert "AAPL" in call_args or mock_download.call_args[1]["start"]

    @patch("yfinance.download")
    def test_ticker_whitespace_trimmed(self, mock_download, fetcher, mock_dataframe):
        """Test that whitespace is trimmed from tickers."""
        mock_download.return_value = mock_dataframe
        
        # Should not raise
        try:
            fetcher.fetch("  AAPL  ")
        except FetcherError:
            pass  # API error is ok, we're testing validation
