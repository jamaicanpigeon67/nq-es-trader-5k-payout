from __future__ import annotations

import pandas as pd
import pytest

from backtest.engine_v2 import BacktestEngineV2
from backtest.metrics_v2 import MetricsV2
from config import Config
from strategy.models.base import ModelRiskProfile, Signal


def _signal(direction: str) -> Signal:
    is_long = direction == 'long'
    entry = 20000.0
    stop = entry - 10.0 if is_long else entry + 10.0
    target = entry + 10.0 if is_long else entry - 10.0
    return Signal(
        idx=0,
        ts=pd.Timestamp('2025-05-09 09:30:00'),
        model='test',
        direction=direction,
        entry=entry,
        stop=stop,
        target=target,
        risk_ticks=40,
        reward_ticks=40,
        rr=1.0,
    )


def _bars(direction: str) -> pd.DataFrame:
    low, high = (19989.0, 20001.0) if direction == 'short' else (19999.0, 20011.0)
    return pd.DataFrame([
        {'datetime': pd.Timestamp('2025-05-09 09:30:00'), 'open': 20000.0,
         'high': 20001.0, 'low': 19999.0, 'close': 20000.0},
        {'datetime': pd.Timestamp('2025-05-09 09:31:00'), 'open': 20000.0,
         'high': high, 'low': low, 'close': 20000.0},
    ])


@pytest.mark.parametrize('direction, expected_entry', [
    ('long', 20000.25),
    ('short', 19999.75),
])
def test_entry_slippage_and_round_trip_commission_are_net_of_r(direction, expected_entry):
    engine = BacktestEngineV2(
        Config(), entry_slippage_ticks=1,
        round_trip_commission_per_contract=5.0,
    )

    trade = engine._sim(_bars(direction), _signal(direction))

    assert trade is not None
    assert trade.entry_price == expected_entry
    assert trade.risk_ticks == 41
    assert trade.commission_usd == 5.0
    assert trade.commission_r == pytest.approx(
        5.0 / (41 * Config().instrument.live_tick_value),
    )
    assert trade.total_r == pytest.approx(9.75 / 10.25 - trade.commission_r)
    metrics = MetricsV2([trade], Config()).df
    assert metrics.loc[0, 'commission_usd_per_contract'] == 5.0
    assert metrics.loc[0, 'commission_r'] == pytest.approx(trade.commission_r)


def test_cost_defaults_preserve_existing_fill_and_result():
    trade = BacktestEngineV2(Config())._sim(_bars('long'), _signal('long'))

    assert trade is not None
    assert trade.entry_price == 20000.0
    assert trade.commission_usd == 0.0
    assert trade.total_r == pytest.approx(1.0)


def test_entry_uses_open_after_signal_bar():
    bars = _bars('long')
    bars.loc[0, ['open', 'high', 'low', 'close']] = [19800.0, 19801.0, 19799.0, 19800.0]

    trade = BacktestEngineV2(Config())._sim(bars, _signal('long'))

    assert trade is not None
    assert trade.entry_price == 20000.0


def test_stop_gap_fills_from_bar_open_plus_adverse_slippage():
    bars = pd.DataFrame([
        {'datetime': pd.Timestamp('2025-05-09 09:30:00'), 'open': 20000.0,
         'high': 20001.0, 'low': 19999.0, 'close': 20000.0},
        {'datetime': pd.Timestamp('2025-05-09 09:31:00'), 'open': 20000.0,
         'high': 20001.0, 'low': 19999.0, 'close': 20000.0},
        {
            'datetime': pd.Timestamp('2025-05-09 09:32:00'),
            'open': 19985.0, 'high': 19988.0,
            'low': 19980.0, 'close': 19983.0,
        },
    ])

    trade = BacktestEngineV2(Config())._sim(bars, _signal('long'))

    assert trade is not None
    assert trade.exit_reason == 'stop'
    assert trade.exit_price == pytest.approx(19984.5)


def test_ambiguous_bar_resolves_to_stop_first():
    signal = _signal('long')
    signal.target = 20005.0
    bars = pd.DataFrame([
        {'datetime': pd.Timestamp('2025-05-09 09:30:00'), 'open': 20000.0,
         'high': 20001.0, 'low': 19999.0, 'close': 20000.0},
        {'datetime': pd.Timestamp('2025-05-09 09:31:00'), 'open': 20004.0,
         'high': 20006.0, 'low': 19989.0, 'close': 20000.0},
    ])

    trade = BacktestEngineV2(Config())._sim(bars, signal)

    assert trade is not None
    assert trade.exit_reason == 'stop_ambiguous'
    assert trade.exit_price == pytest.approx(19989.5)


def test_trailing_update_does_not_change_stop_fill_for_current_bar():
    signal = _signal('long')
    signal.risk_profile = ModelRiskProfile(
        min_risk_ticks=40,
        max_risk_ticks=80,
        min_rr=0.5,
        be_trigger_rr=99,
        partial_rr=0.5,
        partial_pct=0.5,
        trail_pct=0.5,
    )
    bars = pd.DataFrame([
        {'datetime': pd.Timestamp('2025-05-09 09:30:00'), 'open': 20000.0,
         'high': 20001.0, 'low': 19999.0, 'close': 20000.0},
        {'datetime': pd.Timestamp('2025-05-09 09:31:00'), 'open': 20000.0,
         'high': 20006.0, 'low': 19999.0, 'close': 20004.0},
        {'datetime': pd.Timestamp('2025-05-09 09:32:00'), 'open': 20000.0,
         'high': 20020.0, 'low': 19989.0, 'close': 20010.0},
    ])

    trade = BacktestEngineV2(Config())._sim(bars, signal)

    assert trade is not None
    assert trade.exit_reason == 'trail'
    assert trade.exit_price == pytest.approx(19989.5)
