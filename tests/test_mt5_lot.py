import json

import pytest

from src.risk.mt5_lot import RiskLimits, load_limits, lot_check

# XAUUSD-like contract: 100 oz, tick 0.01 worth 1 USD per lot (broker-declared in real use).
GOLD = {'trade_tick_size': 0.01, 'trade_tick_value': 1.0, 'volume_min': 0.01, 'volume_step': 0.01, 'volume_max': 100.0}


def test_owner_capital_cannot_afford_the_minimum_gold_lot_and_is_told_why():
    """~100 USD, stop 1.5 x ATR ~ 6 USD on gold: 0.01 lot risks 6 USD = 6% > 1%. Refused, not forced."""
    result = lot_check(equity=99.81, currency='USD', stop_distance=6.0, spec=GOLD, open_risk=0, loss_today=0)
    assert not result['ok'] and result['lots'] is None
    assert result['min_lot_risk'] == 6.0 and 'refused, the size is not forced' in result['reason']
    assert '6.0% of 99.81 USD' in result['reason']


def test_lots_fit_the_per_trade_limit_and_round_down_to_the_step():
    result = lot_check(equity=10_000, currency='USD', stop_distance=6.0, spec=GOLD, open_risk=0, loss_today=0)
    assert result['ok'] and result['lots'] == 0.16  # 100 USD budget / 600 USD per lot = 0.1666 -> 0.16
    assert result['risk_amount'] == 96.0 and result['risk_pct'] <= 0.01


def test_total_open_risk_and_daily_loss_block_new_proposals():
    full = lot_check(equity=10_000, currency='USD', stop_distance=6.0, spec=GOLD, open_risk=300, loss_today=0)
    assert not full['ok'] and '3%' in full['reason']
    partial = lot_check(equity=10_000, currency='USD', stop_distance=6.0, spec=GOLD, open_risk=250, loss_today=0)
    assert partial['ok'] and partial['budget'] == 50 and partial['lots'] == 0.08
    stopped = lot_check(equity=10_000, currency='USD', stop_distance=6.0, spec=GOLD, open_risk=0, loss_today=300)
    assert not stopped['ok'] and 'until tomorrow' in stopped['reason']


@pytest.mark.parametrize('field,value', [('stop_distance', 0), ('stop_distance', None), ('equity', float('nan'))])
def test_missing_stop_or_values_mean_no_check_never_a_guess(field, value):
    kwargs = dict(equity=10_000, currency='USD', stop_distance=6.0, spec=GOLD, open_risk=0, loss_today=0)
    kwargs[field] = value
    result = lot_check(**kwargs)
    assert not result['ok'] and 'N/D' in result['reason']
    broken = lot_check(**{**kwargs, field: 6.0 if field == 'stop_distance' else 10_000, 'spec': {**GOLD, 'trade_tick_value': None}})
    assert not broken['ok'] and 'tick value' in broken['reason']


def test_limits_come_from_the_file_and_never_loosen_on_errors(tmp_path):
    good = tmp_path / 'limits.json'
    good.write_text(json.dumps({'per_trade': 0.005, 'total_open': 0.02, 'daily_loss': 0.02}))
    assert load_limits(good) == RiskLimits(0.005, 0.02, 0.02)
    for bad in ({'per_trade': 0.5, 'total_open': 0.6, 'daily_loss': 0.03}, {'per_trade': 0.04, 'total_open': 0.03, 'daily_loss': 0.03}, 'nonsense'):
        good.write_text(json.dumps(bad) if isinstance(bad, dict) else bad)
        assert load_limits(good) == RiskLimits()
    assert load_limits(tmp_path / 'missing.json') == RiskLimits(0.01, 0.03, 0.03)
    assert load_limits() == RiskLimits(0.01, 0.03, 0.03), 'shipped file holds the owner-approved 1% / 3% / 3%'
