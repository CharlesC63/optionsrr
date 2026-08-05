"""WFV satellite (audit G1) — fold splitter, replay, and report-only publication.

The fold-splitter tests were written FIRST (failing) with HAND-COMPUTED
boundaries: the split is a deterministic, contiguous, chronological partition
of a closed date window into ``n_folds`` pieces, earlier folds absorbing the
remainder days, so every boundary below was computed by hand from a calendar,
not by running the code.

D6.1 posture pinned here: ``n_folds`` is a REQUIRED caller argument with NO
default — the fold count is operator input; the window itself comes from
existing facts (the campaign artifact's committed windows, or the coverage
registry's binding-dataset intersection).
"""

from __future__ import annotations

import datetime as dt
import inspect
import itertools
import json
from pathlib import Path

import pytest

from optionsr.agents.research import loop
from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.types import Hypothesis
from optionsr.agents.research.wfv_satellite import (
    derive_fold_windows,
    fold_source_window_from_coverage,
    run_wfv_satellite,
)

# --- fold splitter: hand-computed boundaries ----------------------------------

_Y2023 = (dt.date(2023, 1, 1), dt.date(2023, 12, 31))  # 365 days inclusive


def test_four_folds_over_2023_hand_computed() -> None:
    # 365 days / 4 folds -> sizes [92, 91, 91, 91] (earlier folds absorb the
    # remainder). Hand-computed: Jan1+91d = Apr 2; Apr3+90d = Jul 2;
    # Jul3+90d = Oct 1; Oct2+90d = Dec 31.
    folds = derive_fold_windows(_Y2023, n_folds=4)
    assert [(f.start, f.end) for f in folds] == [
        (dt.date(2023, 1, 1), dt.date(2023, 4, 2)),
        (dt.date(2023, 4, 3), dt.date(2023, 7, 2)),
        (dt.date(2023, 7, 3), dt.date(2023, 10, 1)),
        (dt.date(2023, 10, 2), dt.date(2023, 12, 31)),
    ]
    assert [f.index for f in folds] == [0, 1, 2, 3]
    assert [f.days for f in folds] == [92, 91, 91, 91]


def test_folds_are_contiguous_chronological_and_exactly_cover_the_window() -> None:
    folds = derive_fold_windows(_Y2023, n_folds=7)
    assert folds[0].start == _Y2023[0]
    assert folds[-1].end == _Y2023[1]
    for prev, nxt in itertools.pairwise(folds):
        assert nxt.start == prev.end + dt.timedelta(days=1)  # no gap, no overlap
    assert sum(f.days for f in folds) == 365


def test_single_fold_is_the_whole_window() -> None:
    folds = derive_fold_windows(_Y2023, n_folds=1)
    assert len(folds) == 1
    assert (folds[0].start, folds[0].end) == _Y2023


def test_one_day_folds_at_the_maximum_fold_count() -> None:
    window = (dt.date(2024, 3, 1), dt.date(2024, 3, 5))  # 5 days
    folds = derive_fold_windows(window, n_folds=5)
    assert [f.days for f in folds] == [1, 1, 1, 1, 1]
    assert folds[2].start == folds[2].end == dt.date(2024, 3, 3)


def test_n_folds_is_required_operator_input_with_no_default() -> None:
    # D6.1: the fold count is never invented by code — it is a required,
    # keyword-only argument with NO default.
    param = inspect.signature(derive_fold_windows).parameters["n_folds"]
    assert param.default is inspect.Parameter.empty
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    with pytest.raises(TypeError):
        derive_fold_windows(_Y2023)  # type: ignore[call-arg]


def test_invalid_fold_counts_fail_loud() -> None:
    with pytest.raises(ValueError, match="n_folds"):
        derive_fold_windows(_Y2023, n_folds=0)
    with pytest.raises(ValueError, match="n_folds"):
        derive_fold_windows(_Y2023, n_folds=-2)
    # more folds than days -> a fold would be empty -> fail loud.
    with pytest.raises(ValueError, match="folds"):
        derive_fold_windows((dt.date(2024, 3, 1), dt.date(2024, 3, 5)), n_folds=6)


def test_inverted_window_fails_loud() -> None:
    with pytest.raises(ValueError, match="window"):
        derive_fold_windows((dt.date(2023, 12, 31), dt.date(2023, 1, 1)), n_folds=2)


# --- fold-source window from a synthetic coverage registry --------------------

_SYNTHETIC_REGISTRY = """\
schema_version: "1.0"
datasets:
  iv_surface:
    coverage_start: "2024-01-01"
    coverage_end: "2024-01-31"
  strikes:
    coverage_start: "2024-01-05"
    coverage_end: "2024-02-10"
  bars:
    coverage_start: "2023-12-01"
    coverage_end: "2024-01-20"
"""


def test_coverage_registry_intersection_window_hand_computed(tmp_path: Path) -> None:
    reg = tmp_path / "data_coverage.yaml"
    reg.write_text(_SYNTHETIC_REGISTRY, encoding="utf-8")
    # Intersection of the three binding stamps, by hand:
    # start = max(2024-01-01, 2024-01-05, 2023-12-01) = 2024-01-05
    # end   = min(2024-01-31, 2024-02-10, 2024-01-20) = 2024-01-20  (16 days)
    window = fold_source_window_from_coverage(reg)
    assert window == (dt.date(2024, 1, 5), dt.date(2024, 1, 20))

    # 16 days / 3 folds -> sizes [6, 5, 5], boundaries by hand:
    folds = derive_fold_windows(window, n_folds=3)
    assert [(f.start, f.end) for f in folds] == [
        (dt.date(2024, 1, 5), dt.date(2024, 1, 10)),
        (dt.date(2024, 1, 11), dt.date(2024, 1, 15)),
        (dt.date(2024, 1, 16), dt.date(2024, 1, 20)),
    ]


