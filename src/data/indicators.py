"""Chart indicators (analysis only, never order signals). Causal: each value uses only that bar and earlier ones.

Conventions follow the usual definitions; warm-up bars stay NaN (shown as N/D), never back-filled.
"""
from __future__ import annotations

import pandas as pd


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = (close.ewm(span=fast, adjust=False, min_periods=fast).mean()
            - close.ewm(span=slow, adjust=False, min_periods=slow).mean())
    trigger = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame({'macd': line, 'signal': trigger, 'histogram': line - trigger})


def bollinger(close: pd.Series, window: int = 20, width: float = 2.0) -> pd.DataFrame:
    middle = close.rolling(window, min_periods=window).mean()
    spread = close.rolling(window, min_periods=window).std(ddof=0) * width  # population std, as in Bollinger's definition
    return pd.DataFrame({'upper': middle + spread, 'middle': middle, 'lower': middle - spread})


def atr(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    previous = close.shift(1)
    true_range = pd.concat([high - low, (high - previous).abs(), (low - previous).abs()], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / window, adjust=False, min_periods=window).mean()  # Wilder smoothing


def stochastic(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14, smooth: int = 3) -> pd.DataFrame:
    lowest = low.rolling(window, min_periods=window).min()
    highest = high.rolling(window, min_periods=window).max()
    span = highest - lowest
    k = (100 * (close - lowest) / span).where(span > 0)  # flat range: undefined, stays N/D
    return pd.DataFrame({'k': k, 'd': k.rolling(smooth, min_periods=smooth).mean()})


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """Wilder RSI, same formula as the chart's RSI14 (src/strategy/trend.py)."""
    changes = close.diff()
    gains = changes.clip(lower=0).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    losses = (-changes.clip(upper=0)).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    return (100 - 100 / (1 + gains / losses)).mask((gains == 0) & (losses == 0), 50)
