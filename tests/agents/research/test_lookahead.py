"""Deterministic tests for the LLM parametric-look-ahead control (GAP 6).

Every probe verdict is pinned on a synthetic fixture with a KNOWN planted
property (no real lake, no network, no campaign runner):

  * a pre-cutoff-only edge (strong PRE, collapses POST) MUST flag
    ``memorization_suspected``;
  * a stationary edge (strong PRE and POST) MUST NOT flag;
  * a too-small POST subsample MUST report UNDERPOWERED (never a false all-clear);
  * a missing / null / unconfirmed cutoff with no override MUST fail loud;
  * an isolated-spike grid MUST flag brittleness, a smooth grid MUST NOT.
"""

from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import pytest

from optionsr.agents.research.lookahead import (
    MEMO_MIN_POST_EVENTS,
    MEMO_PRE_STRONG_SHARPE,
    CutoffUnavailableError,
    parametrization_robustness_probe,
    post_cutoff_subsample_probe,
    resolve_knowledge_cutoff,
    run_lookahead_harness,
)

_UTC = dt.UTC


def _times(start: dt.date, n: int) -> list[dt.datetime]:
    """``n`` consecutive-day UTC datetimes from ``start`` (as ISO strings would be)."""
    return [
        dt.datetime(start.year, start.month, start.day, tzinfo=_UTC) + dt.timedelta(days=i)
        for i in range(n)
    ]


#: A low-variance strongly-positive per-event series (per-event Sharpe ~12; after
#: annualization comfortably clears the ship floor MEMO_PRE_STRONG_SHARPE=1.0).
def _strong_positive(n: int) -> list[float]:
    cycle = [0.9, 1.0, 1.1, 1.05, 0.95]
    return [cycle[i % len(cycle)] for i in range(n)]


def _strong_negative(n: int) -> list[float]:
    return [-x for x in _strong_positive(n)]


# --- probe 1: post-cutoff subsample ------------------------------------------


def test_planted_pre_cutoff_only_edge_is_flagged() -> None:
    """Strong PRE Sharpe that collapses to negative POST => memorization_suspected."""
    cutoff = dt.date(2021, 1, 1)
    n = 40
    pre_p, pre_t = _strong_positive(n), _times(dt.date(2019, 6, 3), n)
    post_p, post_t = _strong_negative(n), _times(dt.date(2023, 6, 5), n)
    res = post_cutoff_subsample_probe(pre_p + post_p, pre_t + post_t, cutoff=cutoff, n_study=4)
    assert res.verdict == "MEMORIZATION_SUSPECTED"
    assert res.memorization_suspected is True
    assert res.n_pre == n and res.n_post == n
    assert res.pre.net_sharpe >= MEMO_PRE_STRONG_SHARPE
    assert res.post.net_sharpe < res.pre.net_sharpe


def test_stationary_edge_is_not_flagged() -> None:
    """Strong PRE and equally-strong POST => CLEAN (edge persists past the cutoff)."""
    cutoff = dt.date(2021, 1, 1)
    n = 40
    pre_p, pre_t = _strong_positive(n), _times(dt.date(2019, 6, 3), n)
    post_p, post_t = _strong_positive(n), _times(dt.date(2023, 6, 5), n)
    res = post_cutoff_subsample_probe(pre_p + post_p, pre_t + post_t, cutoff=cutoff, n_study=4)
    assert res.verdict == "CLEAN"
    assert res.memorization_suspected is False
    assert res.post.net_sharpe > 0.0


def test_small_post_subsample_is_underpowered_not_all_clear() -> None:
    """A POST subsample below the power floor reports UNDERPOWERED, not CLEAN."""
    cutoff = dt.date(2021, 1, 1)
    n_pre = 40
    n_post = MEMO_MIN_POST_EVENTS - 1  # deliberately one short
    pre_p, pre_t = _strong_positive(n_pre), _times(dt.date(2019, 6, 3), n_pre)
    post_p, post_t = _strong_negative(n_post), _times(dt.date(2023, 6, 5), n_post)
    res = post_cutoff_subsample_probe(pre_p + post_p, pre_t + post_t, cutoff=cutoff, n_study=4)
    assert res.verdict == "UNDERPOWERED"
    # Never a false all-clear: the flag is None (unknown), not False (clean).
    assert res.memorization_suspected is None
    assert res.n_post == n_post


