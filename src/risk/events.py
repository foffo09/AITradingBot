"""Event traffic light from an owner-edited local file: OPERARE / PRUDENZA / BLOCCO. Read-only input to the risk
check and the signals; it never sends, sizes or modifies orders. A missing or unreadable file is treated as BLOCCO."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

EVENTS_FILE = Path(__file__).resolve().parents[2] / 'config' / 'eventi.json'
LEVELS = ('OPERARE', 'PRUDENZA', 'BLOCCO')
PRUDENCE_FACTOR = 0.5  # PRUDENZA halves the per-trade risk


def _when(value):
    moment = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if moment.tzinfo is None:
        raise ValueError('event time without timezone')
    return moment


def traffic_light(path: Path = EVENTS_FILE, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:  # fail safe: a deleted or not-shipped file must not mean "no events"
        return {'level': 'BLOCCO', 'reason': f'Events file {Path(path).name} missing: blocked until it is restored.', 'active': []}
    except (OSError, ValueError):
        return {'level': 'BLOCCO', 'reason': f'Events file {Path(path).name} unreadable or invalid JSON: blocked until fixed.', 'active': []}
    try:
        manual = data.get('stato', 'OPERARE')
        if manual not in LEVELS:
            raise ValueError(f'stato {manual!r}')
        level, reasons, active = manual, [f"Manual level {manual}" + (f": {data['motivo']}" if data.get('motivo') else '')], []
        for event in data.get('eventi', []):
            if event['livello'] not in LEVELS:
                raise ValueError(f"livello {event['livello']!r}")
            start, end = _when(event['inizio']), _when(event['fine'])
            if end <= start:
                raise ValueError('event ends before it starts')
            if start <= now < end:
                active.append({'level': event['livello'], 'description': str(event.get('descrizione', '')),
                               'start': start.isoformat(), 'end': end.isoformat()})
                if LEVELS.index(event['livello']) > LEVELS.index(level):
                    level = event['livello']
        reasons += [f"{item['level']}: {item['description']} until {item['end']}" for item in active]
        return {'level': level, 'reason': '; '.join(reasons) + '.', 'active': active}
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        return {'level': 'BLOCCO', 'reason': f'Events file {Path(path).name} invalid ({error}): blocked until fixed.', 'active': []}