def test_missing_binding_dataset_fails_loud(tmp_path: Path) -> None:
    reg = tmp_path / "data_coverage.yaml"
    reg.write_text(
        'schema_version: "1.0"\ndatasets:\n  iv_surface:\n'
        '    coverage_start: "2024-01-01"\n    coverage_end: "2024-01-31"\n',
        encoding="utf-8",
    )
    from optionsr.agents.research.windows import WindowDerivationError

    with pytest.raises(WindowDerivationError):
        fold_source_window_from_coverage(reg)


# --- replay + publication (hermetic, same engine as the pooled campaign) ------

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_EDGE = "EDGE-02-ivpctile-extreme-short"


def _hyp() -> Hypothesis:
    from datetime import UTC, datetime

    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=_EDGE,
        edge_id=_EDGE,
        mechanism="a real mechanism statement for the test",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
    )


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date):
    import pandas as pd

    col = "iv_pctile_1y"
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", col])
    rows = [
        ("2023-02-01", 96.0),
        ("2023-03-01", 97.0),
        ("2023-04-01", 98.0),
        ("2023-08-01", 99.0),
        ("2023-09-01", 96.5),
    ]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], col: [r[1] for r in rows]})


def _fake_ic_sim(triggers, **_kw):
    import pandas as pd

    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) if i % 2 == 0 else -5.0 for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _runner(tmp_path: Path) -> EdgeCampaignRunner:
    return EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_ic_sim,
        dv_sim=_fake_ic_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
    )


def test_satellite_replays_folds_and_publishes_beside_the_pooled_artifact(
    tmp_path: Path,
) -> None:
    runner = _runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    artifact_path = Path(result.artifact_uri.removeprefix("file://"))
    artifact_bytes_before = artifact_path.read_bytes()
    verdict_before = evaluate_gate(result).verdict

    summary, json_path, md_path = run_wfv_satellite(
        runner,
        _hyp(),
        campaign_artifact_path=artifact_path,
        window_leg="discovery",
        n_folds=2,
        n_study=result.n_study,
    )

    # Discovery window 2023-01-01..2023-06-30 = 181 days -> folds of 91/90:
    # fold0 2023-01-01..2023-04-01 carries all three signal dates
    # (02-01, 03-01, 04-01); fold1 2023-04-02..2023-06-30 is empty.
    assert summary.n_folds == 2
    assert [r.n_events for r in summary.rows] == [3, 0]
    assert summary.rows[0].start == dt.date(2023, 1, 1)
    assert summary.rows[0].end == dt.date(2023, 4, 1)
    assert summary.rows[1].end == dt.date(2023, 6, 30)

    # The fold replay re-priced the SAME events the pooled leg committed:
    # fold totals reconcile to the pooled per-trial series ([10, -5, 30]).
    assert summary.pooled_n_events == 3
    assert summary.rows[0].total_net_pnl == pytest.approx(35.0)
    assert sum(r.total_net_pnl for r in summary.rows) == pytest.approx(sum(result.net_pnls))
    assert summary.pooled_mean_net_pnl == pytest.approx(35.0 / 3)

    # Sign consistency vs the pooled sign over NON-EMPTY folds only.
    assert summary.pooled_sign == 1
    assert summary.n_positive_folds == 1
    assert summary.n_empty_folds == 1
    assert summary.sign_consistency == pytest.approx(1.0)

    # Published BESIDE the pooled artifact, report-only.
    assert json_path.parent == artifact_path.parent
    assert json_path.name == f"WFV-{result.correlation_id}.json"
    published = json.loads(json_path.read_text(encoding="utf-8"))
    assert published["report_only"] is True
    assert published["n_folds"] == 2
    md = md_path.read_text(encoding="utf-8")
    assert "Walk-forward fold replay (report-only)" in md
    assert "| pooled |" in md  # the fold table sits beside the pooled row

    # INERT vs the pooled record: the campaign artifact is byte-identical and
    # the gate verdict recomputed AFTER the satellite ran equals the verdict
    # captured BEFORE it was invoked (a satellite that mutated any gate input
    # would flip this).
    assert artifact_path.read_bytes() == artifact_bytes_before
    assert evaluate_gate(result).verdict == verdict_before


def test_satellite_inputs_are_required_operator_inputs_with_no_defaults() -> None:
    params = inspect.signature(run_wfv_satellite).parameters
    for name in ("campaign_artifact_path", "window_leg", "n_folds", "n_study"):
        assert params[name].default is inspect.Parameter.empty, name
        assert params[name].kind is inspect.Parameter.KEYWORD_ONLY, name


def test_satellite_rejects_unknown_window_leg(tmp_path: Path) -> None:
    runner = _runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    artifact_path = Path(result.artifact_uri.removeprefix("file://"))
    with pytest.raises(ValueError, match="window_leg"):
        run_wfv_satellite(
            runner,
            _hyp(),
            campaign_artifact_path=artifact_path,
            window_leg="full",
            n_folds=2,
            n_study=result.n_study,
        )


def test_loop_does_not_import_the_satellite() -> None:
    # Inert unless invoked: the loop's flow is untouched — no import seam.
    source = Path(loop.__file__).read_text(encoding="utf-8")
    assert "wfv_satellite" not in source
