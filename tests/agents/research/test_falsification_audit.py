"""Unit + positive-control tests for the R1 falsification-audit harness.

The positive control is NON-VACUOUS: a correctly-deflated CLEAN pipeline is NOT
falsified on pure nulls, but a KNOWN-LEAKY pipeline (look-ahead OOS selection +
no selection deflation) IS falsified with the offending environment named. The
generators are deterministic under a fixed seed, the bid-ask-bounce placebo has
a non-positive net-of-cost mean, dataclasses round-trip, and the record write
appends a HASHLOG line.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from optionsr.agents.research.falsification_audit import (
    ENV_BID_ASK_BOUNCE,
    ENV_WHITE_NOISE,
    FalsificationVerdict,
    _simple_sharpe,
    _winner_clears,
    bid_ask_bounce_returns,
    factor_null_returns,
    garch11_returns,
    regime_switching_returns,
    render_falsification_markdown,
    run_falsification_audit,
    white_noise_returns,
    write_falsification_record,
)
from optionsr.agents.research.types import CampaignResult

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)


def _campaign(cid: str = "CAMP-fixed") -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H1",
        sleeve_id="A",
        correlation_id=cid,
        artifact_uri="s3://optionsrr/art",
        n_study=1,
        net_pnls=[0.01, -0.005, 0.02],
        edges=[0.6, 0.4, 0.7],
        event_times=[_NOW],
        oos_net_stopfill=[0.01],
        oos_event_times=[_NOW],
        binom_p=0.01,
    )


def _leaky_evaluator(
    *,
    candidates_is: list[np.ndarray],
    candidates_oos: list[np.ndarray],
    n_family: int,
) -> bool:
    """KNOWN-LEAKY: select the winner on the OOS series itself (look-ahead) AND
    apply NO selection deflation (n_study = n_trials = 1)."""
    idx = int(np.argmax([_simple_sharpe(s) for s in candidates_oos]))
    return _winner_clears(candidates_is[idx], candidates_oos[idx], n_study=1, n_trials=1)


# --- positive control ---------------------------------------------------------
def test_clean_pipeline_is_not_falsified() -> None:
    verdict = run_falsification_audit(_campaign())
    assert verdict.falsified is False
    assert verdict.offending_environments == ()
    # every environment computed, none falsified, and the clean deflated gate
    # clears at (well) below the family-wise budget.
    assert len(verdict.environments) == 5
    for e in verdict.environments:
        assert e.falsified is False
        assert e.fpr <= e.alpha_fw or e.exceed_p_value >= 0.05


def test_known_leaky_pipeline_is_falsified_with_env_named() -> None:
    verdict = run_falsification_audit(_campaign(), evaluate_fn=_leaky_evaluator)
    assert verdict.falsified is True
    assert len(verdict.offending_environments) >= 1
    # the named offending environments must be a subset of the registry and each
    # must actually carry a falsified per-env verdict.
    offenders = set(verdict.offending_environments)
    assert offenders <= {e.name for e in verdict.environments}
    for e in verdict.environments:
        assert (e.name in offenders) == e.falsified


# --- generator determinism / properties ---------------------------------------
def test_generators_are_deterministic_under_fixed_seed() -> None:
    for gen in (
        white_noise_returns,
        regime_switching_returns,
        factor_null_returns,
        garch11_returns,
    ):
        a = gen(np.random.default_rng(11), 200)
        b = gen(np.random.default_rng(11), 200)
        assert np.array_equal(a, b), gen.__name__
        assert a.shape == (200,)


def test_bid_ask_bounce_net_of_cost_mean_is_non_positive() -> None:
    r = bid_ask_bounce_returns(np.random.default_rng(3), 20_000, cost_frac=0.001)
    assert r.mean() <= 0.0


def test_audit_is_deterministic_modulo_wallclock() -> None:
    v1 = run_falsification_audit(_campaign()).as_dict()
    v2 = run_falsification_audit(_campaign()).as_dict()
    for d in (v1, v2):
        d.pop("elapsed_seconds")
        d.pop("timed_out")
    assert v1 == v2


# --- dataclass round-trip + record write --------------------------------------
def test_as_dict_round_trips_and_reports_falsified_key() -> None:
    verdict = run_falsification_audit(_campaign())
    d = verdict.as_dict()
    assert isinstance(d["falsified"], bool)
    assert d["k_family"] == 5
    assert d["environments"][0]["name"] == ENV_WHITE_NOISE
    # per-env dict carries the family-wise fields the loop / memo render.
    env0 = d["environments"][0]
    assert {"clears", "fpr", "alpha_fw", "exceed_p_value", "falsified"} <= set(env0)


def test_render_markdown_is_non_empty_for_computed_verdict() -> None:
    lines = render_falsification_markdown(run_falsification_audit(_campaign()))
    assert lines
    assert any("Falsification audit" in ln for ln in lines)
    assert any(ENV_BID_ASK_BOUNCE in ln for ln in lines)


def test_render_markdown_empty_for_empty_verdict() -> None:
    empty = FalsificationVerdict(
        environments=(),
        falsified=False,
        offending_environments=(),
        nominal_alpha=0.05,
        k_family=5,
        alpha_fw=0.01,
        n_replications=0,
        n_family=0,
        seed=1,
        elapsed_seconds=0.0,
        timed_out=False,
    )
    assert render_falsification_markdown(empty) == []


def test_write_record_appends_hashlog_line(tmp_path: Path) -> None:
    verdict = run_falsification_audit(_campaign())
    path = write_falsification_record(
        tmp_path, correlation_id="CAMP-fixed", verdict=verdict.as_dict(), now=_NOW
    )
    assert path.exists()
    assert path.name == "FALSIFICATION-CAMP-fixed.md"
    hashlog = tmp_path / "HASHLOG.txt"
    assert hashlog.exists()
    line = hashlog.read_text(encoding="utf-8").strip()
    digest, name = line.split("  ")
    assert len(digest) == 64
    assert name == "FALSIFICATION-CAMP-fixed.md"
