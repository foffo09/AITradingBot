"""Optional storage of the MT5 Demo password in the operating system keyring (Windows Credential Manager).

Nothing is written to files, logs or the frontend. Without the ``keyring`` package the feature is simply off.
"""
from __future__ import annotations

SERVICE = 'AITradingBot MT5 Demo'


def _keyring():
    try:
        import keyring
    except Exception:
        return None
    return keyring


def available():
    return _keyring() is not None


def _user(login, server):
    return f'{server.strip()}|{int(login)}'


def save(login, server, password):
    store = _keyring()
    if store is None:
        return False
    try:
        store.set_password(SERVICE, _user(login, server), password)
        return True
    except Exception:
        return False


def load(login, server):
    store = _keyring()
    if store is None:
        return None
    try:
        return store.get_password(SERVICE, _user(login, server)) or None
    except Exception:
        return None


def forget(login, server):
    store = _keyring()
    if store is None:
        return
    try:
        store.delete_password(SERVICE, _user(login, server))
    except Exception:
        pass
