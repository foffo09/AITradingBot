from datetime import datetime, timezone
import time
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.broker import mt5_readonly


@pytest.fixture
def terminal(monkeypatch):
    now = pd.Timestamp.now(tz='UTC').floor('ms')
    rows = np.array([(int((now - pd.Timedelta(days=1)).timestamp()), 100., 102., 99., 101., 42)], dtype=[('time', 'i8'), ('open', 'f8'), ('high', 'f8'), ('low', 'f8'), ('close', 'f8'), ('tick_volume', 'i8')])
    state = SimpleNamespace(
        account=SimpleNamespace(trade_mode=0, login=123, server='Offline broker', balance=1000., equity=1001., currency='USD'),
        connected=True, positions=(), orders=(),
        tick=SimpleNamespace(bid=100., ask=101., time_msc=int(now.timestamp() * 1000)),
        rows=rows, initializations=[], shutdowns=[], symbol=SimpleNamespace(digits=5),
        # Test fixture, never app data: a live feed stamps each new tick with the server clock (UTC + offset).
        live=True, server_offset_s=0, pc_skew_s=0, sequence=0, unknown_symbols=set(),
        # Weekend: only these symbols (crypto) keep ticking while state.live is False.
        open_symbols=set(), selected=[],
        # Manual login: the account the trade server signs in (None = wrong password), and the calls received.
        login_account=None, logins=[],
    )

    def login(number, password=None, server=None, timeout=None):
        state.logins.append((number, server, timeout))  # the password is not kept, not even by the fixture
        if state.login_account is None:
            return False
        state.account = state.login_account
        return True

    def tick(symbol):
        if symbol in state.open_symbols:
            state.sequence += 1
            return SimpleNamespace(bid=100., ask=101., time_msc=int((time.time() + state.server_offset_s) * 1000) + state.sequence)
        if state.tick is not None and state.live:
            state.sequence += 1
            state.tick.time_msc = int((time.time() + state.server_offset_s + state.pc_skew_s) * 1000) + state.sequence
        return state.tick
    module = SimpleNamespace(
        initialize=lambda **kwargs: state.initializations.append(kwargs) or True,
        shutdown=lambda: state.shutdowns.append(True),
        terminal_info=lambda: SimpleNamespace(connected=state.connected),
        account_info=lambda: state.account,
        positions_get=lambda: state.positions,
        orders_get=lambda: state.orders,
        symbol_info_tick=tick,
        symbol_select=lambda symbol, enable: state.selected.append(symbol) or symbol not in state.unknown_symbols,
        symbols_get=lambda: (SimpleNamespace(name='XAUUSD', visible=True), SimpleNamespace(name='HIDDEN', visible=False),
                             SimpleNamespace(name='BTCUSD', visible=False)),
        copy_rates_from_pos=lambda *args: state.rows,
        symbol_info=lambda symbol: state.symbol,
        login=login, last_error=lambda: (-6, 'Authorization failed'),
        TIMEFRAME_D1=1440, TIMEFRAME_H1=60, ACCOUNT_TRADE_MODE_DEMO=0,
    )
    monkeypatch.setattr(mt5_readonly, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(mt5_readonly, 'importlib', SimpleNamespace(import_module=lambda name: module))
    monkeypatch.setattr(mt5_readonly, '_terminal_running', lambda: True)
    reader = mt5_readonly.MT5ReadOnly()
    reader.connect()
    return reader, state


def test_snapshot_has_verified_connection_finite_units_and_utc_observation(terminal):
    reader, state = terminal
    assert state.initializations == [{'timeout': 5000}]
    snapshot = reader.snapshot()
    assert snapshot['connection']['status'] == 'connected'
    assert snapshot['account']['cash'] == 1000
    assert snapshot['account']['currency'] == 'USD'
    assert snapshot['account']['source'] == 'MetaTrader 5 terminal'
    assert datetime.fromisoformat(snapshot['account']['updated_at']).tzinfo == timezone.utc
    assert 'login' not in snapshot['account']


@pytest.mark.parametrize('field,value', [('balance', float('nan')), ('equity', float('inf')), ('balance', True), ('balance', '100'), ('login', None), ('login', True), ('server', ''), ('currency', '')])
def test_invalid_account_is_not_published_as_connected(terminal, field, value):
    reader, state = terminal
    setattr(state.account, field, value)
    result = reader.snapshot()
    assert result['connection']['status'] == 'unavailable'
    assert result['account'] is None
    assert result['positions'] == [] and result['orders'] == []


def test_disconnect_or_missing_collections_never_reuses_previous_balance(terminal):
    reader, state = terminal
    assert reader.snapshot()['account']['cash'] == 1000
    state.connected = False
    assert reader.snapshot()['account'] is None
    state.connected = True
    state.orders = None
    assert reader.snapshot()['account'] is None


def test_quote_is_real_bid_ask_with_utc_timestamp_and_midpoint(terminal):
    reader, state = terminal
    quote = reader.latest_quote('AAPL')
    assert quote['bid'] == 100 and quote['ask'] == 101 and quote['price'] == 100.5
    assert quote['source'] == 'MetaTrader 5 terminal tick'
    assert datetime.fromisoformat(quote['timestamp']).tzinfo == timezone.utc


@pytest.mark.parametrize('field,value', [('bid', float('nan')), ('ask', float('inf')), ('bid', True), ('bid', -1), ('ask', 99), ('time_msc', None), ('time_msc', True), ('time_msc', 0)])
def test_invalid_tick_never_falls_back_to_historical_close(terminal, field, value):
    reader, state = terminal
    state.live = False
    setattr(state.tick, field, value)
    with pytest.raises(ValueError):
        reader.latest_quote('AAPL')


@pytest.mark.parametrize('age', [121, -600])
def test_stale_and_future_quote_are_rejected(terminal, age):
    """After calibration (offset 0): older than 120 s is stale; more than half a quarter hour ahead is impossible."""
    reader, state = terminal
    state.live = False
    state.tick.time_msc = int((pd.Timestamp.now(tz='UTC') - pd.Timedelta(seconds=age)).timestamp() * 1000)
    with pytest.raises(ValueError):
        reader.latest_quote('AAPL')


@pytest.mark.parametrize('gap,offset,residual', [(3835, 3600, 235), (7193, 7200, -7), (-1800, -1800, 0), (0.4, 0, 0.4), (19800, 19800, 0)])
def test_offset_is_the_nearest_quarter_hour_and_the_rest_is_reported(gap, offset, residual):
    clock = mt5_readonly.estimate_clock(1_000_000 + gap, 1_000_000)
    assert clock['offset_s'] == offset and clock['residual_s'] == pytest.approx(residual)


def test_offsets_beyond_real_time_zones_are_not_accepted():
    assert mt5_readonly.estimate_clock(1_000_000 + 15 * 3600, 1_000_000) is None


def _server_bars(state, hours_ago=1):
    """Bar stamped like MT5 does: server wall clock written as epoch seconds."""
    server = int(time.time() - hours_ago * 3600 + state.server_offset_s)
    state.rows['time'][0] = server - server % 3600
    return state.rows['time'][0] - state.server_offset_s


def test_server_utc_plus_1_with_pc_clock_235_s_behind_keeps_the_skew_visible(terminal):
    """Hypothetical skewed PC (the 4 Dec +3835 s reading was not confirmed): UTC+1 applied, 235 s stays visible."""
    reader, state = terminal
    state.server_offset_s, state.pc_skew_s = 3600, 235
    reader.connect()
    quote = reader.latest_quote('XAUUSD')
    assert quote['clock']['offset_s'] == 3600 and 233 <= quote['clock']['residual_s'] <= 237
    age = time.time() - datetime.fromisoformat(quote['timestamp']).timestamp()
    assert -240 < age < -230, 'converted tick keeps the measured skew, nothing hides it'
    expected = _server_bars(state)
    data = reader.market_data('XAUUSD', '1Hour')
    assert int(data['timestamp'].iloc[-1].timestamp()) == expected, 'bars moved from server time to UTC'
    assert data.attrs['clock']['offset_s'] == 3600
    assert not mt5_readonly.clock_ok_for_signals(data.attrs['clock']), 'skew above 60 s blocks signals'


def test_owner_case_utc_plus_2_synchronised_pc_allows_signals_and_threshold_is_configurable(terminal, monkeypatch):
    """Owner's Windows run (10 Dec, TenTrade-Server): +7200 s, residual 0, PC in sync with network time."""
    reader, state = terminal
    state.server_offset_s = 7200
    reader.connect()
    clock = reader.latest_quote('XAUUSD')['clock']
    assert clock['offset_s'] == 7200 and mt5_readonly.clock_ok_for_signals(clock)
    monkeypatch.setenv('MT5_MAX_CLOCK_SKEW_SECONDS', '300')
    assert mt5_readonly.max_clock_skew_s() == 300
    assert mt5_readonly.clock_ok_for_signals({'offset_s': 3600, 'residual_s': 235})
    for invalid in ('abc', '0', '1000'):
        monkeypatch.setenv('MT5_MAX_CLOCK_SKEW_SECONDS', invalid)
        assert mt5_readonly.max_clock_skew_s() == 60


def test_server_dst_change_is_picked_up_by_the_next_live_tick(terminal):
    reader, state = terminal
    state.server_offset_s = 7200
    reader.connect()
    assert reader.latest_quote('XAUUSD')['clock']['offset_s'] == 7200
    state.server_offset_s = 3600  # broker leaves summer time: the server clock steps back one hour
    with pytest.raises(mt5_readonly.MT5ReadError):
        reader.latest_quote('XAUUSD')  # first tick after the step looks an hour old: refused, not guessed
    assert reader.latest_quote('XAUUSD')['clock']['offset_s'] == 3600


def test_market_closed_at_connect_leaves_the_clock_uncalibrated_and_data_unplaced(terminal):
    reader, state = terminal
    state.live = False
    state.tick.time_msc = int((time.time() + 3600 - 2 * 86400) * 1000)  # Friday's last tick, read on Sunday
    reader.connect()
    with pytest.raises(mt5_readonly.MT5ReadError, match='not calibrated') as quote:
        reader.latest_quote('XAUUSD')
    assert quote.value.status == 'stale'
    with pytest.raises(mt5_readonly.MT5ReadError, match='bars cannot be placed in UTC'):
        reader.market_data('XAUUSD', '1Hour')


def _closed(state, offset=7200):
    state.live, state.server_offset_s = False, offset
    state.tick.time_msc = int((time.time() + offset - 2 * 86400) * 1000)  # Friday's last tick, read on Sunday


def _stored(offset=7200, server='Offline broker', days_ago=1.0):
    measured = pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=days_ago)
    return {'offset_s': offset, 'residual_s': -0.1, 'symbol': 'XAUUSD', 'measured_at': measured.isoformat(), 'server': server}


