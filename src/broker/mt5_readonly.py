"""Optional Windows terminal reader. No trading methods are exposed or called."""
from __future__ import annotations

from datetime import datetime, timezone
import importlib
import math
import re
from numbers import Integral, Real
import subprocess
import sys
import time

# numpy/pandas are imported only where bars are parsed: the reader runs in a spawn worker whose
# start-up time is on the critical path of every connection (see docs/MT5_CONNECTION_FIX_REPORT.md).

SOURCE = 'MetaTrader 5 terminal'
INITIALIZE_TIMEOUT_MS = 5000
_TERMINAL_IMAGES = ('terminal64.exe', 'terminal.exe')
# MT5 stamps ticks and bars with the trade server's wall clock written as epoch seconds (not UTC).
# Server zones are whole quarter hours; the offset is measured from live ticks, never configured.
CLOCK_QUANTUM_S = 900
_MAX_ABS_OFFSET_S = 14 * 3600
_CALIBRATION_WAIT_S = 1.5
_CLOCK_SYMBOLS_MAX = 30
QUOTE_MAX_AGE_S = 120
# Closed market (weekend): crypto CFDs usually keep quoting, so they can still prove the server clock.
_ALWAYS_OPEN_PREFIXES = ('BTC', 'ETH')
_ALWAYS_OPEN_MAX = 3
# A stored offset older than this is not reused: a DST change or a server move is too likely.
STORED_CLOCK_MAX_AGE_S = 31 * 86400


# What the user should do for the documented MetaTrader5 last_error() codes (docs: python_metatrader5 'last_error').
_HINTS = {
    -6: 'login or password not accepted by the terminal: sign in again to the Demo account in MetaTrader 5',
    -10003: 'terminal not found or failed to start: check that MetaTrader 5 is installed and opens normally',
    -10004: 'no connection to the terminal: open MetaTrader 5 and wait until it shows the account',
    -10005: 'terminal did not answer in time: close dialogs in MetaTrader 5 and retry',
    -10001: 'terminal connection broken: restart MetaTrader 5 and retry',
    -10002: 'terminal connection broken: restart MetaTrader 5 and retry',
}


def hint(mt5_error):
    return _HINTS.get(mt5_error[0]) if isinstance(mt5_error, (list, tuple)) and mt5_error else None


def estimate_clock(server_epoch_s, utc_now_s):
    """Offset of the server clock from a *live* tick: nearest quarter hour; the rest is clock skew/latency."""
    gap = server_epoch_s - utc_now_s
    offset = round(gap / CLOCK_QUANTUM_S) * CLOCK_QUANTUM_S
    if abs(offset) > _MAX_ABS_OFFSET_S:
        return None
    return {'offset_s': int(offset), 'residual_s': round(gap - offset, 1)}


def max_clock_skew_s():
    """Residual skew above which MT5 data stays visible but signals are blocked (env MT5_MAX_CLOCK_SKEW_SECONDS)."""
    import os
    try:
        value = float(os.environ.get('MT5_MAX_CLOCK_SKEW_SECONDS', '60'))
    except ValueError:
        return 60.0
    return value if 1 <= value <= CLOCK_QUANTUM_S / 2 else 60.0


def clock_ok_for_signals(clock):
    # A reused (unverified) offset places history only; signals need a clock proven by a live tick.
    return (isinstance(clock, dict) and clock.get('verified', True) is True
            and abs(clock.get('residual_s', math.inf)) <= max_clock_skew_s())


def stored_clock(value, server, now_s=None):
    """Last offset measured from live ticks on this same server, reusable for history only; None if not trustworthy."""
    try:
        offset, measured = value['offset_s'], datetime.fromisoformat(value['measured_at'])
        if (value.get('server') != server or isinstance(offset, bool) or not isinstance(offset, int)
                or offset % CLOCK_QUANTUM_S or abs(offset) > _MAX_ABS_OFFSET_S or measured.tzinfo is None):
            return None
        age = (time.time() if now_s is None else now_s) - measured.timestamp()
        if not 0 <= age <= STORED_CLOCK_MAX_AGE_S:
            return None
        return {'offset_s': offset, 'residual_s': float(value.get('residual_s', 0.0)), 'symbol': str(value.get('symbol', '')),
                'measured_at': measured.isoformat(), 'server': server, 'verified': False}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


