"""Real HTTP smoke with disposable synthetic data; never connects to a broker."""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid

from scripts.start_local import wait_ready, shutdown_child, _NoRedirect


def startup_failure(output):
    missing = re.search(r"^ModuleNotFoundError: No module named '([A-Za-z0-9_.]+)'$", output, re.MULTILINE)
    return ('Frozen startup failed: missing module ' + missing[1] + '.' if missing
            else 'Frozen startup failed; detailed diagnostics withheld.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path)
    parser.add_argument('--ui-dir', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    ui = (args.ui_dir or root / 'frontend' / 'dist').resolve()
    assert (ui / 'index.html').is_file(), 'Build the React frontend first.'
    env = {key: value for key, value in os.environ.items()
           if not any(word in key.upper() for word in ('KEY', 'SECRET', 'TOKEN', 'PASSWORD', 'ALPACA', 'MT5'))}
    # No start-up MT5 attach here: a worker holding the MT5 lock would make the timing of the MT5 checks below vary.
    env.update(PYTHON_DOTENV_DISABLED='1', AUTO_TRADE='false', PAPER_EXECUTION_SCOPE='disabled', AITB_MT5_AUTOCONNECT='0')
    with tempfile.TemporaryDirectory(prefix='aitrading-smoke-') as folder, tempfile.TemporaryFile(mode='w+t', encoding='utf-8', errors='replace') as diagnostics:
        command = [str(args.binary.resolve())] if args.binary else [sys.executable, '-m', 'src.runtime.local_service']
        child = subprocess.Popen(command + ['--port', '0', '--ui-dir', str(ui), '--data-dir', folder],
            cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=diagnostics, text=True)
        try:
            # The frozen onefile bootloader owns a Python subprocess; the pipe
            # remains the only control channel, never a PID supplied by HTTP.
            info = wait_ready(child.stdout, expected_pid=child.pid)
            origin = f"http://127.0.0.1:{info['port']}"
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), _NoRedirect())
            def request(path, body=None, *, foreign=False):
                headers = {'Origin': 'http://untrusted.invalid' if foreign else origin,
                           'X-Local-Request': '1', 'Content-Type': 'application/json'}
                data = None if body is None else json.dumps(body).encode()
                with opener.open(urllib.request.Request(origin + '/api/v1/' + path,
                                  data=data, headers=headers), timeout=10) as response:
                    return json.load(response)
            def denied(path, body=None, *, foreign=False, status=403):
                try:
                    request(path, body, foreign=foreign)
                except urllib.error.HTTPError as error:
                    assert error.code == status, error.code
                else:
                    raise AssertionError('Untrusted request unexpectedly accepted.')
            assert request('health')['status'] == 'ready'
            denied('state?context=demo', status=401)
            request('session')
            denied('local-account', {'context': 'demo', 'initial_cash': 10000.0}, foreign=True)
            assert request('state?context=demo')['account'] is None
            demo = request('local-account', {'context': 'demo', 'initial_cash': 10000.0})
            assert demo['account']['cash'] == 10000
            trade = {'context': 'demo', 'symbol': 'AAPL', 'side': 'buy', 'quantity': 1.0,
                     'idempotency_key': str(uuid.uuid4())}
            traded = request('local-trades', trade)
            assert len(traded['positions']) == 1
            replay = request('local-trades', trade)
            assert replay['fill']['duplicate'] is True and replay['fill']['id'] == traded['fill']['id']
            assert replay['positions'] == traded['positions'] and replay['trades'] == traded['trades']
            assert all(replay['account'][key] == traded['account'][key] for key in ('cash', 'equity', 'fees', 'spread', 'slippage')), 'Retry changed the balance or costs.'
            assert request('state?context=simulation')['account'] is None
            assert request('state?context=paper')['account'] is None
            assert request('state?context=paper')['automation']['state'] == 'STOPPED'
            market = request('market?context=demo&symbol=AAPL&interval=1Day')
            assert len(market['bars']) == 200 and market['source'] == 'synthetic-demo'
            proposal = request('proposal?context=demo')
            assert proposal['validation_state'] == 'NO_TRADE'
            assert proposal['reason'] == 'Only the Paper context can produce an analytical proposal.'
            assert proposal['provenance']['bars']['source'] == 'synthetic-demo'
            result = request('backtest', {'context': 'demo', 'symbol': 'AAPL'})
            assert result['source'] == 'synthetic-demo' and len(result['equity']) == 200
            assert result['metrics']['total_transaction_costs'] >= 0
            # Single screen (C): the served UI always carries the safety strip; MT5 signals never enable orders.
            with opener.open(urllib.request.Request(origin + '/', headers={'Origin': origin}), timeout=10) as response:
                page = response.read().decode('utf-8')
            bundle = ''
            for asset in re.findall(r'src="(/assets/[^"]+\.js)"', page):
                with opener.open(urllib.request.Request(origin + asset, headers={'Origin': origin}), timeout=10) as response:
                    bundle += response.read().decode('utf-8')
            for text in ('Invio ordini disabilitato', 'Arresto di emergenza', 'Strategie e backtest', 'Connessioni e diagnostica MT5'):
                assert text in bundle, f'UI bundle without {text!r}'
            signals = request('signals/mt5?symbol=XAUUSD&interval=1Hour')
            assert signals['order_submission'] == 'disabled' and signals['status'] == 'unavailable' and signals['signals'] == []
            denied('connections/mt5/login', {'login': 1, 'server': 'S', 'password': 'smoke-only'}, foreign=True)
            denied('connections/mt5/login', {'login': 0, 'server': 'S', 'password': 'smoke-only'}, status=422)
            request('shutdown', {})
            child.wait(timeout=15)
            assert child.returncode == 0, child.returncode
            print('HTTP SMOKE PASS: session, origin rejection, Demo fill, isolated accounts, synthetic market, NO_TRADE, backtest, '
                  'single-screen UI, MT5 signals without orders, login validation, shutdown.')
            print('No broker connection, credentials or authenticated order; disposable databases only.')
        finally:
            shutdown_child(child)
            if child.returncode != 0:
                diagnostics.seek(0)
                print(startup_failure(diagnostics.read(32768)), file=sys.stderr)


if __name__ == '__main__':
    main()