def test_closed_market_calibrates_on_a_weekend_crypto_symbol(terminal):
    reader, state = terminal
    _closed(state)
    state.open_symbols = {'BTCUSD'}
    reader.connect()
    assert 'BTCUSD' in state.selected, 'hidden crypto symbol added to Market Watch only to read its ticks'
    expected = _server_bars(state, hours_ago=50)
    data = reader.market_data('XAUUSD', '1Hour')
    clock = data.attrs['clock']
    assert clock['symbol'] == 'BTCUSD' and clock['offset_s'] == 7200 and clock['verified'] is True
    assert int(data['timestamp'].iloc[-1].timestamp()) == expected
    assert mt5_readonly.clock_ok_for_signals(clock)


@pytest.mark.parametrize('offset', [7200, 10800, -18000, 0])
def test_closed_market_reuses_the_last_measured_offset_unverified_and_blocks_signals(terminal, offset):
    reader, state = terminal
    _closed(state, offset)
    reader.connect(_stored(offset))
    expected = _server_bars(state, hours_ago=50)
    data = reader.market_data('XAUUSD', '1Hour')
    assert int(data['timestamp'].iloc[-1].timestamp()) == expected, 'history placed with the stored, measured offset'
    clock = data.attrs['clock']
    assert clock['verified'] is False and clock['offset_s'] == offset
    assert not mt5_readonly.clock_ok_for_signals(clock), 'an unverified offset never enables signals'
    with pytest.raises(mt5_readonly.MT5ReadError, match='not calibrated'):
        reader.latest_quote('XAUUSD')  # quotes still need a live tick


