"""MT5 terminal → worker → FastAPI → dashboard: balances, currency, candles; read-only throughout."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.broker.mt5_process import MT5Process
from src.broker.mt5_readonly import MT5ReadError

ORIGIN = {'Origin': 'http://127.0.0.1:8123', 'X-Local-Request': '1'}


def _bars():
    stamps = pd.date_range(end=pd.Timestamp.now(tz='UTC').floor('h') - pd.Timedelta(hours=1), periods=3, freq='h')
    data = pd.DataFrame({'timestamp': stamps, 'open': [1.08341, 1.08345, 1.08350], 'high': [1.08360, 1.08361, 1.08370],
                         'low': [1.08330, 1.08340, 1.08345], 'close': [1.08345, 1.08347, 1.08360], 'volume': [10., 12., 9.]})
    data.attrs.update(source='MetaTrader 5 terminal', quality='broker', interval='1Hour', price_digits=5)
    return data


def _snapshot(currency='EUR', balance=2534.18):
    return {'connection': {'status': 'connected', 'reason': 'Windows terminal read-only.'},
            'account': {'cash': balance, 'balance': balance, 'equity': balance + 1.5, 'profit': 1.5, 'margin': 0.0,
                        'margin_free': balance + 1.5, 'margin_level': None, 'currency': currency, 'server': 'Broker-Demo',
                        'trade_mode': 'demo', 'company': 'Broker Ltd', 'source': 'MetaTrader 5 terminal',
                        'updated_at': '2026-11-30T09:00:00+00:00'},
            'positions': [], 'orders': []}


@pytest.fixture
def app(tmp_path, monkeypatch):
    from src.api.local_app import create_local_app
    calls = []
    monkeypatch.setattr(MT5Process, 'snapshot', lambda self: _snapshot())
    monkeypatch.setattr(MT5Process, 'market_data', lambda self, symbol, interval: _bars())
    c = TestClient(create_local_app(data_dir=tmp_path, port=8123), base_url='http://127.0.0.1:8123')
    assert c.get('/api/v1/session', headers={'Origin': ORIGIN['Origin']}).status_code == 200
    return c, calls


def test_stale_live_tick_keeps_verified_bars_and_says_so(app, monkeypatch):
    c, _ = app

    def stale(self, symbol):
        raise MT5ReadError('Terminal quote is stale or in the future (+7200 s vs UTC).', status='stale')
    monkeypatch.setattr(MT5Process, 'latest_quote', stale)
    body = c.get('/api/v1/market?context=mt5&symbol=EURUSD&interval=1Hour').json()
    assert body['status'] == 'ready' and len(body['bars']) == 3
    assert body['quote'] is None and 'live quote unavailable' in body['reason'] and '+7200 s' in body['reason']
    assert body['metadata']['price_digits'] == 5
    assert [bar['close'] for bar in body['bars']] == [1.08345, 1.08347, 1.0836]


def test_unverified_bars_are_still_discarded_without_synthetic_fill(app, monkeypatch):
    c, _ = app

    def ahead(self, symbol, interval):
        raise MT5ReadError('Terminal bars are +7200 s ahead of UTC.')
    monkeypatch.setattr(MT5Process, 'market_data', ahead)
    body = c.get('/api/v1/market?context=mt5&symbol=EURUSD&interval=1Hour').json()
    assert body['status'] == 'unavailable' and body['bars'] == [] and '+7200 s' in body['reason']


@pytest.mark.parametrize('currency', ['EUR', 'USD', 'GBP'])
def test_mt5_state_reports_the_terminal_balance_in_its_own_currency(app, monkeypatch, currency):
    c, _ = app
    monkeypatch.setattr(MT5Process, 'snapshot', lambda self: _snapshot(currency))
    account = c.get('/api/v1/state?context=mt5').json()['account']
    assert account['currency'] == currency and account['balance'] == 2534.18 and account['equity'] == 2535.68
    assert account['source'] == 'MetaTrader 5 terminal'


def test_demo_virtual_capital_never_appears_in_the_mt5_context(app):
    c, _ = app
    assert c.post('/api/v1/local-account', json={'context': 'demo', 'initial_cash': 10000}, headers=ORIGIN).status_code == 200
    demo = c.get('/api/v1/state?context=demo').json()['account']
    mt5 = c.get('/api/v1/state?context=mt5').json()['account']
    assert demo['cash'] == 10000 and demo['source'] == 'local-simulation'
    assert mt5['balance'] == 2534.18 and mt5['currency'] == 'EUR'
    assert 'initial_cash' not in mt5 and 10000 not in mt5.values()
    assert c.post('/api/v1/local-account', json={'context': 'mt5', 'initial_cash': 10000}, headers=ORIGIN).status_code == 422


def test_disconnected_mt5_shows_no_account_instead_of_virtual_capital(app, monkeypatch):
    c, _ = app
    c.post('/api/v1/local-account', json={'context': 'demo', 'initial_cash': 10000}, headers=ORIGIN)
    monkeypatch.setattr(MT5Process, 'snapshot', lambda self: {
        'connection': {'status': 'unavailable', 'reason': 'Worker timed out.'}, 'account': None, 'positions': [], 'orders': []})
    state = c.get('/api/v1/state?context=mt5').json()
    assert state['account'] is None and state['connection']['status'] == 'unavailable'


def test_connecting_and_reading_mt5_leaves_automation_stopped_and_execution_disabled(app, monkeypatch):
    c, _ = app
    monkeypatch.setattr(MT5Process, 'connect', lambda self: None)
    monkeypatch.setattr(MT5Process, 'latest_quote', lambda self, symbol: None)
    c.post('/api/v1/connections/mt5', headers=ORIGIN)
    c.get('/api/v1/market?context=mt5&symbol=EURUSD&interval=1Hour')
    c.get('/api/v1/proposal?context=mt5&symbol=EURUSD&interval=1Hour')
    automation = c.get('/api/v1/state?context=mt5').json()['automation']
    assert automation['state'] == 'STOPPED' and automation['execution_enabled'] is False and automation['intents'] == 0


@pytest.mark.parametrize('clock,blocked', [({'offset_s': 3600, 'residual_s': 235.0, 'symbol': 'XAUUSD', 'measured_at': 'x'}, 'clock skew +235 s'),
                                           (None, 'not calibrated'),
                                           ({'offset_s': 3600, 'residual_s': 4.0, 'symbol': 'XAUUSD', 'measured_at': 'x'}, None)])
def test_mt5_signals_are_blocked_while_the_clock_is_skewed_or_uncalibrated(app, monkeypatch, clock, blocked):
    c, _ = app

    def bars(self, symbol, interval):
        data = _bars()
        data.attrs['clock'] = clock
        return data
    monkeypatch.setattr(MT5Process, 'market_data', bars)
    proposal = c.get('/api/v1/proposal?context=mt5&symbol=XAUUSD&interval=1Hour').json()
    if blocked:
        assert proposal['direction'] == 'WAIT' and proposal['validation_state'] == 'NO_TRADE' and blocked in proposal['reason']
    else:
        assert 'clock' not in proposal['reason']