def test_boundary_event_on_cutoff_is_pre() -> None:
    """An event dated exactly ON the cutoff day counts as PRE (seen up to cutoff)."""
    cutoff = dt.date(2021, 1, 1)
    on = [dt.datetime(2021, 1, 1, tzinfo=_UTC)]
    res = post_cutoff_subsample_probe([1.0], on, cutoff=cutoff, n_study=1)
    assert res.n_pre == 1 and res.n_post == 0


def test_weak_pre_is_never_memorization() -> None:
    """A weak PRE Sharpe cannot be memorization even if POST decays further."""
    cutoff = dt.date(2021, 1, 1)
    n = 40
    # near-zero-mean PRE => not ship-worthy; strongly negative POST.
    pre_p = [0.5 if i % 2 else -0.5 for i in range(n)]
    res = post_cutoff_subsample_probe(
        pre_p + _strong_negative(n),
        _times(dt.date(2019, 6, 3), n) + _times(dt.date(2023, 6, 5), n),
        cutoff=cutoff,
        n_study=4,
    )
    assert res.verdict == "CLEAN"
    assert res.memorization_suspected is False
    assert res.pre.net_sharpe < MEMO_PRE_STRONG_SHARPE


# --- probe 2: parametrization robustness -------------------------------------


def _point(label: str, pnl: float, n: int = 3) -> dict[str, object]:
    return {
        "label": label,
        "net_pnls": [pnl] * n,
        "event_times": _times(dt.date(2022, 1, 3), n),
    }


def test_isolated_spike_grid_is_brittle() -> None:
    """Strong at exactly one setting, every neighbour collapses => BRITTLE."""
    points = [
        _point("thr=1", 1.0),
        _point("thr=2", 5.0),
        _point("thr=3", 1.0),
        _point("thr=4", 0.5),
    ]
    res = parametrization_robustness_probe(points, n_study=4)
    assert res.verdict == "BRITTLE"
    assert res.brittle is True
    assert res.peak_label == "thr=2"
    assert res.n_supporting == 0


def test_smooth_grid_is_robust() -> None:
    """Graceful degradation across the neighbourhood => ROBUST (not brittle)."""
    points = [
        _point("thr=1", 5.0),
        _point("thr=2", 4.0),
        _point("thr=3", 4.5),
        _point("thr=4", 3.0),
    ]
    res = parametrization_robustness_probe(points, n_study=4)
    assert res.verdict == "ROBUST"
    assert res.brittle is False
    assert res.n_supporting is not None and res.n_supporting >= 1


def test_too_few_finite_cells_is_underpowered() -> None:
    """Fewer than BRITTLE_MIN_CELLS finite settings => UNDERPOWERED, not brittle."""
    points = [_point("thr=1", 5.0), {"label": "thr=2", "net_pnls": [], "event_times": []}]
    res = parametrization_robustness_probe(points, n_study=4)
    assert res.verdict == "UNDERPOWERED"
    assert res.brittle is None


def test_all_negative_grid_has_no_positive_edge() -> None:
    """No positive edge at any setting => nothing to be brittle about."""
    points = [_point("thr=1", -1.0), _point("thr=2", -2.0), _point("thr=3", -1.5)]
    res = parametrization_robustness_probe(points, n_study=4)
    assert res.verdict == "NO_POSITIVE_EDGE"
    assert res.brittle is False


# --- cutoff resolution (fail-loud) -------------------------------------------


