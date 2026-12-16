"""MT5 analytical signals (D3) and symbol costs (D5): closed bars only, live quote required, never an order."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.broker.mt5_process import MT5Process
from src.broker.mt5_readonly import MT5ReadError
from src.strategy import mt5_signals

ORIGIN = {'Origin': 'http://127.0.0.1:8123', 'X-Local-Request': '1'}
NOW = pd.Timestamp('2026-12-14T12:30:00Z')
CLOCK = {'offset_s': 7200, 'residual_s': 0.0, 'symbol': 'XAUUSD', 'measured_at': '2026-12-14T12:00:00+00:00', 'server': 'S', 'verified': True}


def _bars(closes, now=NOW):
    """Hourly bars ending with the bar still forming at ``now`` (MT5 position 0)."""
    stamps = pd.date_range(end=now.floor('h'), periods=len(closes), freq='h')
    close = np.asarray(closes, dtype=float)
    data = pd.DataFrame({'timestamp': stamps, 'open': close, 'high': close + 1.0, 'low': close - 1.0, 'close': close, 'volume': 10.0})
    data.attrs.update(source='MetaTrader 5 terminal', quality='real', interval='1Hour', clock=CLOCK)
    return data


def _breakout():
    # Flat range, then the last *closed* bar breaks the 20-bar high; the forming bar would undo it.
    closes = [2000.0 + (i % 3) for i in range(60)] + [2010.0, 1990.0]
    return _bars(closes)


# Price kept rising after the breakout bar, so the target is not capped by that bar's high.
QUOTE = {'bid': 2011.8, 'ask': 2012.1, 'timestamp': NOW.isoformat(), 'source': 'MetaTrader 5 terminal tick'}


def test_forming_bar_is_excluded():
    data = _bars([2000.0] * 5)
    assert len(mt5_signals.closed_bars(data, '1Hour', NOW)) == 4
    monthly = data.assign(timestamp=pd.date_range('2026-08-01', periods=5, freq='MS', tz='UTC'))
    assert list(mt5_signals.closed_bars(monthly, '1Month', NOW)['timestamp'].dt.month) == [8, 9, 10, 11]


def test_breakout_on_last_closed_bar_gives_buy_with_levels_around_the_live_ask():
    blocked, atr, rows = mt5_signals.evaluate(_breakout(), '1Hour', QUOTE, NOW)
    assert blocked is None and atr > 0
    by_name = {row['strategy']: row for row in rows}
    assert set(by_name) == {'sma', 'rsi', 'macd', 'bollinger', 'breakout'}
    buy = by_name['breakout']
    assert buy['direction'] == 'BUY' and buy['price'] == QUOTE['ask']
    assert buy['stop_loss'] < buy['price'] < buy['take_profit']
    assert buy['bar_time'] == (NOW.floor('h') - pd.Timedelta(hours=1)).isoformat()
    assert all(row['direction'] in {'BUY', 'SELL', 'NEUTRAL'} for row in rows)
    assert all(row['price'] is None for row in rows if row['direction'] == 'NEUTRAL')
    assert mt5_signals.evaluate(_breakout(), '1Hour', QUOTE, NOW) == (blocked, atr, rows), 'deterministic'


def test_abnormal_spread_and_short_history_block_signals():
    blocked, _, rows = mt5_signals.evaluate(_breakout(), '1Hour', {**QUOTE, 'bid': 2000.0, 'ask': 2010.0}, NOW)
    assert 'Abnormal spread' in blocked and rows == []
    blocked, _, rows = mt5_signals.evaluate(_bars([2000.0] * 10), '1Hour', QUOTE, NOW)
    assert 'closed bars' in blocked and rows == []


SPEC = {'volume_min': 0.01, 'volume_step': 0.01, 'volume_max': 100.0, 'trade_tick_size': 0.01, 'trade_tick_value': 1.0,
        'point': 0.01, 'spread_points': 30.0}


@pytest.fixture
def client(tmp_path, monkeypatch):
    from src.api.local_app import create_local_app
    monkeypatch.setattr(MT5Process, 'state', property(lambda self: 'connected'))
    monkeypatch.setattr(MT5Process, 'market_data', lambda self, symbol, interval: _bars([2000.0 + (i % 3) for i in range(60)] + [2010.0, 1990.0], pd.Timestamp.now(tz='UTC')))
    monkeypatch.setattr(MT5Process, 'risk_inputs', lambda self, symbol: {'spec': SPEC})
    monkeypatch.setattr(MT5Process, 'latest_quote', lambda self, symbol: QUOTE)
    from src.api import local_app  # tests never depend on the owner's config/eventi.json
    monkeypatch.setattr(local_app, 'traffic_light', lambda: {'level': 'OPERARE', 'reason': 'test', 'active': []})
    c = TestClient(create_local_app(data_dir=tmp_path, port=8123), base_url='http://127.0.0.1:8123')
    assert c.get('/api/v1/session', headers={'Origin': ORIGIN['Origin']}).status_code == 200
    return c


def test_signals_endpoint_reports_signals_costs_and_disabled_orders(client):
    body = client.get('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert body['status'] == 'ready' and body['order_submission'] == 'disabled'
    assert {row['strategy'] for row in body['signals']} == {'sma', 'rsi', 'macd', 'bollinger', 'breakout'}
    assert next(row for row in body['signals'] if row['strategy'] == 'breakout')['direction'] == 'BUY'
    costs = body['costs']
    assert costs['volume_min'] == 0.01 and costs['spread_points'] == 30.0 and costs['point_value_per_lot'] == pytest.approx(1.0)
    assert costs['spread'] == pytest.approx(0.3) and costs['atr14'] > 0
    automation = client.get('/api/v1/state?context=mt5').json()['automation']
    assert automation['state'] == 'STOPPED' and automation['execution_enabled'] is False and automation['intents'] == 0


def test_no_live_quote_unverified_clock_or_disconnected_block_signals(client, monkeypatch):
    def closed(self, symbol):
        raise MT5ReadError('Last tick is 172800 s old', status='stale')
    monkeypatch.setattr(MT5Process, 'latest_quote', closed)
    body = client.get('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert body['status'] == 'blocked' and body['signals'] == [] and 'No live quote' in body['reason']
    assert body['costs']['volume_min'] == 0.01, 'costs stay visible while signals are blocked'

    monkeypatch.setattr(MT5Process, 'latest_quote', lambda self, symbol: QUOTE)
    unverified = _bars([2000.0] * 60, pd.Timestamp.now(tz='UTC'))
    unverified.attrs['clock'] = {**CLOCK, 'verified': False}
    monkeypatch.setattr(MT5Process, 'market_data', lambda self, symbol, interval: unverified)
    body = client.get('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert body['status'] == 'blocked' and 'clock not verified' in body['reason']

    monkeypatch.setattr(MT5Process, 'state', property(lambda self: 'disconnected'))
    body = client.get('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert body['status'] == 'unavailable' and body['signals'] == []


def test_a_rule_still_true_on_the_next_bar_is_not_repeated():
    closes = [2000.0 + (i % 3) for i in range(60)] + [2010.0, 2011.5, 1990.0]  # two consecutive breakouts
    _, _, rows = mt5_signals.evaluate(_bars(closes), '1Hour', QUOTE, NOW)
    assert next(row for row in rows if row['strategy'] == 'breakout')['direction'] == 'NEUTRAL'


@pytest.mark.parametrize('level', ['BLOCCO', 'PRUDENZA'])
def test_event_traffic_light_reaches_signals_and_risk(client, monkeypatch, level):
    from src.api import local_app
    light = {'level': level, 'reason': 'NFP USA until 14:00', 'active': []}
    monkeypatch.setattr(local_app, 'traffic_light', lambda: light)
    monkeypatch.setattr(MT5Process, 'risk_inputs', lambda self, symbol: {
        'spec': SPEC, 'equity': 10000.0, 'currency': 'USD', 'open_risk': 0.0, 'unprotected_positions': [], 'loss_today': 0.0, 'clock': CLOCK})
    signals = client.get('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour').json()
    risk = client.get('/api/v1/risk/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert client.get('/api/v1/events').json()['level'] == level
    assert risk['limits']['events_level'] == level
    if level == 'BLOCCO':
        assert signals['status'] == 'blocked' and signals['signals'] == [] and 'BLOCCO' in signals['reason']
        assert risk['ok'] is False and 'BLOCCO' in risk['reason']
    else:
        assert signals['status'] == 'ready' and 'PRUDENZA' in signals['reason']
        assert risk['limits']['per_trade'] == pytest.approx(0.005) and 'halved' in risk['reason']


def test_month_bar_of_a_utc_plus_2_server_is_not_closed_a_day_early():
    """Review 14 Dec: December starts 30 Nov 22:00 UTC; on 2 Dec it is still forming."""
    starts = pd.DatetimeIndex(['2026-09-30 22:00', '2026-10-31 22:00', '2026-11-30 22:00'], tz='UTC')
    data = pd.DataFrame({'timestamp': starts, 'open': 1., 'high': 1., 'low': 1., 'close': 1., 'volume': 1.})
    closed = mt5_signals.closed_bars(data, '1Month', pd.Timestamp('2026-12-02 10:00', tz='UTC'))
    assert list(closed['timestamp']) == list(starts[:2])


def test_old_last_bar_blocks_signals_after_a_reopen():
    later = {**QUOTE, 'timestamp': (NOW + pd.Timedelta(hours=60)).isoformat()}  # Monday open, bars end Friday
    blocked, _, rows = mt5_signals.evaluate(_breakout(), '1Hour', later, NOW + pd.Timedelta(hours=60))
    assert rows == [] and 'before the live quote' in blocked


def test_spread_spike_blocks_even_when_atr_is_large():
    """Review 14 Dec: on 1Day/1Week 0.5 x ATR is huge; the 0.1%-of-price cap still catches a rollover spike."""
    assert mt5_signals._spread_reason(0.5, atr=60.0, price=2000.0, interval='1Day') is None
    reason = mt5_signals._spread_reason(4.0, atr=60.0, price=2000.0, interval='1Day')  # 4.0 < 30 (0.5 x ATR) but > 2.0
    assert reason and '0.10% of price' in reason


@pytest.mark.parametrize('env,expected', [(None, 0.001), ('0.002', 0.002), ('0.5', 0.001), ('0', 0.001), ('abc', 0.001)])
def test_spread_cap_is_configurable_within_safe_bounds(monkeypatch, env, expected):
    if env is None:
        monkeypatch.delenv('MT5_MAX_SPREAD_PRICE', raising=False)
    else:
        monkeypatch.setenv('MT5_MAX_SPREAD_PRICE', env)
    assert mt5_signals.max_spread_price() == expected
