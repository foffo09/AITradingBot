"""MT5 lot check for proposals only: never sizes or sends an order.

Risk of one lot = stop distance / tick size * tick value (account currency, as declared by the broker).
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from numbers import Real
from pathlib import Path

LIMITS_FILE = Path(__file__).resolve().parents[2] / 'config' / 'risk_limits.json'


@dataclass(frozen=True)
class RiskLimits:
    per_trade: float = 0.01
    total_open: float = 0.03
    daily_loss: float = 0.03

    def __post_init__(self):
        for value in (self.per_trade, self.total_open, self.daily_loss):
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or not 0 < value <= 0.05:
                raise ValueError('Risk limits must be fractions in (0, 0.05].')
        if self.per_trade > self.total_open:
            raise ValueError('Per-trade risk cannot exceed total open risk.')


def load_limits(path: Path = LIMITS_FILE) -> RiskLimits:
    """Owner-edited file; a missing or invalid file falls back to the prudent defaults, never to looser ones."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        return RiskLimits(**{key: data[key] for key in ('per_trade', 'total_open', 'daily_loss')})
    except (OSError, ValueError, KeyError, TypeError):
        return RiskLimits()


def _finite(value, name, positive=True):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or (value <= 0 if positive else value < 0):
        raise ValueError(f'{name} unavailable or invalid')
    return float(value)


def lot_check(*, equity, currency, stop_distance, spec, open_risk, loss_today, limits=RiskLimits()):
    """Largest lot within the limits, or a refusal that says why. Values come from the broker; none is guessed."""
    def refuse(reason, **extra):
        return {'ok': False, 'lots': None, 'reason': reason, 'currency': currency, **extra}
    try:
        equity = _finite(equity, 'equity')
        stop = _finite(stop_distance, 'stop loss distance')
        tick_size, tick_value = _finite(spec.get('trade_tick_size'), 'tick size'), _finite(spec.get('trade_tick_value'), 'tick value')
        minimum, step = _finite(spec.get('volume_min'), 'minimum lot'), _finite(spec.get('volume_step'), 'lot step')
        maximum = _finite(spec.get('volume_max'), 'maximum lot')
        open_risk = _finite(open_risk, 'open risk', positive=False)
        loss_today = _finite(loss_today, "today's loss", positive=False)
    except ValueError as error:
        return refuse(f'Risk check not possible: {error} (N/D).')
    risk_per_lot = stop / tick_size * tick_value
    if loss_today >= limits.daily_loss * equity:
        return refuse(f"Daily loss limit reached ({loss_today:.2f} {currency} >= {limits.daily_loss:.0%}): no new proposals until tomorrow.")
    budget = min(limits.per_trade * equity, limits.total_open * equity - open_risk)
    if budget <= 0:
        return refuse(f'Total open risk {open_risk:.2f} {currency} already uses the {limits.total_open:.0%} limit.')
    min_risk = minimum * risk_per_lot
    if min_risk > budget:
        return refuse(f'Minimum lot {minimum:g} with this stop risks {min_risk:.2f} {currency} '
                      f'({min_risk / equity:.1%} of {equity:.2f} {currency}), above the allowed {budget:.2f} {currency}: '
                      'refused, the size is not forced.', min_lot_risk=round(min_risk, 2), budget=round(budget, 2))
    lots = min(maximum, math.floor(budget / risk_per_lot / step + 1e-9) * step)
    lots = round(lots, 8)
    return {'ok': True, 'lots': lots, 'risk_amount': round(lots * risk_per_lot, 2), 'risk_pct': lots * risk_per_lot / equity,
            'budget': round(budget, 2), 'currency': currency,
            'reason': f'{lots:g} lots risk {lots * risk_per_lot:.2f} {currency} with the stop at {stop:g}.'}