@pytest.mark.parametrize('stored', [_stored(server='Another-Server'), _stored(days_ago=40), _stored(offset=7201),
                                    _stored(days_ago=-1), {'offset_s': 7200}, {'offset_s': True, 'measured_at': 'x'}, 'garbage'])
def test_stored_offset_from_another_server_too_old_or_malformed_is_not_reused(terminal, stored):
    reader, state = terminal
    _closed(state)
    reader.connect(stored)
    with pytest.raises(mt5_readonly.MT5ReadError, match='bars cannot be placed in UTC'):
        reader.market_data('XAUUSD', '1Hour')


def test_live_tick_replaces_the_stored_offset_after_a_dst_change(terminal):
    """Stored summer offset (UTC+3) but the server moved to UTC+2: the first live tick wins."""
    reader, state = terminal
    state.server_offset_s = 7200
    reader.connect(_stored(10800))
    clock = reader.market_data('XAUUSD', '1Hour').attrs['clock']
    assert clock['offset_s'] == 7200 and clock['verified'] is True


def test_dst_change_while_closed_keeps_the_stored_offset_unverified_and_signals_blocked(terminal):
    """Known limit (docs/MT5_TIME.md): no live tick and no crypto after a DST change -> the stored summer offset
    places history one hour off, but it is marked unverified, quotes stay N/D and signals stay blocked."""
    reader, state = terminal
    _closed(state, 7200)  # server already on winter time, no symbol ticking
    reader.connect(_stored(10800))
    clock = reader.market_data('XAUUSD', '1Hour').attrs['clock']
    assert clock['offset_s'] == 10800 and clock['verified'] is False
    assert not mt5_readonly.clock_ok_for_signals(clock)
    with pytest.raises(mt5_readonly.MT5ReadError):
        reader.latest_quote('XAUUSD')


