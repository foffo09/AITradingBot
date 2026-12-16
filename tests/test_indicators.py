import math

import numpy as np
import pandas as pd
import pytest

from src.data.indicators import atr, bollinger, macd, stochastic


def test_bollinger_matches_hand_computed_band():
    close = pd.Series([1., 2., 3., 4., 5.])
    bands = bollinger(close, window=5, width=2)
    std = math.sqrt(2)  # population std of 1..5
    assert bands['middle'].iloc[-1] == 3
    assert bands['upper'].iloc[-1] == pytest.approx(3 + 2 * std)
    assert bands['lower'].iloc[-1] == pytest.approx(3 - 2 * std)
    assert bands.iloc[:4].isna().all().all(), 'warm-up stays N/D'


def test_atr_uses_true_range_with_gaps_and_wilder_smoothing():
    high = pd.Series([10., 12., 11.])
    low = pd.Series([9., 10., 8.])
    close = pd.Series([9.5, 11., 10.])
    # true ranges: 1, max(2, 2.5, 0.5)=2.5, max(3, 0, 3)=3
    values = atr(high, low, close, window=2)
    assert math.isnan(values.iloc[0])
    first = (1 + 0.5 * (2.5 - 1))  # ewm alpha=1/2 seeded by the first true range
    assert values.iloc[1] == pytest.approx(first)
    assert values.iloc[2] == pytest.approx(first + 0.5 * (3 - first))


def test_stochastic_bounds_and_flat_range_is_undefined():
    high = pd.Series([10., 11., 12., 13.])
    low = pd.Series([8., 9., 10., 11.])
    close = pd.Series([9., 10., 12., 11.])
    result = stochastic(high, low, close, window=3, smooth=2)
    # last window: low 9..11 -> 9, high 11..13 -> 13; (11-9)/(13-9)=50
    assert result['k'].iloc[-1] == pytest.approx(50)
    assert result['k'].iloc[-2] == pytest.approx(100 * (12 - 8) / (12 - 8))
    assert result['d'].iloc[-1] == pytest.approx((100 + 50) / 2)
    flat = stochastic(pd.Series([5.] * 4), pd.Series([5.] * 4), pd.Series([5.] * 4), window=3)
    assert flat['k'].isna().all()


def test_macd_line_signal_and_histogram_are_consistent():
    close = pd.Series(np.linspace(1.0, 2.0, 60))
    result = macd(close)
    assert result['macd'].iloc[:25].isna().all() and result['signal'].iloc[:33].isna().all()
    assert (result['macd'].dropna() > 0).all(), 'rising series: fast EMA above slow EMA'
    assert np.allclose(result['histogram'].dropna(), (result['macd'] - result['signal']).dropna())


@pytest.mark.parametrize('compute', [
    lambda d: macd(d['close'])['macd'], lambda d: bollinger(d['close'])['upper'],
    lambda d: atr(d['high'], d['low'], d['close']), lambda d: stochastic(d['high'], d['low'], d['close'])['k']])
def test_indicators_never_look_ahead(compute):
    """Appending future bars must not change any earlier value."""
    rng = np.random.default_rng(7)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 120)))
    data = pd.DataFrame({'close': close, 'high': close * 1.005, 'low': close * 0.995})
    past, full = compute(data.iloc[:80]), compute(data)
    pd.testing.assert_series_equal(past, full.iloc[:80])
