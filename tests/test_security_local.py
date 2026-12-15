"""F: every API route needs the local session, foreign Host/Origin is refused, request rates are bounded,
and neither the session token nor an MT5 password reaches the logs."""
import logging

import pytest
from fastapi.testclient import TestClient

from src.api import rate_limit
from src.api.local_app import create_local_app
from src.broker.mt5_process import MT5Process

BASE = 'http://127.0.0.1:8123'
ORIGIN = {'Origin': BASE, 'X-Local-Request': '1'}
OPEN = {'/api/v1/health', '/api/v1/identity', '/api/v1/session'}


@pytest.fixture
def app(tmp_path):
    return create_local_app(data_dir=tmp_path, port=8123)


def _api_routes(app):
    for route in app.routes:
        path = getattr(route, 'path', '')
        if path.startswith('/api/') and path not in OPEN:
            for method in sorted(getattr(route, 'methods', ()) - {'HEAD'}):
                yield method, path


def test_every_api_route_requires_the_session(app):
    c = TestClient(app, base_url=BASE)
    routes = list(_api_routes(app))
    assert len(routes) > 20 and ('POST', '/api/v1/connections/mt5/login') in routes and ('GET', '/api/v1/signals/mt5') in routes
    for method, path in routes:
        response = c.request(method, path, headers=ORIGIN, json={})
        assert response.status_code == 401, (method, path, response.status_code)


@pytest.mark.parametrize('host', ['localhost:8123', '127.0.0.1:9999', 'evil.example', '0.0.0.0:8123'])
def test_foreign_host_is_refused_even_with_a_session(app, host):
    c = TestClient(app, base_url=BASE)
    assert c.get('/api/v1/session', headers={'Origin': BASE}).status_code == 200
    assert c.get('/api/v1/state?context=demo', headers={'Host': host}).status_code == 403
    assert c.get('/', headers={'Host': host}).status_code == 403


def test_foreign_origin_cannot_post(app):
    c = TestClient(app, base_url=BASE)
    c.get('/api/v1/session', headers={'Origin': BASE})
    response = c.post('/api/v1/automation', json={'context': 'demo', 'command': 'stop', 'request_id': '00000000-0000-4000-8000-000000000000'},
                      headers={'Origin': 'http://evil.example', 'X-Local-Request': '1'})
    assert response.status_code == 403


def test_sliding_window_limiter():
    now = [0.0]
    limiter = rate_limit.RateLimiter(2, 10, clock=lambda: now[0])
    assert limiter.allow() == 0 and limiter.allow() == 0
    assert limiter.allow() == 10
    now[0] = 10.0
    assert limiter.allow() == 0
    assert rate_limit.match(rate_limit.limiters(), '/api/v1/connections/mt5/login').limit == 5
    assert rate_limit.match(rate_limit.limiters(), '/api/v1/market').limit == 600
    assert rate_limit.match(rate_limit.limiters(), '/assets/x.js') is None


def test_mt5_login_guessing_is_rate_limited(app, monkeypatch):
    monkeypatch.setattr(MT5Process, 'login', lambda self, *args: None)
    c = TestClient(app, base_url=BASE)
    c.get('/api/v1/session', headers={'Origin': BASE})
    body = {'login': 1, 'server': 'S', 'password': 'guess'}
    codes = [c.post('/api/v1/connections/mt5/login', json=body, headers=ORIGIN).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429
    blocked = c.post('/api/v1/connections/mt5/login', json=body, headers=ORIGIN)
    assert blocked.status_code == 429 and int(blocked.headers['Retry-After']) >= 1
    assert c.get('/api/v1/state?context=demo').status_code == 200, 'other routes keep working'



def test_cross_site_requests_cannot_use_up_the_rate_limit(app, monkeypatch):
    """Review 14 Dec: an <img> from any web page (right Host, no Origin, no cookie) must not lock the owner out."""
    monkeypatch.setattr(MT5Process, 'login', lambda self, *args: None)
    attacker = TestClient(app, base_url=BASE)
    for _ in range(20):
        assert attacker.get('/api/v1/connections/mt5/login').status_code in {401, 405}
    for _ in range(700):
        attacker.get('/api/v1/health')
    owner = TestClient(app, base_url=BASE)
    owner.get('/api/v1/session', headers={'Origin': BASE})
    body = {'login': 1, 'server': 'S', 'password': 'p'}
    assert owner.post('/api/v1/connections/mt5/login', json=body, headers=ORIGIN).status_code == 200
    assert owner.get('/api/v1/state?context=demo').status_code == 200

def test_no_session_token_or_password_in_logs(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(MT5Process, 'login', lambda self, *args: logging.getLogger('aitradingbot.mt5').warning('login attempt done'))
    app = create_local_app(data_dir=tmp_path, port=8123)
    c = TestClient(app, base_url=BASE)
    c.get('/api/v1/session', headers={'Origin': BASE})
    token = c.cookies.get(next(iter(c.cookies.keys())))
    c.post('/api/v1/connections/mt5/login', json={'login': 7, 'server': 'S', 'password': 'pw-in-log-check'}, headers=ORIGIN)
    c.post('/api/v1/connections/mt5/login', json={'login': 'x', 'password': 'pw-in-log-check'}, headers=ORIGIN)
    logged = caplog.text + ''.join(path.read_text(errors='replace') for path in tmp_path.rglob('*.log'))
    assert token and token not in logged
    assert 'pw-in-log-check' not in logged


def test_rate_limiter_memory_is_bounded():
    """4.8: one fixed table for the process (no per-client keys) and at most `limit` timestamps per limiter."""
    now = [0.0]
    limiter = rate_limit.RateLimiter(5, 300, clock=lambda: now[0])
    for step in range(100_000):
        now[0] = step * 0.001
        limiter.allow()
    assert len(limiter._hits) <= 5
    table = rate_limit.limiters()
    for path in ('/api/v1/a', '/api/v1/b?x=1', '/api/v1/connections/mt5/login', '/x/y'):
        rate_limit.match(table, path)
    assert set(table) == set(rate_limit.LIMITS)