class MT5ReadError(ValueError):
    def __init__(self, reason: str, status: str = 'unavailable'):
        super().__init__(reason)
        self.status = status


def _number(value):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise MT5ReadError('Terminal returned a non-finite or unverifiable numeric value.')
    return float(value)


def _records(items, required_numbers):
    if not isinstance(items, (list, tuple)):
        raise MT5ReadError('Terminal collection unavailable.')
    result = []
    for item in items:
        record = item._asdict()
        for key in required_numbers:
            _number(record.get(key))
        for value in record.values():
            if isinstance(value, Real):
                _number(value)
        result.append(record)
    return result


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _last_error(module):
    """MT5's own (code, description) for the last failure; the description holds no credentials."""
    try:
        code, message = module.last_error()
        return [int(code), str(message)[:120]]
    except Exception:
        return None


def _terminal_running():
    """True/False from the process list; None when it cannot be determined (then not enforced)."""
    try:
        listing = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace', timeout=5,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return None
    return any(f'"{image}"' in listing for image in _TERMINAL_IMAGES)


def _demo_account(module, account):
    mode = getattr(account, 'trade_mode', None)
    expected = getattr(module, 'ACCOUNT_TRADE_MODE_DEMO', None)
    if (isinstance(mode, bool) or not isinstance(mode, Integral)
            or type(expected) is not int or mode != expected):
        raise MT5ReadError('Only a verified Demo terminal account is allowed; real or unknown accounts are blocked.')


