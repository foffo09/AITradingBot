"""G: event traffic light from config/eventi.json; read by the risk check and the signals, never sends orders."""
from datetime import datetime, timezone
import json

import pytest

from src.risk import events

NOW = datetime(2026, 12, 18, 13, 30, tzinfo=timezone.utc)


def _file(tmp_path, **data):
    path = tmp_path / 'eventi.json'
    path.write_text(json.dumps({'stato': 'OPERARE', 'eventi': [], **data}), encoding='utf-8')
    return path


def test_shipped_file_is_valid():
    assert 'invalid' not in events.traffic_light(now=NOW)['reason']


def test_active_event_raises_the_level_only_while_it_lasts(tmp_path):
    nfp = {'inizio': '2026-12-18T13:00:00Z', 'fine': '2026-12-18T14:00:00Z', 'livello': 'BLOCCO', 'descrizione': 'NFP USA'}
    path = _file(tmp_path, eventi=[nfp, {**nfp, 'livello': 'PRUDENZA', 'inizio': '2026-12-17T00:00:00Z', 'fine': '2026-12-17T01:00:00Z'}])
    light = events.traffic_light(path, NOW)
    assert light['level'] == 'BLOCCO' and 'NFP USA' in light['reason'] and len(light['active']) == 1
    assert events.traffic_light(path, datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc))['level'] == 'OPERARE'


def test_manual_level_is_never_lowered_by_events(tmp_path):
    path = _file(tmp_path, stato='PRUDENZA', motivo='settimana di festività',
                 eventi=[{'inizio': '2026-12-18T13:00:00Z', 'fine': '2026-12-18T14:00:00Z', 'livello': 'OPERARE'}])
    light = events.traffic_light(path, NOW)
    assert light['level'] == 'PRUDENZA' and 'festività' in light['reason']


def test_missing_or_broken_file_blocks(tmp_path):
    missing = events.traffic_light(tmp_path / 'none.json', NOW)
    assert missing['level'] == 'BLOCCO' and 'missing' in missing['reason']
    broken = tmp_path / 'broken.json'
    broken.write_text('{not json', encoding='utf-8')
    assert events.traffic_light(broken, NOW)['level'] == 'BLOCCO'


@pytest.mark.parametrize('data', [{'stato': 'VERDE'}, {'eventi': [{'inizio': '2026-12-18T13:00:00', 'fine': '2026-12-18T14:00:00Z', 'livello': 'BLOCCO'}]},
                                  {'eventi': [{'inizio': '2026-12-18T14:00:00Z', 'fine': '2026-12-18T13:00:00Z', 'livello': 'BLOCCO'}]},
                                  {'eventi': [{'inizio': '2026-12-18T13:00:00Z', 'fine': '2026-12-18T14:00:00Z', 'livello': 'ROSSO'}]},
                                  {'eventi': [{'livello': 'BLOCCO'}]}, {'eventi': 'oggi'}])
def test_invalid_content_blocks_with_the_reason(tmp_path, data):
    light = events.traffic_light(_file(tmp_path, **data), NOW)
    assert light['level'] == 'BLOCCO' and 'invalid' in light['reason']


def test_module_has_no_order_path():
    from pathlib import Path
    source = Path(events.__file__).read_text(encoding='utf-8')
    assert not [name for name in ('order_send', 'order_check', 'position_close', 'submit') if name in source]


def test_unreadable_file_blocks(tmp_path):
    folder = tmp_path / 'eventi.json'
    folder.mkdir()  # a directory with the file's name cannot be read (IsADirectoryError / PermissionError)
    assert events.traffic_light(folder, NOW)['level'] == 'BLOCCO'


def test_windows_sidecar_ships_the_default_files():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).parents[1] / 'scripts' / 'build_backend.py'
    spec = importlib.util.spec_from_file_location('backend_build', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    data = [item for index, item in enumerate(module.build_command(Path('/tmp/out'))) if index and item.endswith('config')]
    assert any('eventi.json' in item for item in data) and any('risk_limits.json' in item for item in data)