def test_tick_that_stops_after_calibration_is_stale_not_reused(terminal):
    reader, state = terminal
    state.server_offset_s = 3600
    reader.connect()
    reader.latest_quote('XAUUSD')
    state.live = False
    state.tick.time_msc = int((time.time() + 3600 - 600) * 1000)
    with pytest.raises(mt5_readonly.MT5ReadError, match=r'600 s old after server-time correction') as stale:
        reader.latest_quote('XAUUSD')
    assert stale.value.status == 'stale'


def test_unknown_symbol_is_reported_by_name(terminal):
    reader, state = terminal
    state.unknown_symbols = {'GOLD'}
    with pytest.raises(mt5_readonly.MT5ReadError, match='Symbol GOLD is not available'):
        reader.latest_quote('GOLD')
    with pytest.raises(mt5_readonly.MT5ReadError, match='Symbol GOLD is not available'):
        reader.market_data('GOLD', '1Hour')


@pytest.mark.parametrize('digits,expected', [(5, 5), (3, 3), (0, 0), (None, None), (True, None), (11, None), (-1, None)])
def test_bars_carry_only_broker_declared_price_digits(terminal, digits, expected):
    reader, state = terminal
    state.symbol = SimpleNamespace(digits=digits)
    assert reader.market_data('AAPL', '1Day').attrs['price_digits'] == expected


def test_missing_symbol_info_leaves_precision_unknown(terminal):
    reader, state = terminal
    state.symbol = None
    assert reader.market_data('AAPL', '1Day').attrs['price_digits'] is None


def test_missing_quote_is_not_synthetic(terminal):
    reader, state = terminal
    state.tick = None
    with pytest.raises(ValueError):
        reader.latest_quote('AAPL')


def test_history_preserves_real_source_and_tick_volume_units(terminal):
    reader, state = terminal
    data = reader.market_data('AAPL', '1Day')
    assert data.attrs['quality'] == 'real'
    assert data.attrs['volume_unit'] == 'ticks'
    assert data.attrs['fetched_at']
    assert data.iloc[0]['volume'] == 42


@pytest.mark.parametrize('field,value', [('open', float('nan')), ('high', 1), ('low', 1000), ('close', -1), ('time', 9999999999), ('tick_volume', -1)])
def test_invalid_bar_never_reaches_chart_or_strategy(terminal, field, value):
    reader, state = terminal
    state.rows[field][0] = value
    with pytest.raises(ValueError):
        reader.market_data('AAPL', '1Day')


