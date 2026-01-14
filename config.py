"""
Configuration management for the stock market service.
Handles environment variables and default settings.
"""

import os
from pathlib import Path


class Config:
    """Application configuration loaded from environment variables."""

    # Database
    DB_PATH = os.getenv("DB_PATH", "market_data.db")
    
    # API Server
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", 8000))
    
    # Default ticker for startup (can be overridden via endpoint)
    DEFAULT_TICKER = os.getenv("DEFAULT_TICKER", "AAPL")
    
    # Fetch interval in seconds (not used if on-demand, but available)
    FETCH_INTERVAL = int(os.getenv("FETCH_INTERVAL", 3600))
    
    # Number of days of historical data to fetch on first request
    HISTORICAL_DAYS = int(os.getenv("HISTORICAL_DAYS", 30))
    
    # yfinance parameters
    YFINANCE_TIMEOUT = int(os.getenv("YFINANCE_TIMEOUT", 10))
    
    @staticmethod
    def validate():
        """Validate configuration values."""
        if not Config.DB_PATH:
            raise ValueError("DB_PATH cannot be empty")
        if Config.PORT <= 0 or Config.PORT > 65535:
            raise ValueError("PORT must be between 1 and 65535")
        if Config.FETCH_INTERVAL <= 0:
            raise ValueError("FETCH_INTERVAL must be positive")
