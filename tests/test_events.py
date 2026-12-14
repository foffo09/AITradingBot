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


def test_shipped_file_is_valid_and_operating():
    assert events.traffic_light(now=NOW)['level'] == 'OPERARE'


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


def test_missing_file_operates_but_a_broken_one_blocks(tmp_path):
    assert events.traffic_light(tmp_path / 'none.json', NOW)['level'] == 'OPERARE'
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