def _write_cfg(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "cutoffs.yaml"
    p.write_text(body, encoding="utf-8")
    return p


def test_null_cutoff_entry_fails_loud(tmp_path: Path) -> None:
    cfg = _write_cfg(
        tmp_path, "cutoffs:\n  m1:\n    knowledge_cutoff: null\n    confirmed: false\n"
    )
    with pytest.raises(CutoffUnavailableError):
        resolve_knowledge_cutoff("m1", config_path=cfg)


def test_absent_model_fails_loud(tmp_path: Path) -> None:
    cfg = _write_cfg(tmp_path, "cutoffs:\n  m1:\n    knowledge_cutoff: '2024-01-01'\n")
    with pytest.raises(CutoffUnavailableError):
        resolve_knowledge_cutoff("does-not-exist", config_path=cfg)


def test_missing_config_file_fails_loud(tmp_path: Path) -> None:
    with pytest.raises(CutoffUnavailableError):
        resolve_knowledge_cutoff("m1", config_path=tmp_path / "nope.yaml")


def test_cli_override_wins_and_is_confirmed(tmp_path: Path) -> None:
    cfg = _write_cfg(tmp_path, "cutoffs:\n  m1:\n    knowledge_cutoff: null\n")
    res = resolve_knowledge_cutoff("m1", config_path=cfg, cli_override="2025-03-01")
    assert res.cutoff == dt.date(2025, 3, 1)
    assert res.source == "cli-override" and res.confirmed is True


def test_unconfirmed_config_entry_used_but_flagged(tmp_path: Path) -> None:
    cfg = _write_cfg(
        tmp_path, "cutoffs:\n  m1:\n    knowledge_cutoff: '2024-01-01'\n    confirmed: false\n"
    )
    res = resolve_knowledge_cutoff("m1", config_path=cfg)
    assert res.cutoff == dt.date(2024, 1, 1)
    assert res.confirmed is False and "UNCONFIRMED" in res.source


def test_shipped_config_pins_fable5_null_and_opus_present() -> None:
    """Guard against drift in the shipped config: fable-5 unsourced, opus present."""
    cfg = Path(__file__).resolve().parents[3] / "config" / "model_knowledge_cutoffs.yaml"
    with pytest.raises(CutoffUnavailableError):
        resolve_knowledge_cutoff("claude-fable-5", config_path=cfg)
    res = resolve_knowledge_cutoff("claude-opus-4-8", config_path=cfg)
    assert res.cutoff == dt.date(2026, 1, 31)
    assert res.confirmed is False  # 《confirm》 pending


# --- combined harness round-trip ---------------------------------------------


def _synthetic_artifact() -> dict[str, object]:
    n = 40
    disc_t = [t.isoformat() for t in _times(dt.date(2019, 6, 3), n)]
    oos_t = [t.isoformat() for t in _times(dt.date(2023, 6, 5), n)]

    def cell(threshold: float, disc_pnl: list[float], oos_pnl: list[float]) -> dict[str, object]:
        return {
            "threshold": threshold,
            "per_trial": {
                "discovery": {"net_pnls": disc_pnl, "event_times": disc_t, "exit_times": []},
                "oos": {"net_pnls": oos_pnl, "event_times": oos_t, "exit_times": []},
            },
        }

    # Gate cell (95.0): strong PRE (discovery) + collapsing POST (oos) => flag.
    return {
        "correlation_id": "CAMP-SYN",
        "edge_id": "GEN-syn",
        "grid": {
            "n_study": 4,
            "gate_threshold": 95.0,
            "selected_threshold": 95.0,
            "thresholds": [70.0, 90.0, 95.0],
            "cells": [
                cell(70.0, _strong_positive(n), _strong_positive(n)),
                cell(90.0, _strong_positive(n), _strong_positive(n)),
                cell(95.0, _strong_positive(n), _strong_negative(n)),
            ],
        },
    }


def test_harness_round_trip_and_json_safe() -> None:
    art = _synthetic_artifact()
    rep = run_lookahead_harness(art, model_id="m1", cli_cutoff="2021-01-01")
    # Gate cell 95.0 pools strong-PRE + collapsing-POST => memorization flagged.
    assert rep.post_cutoff.verdict == "MEMORIZATION_SUSPECTED"
    assert rep.cell_threshold == 95.0
    assert rep.cutoff_confirmed is True
    # to_dict must be JSON-serialisable with no NaN/inf leaking through.
    text = json.dumps(rep.to_dict())
    assert "NaN" not in text and "Infinity" not in text
    assert isinstance(rep.to_markdown(), str) and rep.to_markdown().strip()


def test_harness_fails_loud_without_cutoff(tmp_path: Path) -> None:
    cfg = _write_cfg(tmp_path, "cutoffs:\n  m1:\n    knowledge_cutoff: null\n")
    with pytest.raises(CutoffUnavailableError):
        run_lookahead_harness(_synthetic_artifact(), model_id="m1", config_path=cfg)


def test_metrics_finite_where_expected() -> None:
    """Sanity: the reused delta1 bundle returns finite Sharpe on a powered leg."""
    res = post_cutoff_subsample_probe(
        _strong_positive(40) + _strong_positive(40),
        _times(dt.date(2019, 6, 3), 40) + _times(dt.date(2023, 6, 5), 40),
        cutoff=dt.date(2021, 1, 1),
        n_study=4,
    )
    assert math.isfinite(res.pre.net_sharpe)
    assert math.isfinite(res.post.net_sharpe)
