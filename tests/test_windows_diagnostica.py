"""Chiusura V1, section 5: the Windows diagnostic separates the clocks, reads spreads and costs, never trades."""
import json
import time
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import windows_diagnostica as diag


def test_broker_suffixes_and_crypto_are_found():
    names = ['EURUSDz', 'EURUSD.m', 'XAUUSD', 'XAUUSD.pro', 'BTCUSD.m', 'US500']
    assert diag.pick_symbols(names) == {'EURUSD': 'EURUSDz', 'XAUUSD': 'XAUUSD', 'CRYPTO': 'BTCUSD.m'}
    assert 'CRYPTO' not in diag.pick_symbols(['EURUSD', 'XAUUSD'])


def test_clock_parts_separate_offset_skew_and_bar():
    utc = 1_765_000_000.0
    parts = diag.clock_parts((utc + 7200 + 3.4) * 1000, utc, bar_open_s=int(utc + 7200) - 20, local_offset_s=3600)
    assert parts['offset_server_s'] == 7200 and parts['residuo_s'] == 3.4 and parts['tick_grezzo_meno_utc_s'] == 7203.4
    assert -60 <= parts['candela_m1_meno_ora_server_s'] <= 0
    assert 'coincide' in diag.explain_clock(parts, advancing=True, pc_skew_s=3.0)


def test_stale_tick_explains_the_3835_s_reading():
    utc = 1_765_000_000.0
    parts = diag.clock_parts((utc + 3835) * 1000, utc, None, 3600)  # UTC+2 server, tick 3365 s old
    text = diag.explain_clock(parts, advancing=False, pc_skew_s=0.0)
    assert 'tick fermo' in text and '3835' in text


def test_spread_against_the_configurable_cap(monkeypatch):
    assert diag.spread_check(2000.0, 2000.3, 0.001)['entro_soglia'] is True
    assert diag.spread_check(2000.0, 2003.0, 0.001)['entro_soglia'] is False


@pytest.fixture
def fake_mt5(monkeypatch):
    calls = []
    now = time.time()
    state = SimpleNamespace(trade_mode=0, sequence=0)

    def tick(name):
        state.sequence += 1
        return SimpleNamespace(bid=2000.0, ask=2000.25, time_msc=int((time.time() + 7200) * 1000) + state.sequence)

    def forbidden(*args, **kwargs):
        pytest.fail('trading call')
    module = SimpleNamespace(
        initialize=lambda **kwargs: calls.append('initialize') or True, shutdown=lambda: calls.append('shutdown'),
        last_error=lambda: (1, 'ok'), ACCOUNT_TRADE_MODE_DEMO=0, TIMEFRAME_M1=1,
        account_info=lambda: SimpleNamespace(company='Broker Ltd', server='TenTrade-Server', currency='USD', trade_mode=state.trade_mode,
                                             login=123456, balance=100.0),
        symbols_get=lambda: [SimpleNamespace(name=n) for n in ('EURUSD', 'XAUUSD', 'BTCUSD')],
        symbol_select=lambda name, enable: calls.append(('select', name)) or True,
        symbol_info_tick=tick,
        symbol_info=lambda name: SimpleNamespace(spread=25, point=0.01, volume_min=0.01, volume_step=0.01, trade_tick_value=1.0, trade_tick_size=0.01),
        copy_rates_from_pos=lambda *args: np.array([(int(now + 7200) - 10,)], dtype=[('time', 'i8')]),
        order_send=forbidden, order_check=forbidden, positions_get=forbidden,
    )
    monkeypatch.setitem(__import__('sys').modules, 'MetaTrader5', module)
    monkeypatch.setattr(diag, 'terminal_running', lambda: True)
    return calls, state


def test_direct_reads_report_clock_spread_costs_without_private_data(fake_mt5):
    calls, _ = fake_mt5
    report = diag.Report()
    measured = diag.mt5_direct(report, pc_skew=0.0, local_offset=3600)
    rows = {row['id']: row for row in report.rows}
    assert rows['M02']['esito'] == 'OK' and rows['M02']['valore']['server'] == 'TenTrade-Server'
    assert set(measured) == {'EURUSD', 'XAUUSD', 'CRYPTO'} and measured['XAUUSD']['offset_server_s'] == 7200
    assert rows['T-XAUUSD']['esito'] == 'OK' and rows['S-XAUUSD']['valore']['lotto_minimo'] == 0.01
    text = json.dumps(report.rows)
    assert '123456' not in text and 'balance' not in text and '100.0' not in text
    assert calls[0] == 'initialize' and calls[-1] == 'shutdown'


def test_a_real_account_stops_every_further_read(fake_mt5):
    calls, state = fake_mt5
    state.trade_mode = 2
    report = diag.Report()
    assert diag.mt5_direct(report, 0.0, 3600) == {}
    assert report.ko() == ['M02'] and not [c for c in calls if isinstance(c, tuple)]


def test_report_rows_only_take_the_three_outcomes():
    report = diag.Report()
    with pytest.raises(AssertionError):
        report.add('X', 'x', 'PASS')
