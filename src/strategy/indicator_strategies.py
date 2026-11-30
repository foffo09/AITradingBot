"""Backtest-only, long-only strategies built on causal indicators.

Contract of BacktestEngine: signal 1 = enter long, -1 = exit, 0 = hold, decided on the close of bar t and
executed on the open of bar t+1. No strategy here sends orders or feeds live proposals.
"""
from __future__ import annotations

from numbers import Real


from src.data import indicators


def _int(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, Real) or int(value) != value or not low <= value <= high:
        raise ValueError(f'{name} must be an integer between {low} and {high}.')
    return int(value)


def _float(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, Real) or not low <= value <= high:
        raise ValueError(f'{name} must be between {low} and {high}.')
    return float(value)


def _frame(data, entry, exit_, entry_reason, exit_reason):
    df = data.copy()
    df['signal'] = 0
    df.loc[entry.fillna(False).astype(bool), 'signal'] = 1
    df.loc[exit_.fillna(False).astype(bool) & (df['signal'] == 0), 'signal'] = -1
    df['signal_reason'] = df['signal'].map({1: entry_reason, -1: exit_reason, 0: 'No rule triggered on this closed bar.'})
    return df


class RSIReversionStrategy:
    name = 'rsi'

    def __init__(self, window=14, oversold=30, overbought=70):
        self.window = _int(window, 'window', 2, 100)
        self.oversold = _float(oversold, 'oversold', 1, 49)
        self.overbought = _float(overbought, 'overbought', 51, 99)
        self.warmup_bars = self.window + 1
        self.parameters = {'window': self.window, 'oversold': self.oversold, 'overbought': self.overbought}

    def generate_signals(self, data):
        value = indicators.rsi(data['close'], self.window)
        entry = (value.shift(1) < self.oversold) & (value >= self.oversold)
        exit_ = value > self.overbought
        return _frame(data, entry, exit_, f'RSI{self.window} crossed back above {self.oversold:g} (oversold exit).',
                      f'RSI{self.window} above {self.overbought:g} (overbought).')


class MACDCrossStrategy:
    name = 'macd'

    def __init__(self, fast=12, slow=26, signal=9):
        self.fast = _int(fast, 'fast', 2, 100)
        self.slow = _int(slow, 'slow', 3, 200)
        self.signal = _int(signal, 'signal', 2, 100)
        if self.fast >= self.slow:
            raise ValueError('fast must be smaller than slow.')
        self.warmup_bars = self.slow + self.signal
        self.parameters = {'fast': self.fast, 'slow': self.slow, 'signal': self.signal}

    def generate_signals(self, data):
        frame = indicators.macd(data['close'], self.fast, self.slow, self.signal)
        above = frame['macd'] > frame['signal']
        valid = frame['signal'].notna() & frame['signal'].shift(1).notna()
        entry = valid & above & ~above.shift(1, fill_value=False)
        exit_ = valid & ~above & above.shift(1, fill_value=False)
        return _frame(data, entry, exit_, 'MACD crossed above its signal line.', 'MACD crossed below its signal line.')


class BollingerReversionStrategy:
    name = 'bollinger'

    def __init__(self, window=20, width=2.0):
        self.window = _int(window, 'window', 5, 200)
        self.width = _float(width, 'width', 0.5, 4)
        self.warmup_bars = self.window + 1
        self.parameters = {'window': self.window, 'width': self.width}

    def generate_signals(self, data):
        bands = indicators.bollinger(data['close'], self.window, self.width)
        close = data['close']
        entry = (close.shift(1) < bands['lower'].shift(1)) & (close >= bands['lower'])
        exit_ = close >= bands['middle']
        return _frame(data, entry, exit_, 'Close returned inside the lower Bollinger band.',
                      'Close reached the Bollinger middle band.')


class BreakoutStrategy:
    name = 'breakout'

    def __init__(self, window=20, exit_window=10):
        self.window = _int(window, 'window', 5, 200)
        self.exit_window = _int(exit_window, 'exit_window', 2, 200)
        self.warmup_bars = max(self.window, self.exit_window) + 1
        self.parameters = {'window': self.window, 'exit_window': self.exit_window}

    def generate_signals(self, data):
        # Channels use only the bars *before* t, so the current bar can break them.
        resistance = data['high'].rolling(self.window, min_periods=self.window).max().shift(1)
        support = data['low'].rolling(self.exit_window, min_periods=self.exit_window).min().shift(1)
        entry = data['close'] > resistance
        exit_ = data['close'] < support
        return _frame(data, entry, exit_, f'Close broke the {self.window}-bar high (resistance).',
                      f'Close broke the {self.exit_window}-bar low (support).')


STRATEGIES = {cls.name: cls for cls in (RSIReversionStrategy, MACDCrossStrategy, BollingerReversionStrategy, BreakoutStrategy)}