class MT5ReadOnly:
    def __init__(self):
        self._module = None
        self._reason = 'Explicit terminal connection required.'
        self._clock = None
        self._seen = {}
        self._clock_symbols = []
        self._server = None
        self._stored = None

    def _bar_clock(self, clock):
        """Live clock, else the last offset measured on this server (marked unverified), else None."""
        return clock if clock is not None else self._stored

    def _observe(self, symbols):
        """Re-measure the server offset from ticks that changed since the last look (a changing tick is live).

        Re-done on every read, so a daylight-saving change on the server is picked up by the next live tick.
        """
        best = None
        for symbol in dict.fromkeys(symbols):
            try:
                milliseconds = self._module.symbol_info_tick(symbol).time_msc
            except Exception:
                continue
            if isinstance(milliseconds, bool) or not isinstance(milliseconds, Integral) or milliseconds <= 0:
                continue
            previous = self._seen.get(symbol)
            self._seen[symbol] = milliseconds
            # Only an advancing tick proves new ticks are arriving; after a server DST step back the next
            # advancing tick (one read later) recalibrates.
            if previous is not None and milliseconds > previous and (best is None or milliseconds > best[1]):
                best = (symbol, milliseconds)
        if best is not None:
            clock = estimate_clock(best[1] / 1000, time.time())
            if clock is not None:
                self._clock = {**clock, 'symbol': best[0], 'measured_at': _now_iso(), 'server': self._server, 'verified': True}
        return self._clock

    def _wait_for_tick(self):
        deadline = time.monotonic() + _CALIBRATION_WAIT_S
        self._observe(self._clock_symbols)
        while self._clock is None and self._clock_symbols and time.monotonic() < deadline:
            time.sleep(0.1)
            self._observe(self._clock_symbols)

    def _calibrate_at_connect(self):
        try:
            symbols = list(self._module.symbols_get() or ())
        except Exception:
            symbols = []
        self._clock_symbols = [item.name for item in symbols if getattr(item, 'visible', False)][:_CLOCK_SYMBOLS_MAX]
        self._wait_for_tick()
        if self._clock is not None:
            return
        # Market closed: try crypto symbols that trade on weekends (adds them to Market Watch; not a trading action).
        extra = [item.name for item in symbols if not getattr(item, 'visible', False)
                 and str(getattr(item, 'name', '')).upper().startswith(_ALWAYS_OPEN_PREFIXES)][:_ALWAYS_OPEN_MAX]
        extra = [name for name in extra if self._try_select(name)]
        if extra:
            self._clock_symbols += extra
            self._wait_for_tick()

    def _try_select(self, name):
        try:  # calibration is best effort: a failing crypto symbol must not fail a valid Demo connection
            return bool(self._module.symbol_select(name, True))
        except Exception:
            return False

    def _select(self, terminal, symbol):
        # Adds the symbol to Market Watch so ticks and history are served; not a trading action.
        if not terminal.symbol_select(symbol, True):
            raise MT5ReadError(f'Symbol {symbol} is not available on this trade server (check the exact name, e.g. XAUUSD).')

    def _uncalibrated(self, what):
        return MT5ReadError(f'MT5 server clock not calibrated yet: no live tick seen (market closed or feed idle); '
                            f'{what} cannot be placed in UTC (no offset measured on this server in the last '
                            f'{STORED_CLOCK_MAX_AGE_S // 86400} days to reuse).', status='stale')

    def connect(self, last_clock=None):
        """Connect read-only and report the outcome of every phase (status, phase, reason, MT5 code, time)."""
        started = time.monotonic()

        def outcome(status, phase, reason, mt5_error=None):
            self._reason = reason
            return {'status': status, 'phase': phase, 'reason': reason, 'mt5_error': mt5_error,
                    'elapsed_ms': round((time.monotonic() - started) * 1000)}

        if sys.platform != 'win32':
            return outcome('unsupported', 'platform', 'MetaTrader 5 is unsupported on this platform; Windows terminal required.')
        self.close()
        try:
            module = importlib.import_module('MetaTrader5')
        except Exception as error:
            return outcome('unavailable', 'import', f'MetaTrader5 package not importable by the service interpreter ({type(error).__name__}); '
                                                    'install packaging/backend/requirements-mt5.txt in the same environment.')
        # The app never launches the terminal: initialize() would start it inside the desktop app's job
        # object, and closing the app would then also close the user's terminal.
        if _terminal_running() is False:
            return outcome('unavailable', 'terminal_not_running', 'MetaTrader 5 terminal is not running: open it and sign in to a Demo account, then connect again.')
        phase = 'initialize'
        try:
            if not module.initialize(timeout=INITIALIZE_TIMEOUT_MS):
                error = _last_error(module)
                module.shutdown()
                detail = f' (MT5 {error[0]}: {error[1]})' if error else ''
                advice = hint(error)
                return outcome('unavailable', phase, f'Terminal initialization failed{detail}' + (f' — {advice}.' if advice else '.'), error)
            self._module = module
            phase = 'terminal_info'
            info = module.terminal_info()
            if info is None or getattr(info, 'connected', None) is not True:
                raise MT5ReadError('Terminal is not connected to its trade server.')
            phase = 'account'
            account = module.account_info()
            _demo_account(module, account)
            self._server = account.server if isinstance(getattr(account, 'server', None), str) else None
            self._stored = stored_clock(last_clock, self._server) if isinstance(last_clock, dict) and self._server else None
            self._clock, self._seen = None, {}
            self._calibrate_at_connect()
        except Exception as error:
            reason = str(error) if isinstance(error, MT5ReadError) else f'{phase} failed ({type(error).__name__}).'
            mt5_error = _last_error(module)
            try:
                self.close()
            except Exception:
                reason += ' Terminal cleanup was not confirmed.'
            return outcome('unavailable', phase, reason, mt5_error)
        return outcome('connected', 'connected', 'Windows terminal read-only; account observation is not a broker timestamp.')

    def login(self, login, password, server, last_clock=None):
        """Manual sign-in, only when no account is active in the open terminal; a real account is refused.

        The password goes to the terminal only and is never stored, logged or returned here.
        """
        started = time.monotonic()
        if sys.platform != 'win32':
            return {'status': 'unsupported', 'phase': 'platform', 'reason': 'MetaTrader 5 is unsupported on this platform; Windows terminal required.',
                    'mt5_error': None, 'elapsed_ms': 0}
        if (isinstance(login, bool) or not isinstance(login, Integral) or login <= 0 or not isinstance(password, str)
                or not password or not isinstance(server, str) or not server.strip()):
            return {'status': 'unavailable', 'phase': 'login', 'reason': 'Login number, server and password are required.',
                    'mt5_error': None, 'elapsed_ms': 0}
        outcome = self.connect(last_clock)
        if outcome['status'] == 'connected':
            return {**outcome, 'reason': 'An account is already active in MetaTrader 5: connected to it, manual login not used.'}
        if outcome['phase'] != 'account':
            return outcome  # terminal closed, not initialised or disconnected: logging in would not help
        module = importlib.import_module('MetaTrader5')
        try:
            if not module.initialize(timeout=INITIALIZE_TIMEOUT_MS):
                error = _last_error(module)
                module.shutdown()
                return {'status': 'unavailable', 'phase': 'initialize', 'reason': 'Terminal initialization failed before login.',
                        'mt5_error': error, 'elapsed_ms': round((time.monotonic() - started) * 1000)}
            active = module.account_info()
            if active is not None and getattr(active, 'login', 0):
                module.shutdown()  # connect() refused it, so it is not a verified Demo account: never switch it here
                return {'status': 'unavailable', 'phase': 'account', 'mt5_error': None, 'elapsed_ms': round((time.monotonic() - started) * 1000),
                        'reason': 'A non-Demo account is active in MetaTrader 5: switch to a Demo account there. '
                                  'Manual login is only for a terminal with no account.'}
            if not module.login(int(login), password=password, server=server.strip(), timeout=INITIALIZE_TIMEOUT_MS):
                error = _last_error(module)
                module.shutdown()
                advice = hint(error)
                return {'status': 'unavailable', 'phase': 'login', 'mt5_error': error, 'elapsed_ms': round((time.monotonic() - started) * 1000),
                        'reason': 'Login refused by the trade server' + (f' (MT5 {error[0]}: {error[1]})' if error else '') + (f' — {advice}.' if advice else '.')}
            try:
                _demo_account(module, module.account_info())
            except MT5ReadError:
                module.shutdown()
                return {'status': 'unavailable', 'phase': 'account', 'mt5_error': None, 'elapsed_ms': round((time.monotonic() - started) * 1000),
                        'reason': 'The account is not a Demo account: refused, nothing was read. MetaTrader 5 stays signed in to it '
                                      '(the MT5 API has no logout): switch it back to a Demo account in MetaTrader 5 now.'}
            module.shutdown()
        except Exception as error:
            try:
                module.shutdown()
            except Exception:
                pass
            return {'status': 'unavailable', 'phase': 'login', 'reason': f'Login failed ({type(error).__name__}).', 'mt5_error': None,
                    'elapsed_ms': round((time.monotonic() - started) * 1000)}
        return self.connect(last_clock)  # attach read-only to the Demo account now active, with the usual checks

    # shortcut: native reads expose no timeout, isolate MT5 in a process before requiring a hard deadline.
    def _terminal(self):
        if self._module is None:
            raise MT5ReadError('Terminal not connected.')
        info = self._module.terminal_info()
        if info is None or getattr(info, 'connected', None) is not True:
            raise MT5ReadError('Terminal disconnected; cached values are not published.')
        _demo_account(self._module, self._module.account_info())
        return self._module

    def snapshot(self):
        if self._module is None:
            return {'connection': {'status': 'unsupported' if sys.platform != 'win32' else 'disconnected', 'reason': self._reason}, 'account': None, 'positions': [], 'orders': []}
        try:
            terminal = self._terminal()
            account = terminal.account_info()
            _demo_account(terminal, account)
            login = getattr(account, 'login', None)
            if isinstance(login, bool) or not isinstance(login, Integral) or login <= 0:
                raise MT5ReadError('Terminal account identity unavailable.')
            if not isinstance(account.server, str) or not account.server.strip():
                raise MT5ReadError('Terminal account server unavailable.')
            if not isinstance(account.currency, str) or not account.currency.strip():
                raise MT5ReadError('Terminal account currency unavailable.')
            cash, equity = _number(account.balance), _number(account.equity)
            positions = _records(terminal.positions_get(), ('volume', 'price_open', 'price_current', 'profit'))
            orders = _records(terminal.orders_get(), ('volume_initial', 'volume_current', 'price_open'))
            # Optional fields stay None (N/D) when the terminal does not provide a finite value.
            def optional(name):
                value = getattr(account, name, None)
                return float(value) if isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value) else None
            details = {name: optional(name) for name in ('profit', 'margin', 'margin_free', 'margin_level')}
            company = getattr(account, 'company', None)
            eur = self._eur_conversion(account.currency.strip())
            return {'connection': {'status': 'connected', 'reason': self._reason},
                    'account': {'cash': cash, 'balance': cash, 'equity': equity, **details, 'currency': account.currency,
                                'server': account.server, 'trade_mode': 'demo',
                                'company': company.strip() if isinstance(company, str) and company.strip() else None,
                                'eur_conversion': eur,
                                'source': SOURCE, 'updated_at': _now_iso()},
                    'positions': positions, 'orders': orders}
        except Exception:
            return {'connection': {'status': 'unavailable', 'reason': 'Terminal account or snapshot is not verifiable.'}, 'account': None, 'positions': [], 'orders': []}

    def _eur_conversion(self, currency):
        """EUR display value for a non-EUR account, only from a fresh broker EUR<ccy> tick; otherwise None (N/D)."""
        if currency == 'EUR':
            return {'rate': 1.0, 'pair': None, 'source': 'native EUR account', 'timestamp': None}
        pair = f'EUR{currency}'
        try:
            quote = self.latest_quote(pair)
        except MT5ReadError:
            return None
        # rate = units of account currency per 1 EUR (mid); EUR value = amount / rate.
        return {'rate': quote['price'], 'pair': pair, 'source': quote['source'], 'timestamp': quote['timestamp']}

    def risk_inputs(self, symbol):
        """Broker-declared inputs for the lot check (read-only): contract spec, open risk, today's loss."""
        try:
            terminal = self._terminal()
            self._select(terminal, symbol)
            specs = {}

            def spec_of(name):
                if name not in specs:
                    info = terminal.symbol_info(name)
                    if info is None:
                        raise MT5ReadError(f'Contract specification for {name} unavailable.')
                    specs[name] = {key: _number(getattr(info, key)) for key in
                                   ('volume_min', 'volume_step', 'volume_max', 'trade_tick_size', 'trade_tick_value', 'point')}
                    specs[name]['spread_points'] = _number(getattr(info, 'spread', None))
                return specs[name]

            account = terminal.account_info()
            _demo_account(terminal, account)
            open_risk, unprotected = 0.0, []
            for position in terminal.positions_get() or ():
                stop = _number(position.sl) if position.sl else 0.0
                if stop <= 0:  # stop loss is mandatory: without one the total risk cannot be known
                    unprotected.append(str(position.symbol))
                    continue
                spec = spec_of(position.symbol)
                open_risk += abs(_number(position.price_open) - stop) / spec['trade_tick_size'] * spec['trade_tick_value'] * _number(position.volume)
            loss_today = None
            clock = self._clock
            if clock is not None:
                # Deals are stamped in server time: today's UTC midnight expressed on the server clock.
                now = time.time()
                start = int(now - now % 86400) + clock['offset_s']
                deals = terminal.history_deals_get(start, int(now) + clock['offset_s'] + 60)
                if deals is not None:
                    realised = sum(_number(getattr(deal, key, 0.0) or 0.0) for deal in deals for key in ('profit', 'commission', 'swap', 'fee'))
                    loss_today = max(0.0, -(realised + _number(account.profit)))
            return {'equity': _number(account.equity), 'currency': account.currency, 'spec': spec_of(symbol),
                    'open_risk': round(open_risk, 2), 'unprotected_positions': unprotected, 'loss_today': loss_today, 'clock': clock}
        except MT5ReadError:
            raise
        except Exception:
            raise MT5ReadError('Risk inputs unavailable from the terminal.') from None

    def latest_quote(self, symbol):
        import pandas as pd
        try:
            terminal = self._terminal()
            self._select(terminal, symbol)
            clock = self._observe([symbol, *self._clock_symbols])
            tick = terminal.symbol_info_tick(symbol)
            if tick is None:
                raise MT5ReadError('Terminal quote unavailable; no historical-price fallback.')
            bid, ask = _number(tick.bid), _number(tick.ask)
            if bid <= 0 or ask <= 0 or bid > ask:
                raise MT5ReadError('Terminal bid/ask is invalid.')
            milliseconds = tick.time_msc
            if isinstance(milliseconds, bool) or not isinstance(milliseconds, Integral) or milliseconds <= 0:
                raise MT5ReadError('Terminal quote timestamp unavailable.')
            if clock is None:
                gap = milliseconds / 1000 - time.time()
                raise MT5ReadError(f'MT5 server clock not calibrated yet: no live tick seen (market closed or feed idle); '
                                   f'raw tick ({gap:+.0f} s vs UTC).', status='stale')
            timestamp = pd.Timestamp(milliseconds / 1000 - clock['offset_s'], unit='s', tz='UTC')
            age = (pd.Timestamp.now(tz='UTC') - timestamp).total_seconds()
            if age > QUOTE_MAX_AGE_S:
                raise MT5ReadError(f'Last tick is {age:.0f} s old after server-time correction '
                                   f"(server UTC{clock['offset_s'] / 3600:+g} h): market closed or feed idle.", status='stale')
            if age < -CLOCK_QUANTUM_S / 2:
                raise MT5ReadError(f'Terminal quote is {-age:.0f} s ahead of UTC even after server-time correction.', status='stale')
            return {'bid': bid, 'ask': ask, 'price': bid + (ask - bid) / 2, 'timestamp': timestamp.isoformat(),
                    'source': f'{SOURCE} tick', 'clock': clock}
        except MT5ReadError:
            raise
        except Exception:
            raise MT5ReadError('Terminal quote unavailable; no historical-price fallback.') from None

    def market_data(self, symbol, interval):
        import numpy as np
        import pandas as pd
        try:
            terminal = self._terminal()
            self._select(terminal, symbol)
            clock = self._bar_clock(self._observe([symbol, *self._clock_symbols]))
            name = {'1Min': 'TIMEFRAME_M1', '5Min': 'TIMEFRAME_M5', '15Min': 'TIMEFRAME_M15', '30Min': 'TIMEFRAME_M30', '1Hour': 'TIMEFRAME_H1',
                    '4Hour': 'TIMEFRAME_H4', '1Day': 'TIMEFRAME_D1', '1Week': 'TIMEFRAME_W1', '1Month': 'TIMEFRAME_MN1'}[interval]
            rates = terminal.copy_rates_from_pos(symbol, getattr(terminal, name), 0, 200)
            if rates is None or not len(rates):
                raise MT5ReadError('Terminal bars unavailable.')
            if clock is None:
                raise self._uncalibrated('bars')
            data = pd.DataFrame(rates).rename(columns={'tick_volume': 'volume'})
            # Server wall clock -> UTC with the measured offset. shortcut: one offset for the whole history,
            # so bars from before a server DST change are off by that hour; per-bar DST needs the broker's zone rules.
            data['timestamp'] = pd.to_datetime(data['time'] - clock['offset_s'], unit='s', utc=True, errors='raise')
            timestamps = data['timestamp']
            values = data[['open', 'high', 'low', 'close', 'volume']]
            if any(pd.api.types.is_bool_dtype(dtype) for dtype in values.dtypes):
                raise MT5ReadError('Terminal bar prices and volume cannot be boolean.')
            ahead = (timestamps.max() - pd.Timestamp.now(tz='UTC')).total_seconds()
            if ahead > CLOCK_QUANTUM_S / 2:
                raise MT5ReadError(f'Terminal bars are {ahead:+.0f} s ahead of UTC even after server-time correction.')
            if (
                timestamps.isna().any() or timestamps.duplicated().any()
                or not timestamps.is_monotonic_increasing
                or not np.isfinite(values.to_numpy(dtype=float)).all()
                or (data[['open', 'high', 'low', 'close']] <= 0).any().any()
                or (data['volume'] < 0).any()
                or (data['high'] < data[['open', 'close', 'low']].max(axis=1)).any()
                or (data['low'] > data[['open', 'close', 'high']].min(axis=1)).any()
            ):
                raise MT5ReadError('Terminal bars contain invalid OHLCV or timestamps.')
            data['is_synthetic'] = False
            try:
                info = terminal.symbol_info(symbol)
            except Exception:
                info = None
            digits, profit = getattr(info, 'digits', None), getattr(info, 'currency_profit', None)
            # Broker-declared quote precision (EURUSD 5, USDJPY 3); absent or odd values stay unknown.
            price_digits = digits if isinstance(digits, Integral) and not isinstance(digits, bool) and 0 <= digits <= 10 else None
            # Prices are quoted in the symbol's profit currency as the terminal declares it (XAUUSD -> USD), never
            # deduced from the symbol name or the account currency.
            price_currency = profit if isinstance(profit, str) and re.fullmatch(r'[A-Z]{3}', profit) else None
            data.attrs.update(source=f'{SOURCE} (broker bars; tick volume)', quality='real', volume_unit='ticks', interval=interval,
                              fetched_at=pd.Timestamp.now(tz='UTC').isoformat(), price_digits=price_digits, clock=clock,
                              price_currency=price_currency,
                              price_currency_source='MetaTrader 5 symbol_info.currency_profit' if price_currency else
                              'N/D: the terminal did not declare the symbol profit currency')
            return data
        except MT5ReadError:
            raise
        except Exception:
            raise MT5ReadError('Terminal bars unavailable or malformed.') from None

    def close(self):
        module, self._module = self._module, None
        if module is not None:
            module.shutdown()