def test_api_stale_tick_clears_the_quote_but_keeps_verified_bars(terminal, tmp_path, monkeypatch):
    """Owner decision 30/11: a stale live tick must not erase valid history; the earlier quote is never reused."""
    from src.api.local_app import create_local_app
    from fastapi.testclient import TestClient
    reader, state = terminal
    import sys
    monkeypatch.setattr(sys.modules['src.api.local_app'], 'MT5Process', lambda **kwargs: reader)
    client = TestClient(create_local_app(data_dir=tmp_path, port=8123), base_url='http://127.0.0.1:8123')
    headers = {'Origin': 'http://127.0.0.1:8123', 'X-Local-Request': '1'}
    client.get('/api/v1/session', headers=headers)
    client.post('/api/v1/connections/mt5', headers=headers)
    first = client.get('/api/v1/market?context=mt5&symbol=AAPL').json()
    assert first['status'] == 'ready'
    assert first['quote']['bid'] == 100
    state.live = False
    state.tick.time_msc = int((pd.Timestamp.now(tz='UTC') - pd.Timedelta(minutes=5)).timestamp() * 1000)
    stale = client.get('/api/v1/market?context=mt5&symbol=AAPL').json()
    assert stale['quote'] is None, 'earlier quote must not be reused'
    assert stale['status'] == 'ready' and stale['bars'] == first['bars']
    assert stale['reason'].startswith('Historical bars available; live quote unavailable: Last tick is 300 s old')


def test_nonfinite_native_position_clears_entire_snapshot(terminal):
    reader, state = terminal
    from collections import namedtuple
    Position = namedtuple('Position', 'volume price_open price_current profit')
    state.positions = (Position(1, 100, 100, float('nan')),)
    assert reader.snapshot()['account'] is None


def test_boolean_bar_prices_are_not_money(terminal):
    reader, state = terminal
    state.rows = np.array([(int(pd.Timestamp.now(tz='UTC').timestamp()), True, True, True, True, 1)], dtype=[('time', 'i8'), ('open', '?'), ('high', '?'), ('low', '?'), ('close', '?'), ('tick_volume', 'i8')])
    with pytest.raises(ValueError):
        reader.market_data('AAPL', '1Day')


@pytest.mark.parametrize('mode', [None, True, 1, 2, '0'])
def test_non_demo_or_unknown_terminal_account_is_blocked_on_every_read(terminal, mode):
    reader, state = terminal
    state.account.trade_mode = mode
    assert reader.snapshot()['account'] is None
    with pytest.raises(mt5_readonly.MT5ReadError):
        reader.latest_quote('AAPL')
    with pytest.raises(mt5_readonly.MT5ReadError):
        reader.market_data('AAPL', '1Day')
    reader.connect()
    assert reader.snapshot()['connection']['status'] != 'connected'
    assert reader._module is None


