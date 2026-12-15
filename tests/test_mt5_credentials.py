"""Chiusura V1, 4.6: the MT5 Demo password never reaches logs, exceptions or responses; keyring is optional."""
import logging
import sys
from types import SimpleNamespace

import pytest

from src.broker import mt5_credentials, mt5_readonly

SECRET = 'S3cret-Demo-pw!'


def test_without_keyring_the_feature_is_simply_off(monkeypatch):
    monkeypatch.setitem(sys.modules, 'keyring', None)  # import keyring -> ImportError
    assert mt5_credentials.available() is False
    assert mt5_credentials.save(1, 'TenTrade-Server', SECRET) is False
    assert mt5_credentials.load(1, 'TenTrade-Server') is None
    assert mt5_credentials.forget(1, 'TenTrade-Server') is None


def test_a_failing_keyring_never_raises_or_logs_the_password(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)

    def broken(*args):
        raise RuntimeError(f'backend refused {args}')  # a backend error that would echo the password
    monkeypatch.setitem(sys.modules, 'keyring', SimpleNamespace(set_password=broken, get_password=broken, delete_password=broken))
    assert mt5_credentials.save(1, 'S', SECRET) is False
    assert mt5_credentials.load(1, 'S') is None
    mt5_credentials.forget(1, 'S')
    assert SECRET not in caplog.text


def test_terminal_error_text_with_the_password_never_reaches_the_outcome(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    reader = mt5_readonly.MT5ReadOnly()
    monkeypatch.setattr(mt5_readonly, 'sys', SimpleNamespace(platform='win32'))
    monkeypatch.setattr(reader, 'connect', lambda last_clock=None: {'status': 'unavailable', 'phase': 'account', 'reason': 'no account'})

    def login(*args, **kwargs):
        raise RuntimeError(f'IPC failure while sending {kwargs}')
    module = SimpleNamespace(initialize=lambda **kwargs: True, shutdown=lambda: None, account_info=lambda: None, login=login)
    monkeypatch.setattr(mt5_readonly.importlib, 'import_module', lambda name: module)
    outcome = reader.login(123, SECRET, 'TenTrade-Server')
    assert outcome['status'] == 'unavailable' and outcome['reason'] == 'Login failed (RuntimeError).'
    assert SECRET not in repr(outcome) and SECRET not in caplog.text


@pytest.fixture
def no_keyring_app(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.api.local_app import create_local_app
    from src.broker.mt5_process import MT5Process
    monkeypatch.setitem(sys.modules, 'keyring', None)
    calls = []
    monkeypatch.setattr(MT5Process, 'login', lambda self, login, password, server: calls.append(server))
    c = TestClient(create_local_app(data_dir=tmp_path, port=8123), base_url='http://127.0.0.1:8123')
    c.get('/api/v1/session', headers={'Origin': 'http://127.0.0.1:8123'})
    return c, calls


def test_login_works_without_keyring_and_remember_saves_nothing(no_keyring_app, caplog):
    caplog.set_level(logging.DEBUG)
    c, calls = no_keyring_app
    headers = {'Origin': 'http://127.0.0.1:8123', 'X-Local-Request': '1'}
    response = c.post('/api/v1/connections/mt5/login', headers=headers,
                      json={'login': 123, 'server': 'TenTrade-Server', 'password': SECRET, 'remember': True})
    assert response.status_code == 200 and calls == ['TenTrade-Server']
    assert SECRET not in response.text and SECRET not in caplog.text
    again = c.post('/api/v1/connections/mt5/login', headers=headers, json={'login': 123, 'server': 'TenTrade-Server', 'password': ''})
    assert again.status_code == 422 and 'keyring' in again.json()['detail'] and SECRET not in again.text
