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


def closed_bars(data, interval, now):
    """Rows whose interval has ended at ``now`` (MT5 position 0 is the bar still forming)."""
    starts = data['timestamp']
    ends = starts + pd.offsets.MonthBegin(1) if interval == '1Month' else starts + pd.Timedelta(seconds=_SECONDS[interval])
    return data[ends <= now]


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
    if spread > MAX_SPREAD_ATR * atr:
        return (f'Abnormal spread {spread:g} > {MAX_SPREAD_ATR:g} x ATR14 ({atr:.5g}) on {interval}: signals suspended.', atr, [])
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