def _windows(monkeypatch, module=None, running=True, import_error=None):
    def load(name):
        if import_error:
            raise import_error
        return module
    monkeypatch.setattr(mt5_readonly, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(mt5_readonly, 'importlib', SimpleNamespace(import_module=load))
    monkeypatch.setattr(mt5_readonly, '_terminal_running', lambda: running)
    return mt5_readonly.MT5ReadOnly()


def _sdk(**overrides):
    calls = []
    sdk = dict(initialize=lambda **kwargs: calls.append('initialize') or True, shutdown=lambda: calls.append('shutdown'),
               terminal_info=lambda: SimpleNamespace(connected=True),
               account_info=lambda: SimpleNamespace(trade_mode=0), last_error=lambda: (1, 'Success'),
               ACCOUNT_TRADE_MODE_DEMO=0)
    sdk.update(overrides)
    return SimpleNamespace(**sdk), calls


def test_connect_reports_every_phase_with_a_precise_reason(monkeypatch):
    outcome = _windows(monkeypatch, import_error=ImportError('No module named MetaTrader5')).connect()
    assert outcome['status'] == 'unavailable' and outcome['phase'] == 'import' and 'requirements-mt5' in outcome['reason']

    module, calls = _sdk()
    outcome = _windows(monkeypatch, module, running=False).connect()
    assert outcome['phase'] == 'terminal_not_running' and calls == [], 'the app never launches the terminal'

    module, calls = _sdk(initialize=lambda **kwargs: False, last_error=lambda: (-10005, 'IPC timeout'))
    outcome = _windows(monkeypatch, module).connect()
    assert outcome['phase'] == 'initialize' and outcome['mt5_error'] == [-10005, 'IPC timeout']
    assert 'MT5 -10005: IPC timeout' in outcome['reason'] and calls == ['shutdown']

    module, calls = _sdk(terminal_info=lambda: SimpleNamespace(connected=False))
    outcome = _windows(monkeypatch, module).connect()
    assert outcome['phase'] == 'terminal_info' and 'trade server' in outcome['reason'] and 'shutdown' in calls

    module, calls = _sdk(account_info=lambda: SimpleNamespace(trade_mode=2))
    outcome = _windows(monkeypatch, module).connect()
    assert outcome['phase'] == 'account' and 'Demo' in outcome['reason'] and 'shutdown' in calls

    module, calls = _sdk(terminal_info=lambda: (_ for _ in ()).throw(RuntimeError('native failure')))
    outcome = _windows(monkeypatch, module).connect()
    assert outcome['phase'] == 'terminal_info' and 'RuntimeError' in outcome['reason']

    module, calls = _sdk()
    reader = _windows(monkeypatch, module)
    outcome = reader.connect()
    assert outcome['status'] == 'connected' and outcome['phase'] == 'connected' and outcome['elapsed_ms'] >= 0
    assert calls == ['initialize']


def test_unknown_process_list_does_not_block_the_connection(monkeypatch):
    module, calls = _sdk()
    assert _windows(monkeypatch, module, running=None).connect()['status'] == 'connected'


def test_snapshot_exposes_dashboard_fields_and_null_for_missing_ones(terminal):
    reader, state = terminal
    state.account.profit, state.account.margin, state.account.margin_free = 1., 20., 980.
    state.account.margin_level = float('nan')
    account = reader.snapshot()['account']
    assert account['balance'] == 1000 and account['profit'] == 1 and account['margin_free'] == 980
    assert account['margin_level'] is None, 'non-finite stays N/D'
    assert account['server'] == 'Offline broker' and 'login' not in account
    assert account['trade_mode'] == 'demo' and account['company'] is None, 'missing company stays N/D'
    state.account.company = ' Offline Broker Ltd '
    assert reader.snapshot()['account']['company'] == 'Offline Broker Ltd'


def test_reader_and_worker_expose_no_write_operation():
    """Read-only by construction: no MT5 trading call exists in the code paths the service can reach."""
    from pathlib import Path
    from src.broker import mt5_process
    forbidden = ('order_send', 'order_check', 'order_modify', 'position_close', 'Close(', 'order_calc')
    for module in (mt5_readonly, mt5_process):
        source = Path(module.__file__).read_text(encoding='utf-8')
        assert not [name for name in forbidden if name in source], module.__name__
    # risk_inputs reads symbol specs, positions, account and today's deals: read-only like the others.
    # login only signs an empty terminal into a Demo account (real refused, see test_login_*).
    assert mt5_process._OPERATIONS == {'connect', 'login', 'snapshot', 'latest_quote', 'market_data', 'risk_inputs', 'close'}


@pytest.mark.parametrize('interval,constant', [('30Min', 'TIMEFRAME_M30'), ('4Hour', 'TIMEFRAME_H4'),
                                               ('1Month', 'TIMEFRAME_MN1'), ('1Day', 'TIMEFRAME_D1')])
def test_every_app_interval_maps_to_its_mt5_timeframe(terminal, interval, constant):
    reader, state = terminal
    seen = []
    setattr(reader._module, constant, 777)
    reader._module.copy_rates_from_pos = lambda symbol, frame, start, count: seen.append(frame) or state.rows
    assert reader.market_data('EURUSD', interval).attrs['interval'] == interval
    assert seen == [777]


def test_eur_account_needs_no_conversion(terminal):
    reader, state = terminal
    state.account.currency = 'EUR'
    conversion = reader.snapshot()['account']['eur_conversion']
    assert conversion == {'rate': 1.0, 'pair': None, 'source': 'native EUR account', 'timestamp': None}


def test_usd_account_gets_eur_rate_only_from_a_fresh_broker_eurusd_tick(terminal):
    reader, state = terminal
    seen = []
    tick = reader._module.symbol_info_tick
    reader._module.symbol_info_tick = lambda symbol: seen.append(symbol) or tick(symbol)
    state.tick.bid, state.tick.ask = 1.08, 1.0802
    account = reader.snapshot()['account']
    assert 'EURUSD' in seen
    conversion = account['eur_conversion']
    assert conversion['pair'] == 'EURUSD' and conversion['rate'] == pytest.approx(1.0801)
    assert conversion['timestamp'] and conversion['source'].startswith('MetaTrader 5 terminal')
    assert account['balance'] == 1000, 'native balance untouched'
    state.live = False
    state.tick.time_msc -= 10 * 60 * 1000
    assert reader.snapshot()['account']['eur_conversion'] is None, 'stale rate -> N/D, never a guess'


@pytest.mark.parametrize('code,words', [(-6, 'sign in again'), (-10003, 'installed'), (-10004, 'open MetaTrader 5'), (-10005, 'did not answer')])
def test_initialize_failures_name_the_cause_and_the_next_step(terminal, code, words):
    reader, state = terminal
    reader._module = None
    module = mt5_readonly.importlib.import_module('MetaTrader5')
    module.initialize = lambda **kwargs: False
    module.last_error = lambda: (code, 'native text')
    outcome = reader.connect()
    assert outcome['phase'] == 'initialize' and f'MT5 {code}' in outcome['reason'] and words in outcome['reason']
    assert mt5_readonly.hint([1, 'ok']) is None


def _gold(state):
    state.symbol = SimpleNamespace(digits=2, volume_min=0.01, volume_step=0.01, volume_max=100., trade_tick_size=0.01,
                                   trade_tick_value=1., point=0.01, spread=25)


def test_risk_inputs_are_read_from_the_broker_and_open_risk_needs_a_stop(terminal):
    from collections import namedtuple
    reader, state = terminal
    _gold(state)
    state.account.profit = -1.5
    Position = namedtuple('Position', 'symbol volume price_open sl profit')
    state.positions = (Position('XAUUSD', 0.01, 2000., 1994., -1.5), Position('XAUUSD', 0.02, 2001., 0., 0.))
    Deal = namedtuple('Deal', 'profit commission swap fee')
    calls = []
    reader._module.history_deals_get = lambda start, end: calls.append((start, end)) or (Deal(-2., -0.1, 0., 0.),)
    inputs = reader.risk_inputs('XAUUSD')
    assert inputs['spec']['volume_min'] == 0.01 and inputs['spec']['trade_tick_value'] == 1 and inputs['spec']['spread_points'] == 25
    assert inputs['open_risk'] == 6.0, '0.01 lot x 6.00 / 0.01 x 1 USD'
    assert inputs['unprotected_positions'] == ['XAUUSD'], 'position without stop loss is reported, not guessed'
    assert inputs['loss_today'] == pytest.approx(3.6), 'realised -2.10 plus floating -1.50'
    start, end = calls[0]
    assert start % 900 == 0 and end > start, 'server-clock day boundary from the measured offset'


def test_risk_inputs_without_a_calibrated_clock_leave_todays_loss_unknown(terminal):
    reader, state = terminal
    _gold(state)
    state.account.profit = 0.
    reader._clock = None
    reader._module.history_deals_get = lambda start, end: pytest.fail('no day boundary without a calibrated clock')
    assert reader.risk_inputs('XAUUSD')['loss_today'] is None


def _empty_terminal(state):
    demo = state.account
    state.account = None  # terminal open, no account signed in
    return demo


def test_login_signs_an_empty_terminal_into_demo_then_connects(terminal):
    reader, state = terminal
    state.login_account = _empty_terminal(state)
    outcome = reader.login(123, 'not-a-real-password', 'Offline broker')
    assert outcome['status'] == 'connected'
    assert state.logins == [(123, 'Offline broker', 5000)]
    assert 'not-a-real-password' not in str(outcome)


def test_login_is_not_used_when_an_account_is_already_active(terminal):
    reader, state = terminal
    outcome = reader.login(123, 'pw', 'Offline broker')
    assert outcome['status'] == 'connected' and 'already active' in outcome['reason'] and state.logins == []


def test_login_refuses_a_real_account_and_never_switches_an_active_one(terminal):
    reader, state = terminal
    demo = _empty_terminal(state)
    state.login_account = SimpleNamespace(**{**vars(demo), 'trade_mode': 2})  # ACCOUNT_TRADE_MODE_REAL
    outcome = reader.login(123, 'pw', 'Offline broker')
    assert outcome['status'] == 'unavailable' and 'not a Demo account' in outcome['reason']
    assert reader.snapshot()['account'] is None, 'nothing is read from a real account'
    state.logins.clear()
    outcome = reader.login(456, 'pw', 'Offline broker')  # real account still active in the terminal
    assert outcome['status'] == 'unavailable' and 'non-Demo account is active' in outcome['reason'] and state.logins == []


def test_wrong_password_reports_the_mt5_code_and_hint(terminal):
    reader, state = terminal
    _empty_terminal(state)
    outcome = reader.login(123, 'wrong', 'Offline broker')
    assert outcome['status'] == 'unavailable' and outcome['mt5_error'] == [-6, 'Authorization failed']
    assert 'sign in again' in outcome['reason']


@pytest.mark.parametrize('args', [(0, 'pw', 'S'), (True, 'pw', 'S'), (1, '', 'S'), (1, 'pw', ' ')])
def test_login_rejects_incomplete_input_before_touching_the_terminal(terminal, args):
    reader, state = terminal
    assert reader.login(*args)['status'] == 'unavailable' and state.logins == []


def test_real_account_is_refused_along_the_whole_flow(terminal):
    """Chiusura V1, 4.3: a real account is never read — start-up attach, manual login, quotes, bars, risk inputs.
    The MetaTrader5 package has no logout call, so the terminal stays on that account and the message says so."""
    reader, state = terminal
    state.account.trade_mode = 2  # ACCOUNT_TRADE_MODE_REAL
    state.account.server = 'TenTrade-Live'
    attach = reader.connect()  # what the start-up attach runs
    assert attach['status'] != 'connected' and reader._module is None
    assert reader.snapshot()['account'] is None
    for read in (lambda: reader.latest_quote('XAUUSD'), lambda: reader.market_data('XAUUSD', '1Day'),
                 lambda: reader.risk_inputs('XAUUSD')):
        with pytest.raises(mt5_readonly.MT5ReadError):
            read()
    state.logins.clear()
    outcome = reader.login(456, 'pw', 'TenTrade-Server')
    assert outcome['status'] == 'unavailable' and state.logins == [], 'an active real account is never switched'
    assert 'switch to a Demo account' in outcome['reason']


def test_the_owners_demo_server_name_is_accepted(terminal):
    """No server-name filter exists: TenTrade-Server is accepted because the account is Demo, nothing else."""
    reader, state = terminal
    demo = _empty_terminal(state)
    state.login_account = SimpleNamespace(**{**vars(demo), 'server': 'TenTrade-Server'})
    assert reader.login(123, 'pw', 'TenTrade-Server')['status'] == 'connected'
    assert state.logins[-1][1] == 'TenTrade-Server'


def test_price_currency_comes_only_from_the_terminal(terminal):
    """richieste-backend.md: metadata.price_currency from symbol_info.currency_profit, else N/D with the reason."""
    reader, state = terminal
    reader.connect()
    attrs = reader.market_data('XAUUSD', '1Day').attrs
    assert attrs['price_currency'] is None and attrs['price_currency_source'].startswith('N/D')  # fixture declares none
    state.symbol = SimpleNamespace(digits=2, currency_profit='USD')
    attrs = reader.market_data('XAUUSD', '1Day').attrs
    assert attrs['price_currency'] == 'USD' and 'currency_profit' in attrs['price_currency_source']
    state.symbol = SimpleNamespace(digits=2, currency_profit='usd ')
    assert reader.market_data('XAUUSD', '1Day').attrs['price_currency'] is None
