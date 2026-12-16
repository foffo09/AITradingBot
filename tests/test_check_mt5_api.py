from scripts.check_mt5_api import server_offset, steps


CLOCK = {'offset_s': 7200, 'residual_s': 1.5, 'symbol': 'XAUUSD', 'measured_at': '2026-12-09T10:00:00+00:00'}


def connected_report(clock=CLOCK, **market):
    return {'connection': {'status': 'connected'}, 'account_fields_present': ['currency', 'server', 'equity'], 'clock': clock,
            'diagnostics': {'phase': 'connected', 'worker': {'pid': 4321}}, 'service_exit_code': 0,
            'market': {'quote_timestamp': '2026-11-25T10:00:00+00:00', 'quote_age_s': 1.5, 'bars': 200,
                       'last_bar_age_s': 900, 'price_digits': 5, 'reason': None, **market}}


def test_all_steps_pass_only_with_fresh_quote_and_bars():
    assert all(ok for _, ok, _ in steps(connected_report()))


def test_server_time_rejection_fails_timestamp_step_and_shows_the_reason():
    reason = 'Terminal quote is stale or in the future (+7200 s vs UTC; MT5 server time may not be UTC).'
    result = {name: (ok, detail) for name, ok, detail in steps(connected_report(quote_timestamp=None, quote_age_s=None, bars=0, last_bar_age_s=None, reason=reason))}
    assert result['4 connection'][0] and not result['6 quote'][0] and not result['8 timestamps'][0]
    assert '+7200 s vs UTC' in result['6 quote'][1]


def test_no_terminal_reports_phase_and_skips_market_steps():
    report = {'connection': {'status': 'unavailable', 'reason': 'MetaTrader 5 is unsupported on this platform.'},
              'diagnostics': {'phase': 'platform', 'worker': None}, 'service_exit_code': 0}
    result = {name: (ok, detail) for name, ok, detail in steps(report)}
    assert [name for name, (ok, _) in result.items() if ok] == ['9 shutdown']
    assert result['7 bars'][1] == 'not read: no verified connection'


def test_server_offset_is_a_diagnostic_estimate_from_the_measured_tick_gap():
    reason = 'Historical bars available; live quote unavailable: Terminal quote is stale or in the future (+7193 s vs UTC; MT5 server time may not be UTC).'
    assert server_offset(reason) == {'measured_gap_s': 7193, 'nearest_utc_offset': 'UTC+02:00', 'residual_s': -7, 'consistent': True}
    assert server_offset('... (-300 s vs UTC; ...)')['consistent'] is False, 'a plainly stale tick is not a zone'
    assert server_offset('... (+5000 s vs UTC; ...)')['consistent'] is False, 'far from a quarter hour'
    assert server_offset('Terminal bars unavailable.') is None


def test_timestamp_step_reports_the_measured_server_clock_and_blocks_a_skewed_pc():
    ok = {name: (passed, detail) for name, passed, detail in steps(connected_report())}
    assert ok['8 timestamps'][0] and 'server UTC+2 h measured from live XAUUSD ticks' in ok['8 timestamps'][1]
    skewed = {name: (passed, detail) for name, passed, detail in
              steps(connected_report(clock={**CLOCK, 'offset_s': 3600, 'residual_s': 235.0}, quote_age_s=-235))}
    assert not skewed['8 timestamps'][0] and 'PC clock skew +235 s' in skewed['8 timestamps'][1]
    assert 'synchronise Windows time' in skewed['8 timestamps'][1]
    closed = {name: (passed, detail) for name, passed, detail in steps(connected_report(clock=None, quote_timestamp=None, quote_age_s=None))}
    assert not closed['8 timestamps'][0] and 'not calibrated' in closed['8 timestamps'][1]


def test_a_timed_out_timeframe_asks_for_a_reconnect_and_others_still_run():
    from scripts.check_mt5_api import TIMEFRAMES, needs_reconnect
    assert len(TIMEFRAMES) == 9 and TIMEFRAMES[-2:] == ('1Week', '1Month')
    assert needs_reconnect({'reason': 'Terminal worker did not answer in time during market_data; reconnect explicitly.'})
    assert not needs_reconnect({'bars': [1, 2]}) and not needs_reconnect({'reason': None})
