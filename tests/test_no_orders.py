"""Contratto chiusura V1, 4.2: no code can send, modify or close an MT5 order.

Every Python, PowerShell and TypeScript file of the repository is scanned for MetaTrader 5 trading calls. The
allowlist is explicit and empty: adding a single call anywhere makes this test fail.
"""
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {'.git', '.venv', 'node_modules', 'dist', 'build', 'target', '__pycache__', 'tests', '.claude'}
# MetaTrader5 package: every call that sends, checks, modifies or closes orders and positions.
MT5_TRADING = re.compile(r'\b(order_send|order_check|order_modify|order_close|order_delete|positions?_close'
                         r'|position_modify|TRADE_ACTION_\w+)\b')
ALLOWED: set[tuple[str, str]] = set()  # (file, call) pairs allowed to trade on MT5: none in V1


def _sources():
    for path in ROOT.rglob('*'):
        if path.suffix in {'.py', '.ps1', '.psm1', '.ts', '.tsx', '.rs', '.mjs'} and path.is_file() \
                and not SKIP_DIRS.intersection(path.relative_to(ROOT).parts):
            yield path


def test_no_mt5_trading_call_anywhere():
    found = {(path.relative_to(ROOT).as_posix(), match.group(1))
             for path in _sources() for match in MT5_TRADING.finditer(path.read_text(encoding='utf-8', errors='replace'))}
    assert found - ALLOWED == set(), f'MT5 trading calls are forbidden in V1: {sorted(found - ALLOWED)}'
    assert ALLOWED == set()


def test_the_scan_reaches_the_mt5_modules():
    scanned = {path.relative_to(ROOT).as_posix() for path in _sources()}
    assert {'src/broker/mt5_readonly.py', 'src/broker/mt5_process.py', 'src/api/local_app.py'} <= scanned


@pytest.mark.parametrize('line', ['mt5.order_send(request)', 'module.positions_close(1)', "{'action': mt5.TRADE_ACTION_DEAL}"])
def test_the_pattern_catches_trading_calls(line):
    assert MT5_TRADING.search(line)


def test_local_service_never_calls_a_broker_order_method():
    """The service reads Alpaca only with paper_trading_enabled=False and never reaches the legacy order paths."""
    source = (ROOT / 'src/api/local_app.py').read_text(encoding='utf-8')
    assert not re.search(r'\b(submit_order|create_order|place_order|cancel_order|close_position)\b', source)
    assert 'paper_trading_enabled=False' in source and 'paper_automation' not in source and 'execution.providers' not in source
