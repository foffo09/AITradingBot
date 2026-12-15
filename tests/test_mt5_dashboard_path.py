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
                                           ({'offset_s': 7200, 'residual_s': 0.0, 'symbol': 'XAUUSD', 'measured_at': '2026-12-11T10:00:00+00:00',
                                             'server': 'S', 'verified': False}, 'not verified'),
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


def _inputs(equity=99.81, **extra):
    return {'equity': equity, 'currency': 'USD', 'open_risk': 0.0, 'unprotected_positions': [], 'loss_today': 0.0,
            'clock': {'offset_s': 7200, 'residual_s': 0.0, 'symbol': 'XAUUSD', 'measured_at': 'x'},
            'spec': {'volume_min': 0.01, 'volume_step': 0.01, 'volume_max': 100., 'trade_tick_size': 0.01,
                     'trade_tick_value': 1., 'point': 0.01, 'spread_points': 25.}, **extra}


def _gold_bars(self, symbol, interval):
    import numpy as np
    close = np.full(50, 2000.0)  # flat range: the structure stop is not wider than 1.5 x ATR14
    data = pd.DataFrame({'timestamp': pd.date_range(end=pd.Timestamp.now(tz='UTC').floor('h'), periods=50, freq='h'),
                         'open': close - 1, 'high': close + 2, 'low': close - 2, 'close': close, 'volume': 10.})
    data.attrs.update(clock=_inputs()['clock'])
    return data  # true range 4 every bar -> ATR14 4 -> stop 6


def _live_quote(self, symbol):
    return {'bid': 2000.0, 'ask': 2000.25, 'timestamp': pd.Timestamp.now(tz='UTC').isoformat(), 'source': 'tick'}


