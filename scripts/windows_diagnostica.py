"""Single read-only Windows acceptance diagnostic (contratto chiusura V1, section 5).

    .\\.venv\\Scripts\\python.exe -m scripts.windows_diagnostica                 # MetaTrader 5 open on the Demo account
    .\\.venv\\Scripts\\python.exe -m scripts.windows_diagnostica --mt5-chiuso    # MetaTrader 5 closed

Writes collaudo/diagnostica_windows_AAAAMMGG_HHMM.json and .txt: one row per check with ID, description,
OK / KO / NON ESEGUITO and the measured value. Read-only: never sends, modifies or closes an order, never starts the
terminal, never changes a file of the project or a setting of the PC. No password, token, account number or balance
is written to the report.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import http.cookiejar
import json
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.broker.mt5_readonly import CLOCK_QUANTUM_S, estimate_clock, max_clock_skew_s  # noqa: E402
from src.strategy.mt5_signals import max_spread_price  # noqa: E402

OK, KO, SKIP = 'OK', 'KO', 'NON ESEGUITO'
TIMEFRAMES = ('1Min', '5Min', '15Min', '30Min', '1Hour', '4Hour', '1Day', '1Week', '1Month')
WANTED = ('EURUSD', 'XAUUSD')
CRYPTO = ('BTCUSD', 'ETHUSD', 'BTC', 'ETH')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class Report:
    def __init__(self):
        self.rows = []

    def add(self, ident, description, status, value=None):
        assert status in (OK, KO, SKIP)
        self.rows.append({'id': ident, 'descrizione': description, 'esito': status, 'valore': value})

    def ko(self):
        return [row['id'] for row in self.rows if row['esito'] == KO]


def pick_symbols(names):
    """Broker names may carry suffixes (XAUUSD.m, EURUSDz): exact name first, else the shortest that starts with it."""
    chosen = {}
    for base in WANTED:
        matches = sorted((n for n in names if n.upper().startswith(base)), key=len)
        if matches:
            chosen[base] = base if base in names else matches[0]
    for base in CRYPTO:
        matches = sorted((n for n in names if n.upper().startswith(base)), key=len)
        if matches:
            chosen['CRYPTO'] = matches[0]
            break
    return chosen


def clock_parts(tick_ms, utc_s, bar_open_s, local_offset_s):
    """Separates the clocks the owner sees: Windows local time, UTC, server time, tick time, bar time."""
    gap = tick_ms / 1000 - utc_s
    estimate = estimate_clock(tick_ms / 1000, utc_s)
    parts = {'utc': datetime.fromtimestamp(utc_s, timezone.utc).isoformat(timespec='seconds'),
             'ora_locale_windows_offset_s': local_offset_s,
             'tick_grezzo_meno_utc_s': round(gap, 1),
             'offset_server_s': estimate['offset_s'] if estimate else None,
             'residuo_s': estimate['residual_s'] if estimate else None,
             'ora_server': (datetime.fromtimestamp(utc_s + estimate['offset_s'], timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
                            if estimate else None)}
    if bar_open_s is not None and estimate:
        # The forming M1 bar opened at most 60 s ago in server time: bar - (UTC + offset) must lie in [-60, 0] s.
        parts['candela_m1_meno_ora_server_s'] = round(bar_open_s - (utc_s + estimate['offset_s']), 1)
    return parts


def explain_clock(parts, advancing, pc_skew_s):
    if parts.get('offset_server_s') is None:
        return 'offset non stimabile (scarto oltre i fusi reali)'
    if not advancing:
        return ('tick fermo (mercato chiuso o feed inattivo): lo scarto grezzo è offset meno età del tick, '
                'quindi non misura il fuso; è il caso del +3835 s del 4/12 (UTC+2 con un tick vecchio di circa 56 minuti)')
    text = f"server UTC{parts['offset_server_s'] / 3600:+g}, residuo {parts['residuo_s']:+g} s"
    if pc_skew_s is not None:
        text += f"; orologio PC vs rete {pc_skew_s:+g} s (w32tm)"
        if abs(parts['residuo_s'] - pc_skew_s) <= 2:
            text += ': il residuo coincide con lo sfasamento del PC'
    return text


def spread_check(bid, ask, cap):
    spread = ask - bid
    fraction = spread / bid if bid > 0 else None
    return {'spread': round(spread, 10), 'spread_su_prezzo': round(fraction, 6) if fraction is not None else None,
            'soglia_MT5_MAX_SPREAD_PRICE': cap, 'entro_soglia': fraction is not None and fraction <= cap}


def _run(command, timeout=20):
    try:
        done = subprocess.run(command, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
        return done.returncode, done.stdout.decode(errors='replace')
    except (OSError, subprocess.SubprocessError) as error:
        return None, type(error).__name__


def pc_checks(report):
    report.add('P01', 'Python 3.11', OK if sys.version_info[:2] == (3, 11) else KO, platform.python_version())
    try:
        from importlib.metadata import version
        mt5_version = version('MetaTrader5')
        report.add('P02', 'pacchetto MetaTrader5 5.0.6231', OK if mt5_version == '5.0.6231' else KO, mt5_version)
    except Exception:
        report.add('P02', 'pacchetto MetaTrader5 5.0.6231', KO if os.name == 'nt' else SKIP, 'non installato')
    now = time.time()
    local_offset = round(datetime.now().astimezone().utcoffset().total_seconds())
    if os.name != 'nt':
        report.add('P03', 'orologio PC vs ora di rete (w32tm)', SKIP, 'solo Windows')
        return None, local_offset
    _code, status = _run(['w32tm', '/query', '/status'])
    _code, chart = _run(['w32tm', '/stripchart', '/computer:time.windows.com', '/samples:3', '/dataonly'], timeout=30)
    samples = [float(v.replace(',', '.')) for v in re.findall(r'([+-]\d+[.,]\d+)s', chart)]
    skew = round(sum(samples) / len(samples), 2) if samples else None
    source = next((line.split(':', 1)[1].strip() for line in status.splitlines() if 'source' in line.lower() or 'origine' in line.lower()), None)
    report.add('P03', 'orologio PC vs ora di rete (w32tm, sola lettura)', SKIP if skew is None else OK if abs(skew) <= 2 else KO,
               {'scarto_s': skew, 'sorgente': source, 'ora_locale': datetime.now().astimezone().isoformat(timespec='seconds'),
                'utc': datetime.fromtimestamp(now, timezone.utc).isoformat(timespec='seconds'), 'fuso_windows_s': local_offset})
    return skew, local_offset


def terminal_running():
    if os.name != 'nt':
        return None
    _code, listing = _run(['tasklist', '/FO', 'CSV', '/NH'])
    return any(f'"{image}"' in listing.lower() for image in ('terminal64.exe', 'terminal.exe'))


def mt5_direct(report, pc_skew, local_offset):
    """Raw terminal reads (no service) to separate the clocks and measure spreads and costs. Never starts MT5."""
    running = terminal_running()
    report.add('M01', 'terminale MetaTrader 5 in esecuzione', SKIP if running is None else OK if running else KO,
               'solo Windows' if running is None else running)
    if not running:
        return {}
    import MetaTrader5 as mt5
    if not mt5.initialize(timeout=5000):
        report.add('M02', 'collegamento in sola lettura al terminale', KO, list(mt5.last_error()))
        return {}
    try:
        account = mt5.account_info()
        demo = account is not None and account.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO
        report.add('M02', 'conto Demo (broker, server, valuta)', OK if demo else KO,
                   None if account is None else {'broker': account.company, 'server': account.server, 'valuta': account.currency,
                                                 'tipo': 'Demo' if demo else 'NON Demo: nessun altro dato letto'})
        if not demo:
            return {}
        names = [item.name for item in (mt5.symbols_get() or ())]
        symbols = pick_symbols(names)
        report.add('M03', 'simboli trovati sul server (EURUSD, XAUUSD, crypto)', OK if {'EURUSD', 'XAUUSD'} <= set(symbols) else KO, symbols)
        measured = {}
        for key, name in symbols.items():
            mt5.symbol_select(name, True)  # Market Watch only, like the app: not a trading action
            first = mt5.symbol_info_tick(name)
            tick, utc, deadline = first, time.time(), time.monotonic() + 3
            while time.monotonic() < deadline and first is not None:
                current = mt5.symbol_info_tick(name)
                if current is not None and current.time_msc != first.time_msc:
                    tick, utc = current, time.time()
                    break
                time.sleep(0.05)
            advancing = tick is not None and first is not None and tick.time_msc != first.time_msc
            info = mt5.symbol_info(name)
            rates = mt5.copy_rates_from_pos(name, mt5.TIMEFRAME_M1, 0, 1)
            if tick is None or info is None:
                report.add(f'S-{key}', f'{name}: orari, spread e costi', KO, 'tick o specifiche non disponibili')
                continue
            parts = clock_parts(tick.time_msc, utc, int(rates[-1]['time']) if rates is not None and len(rates) else None, local_offset)
            spread = spread_check(tick.bid, tick.ask, max_spread_price())
            costs = {'spread_punti': info.spread, 'punto': info.point, 'lotto_minimo': info.volume_min, 'passo_lotto': info.volume_step,
                     'valore_tick': info.trade_tick_value, 'dimensione_tick': info.trade_tick_size,
                     'valore_punto_per_lotto': info.trade_tick_value / info.trade_tick_size * info.point if info.trade_tick_size else None}
            clock_ok = advancing and parts['residuo_s'] is not None and abs(parts['residuo_s']) <= max_clock_skew_s()
            report.add(f'T-{key}', f'{name}: ora server misurata dal tick (offset multiplo di {CLOCK_QUANTUM_S} s)',
                       OK if clock_ok else SKIP if not advancing else KO,
                       {**parts, 'tick_in_movimento': advancing, 'spiegazione': explain_clock(parts, advancing, pc_skew)})
            report.add(f'S-{key}', f'{name}: spread entro la soglia MT5_MAX_SPREAD_PRICE', OK if spread['entro_soglia'] else KO,
                       {**spread, **costs})
            measured[key] = parts
        return measured
    finally:
        mt5.shutdown()


class Service:
    """The application service exactly as the launcher starts it, on a throw-away data directory."""

    def __init__(self, data):
        ui = data / 'ui'
        ui.mkdir(parents=True)
        (ui / 'index.html').write_text('<!doctype html><title>diagnostica</title>', encoding='utf-8')
        self.stderr_path = data / 'service-stderr.txt'
        env = {**os.environ, 'PYTHON_DOTENV_DISABLED': '1', 'AUTO_TRADE': 'false', 'PAPER_EXECUTION_SCOPE': 'disabled'}
        self.process = subprocess.Popen([sys.executable, '-m', 'src.runtime.local_service', '--port', '0', '--ui-dir', str(ui),
                                         '--data-dir', str(data / 'service')], cwd=ROOT, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self.stderr_path.open('w', encoding='utf-8'), text=True)
        self.base = f"http://127.0.0.1:{json.loads(self.process.stdout.readline())['port']}"
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, path, body=None, timeout=60):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method='GET' if body is None else 'POST',
                                         headers={'Origin': self.base, 'X-Local-Request': '1', 'Content-Type': 'application/json'})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            return {'http_status': error.code, **json.loads(error.read() or b'{}')}

    def stop(self):
        try:
            self.process.stdin.write('shutdown\n')
            self.process.stdin.close()
            return self.process.wait(30)
        except Exception:
            self.process.kill()
            return 'terminato dopo 30 s'


def events_checks(report):
    """Traffic-light rules on temporary files (the owner's config/eventi.json is never touched)."""
    from src.risk.events import traffic_light
    folder = Path(tempfile.mkdtemp(prefix='aitb-eventi-'))
    results = {}
    for level in ('OPERARE', 'PRUDENZA', 'BLOCCO'):
        path = folder / f'{level}.json'
        path.write_text(json.dumps({'stato': level, 'eventi': []}), encoding='utf-8')
        results[level] = traffic_light(path)['level']
    results['file mancante'] = traffic_light(folder / 'assente.json')['level']
    broken = folder / 'rotto.json'
    broken.write_text('{non json', encoding='utf-8')
    results['file malformato'] = traffic_light(broken)['level']
    expected = {'OPERARE': 'OPERARE', 'PRUDENZA': 'PRUDENZA', 'BLOCCO': 'BLOCCO', 'file mancante': 'BLOCCO', 'file malformato': 'BLOCCO'}
    report.add('E01', 'semaforo: tre livelli, file mancante e malformato = BLOCCO', OK if results == expected else KO, results)


def service_checks(report, mt5_closed):
    data = Path(tempfile.mkdtemp(prefix='aitb-diagnostica-'))
    started = time.monotonic()
    try:
        service = Service(data)
    except Exception as error:
        report.add('A01', 'avvio del servizio', KO, type(error).__name__)
        return
    report.add('A01', 'avvio del servizio', OK, f'{time.monotonic() - started:.1f} s')
    canary = 'AITB-CANARY-' + secrets.token_hex(6)
    try:
        service.call('/api/v1/session')
        state, waited = {}, time.monotonic() + 15
        while time.monotonic() < waited:  # B1: no explicit connect, the start-up attach must do it alone
            state = service.call('/api/v1/state?context=mt5')
            if state.get('connection', {}).get('status') == 'connected':
                break
            time.sleep(1)
        status = state.get('connection', {}).get('status')
        diagnostics = service.call('/api/v1/diagnostics/mt5')
        if mt5_closed:
            report.add('A02', 'MT5 chiuso: servizio attivo, nessun aggancio, nessun errore', OK if status != 'connected' else KO,
                       {'stato': status, 'fase': diagnostics.get('phase')})
        elif os.name != 'nt':
            report.add('A02', 'aggancio automatico a MT5 aperto (senza premere nulla)', SKIP, 'solo Windows')
        else:
            report.add('A02', 'aggancio automatico a MT5 aperto (senza premere nulla)', OK if status == 'connected' else KO,
                       {'stato': status, 'fase': diagnostics.get('phase'), 'motivo': state.get('connection', {}).get('reason')})
        system = service.call('/api/v1/system')
        report.add('A03', 'automazione STOPPED e invio ordini disabilitato',
                   OK if state.get('automation', {}).get('state') == 'STOPPED' and system.get('order_submission') == 'disabled' else KO,
                   {'automazione': state.get('automation', {}).get('state'), 'invio_ordini': system.get('order_submission')})
        events = service.call('/api/v1/events')
        report.add('A04', 'semaforo letto dal servizio (config/eventi.json)', OK if events.get('level') in ('OPERARE', 'PRUDENZA', 'BLOCCO') else KO,
                   {'livello': events.get('level'), 'motivo': events.get('reason')})
        connected = status == 'connected'
        bars = {}
        for interval in TIMEFRAMES:
            if not connected:
                break
            answer = service.call(f'/api/v1/market?context=mt5&interval={interval}&symbol=XAUUSD')
            bars[interval] = len(answer.get('bars') or []) or answer.get('reason')
        report.add('A05', 'candele XAUUSD su M1 M5 M15 M30 H1 H4 D1 W1 MN1',
                   SKIP if not connected else OK if all(isinstance(v, int) and v > 0 for v in bars.values()) else KO, bars or 'MT5 non collegato')
        signals = service.call('/api/v1/signals/mt5?symbol=XAUUSD&interval=1Hour') if connected else {}
        report.add('A06', 'segnali e costi XAUUSD, invio ordini disabilitato',
                   SKIP if not connected else OK if signals.get('order_submission') == 'disabled' else KO,
                   {k: signals.get(k) for k in ('status', 'reason', 'costs')} if connected else 'MT5 non collegato')
        if connected:  # an account is active, so the login endpoint never sends this canary to the terminal
            answer = service.call('/api/v1/connections/mt5/login', {'login': 1, 'server': 'Canary-Server', 'password': canary, 'remember': False})
            report.add('A07', 'password mai nella risposta del login', OK if canary not in json.dumps(answer) else KO,
                       answer.get('connection', {}).get('reason') if isinstance(answer.get('connection'), dict) else answer.get('detail'))
        else:
            report.add('A07', 'password mai nella risposta del login', SKIP, 'MT5 non collegato: il login userebbe il terminale')
    finally:
        exit_code = service.stop()
    stderr = service.stderr_path.read_text(encoding='utf-8', errors='replace')
    logs = stderr + ''.join(p.read_text(encoding='utf-8', errors='replace') for p in (data / 'service').rglob('*.log'))
    token_leak = any(cookie.value and cookie.value in logs for cookie in service.jar)
    report.add('A08', 'password e token mai nei log del servizio', KO if canary in logs or token_leak else OK,
               {'righe_log': len(logs.splitlines())})
    noisy = [line for line in stderr.splitlines() if re.search(r'\b(ERROR|CRITICAL|Traceback)\b', line)]
    report.add('A09', 'arresto ordinato del servizio, nessun errore sullo standard error', OK if exit_code == 0 and not noisy else KO,
               {'codice_uscita': exit_code, 'errori': noisy[:5]})


def summary(report, meta):
    lines = [f"Diagnostica Windows AITradingBot — commit {meta['commit']} — {meta['generato']}", '']
    for row in report.rows:
        value = row['valore'] if isinstance(row['valore'], (str, int, float, type(None))) else json.dumps(row['valore'], ensure_ascii=False)
        lines.append(f"{row['esito']:<12} {row['id']:<10} {row['descrizione']}: {value}")
    lines += ['', 'KO: ' + (', '.join(report.ko()) or 'nessuno')]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--mt5-chiuso', action='store_true', help='MetaTrader 5 is closed: check the service stays quiet')
    parser.add_argument('--out', type=Path, default=ROOT / 'collaudo')
    args = parser.parse_args(argv)
    report = Report()
    pc_skew, local_offset = pc_checks(report)
    if args.mt5_chiuso:
        running = terminal_running()
        report.add('M01', 'MT5 chiuso come richiesto', SKIP if running is None else KO if running else OK, running)
    else:
        mt5_direct(report, pc_skew, local_offset)
    events_checks(report)
    service_checks(report, args.mt5_chiuso)
    meta = {'generato': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'commit': _run(['git', 'rev-parse', '--short', 'HEAD'])[1].strip(),
            'modalita': 'MT5 chiuso' if args.mt5_chiuso else 'MT5 aperto', 'sistema': platform.platform()}
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"diagnostica_windows_{datetime.now().strftime('%Y%m%d_%H%M')}"
    stem.with_suffix('.json').write_text(json.dumps({**meta, 'controlli': report.rows, 'ko': report.ko()}, indent=2, ensure_ascii=False),
                                         encoding='utf-8')
    text = summary(report, meta)
    stem.with_suffix('.txt').write_text(text, encoding='utf-8')
    print(text)
    print(f'Report: {stem}.json e {stem}.txt (senza password, token, numero di conto o saldi).')
    return 1 if report.ko() else 0


if __name__ == '__main__':
    raise SystemExit(main())
