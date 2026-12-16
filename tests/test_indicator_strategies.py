import numpy as np
import pandas as pd
import pytest

from src.backtesting.engine import BacktestEngine
from src.strategy.indicator_strategies import (STRATEGIES, BollingerReversionStrategy, BreakoutStrategy,
                                               MACDCrossStrategy, RSIReversionStrategy)


def _bars(n=160, seed=3):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.015, n)))
    open_ = np.concatenate(([100.0], close[:-1]))
    return pd.DataFrame({'timestamp': pd.date_range('2026-01-01', periods=n, freq='D', tz='UTC'), 'open': open_,
                         'high': np.maximum(open_, close) * 1.004, 'low': np.minimum(open_, close) * 0.996,
                         'close': close, 'volume': 1000.0})


@pytest.mark.parametrize('name', sorted(STRATEGIES))
def test_signals_are_causal_valid_and_explained(name):
    strategy = STRATEGIES[name]()
    data = _bars()
    full = strategy.generate_signals(data)
    past = strategy.generate_signals(data.iloc[:100])
    pd.testing.assert_series_equal(full['signal'].iloc[:100], past['signal'])  # future bars change nothing
    assert full['signal'].isin([-1, 0, 1]).all() and full['signal_reason'].notna().all()
    assert (full['signal'] == 1).any(), 'fixture should trigger at least one entry'


def test_breakout_enters_only_above_the_previous_high():
    data = _bars(40)
    data.loc[30, ['close', 'high']] = data['high'].iloc[10:30].max() * 1.05
    signals = BreakoutStrategy(window=20, exit_window=10).generate_signals(data)
    assert signals['signal'].iloc[30] == 1 and 'resistance' in signals['signal_reason'].iloc[30]


def test_rsi_entry_is_the_cross_back_above_oversold():
    close = pd.Series([100 - i for i in range(20)] + [81, 83, 86, 90])
    data = pd.DataFrame({'close': close, 'open': close, 'high': close, 'low': close})
    signals = RSIReversionStrategy(window=5).generate_signals(data)
    first = signals.index[signals['signal'] == 1][0]
    from src.data.indicators import rsi
    value = rsi(close, 5)
    assert value.iloc[first - 1] < 30 <= value.iloc[first]


@pytest.mark.parametrize('build', [lambda: RSIReversionStrategy(oversold=60), lambda: MACDCrossStrategy(fast=30, slow=20),
                                   lambda: BollingerReversionStrategy(width=10), lambda: BreakoutStrategy(window=True)])
def test_invalid_parameters_are_rejected(build):
    with pytest.raises(ValueError):
        build()


@pytest.mark.parametrize('name', sorted(STRATEGIES))
def test_backtests_are_reproducible_and_pay_costs(name):
    from config.settings import AppSettings
    engine = BacktestEngine(AppSettings(trading_mode='demo'))
    data = _bars()
    first = engine.run(data, strategy=STRATEGIES[name]()).to_dict()
    second = engine.run(data, strategy=STRATEGIES[name]()).to_dict()
    assert first == second
    assert first['total_trades'] > 0
    assert first['fees_paid'] + first['spread_paid'] + first['slippage_paid'] > 0
