from __future__ import annotations

from datetime import datetime, timedelta, timezone
import zlib

import numpy as np
import pandas as pd


def generate_demo_prices(
    symbol: str = "AAPL",
    periods: int = 200,
    start_price: float = 100.0,
    drift: float = 0.0005,
    volatility: float = 0.012,
) -> pd.DataFrame:
    """Generate synthetic market data clearly marked as demo-only."""
    if periods <= 0:
        raise ValueError("periods must be positive")

    # Deterministic per symbol: a fixed seed made every instrument show the same fake series.
    random = np.random.default_rng(zlib.crc32(symbol.encode('utf-8')))
    # Geometric random walk: each candle opens at the previous close, so the series is continuous.
    close = start_price * np.exp(np.cumsum(drift + random.normal(0.0, volatility, periods)))
    open_ = np.concatenate(([start_price], close[:-1]))
    wick = np.abs(random.normal(0.0, volatility / 2, (2, periods)))
    high = np.maximum(open_, close) * (1 + wick[0])
    low = np.minimum(open_, close) * (1 - wick[1])
    volume = random.integers(800, 5000, periods)

    dates = pd.date_range(end=datetime.now(timezone.utc) - timedelta(days=1), periods=periods, freq="D")
    df = pd.DataFrame({
        "symbol": symbol,
        "timestamp": dates,
        "close": close,
        "open": open_,
        "high": high,
        "low": low,
        "volume": volume,
    })
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    df["is_synthetic"] = True
    df["data_quality"] = "synthetic-demo"
    return df


def generate_synthetic_market_data(symbol: str = "AAPL", periods: int = 200) -> pd.DataFrame:
    return generate_demo_prices(symbol=symbol, periods=periods)