@pytest.mark.parametrize('inputs,ok,words', [
    (_inputs(), False, 'Minimum lot 0.01 with this stop risks 6.00 USD (6.0% of 99.81 USD)'),
    (_inputs(equity=10_000), True, '0.16 lots risk 96.00 USD'),
    (_inputs(unprotected_positions=['XAUUSD']), False, 'without stop loss'),
    (_inputs(clock={'offset_s': 7200, 'residual_s': 240.0, 'symbol': 'XAUUSD', 'measured_at': 'x'}), False, 'clock'),
    (_inputs(loss_today=None), False, 'N/D'),
])
def test_mt5_risk_endpoint_applies_the_owner_limits_and_explains(app, monkeypatch, inputs, ok, words):
    c, _ = app
    from src.api import local_app
    monkeypatch.setattr(local_app, 'traffic_light', lambda: {'level': 'OPERARE', 'reason': 'test', 'active': []})
    monkeypatch.setattr(MT5Process, 'market_data', _gold_bars)
    monkeypatch.setattr(MT5Process, 'risk_inputs', lambda self, symbol: inputs)
    monkeypatch.setattr(MT5Process, 'latest_quote', _live_quote)
    body = c.get('/api/v1/risk/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert body['ok'] is ok and words in body['reason'], body['reason']
    assert {k: v for k, v in body['limits'].items() if k != 'events_level'} == {'per_trade': 0.01, 'total_open': 0.03, 'daily_loss': 0.03}
    assert body['limits']['events_level'] == 'OPERARE'
    assert body['inputs']['stop_distance'] == pytest.approx(6.0)
    assert c.get('/api/v1/state?context=mt5').json()['automation']['state'] == 'STOPPED'


def test_closed_market_shows_bars_with_the_stored_offset_and_says_so(app, monkeypatch):
    c, _ = app

    def bars(self, symbol, interval):
        data = _bars()
        data.attrs['clock'] = {'offset_s': 7200, 'residual_s': 0.0, 'symbol': 'XAUUSD', 'measured_at': '2026-12-11T10:00:00+00:00',
                               'server': 'S', 'verified': False}
        return data
    monkeypatch.setattr(MT5Process, 'market_data', bars)
    monkeypatch.setattr(MT5Process, 'latest_quote', lambda self, symbol: (_ for _ in ()).throw(MT5ReadError('no tick', status='stale')))
    market = c.get('/api/v1/market?context=mt5&symbol=XAUUSD&interval=1Hour').json()
    assert market['status'] == 'ready' and market['bars'] and 'not verified' in market['reason']
    assert market['metadata']['clock']['verified'] is False


def test_mt5_is_attached_once_at_start_up_when_enabled(tmp_path, monkeypatch):
    import threading
    from src.api import local_app
    attached = threading.Event()
    monkeypatch.setattr(MT5Process, "connect", lambda self, **kwargs: attached.set() if kwargs.get("quiet") else None)
    monkeypatch.setattr(local_app, 'mt5_autoconnect_enabled', lambda: True)
    local_app.create_local_app(data_dir=tmp_path, port=8123)
    assert attached.wait(5), 'read-only attach started without a click'


def test_explicit_connect_waits_for_the_start_up_attach_instead_of_503(tmp_path, monkeypatch):
    """CI 15 Dec (frozen sidecar, Windows): the attach held the MT5 lock longer than the 2 s lock wait -> HTTP 503."""
    import threading
    import time
    from src.api import local_app
    calls = []

    def slow_connect(self, **kwargs):
        calls.append('attach' if kwargs.get('quiet') else 'explicit')
        if kwargs.get('quiet'):
            time.sleep(local_app.BROKER_LOCK_WAIT_SECONDS + 1.5)  # longer than the plain lock wait
    monkeypatch.setattr(MT5Process, 'connect', slow_connect)
    monkeypatch.setattr(local_app, 'mt5_autoconnect_enabled', lambda: True)
    c = TestClient(local_app.create_local_app(data_dir=tmp_path, port=8123), base_url='http://127.0.0.1:8123')
    c.get('/api/v1/session', headers={'Origin': ORIGIN['Origin']})
    response = c.post('/api/v1/connections/mt5', headers=ORIGIN)
    assert response.status_code == 200 and calls == ['attach', 'explicit']
    assert not [t for t in threading.enumerate() if t.name == 'mt5-autoconnect']


@pytest.mark.parametrize('system,flag,expected', [('Windows', None, True), ('Windows', '0', False), ('Darwin', None, False)])
def test_autoconnect_only_on_windows_and_can_be_turned_off(monkeypatch, system, flag, expected):
    from src.api import local_app
    monkeypatch.setattr(local_app.platform, 'system', lambda: system)
    if flag is None:
        monkeypatch.delenv('AITB_MT5_AUTOCONNECT', raising=False)
    else:
        monkeypatch.setenv('AITB_MT5_AUTOCONNECT', flag)
    assert local_app.mt5_autoconnect_enabled() is expected


@pytest.fixture
def login_app(app, monkeypatch):
    from src.broker import mt5_credentials
    c, _ = app
    calls, vault = [], {}
    monkeypatch.setattr(MT5Process, 'login', lambda self, login, password, server: calls.append((login, password, server)))
    monkeypatch.setattr(mt5_credentials, 'save', lambda login, server, password: vault.__setitem__((login, server), password))
    monkeypatch.setattr(mt5_credentials, 'load', lambda login, server: vault.get((login, server)))
    monkeypatch.setattr(mt5_credentials, 'forget', lambda login, server: vault.pop((login, server), None))
    return c, calls, vault


def test_manual_demo_login_never_echoes_the_password_and_can_remember_it(login_app, caplog):
    c, calls, vault = login_app
    body = {'login': 5012345, 'server': 'TenTrade-Server', 'password': 'fixture-pw-1', 'remember': True}
    response = c.post('/api/v1/connections/mt5/login', json=body, headers=ORIGIN)
    assert response.status_code == 200 and 'fixture-pw-1' not in response.text and 'fixture-pw-1' not in caplog.text
    assert calls == [(5012345, 'fixture-pw-1', 'TenTrade-Server')] and vault == {(5012345, 'TenTrade-Server'): 'fixture-pw-1'}
    # Saved in the keyring: the next login works without typing it; unticking "remember" forgets it.
    assert c.post('/api/v1/connections/mt5/login', json={**body, 'password': '', 'remember': False}, headers=ORIGIN).status_code == 200
    assert calls[-1][1] == 'fixture-pw-1' and vault == {}


@pytest.mark.parametrize('body', [{'login': 1, 'server': 'S'}, {'login': 0, 'server': 'S', 'password': 'p'},
                                  {'login': '1', 'server': 'S', 'password': 'p'}, {'login': 1, 'server': 'bad/server', 'password': 'secret-x'},
                                  {'login': 1, 'server': 'S', 'password': 'p', 'extra': 1}])
def test_invalid_or_passwordless_login_is_rejected_without_echo(login_app, body):
    c, calls, _ = login_app
    response = c.post('/api/v1/connections/mt5/login', json=body, headers=ORIGIN)
    assert response.status_code == 422 and calls == [] and 'secret-x' not in response.text


def test_login_requires_the_local_session(login_app):
    c, calls, _ = login_app
    response = c.post('/api/v1/connections/mt5/login', json={'login': 1, 'server': 'S', 'password': 'p'})
    assert response.status_code in {401, 403} and calls == []


def test_risk_check_needs_a_live_quote_and_sizes_on_the_widest_signal_stop(app, monkeypatch):
    """Review 14 Dec: Friday data must not size a lot on Saturday; a structure stop wider than 1.5 x ATR is used."""
    c, _ = app
    from src.api import local_app
    monkeypatch.setattr(local_app, 'traffic_light', lambda: {'level': 'OPERARE', 'reason': 'test', 'active': []})
    monkeypatch.setattr(MT5Process, 'risk_inputs', lambda self, symbol: _inputs(equity=10_000))
    monkeypatch.setattr(MT5Process, 'market_data', _gold_bars)
    monkeypatch.setattr(MT5Process, 'latest_quote', lambda self, symbol: (_ for _ in ()).throw(MT5ReadError('Last tick is 90000 s old', status='stale')))
    body = c.get('/api/v1/risk/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert body['ok'] is False and body['lots'] is None and 'No live quote' in body['reason']

    def falling(self, symbol, interval):
        data = _gold_bars(self, symbol, interval)
        data.loc[data.index[-5], 'low'] = 1970.0  # one recent spike low: the BUY structure stop is much wider than 1.5 x ATR
        return data
    monkeypatch.setattr(MT5Process, 'market_data', falling)
    # Price broke out above the range: a BUY signal would carry its stop below the spike low.
    monkeypatch.setattr(MT5Process, 'latest_quote', lambda self, symbol: {**_live_quote(self, symbol), 'bid': 2009.75, 'ask': 2010.0})
    body = c.get('/api/v1/risk/mt5?symbol=XAUUSD&interval=1Hour').json()
    from src.data import indicators
    closed = falling(None, 'XAUUSD', '1Hour').iloc[:-1]
    atr_stop = 1.5 * indicators.atr(closed['high'], closed['low'], closed['close'], 14).iloc[-1]
    from src.strategy.levels import plan_levels
    buy_stop = plan_levels(closed, 'BUY', 2010.0, 0.25)['stop_distance']
    assert buy_stop > atr_stop + 10 and body['inputs']['stop_distance'] == pytest.approx(buy_stop)


def test_real_account_blocks_signals_and_risk_through_the_api(app, monkeypatch):
    """Chiusura V1, 4.3: with a real account the worker refuses every read, so no signal and no lot is produced."""
    c, _ = app
    refused = MT5ReadError('Only a verified Demo terminal account is allowed; real or unknown accounts are blocked.')

    def deny(self, *args):
        raise refused
    for name in ('market_data', 'risk_inputs', 'latest_quote'):
        monkeypatch.setattr(MT5Process, name, deny)
    monkeypatch.setattr(MT5Process, 'state', property(lambda self: 'unavailable'))
    signals = c.get('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert signals['status'] != 'ready' and signals['signals'] == [] and signals['order_submission'] == 'disabled'
    risk = c.get('/api/v1/risk/mt5?symbol=XAUUSD&interval=1Hour').json()
    assert risk['ok'] is False and risk['lots'] is None and 'Demo' in risk['reason']
    assert c.get('/api/v1/state?context=mt5').json()['automation']['state'] == 'STOPPED'


def test_mt5_indicator_units_follow_the_verified_price_currency(app, monkeypatch):
    c, _ = app

    def bars(self, symbol, interval):
        data = _bars()
        data.attrs.update(price_currency='USD', price_currency_source='MetaTrader 5 symbol_info.currency_profit')
        return data
    monkeypatch.setattr(MT5Process, 'market_data', bars)
    body = c.get('/api/v1/market?context=mt5&symbol=XAUUSD&interval=1Day').json()
    units = {row['id']: row['unit'] for row in body['indicators']}
    assert body['metadata']['price_currency'] == 'USD'
    assert units['sma10'] == units['macd'] == units['atr14'] == 'USD' and units['rsi14'] == 'index'
    monkeypatch.setattr(MT5Process, 'market_data', lambda self, symbol, interval: _bars())
    units = {row['id']: row['unit'] for row in c.get('/api/v1/market?context=mt5&symbol=XAUUSD&interval=1Day').json()['indicators']}
    assert units['atr14'] == 'N/D', 'no declared currency: never the account currency'
