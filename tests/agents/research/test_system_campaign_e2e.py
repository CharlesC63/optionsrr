"""Toy end-to-end system campaign, hermetic (PR-SYS-CORE-042 acceptance 2).

One synthetic system exercises the full seam in CI: a ``spec.yaml`` validated
by ``sleeves/_spec.py`` (the prereg-shape contract), a CAUSAL score function
computed from tiny fixture bars through the ``sleeves/_bars.py`` seam,
registered in ``SYSTEM_SCORES`` (monkeypatched — production registration is a
literal dict entry in the system's own PR), thresholded by the campaign
runner through the ``system:`` dataset path, priced by a stub sim, and the
raw series handed to ``evaluate_gate`` — which disposes (the runner never
computes an advancement verdict, LOCK-027 section 7).
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest
import yaml

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.edge_backlog import SYSTEM_PRIMARY
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.types import Hypothesis
from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves._spec import SystemSpec, load_system_spec
from optionsr.sleeves.registry import SYSTEM_SCORES

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))

_TOY_SPEC_YAML: dict[str, object] = {
    "system_id": "toy_momo",
    "book": "H1",
    "expected_events_per_year": [5, 50],
    "universe": ["SPY"],
    "dataset": "system:toy_momo",
    "trigger_column": "system_score",
    "trigger_op": ">",
    "trigger_threshold": 0.01,
    "structures": ["iron_condor"],
    "exit_policy": "documented deck exits; the sim's own settlement semantics price the campaign",
    "mechanism_required": True,
}

# (date, open, close): intraday return is the toy system_score. Two discovery
# triggers (0.02, 0.03), one OOS trigger (0.04), two non-triggers.
_BARS = [
    ("2023-02-01", 100.0, 102.0),
    ("2023-02-02", 100.0, 100.5),
    ("2023-03-01", 100.0, 103.0),
    ("2023-08-01", 100.0, 104.0),
    ("2023-09-01", 100.0, 99.0),
]


def _fixture_panel_loader(tickers: list[str], *, start: dt.date, end: dt.date) -> pd.DataFrame:
    index = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tickers[0]) for d, _o, _c in _BARS], names=["trade_date", "ticker"]
    )
    return pd.DataFrame(
        {
            "open": [o for _d, o, _c in _BARS],
            "high": [max(o, c) for _d, o, c in _BARS],
            "low": [min(o, c) for _d, o, c in _BARS],
            "close": [c for _d, _o, c in _BARS],
            "volume": [1000.0] * len(_BARS),
            "vwap": [(o + c) / 2 for _d, o, c in _BARS],
            "n_trades": [10.0] * len(_BARS),
        },
        index=index,
    )


def _toy_momo_score(ticker: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    """CAUSAL toy score: same-day intraday return from the bars seam.

    Uses only bars up to and including the trade date (trivially causal) and
    is lake-only by construction (the panel loader is a fixture; production
    score functions inherit cache-only behavior from load_daily_bars).
    """
    bars = load_daily_bars(ticker, start, end, panel_loader=_fixture_panel_loader)
    if len(bars) == 0:
        return bars  # empty frame -> the runner blocks honestly, no fabrication
    score = (bars["close"] - bars["open"]) / bars["open"]
    return pd.DataFrame(
        {
            "trade_date": bars["trade_date"],
            "system_score": score,
            "intraday_return": score,  # named sub-component (meta-label feature)
        }
    )


def _stub_ic_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [25.0, -10.0, 40.0][: len(pnl)]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_toy_system_runs_prereg_to_gate_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. prereg-shape: the spec.yaml validates through the typed loader.
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(yaml.safe_dump(_TOY_SPEC_YAML), encoding="utf-8")
    spec = load_system_spec(spec_path)
    assert isinstance(spec, SystemSpec)
    assert spec.dataset == "system:toy_momo"
    assert spec.primary_structure == "iron_condor"

    # 2. the synthetic system registers its score fn (a literal entry in
    #    production; monkeypatched here so the registry stays empty on main).
    monkeypatch.setitem(SYSTEM_SCORES, spec.system_id, _toy_momo_score)

    # 3. the campaign hypothesis carries the spec's contract as params.
    hypothesis = Hypothesis(
        hypothesis_id="H-E2E",
        sleeve_id=spec.system_id,
        edge_id=f"SYS-{spec.system_id}",
        mechanism="toy deck mechanism: intraday momentum persists into the structure's window",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "title": "toy system e2e",
            "family": SYSTEM_PRIMARY,
            "readiness": "runnable",
            "dataset": spec.dataset,
            "trigger_column": spec.trigger_column,
            "trigger_op": spec.trigger_op,
            "trigger_threshold": spec.trigger_threshold,
            "structure": spec.primary_structure,
            "universe": spec.universe,
        },
    )

    # 4. triggers -> stub sim -> raw series (default system loader: the
    #    registry path itself, not an injected loader).
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_stub_ic_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "artifacts",
    )
    result = runner.run(hypothesis, regime_conditioning=False)

    assert result.status == "ok"
    assert len(result.net_pnls) == 2  # 2023-02-01 (0.02), 2023-03-01 (0.03)
    assert len(result.oos_net_stopfill) == 1  # 2023-08-01 (0.04)
    # edge magnitudes are |score - threshold| in trade_date order.
    assert result.edges == pytest.approx([0.01, 0.02], abs=1e-12)
    assert result.artifact_uri.startswith("file://")

    # 5. gate inputs: the raw series feed the deterministic gate, which
    #    disposes. A 3-event toy is honestly UNDERPOWERED — never advanced,
    #    never fabricated past the gate.
    gate = evaluate_gate(result)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False
