"""Analytical BUY/SELL/NEUTRAL signals on the last *closed* MT5 bar. Read-only: nothing here sends or sizes orders.

Each strategy is judged on closed bars only. 1 = BUY, -1 = SELL (for the long-only backtest strategies this is
their exit rule, read here as a sell signal), 0 = NEUTRAL. Levels come from ``plan_levels`` (ATR14 x 1.5 stop,
structure-capped target) around the live bid/ask, so a signal is never published without a fresh quote.
"""
from __future__ import annotations

import math

import pandas as pd

from src.data import indicators
from src.strategy.indicator_strategies import STRATEGIES
from src.strategy.levels import LevelConfig, plan_levels
from src.strategy.moving_average import MovingAverageStrategy

_SECONDS = {'1Min': 60, '5Min': 300, '15Min': 900, '30Min': 1800, '1Hour': 3600, '4Hour': 14400,
            '1Day': 86400, '1Week': 7 * 86400}
# Spread above this share of ATR14 is abnormal for this timeframe: the cost would eat the expected move.
MAX_SPREAD_ATR = 0.5
# On D1/W1/MN1 the ATR is large, so the spread is also capped against the price (a rollover spike is still caught).
# Default 0.1% of price: not validated on a real broker; the Windows diagnostic reports the real spreads to compare.
MAX_SPREAD_PRICE = 0.001


def max_spread_price():
    """Spread cap as a fraction of price (env MT5_MAX_SPREAD_PRICE, from 0.0001 to 0.01); invalid -> default."""
    import os
    try:
        value = float(os.environ.get('MT5_MAX_SPREAD_PRICE', MAX_SPREAD_PRICE))
    except ValueError:
        return MAX_SPREAD_PRICE
    return value if 0.0001 <= value <= 0.01 else MAX_SPREAD_PRICE


def closed_bars(data, interval, now):
    """Rows whose interval has ended at ``now`` (MT5 position 0 is the bar still forming)."""
    if interval == '1Month':
        # Month bars start at the *server's* midnight: a UTC month offset would close them a day early.
        # The newest monthly bar is the current month, so only the earlier ones are closed.
        return data.iloc[:-1]
    return data[data['timestamp'] + pd.Timedelta(seconds=_SECONDS[interval]) <= now]


def _stale(bars, interval, quote):
    """The last closed bar must end within one interval of the live quote (no Friday rule priced on Monday)."""
    if interval == '1Month':
        return None
    end = bars['timestamp'].iloc[-1] + pd.Timedelta(seconds=_SECONDS[interval])
    gap = (pd.Timestamp(quote['timestamp']) - end).total_seconds()
    if gap > _SECONDS[interval]:
        return f'Last closed {interval} bar ended {gap / 60:.0f} min before the live quote (market reopened or history lagging): wait for a new closed bar.'
    return None


def _spread_reason(spread, atr, price, interval):
    cap = max_spread_price()
    if spread > MAX_SPREAD_ATR * atr or spread > cap * price:
        return (f'Abnormal spread {spread:g} (limits: {MAX_SPREAD_ATR:g} x ATR14 = {MAX_SPREAD_ATR * atr:.5g}, '
                f'{cap:.2%} of price = {cap * price:.5g}, MT5_MAX_SPREAD_PRICE) on {interval}: suspended.')
    return None


def risk_stop(data, interval, quote, now=None):
    """(blocked_reason | None, stop distance) for sizing: the widest stop a signal could use (plan_levels BUY/SELL and
    1.5 x ATR14 on closed bars), so the lot never risks more than the limit whatever the signal's stop is."""
    now = now or pd.Timestamp.now(tz='UTC')
    bars = closed_bars(data, interval, now).reset_index(drop=True)
    if len(bars) < 40:
        return f'Only {len(bars)} closed bars: at least 40 are needed.', None
    stale = _stale(bars, interval, quote)
    if stale:
        return stale, None
    spread = quote['ask'] - quote['bid']
    config = LevelConfig()
    atr = float(indicators.atr(bars['high'], bars['low'], bars['close'], config.atr_period).iloc[-1])
    if not math.isfinite(atr) or atr <= 0:
        return 'ATR14 not available on the closed bars.', None
    blocked = _spread_reason(spread, atr, quote['bid'], interval)
    if blocked:
        return blocked, None
    stops = [config.atr_multiple * atr]
    for side, entry in (('BUY', quote['ask']), ('SELL', quote['bid'])):
        try:
            stops.append(plan_levels(bars, side, entry, spread)['stop_distance'])
        except ValueError:
            pass  # that side would publish no signal (kept NEUTRAL), so it cannot size one either
    return None, max(stops)


def strategies():
    return {'sma': MovingAverageStrategy(10, 30), **{name: cls() for name, cls in STRATEGIES.items()}}


def evaluate(data, interval, quote, now=None):
    """Return (blocked_reason | None, atr, rows). ``quote`` must be a live MT5 quote (bid/ask/timestamp)."""
    now = now or pd.Timestamp.now(tz='UTC')
    bars = closed_bars(data, interval, now).reset_index(drop=True)
    if len(bars) < 40:
        return f'Only {len(bars)} closed bars: at least 40 are needed for the strategies.', None, []
    atr = float(indicators.atr(bars['high'], bars['low'], bars['close'], LevelConfig().atr_period).iloc[-1])
    if not math.isfinite(atr) or atr <= 0:
        return 'ATR14 not available on the closed bars.', None, []
    spread = quote['ask'] - quote['bid']
    blocked = _spread_reason(spread, atr, quote['bid'], interval) or _stale(bars, interval, quote)
    if blocked:
        return blocked, atr, []
    bar_time = bars['timestamp'].iloc[-1].isoformat()
    rows = []
    for name, strategy in strategies().items():
        frame = strategy.generate_signals(bars)
        # Only a rule that *starts* on the last closed bar is a signal (e.g. "close above the middle band" is a
        # state that lasts many bars: reported once, when it begins).
        value = int(frame['signal'].iloc[-1]) if frame['signal'].iloc[-1] != frame['signal'].iloc[-2] else 0
        row = {'strategy': name, 'direction': 'NEUTRAL', 'bar_time': bar_time, 'price': None, 'stop_loss': None,
               'take_profit': None, 'reason': 'No rule triggered on the last closed bar.'}
        if value:
            side = 'BUY' if value > 0 else 'SELL'
            entry = quote['ask'] if side == 'BUY' else quote['bid']
            row['reason'] = str(frame['signal_reason'].iloc[-1])
            try:
                levels = plan_levels(bars, side, entry, spread)
                row.update(direction=side, price=entry, stop_loss=round(levels['stop_loss'], 10), take_profit=round(levels['take_profit'], 10))
            except ValueError as error:
                row['reason'] += f' Levels not computable ({error}): kept NEUTRAL.'
        rows.append(row)
    return None, atr, rows
