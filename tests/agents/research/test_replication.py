"""Independent-replication validator (institutional GAPs 4/7, Phase E #4).

Hermetic coverage of ``optionsr.agents.research.replication``:

* a faithful re-run of a completed grid campaign REPRODUCES (metrics + BH
  selection reproduce; provenance MATCH -> verdict REPRODUCED);
* a tampered artifact is caught two ways -- a perturbed recorded metric fails
  the fresh-re-run comparison, and a flipped ``bh_fdr_pass`` fails the
  no-lake BH-selection recompute (both -> NOT_REPRODUCED);
* the per-trial nonstandard-error cross-check PASSES when the persisted Sharpe
  matches its net-PnL array and FAILS when the array is perturbed but the stored
  Sharpe left stale, and recomputes DSR on a >= 30-event leg;
* provenance MATCH / MISMATCH / UNKNOWN route the overall verdict honestly (an
  absent pin -> CANNOT_VERIFY, never a false PASS).

The campaign is produced by the REAL :class:`EdgeCampaignRunner` with injected
deterministic loaders/sims (no lake, real scipy binomial) so the "recorded"
artifact and the re-run share one deterministic pipeline -- exactly the
promotion-path faithfulness the validator asserts.
"""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.replication import (
    PreregParse,
    check_provenance,
    crosscheck_per_trial,
    hypothesis_from_artifact,
    load_artifact,
    parse_prereg,
    recompute_selection,
    replicate,
)
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_GRID = (10.0, 20.0, 30.0, 40.0, 50.0)


# --- deterministic hermetic campaign ------------------------------------------
def _grid_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    """Discovery counts above _GRID thresholds: 8/7/6/5/4; OOS: 9/7/6/5/4."""
    disc_dates = [dt.date(2023, 1, 9) + dt.timedelta(days=7 * i) for i in range(8)]
    disc_vals = [15.0, 25.0, 35.0, 45.0, 55.0, 56.0, 57.0, 58.0]
    oos_dates = [dt.date(2023, 7, 3) + dt.timedelta(days=7 * i) for i in range(9)]
    oos_vals = [15.0, 16.0, 25.0, 35.0, 45.0, 55.0, 56.0, 57.0, 58.0]
    return pd.DataFrame({"trade_date": disc_dates + oos_dates, "grid_signal": disc_vals + oos_vals})


def _fake_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) if i % 2 == 0 else -5.0 for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _make_runner(
    disc: tuple[dt.date, dt.date], oos: tuple[dt.date, dt.date], art_dir: Path
) -> EdgeCampaignRunner:
    """Deterministic runner: injected loader + sim, REAL scipy binomial.

    Reused as both the recorded-artifact producer and the re-run factory, so the
    fresh re-run shares one pipeline with the campaign it validates.
    """
    return EdgeCampaignRunner(
        discovery_window=disc,
        oos_window=oos,
        iv_loader=_grid_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        artifact_dir=art_dir,
        coverage_registry_path=art_dir / "absent_registry.yaml",
    )


def _grid_hyp(cid: str) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-REPL-TEST",
        sleeve_id="SIM-repl",
        edge_id="EDGE-REPL-TEST",
        mechanism="hermetic replication fixture",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "correlation_id": cid,
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "grid_signal",
            "trigger_op": ">",
            "trigger_threshold": None,
            "trigger_threshold_grid": list(_GRID),
            "structure": "iron_condor",
            "universe": ("SPY",),
        },
    )


def _record_campaign(tmp_path: Path, cid: str = "CAMP-REPLTEST0001") -> dict:
    """Run the deterministic campaign once; return the recorded artifact dict."""
    runner = _make_runner(_DISC, _OOS, tmp_path / "recorded")
    result = runner.run(_grid_hyp(cid), regime_conditioning=False)
    return load_artifact(result.artifact_uri.removeprefix("file://"))


def _with_matching_provenance(artifact: dict, repo_root: Path) -> dict:
    """Attach a provenance block whose costs.yaml sha matches ``repo_root``."""
    costs = repo_root / "config" / "costs.yaml"
    costs.parent.mkdir(parents=True, exist_ok=True)
    if not costs.exists():
        costs.write_text("commission_per_contract: 0.65\n", encoding="utf-8")
    sha = hashlib.sha256(costs.read_bytes()).hexdigest()
    art = copy.deepcopy(artifact)
    art["provenance"] = {"costs_yaml_sha256": sha, "head_commit": None}
    return art


# --- faithful re-run REPRODUCES ------------------------------------------------
def test_faithful_rerun_reproduces(tmp_path: Path) -> None:
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)

    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )

    assert report.rerun_performed is True
    assert report.rerun_status == "ok"
    assert all(c.within_tol for c in report.metric_comparisons), [
        (c.name, c.recorded, c.fresh) for c in report.metric_comparisons if not c.within_tol
    ]
    assert report.selection_recompute.status == "PASS"
    assert report.per_trial_crosscheck.status == "PASS"
    assert report.provenance.status == "MATCH"
    assert report.verdict == "REPRODUCED"


# --- tampered artifact is caught ----------------------------------------------
def test_tampered_metric_fails_rerun_comparison(tmp_path: Path) -> None:
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    # Perturb a recorded per-cell event count: the faithful re-run disagrees.
    art["grid"]["cells"][0]["n_events_discovery"] += 3

    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )

    assert report.rerun_performed is True
    assert any(not c.within_tol for c in report.metric_comparisons)
    assert report.verdict == "NOT_REPRODUCED"


def test_tampered_bh_mask_fails_selection_recompute(tmp_path: Path) -> None:
    recorded = _record_campaign(tmp_path)
    # Flip a recorded BH-pass flag: the no-lake recompute from the recorded
    # discovery p-values disagrees -- caught WITHOUT any re-run.
    flipped = copy.deepcopy(recorded)
    flipped["grid"]["cells"][0]["bh_fdr_pass"] = not bool(
        flipped["grid"]["cells"][0]["bh_fdr_pass"]
    )

    selection = recompute_selection(flipped)
    assert selection.status == "FAIL"

    report = replicate(
        artifact=flipped,
        prereg=None,
        repo_root=tmp_path / "repo",
        do_rerun=False,
    )
    assert report.verdict == "NOT_REPRODUCED"


def test_clean_selection_recompute_passes(tmp_path: Path) -> None:
    recorded = _record_campaign(tmp_path)
    selection = recompute_selection(recorded)
    assert selection.status == "PASS"
    # The recomputed mask equals the recorded one, and the gate cell reproduces.
    assert selection.recomputed_bh_pass == selection.recorded_bh_pass
    assert selection.recomputed_gate_threshold == selection.recorded_gate_threshold


# --- per-trial nonstandard-error cross-check ----------------------------------
def _per_trial_artifact(net_disc: list[float], net_oos: list[float]) -> dict:
    """A minimal single-threshold artifact carrying a consistent per_trial block."""
    from optionsr.agents.research.campaign_runner import _per_event_sharpe

    return {
        "correlation_id": "CAMP-PT0001",
        "edge_id": "EDGE-PT",
        "hypothesis_id": "H-PT",
        "sleeve_id": "SIM-pt",
        "structure": "iron_condor",
        "trigger": "cores.x > 1.0",
        "discovery_window": ["2023-01-01", "2023-06-30"],
        "oos_window": ["2023-07-01", "2023-12-31"],
        "n_events_discovery": len(net_disc),
        "n_events_oos": len(net_oos),
        "per_trial": {
            "discovery": {
                "net_pnls": net_disc,
                "event_times": ["2023-02-01T00:00:00+00:00"] * len(net_disc),
                "exit_times": [None] * len(net_disc),
                "sharpe_per_event": _per_event_sharpe(net_disc),
            },
            "oos": {
                "net_pnls": net_oos,
                "event_times": ["2023-08-01T00:00:00+00:00"] * len(net_oos),
                "exit_times": [None] * len(net_oos),
                "sharpe_per_event": _per_event_sharpe(net_oos),
            },
        },
    }


def test_per_trial_crosscheck_passes_when_consistent() -> None:
    art = _per_trial_artifact([-5.0, 10.0, 30.0, -5.0], [30.0, -5.0, 10.0, -5.0])
    check = crosscheck_per_trial(art, n_study=1)
    assert check.status == "PASS"
    assert check.legs["discovery"]["sharpe_agrees"] is True
    assert check.legs["oos"]["sharpe_agrees"] is True


def test_per_trial_crosscheck_fails_when_net_pnls_perturbed() -> None:
    art = _per_trial_artifact([-5.0, 10.0, 30.0, -5.0], [30.0, -5.0, 10.0, -5.0])
    # Perturb one net-PnL but leave the persisted sharpe_per_event stale.
    art["per_trial"]["discovery"]["net_pnls"][0] = 999.0
    check = crosscheck_per_trial(art, n_study=1)
    assert check.status == "FAIL"
    assert check.legs["discovery"]["sharpe_agrees"] is False


def test_per_trial_crosscheck_recomputes_dsr_on_long_leg() -> None:
    # A >= 30-event leg triggers the DSR recomputation (the second gate stat).
    net = [1.5 if i % 3 else -1.0 for i in range(36)]
    art = _per_trial_artifact(net, net)
    check = crosscheck_per_trial(art, n_study=5)
    assert check.status == "PASS"
    assert check.legs["discovery"]["dsr"] is not None
    assert 0.0 <= float(check.legs["discovery"]["dsr"]) <= 1.0


def test_per_trial_crosscheck_skipped_when_absent() -> None:
    art = {"correlation_id": "CAMP-X", "grid": {"cells": [{"threshold": 10.0}]}}
    check = crosscheck_per_trial(art)
    assert check.status == "SKIPPED"


# --- provenance routing --------------------------------------------------------
def test_provenance_match(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance({"correlation_id": "CAMP-P"}, repo_root)
    check = check_provenance(art, repo_root)
    assert check.status == "MATCH"


def test_provenance_mismatch(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    (repo_root / "config" / "costs.yaml").write_text("a: 1\n", encoding="utf-8")
    art = {"provenance": {"costs_yaml_sha256": "deadbeef" * 8, "head_commit": None}}
    check = check_provenance(art, repo_root)
    assert check.status == "MISMATCH"


def test_provenance_unknown_when_no_pins(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    (repo_root / "config" / "costs.yaml").write_text("a: 1\n", encoding="utf-8")
    check = check_provenance({"correlation_id": "CAMP-Q"}, repo_root)
    assert check.status == "UNKNOWN"


def test_provenance_mismatch_routes_cannot_verify_not_reproduced(tmp_path: Path) -> None:
    # A provenance MISMATCH with clean structural checks is CANNOT_VERIFY (honest
    # "code moved, cannot assert bit-repro"), never a false REPRODUCED.
    recorded = _record_campaign(tmp_path)
    art = copy.deepcopy(recorded)
    art["provenance"] = {"costs_yaml_sha256": "deadbeef" * 8, "head_commit": None}
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    (repo_root / "config" / "costs.yaml").write_text("real: costs\n", encoding="utf-8")

    report = replicate(artifact=art, prereg=None, repo_root=repo_root, do_rerun=False)
    assert report.provenance.status == "MISMATCH"
    assert report.selection_recompute.status == "PASS"
    assert report.verdict == "CANNOT_VERIFY"


# --- provenance: prereg-sourced pin fallback (real-corpus shape) ---------------
def _prereg_with_pins(head: str | None, costs_sha: str | None) -> PreregParse:
    """A parsed prereg carrying (only) P-3 provenance pins."""
    return PreregParse(
        correlation_id="CAMP-PIN",
        hypothesis_id="H-PIN",
        sleeve_id="SIM-pin",
        edge_id="EDGE-PIN",
        mechanism="pin fixture",
        params={},
        head_commit=head,
        costs_yaml_sha256=costs_sha,
    )


def test_provenance_falls_back_to_prereg_pins_mismatch(tmp_path: Path) -> None:
    # The real-corpus shape: the artifact carries NO provenance block, the pins
    # live in the prereg. A prereg costs.yaml sha that differs from the current
    # tree fires MISMATCH -- the 'code/data moved' control that was inert before.
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    (repo_root / "config" / "costs.yaml").write_text("real: costs\n", encoding="utf-8")
    prereg = _prereg_with_pins(head=None, costs_sha="deadbeef" * 8)
    check = check_provenance({"correlation_id": "CAMP-PIN"}, repo_root, prereg=prereg)
    assert check.status == "MISMATCH"
    assert "from prereg" in check.detail
    assert check.recorded_costs_sha256 == "deadbeef" * 8


def test_provenance_falls_back_to_prereg_pins_match(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    costs = repo_root / "config" / "costs.yaml"
    costs.write_text("real: costs\n", encoding="utf-8")
    costs_sha = hashlib.sha256(costs.read_bytes()).hexdigest()
    prereg = _prereg_with_pins(head=None, costs_sha=costs_sha)
    check = check_provenance({"correlation_id": "CAMP-PIN"}, repo_root, prereg=prereg)
    assert check.status == "MATCH"
    assert "from prereg" in check.detail


def test_provenance_unknown_when_neither_artifact_nor_prereg_pins(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    (repo_root / "config" / "costs.yaml").write_text("a: 1\n", encoding="utf-8")
    prereg = _prereg_with_pins(head=None, costs_sha=None)
    check = check_provenance({"correlation_id": "CAMP-Q"}, repo_root, prereg=prereg)
    assert check.status == "UNKNOWN"


def test_provenance_artifact_pins_take_precedence_over_prereg(tmp_path: Path) -> None:
    # When the artifact DOES carry its own block, a conflicting prereg pin must
    # not override it (artifact is the primary source).
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    costs = repo_root / "config" / "costs.yaml"
    costs.write_text("real: costs\n", encoding="utf-8")
    costs_sha = hashlib.sha256(costs.read_bytes()).hexdigest()
    art = {"provenance": {"costs_yaml_sha256": costs_sha, "head_commit": None}}
    prereg = _prereg_with_pins(head=None, costs_sha="deadbeef" * 8)
    check = check_provenance(art, repo_root, prereg=prereg)
    assert check.status == "MATCH"
    assert "from artifact" in check.detail


def test_replicate_routes_prereg_pins_into_provenance(tmp_path: Path) -> None:
    # End-to-end wiring: a real-shaped artifact (no provenance block) + a prereg
    # carrying the pins. replicate() must route the prereg pins into the
    # provenance check so the 'code moved' control actually fires (MISMATCH ->
    # CANNOT_VERIFY, never a false PASS) instead of a silent UNKNOWN.
    recorded = _record_campaign(tmp_path)  # runner writes NO provenance block
    assert "provenance" not in recorded
    repo_root = tmp_path / "repo"
    (repo_root / "config").mkdir(parents=True)
    (repo_root / "config" / "costs.yaml").write_text("real: costs\n", encoding="utf-8")
    prereg = _prereg_with_pins(head=None, costs_sha="deadbeef" * 8)

    report = replicate(artifact=recorded, prereg=prereg, repo_root=repo_root, do_rerun=False)
    assert report.provenance.status == "MISMATCH"
    assert "from prereg" in report.provenance.detail
    assert report.selection_recompute.status == "PASS"
    assert report.verdict == "CANNOT_VERIFY"


# --- reconstruction from artifact ---------------------------------------------
def test_hypothesis_from_artifact_reconstructs_grid(tmp_path: Path) -> None:
    recorded = _record_campaign(tmp_path)
    hyp = hypothesis_from_artifact(recorded)
    assert hyp.edge_id == "EDGE-REPL-TEST"
    assert hyp.params["dataset"] == "cores"
    assert hyp.params["trigger_column"] == "grid_signal"
    assert hyp.params["trigger_op"] == ">"
    assert hyp.params["trigger_threshold_grid"] == list(_GRID)
    assert hyp.params["structure"] == "iron_condor"


def test_reconstructed_hypothesis_re_runs_faithfully(tmp_path: Path) -> None:
    # Reconstruct from the artifact ALONE (no prereg) and re-run: the fresh grid
    # matches the recorded one cell-for-cell.
    recorded = _record_campaign(tmp_path)
    report = replicate(
        artifact=recorded,
        prereg=None,
        repo_root=tmp_path / "repo",
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_status == "ok"
    assert all(c.within_tol for c in report.metric_comparisons)


# --- prereg parsing against a real durable pre-registration -------------------
def test_parse_real_prereg() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    prereg = repo_root / "optionsr_logs" / "research" / "prereg" / "PREREG-CAMP-beef8fb9fa6e46a8.md"
    if not prereg.exists():
        pytest.skip("real prereg fixture not present in this checkout")
    parsed = parse_prereg(prereg)
    assert parsed.correlation_id == "CAMP-beef8fb9fa6e46a8"
    assert parsed.edge_id == "GEN-hv5-overshoot-vrp"
    assert parsed.params["dataset"] == "hvs"
    assert parsed.params["trigger_column"] == "hv_5d"
    assert parsed.params["trigger_threshold_grid"] == [0.14, 0.16, 0.18, 0.2, 0.22]
    assert parsed.mechanism.strip()
    # This fixture predates the P-3 provenance pins -> both pin fields are None.
    assert parsed.head_commit is None
    assert parsed.costs_yaml_sha256 is None


_PIN_HEAD = "d712a20f47b882841af3b54625ec7996b805936f"
_PIN_COSTS = "1736d5d3cc3972da8fc4e3d6cb7862d08e4837ab117a3452b1edc9a137a81a1b"


def test_parse_prereg_captures_p3_pins(tmp_path: Path) -> None:
    # The two P-3 pin lines have MULTI-word bold keys the single-word field regex
    # cannot match; dedicated patterns must capture them (they feed the provenance
    # check's prereg fallback). Mirrors the exact real prereg line format.
    text = (
        "# PREREG CAMP-PINNED01\n\n"
        "**Committed:** 2026-07-17T22:10:40.246435+00:00\n"
        "**Hypothesis:** H-pinned\n"
        "**Sleeve:** SIM-pinned\n"
        "**Edge:** EDGE-pinned\n"
        f"**Repo HEAD (campaign start):** {_PIN_HEAD}\n"
        f"**config/costs.yaml sha256 (LOCK-005):** {_PIN_COSTS}\n\n"
        "## Mechanism (required)\nSynthetic mechanism for a pin-parsing fixture.\n\n"
        "## Params\n{'edge_id': 'EDGE-pinned', 'dataset': 'cores', 'trigger_column': 'x'}\n"
    )
    prereg = tmp_path / "PREREG-CAMP-PINNED01.md"
    prereg.write_text(text, encoding="utf-8")
    parsed = parse_prereg(prereg)
    assert parsed.head_commit == _PIN_HEAD
    assert parsed.costs_yaml_sha256 == _PIN_COSTS
    # The single-word bold fields must still parse alongside the pin lines.
    assert parsed.edge_id == "EDGE-pinned"
    assert parsed.params["dataset"] == "cores"


def test_replicate_requires_scratch_dir_for_rerun(tmp_path: Path) -> None:
    # do_rerun writes a fresh artifact; it must land outside the repo tree, so
    # scratch_dir is required (the driver always supplies --out-dir).
    recorded = _record_campaign(tmp_path)
    with pytest.raises(ValueError, match="scratch_dir is required"):
        replicate(artifact=recorded, prereg=None, repo_root=tmp_path / "repo", do_rerun=True)


# --- re-run that comes back blocked is INCONCLUSIVE, not a failure ------------
def test_blocked_rerun_is_inconclusive(tmp_path: Path) -> None:
    recorded = _record_campaign(tmp_path)

    def _blocked_runner(
        disc: tuple[dt.date, dt.date], oos: tuple[dt.date, dt.date], art_dir: Path
    ) -> EdgeCampaignRunner:
        # A loader whose frame LACKS the trigger column -> the runner blocks on
        # data (status != "ok"), the data-not-mounted shape a bare worktree hits.
        return EdgeCampaignRunner(
            discovery_window=disc,
            oos_window=oos,
            iv_loader=lambda _t, _d, *, start, end: pd.DataFrame(
                {"trade_date": [dt.date(2023, 2, 1)], "unrelated": [1.0]}
            ),
            chain_loader=lambda _t, _d: None,
            underlying_loader=lambda _t, _d: None,
            ic_sim=_fake_sim,
            artifact_dir=art_dir,
            coverage_registry_path=art_dir / "absent.yaml",
        )

    report = replicate(
        artifact=recorded,
        prereg=None,
        repo_root=tmp_path / "repo",
        runner_factory=_blocked_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    # A blocked re-run (data not mounted) must NOT be read as a reproduction
    # failure: it is INCONCLUSIVE, and the artifact-only checks still stand.
    assert report.rerun_status == "inconclusive"
    assert report.rerun_performed is False
    assert report.selection_recompute.status == "PASS"
    assert report.verdict == "CANNOT_VERIFY"


# --- B5 Stage 1: null-versioning in the replay path ---------------------------


def test_rerun_forwards_the_recorded_p0_to_a_null_aware_factory(tmp_path: Path) -> None:
    """The recorded p0 is forwarded through the ctor drift_null seam. A
    factory that accepts drift_null receives the RECORDED value (absent
    block ≡ v0 ≡ 0.5); legacy 3-arg factories keep working untouched
    (test_faithful_rerun_reproduces above is that pin)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    seen: dict[str, float] = {}

    def _null_aware_factory(disc, oos, out_dir, *, drift_null):
        seen["drift_null"] = drift_null
        return _make_runner(disc, oos, out_dir)

    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_null_aware_factory,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_performed is True
    assert seen["drift_null"] == 0.5  # v0-half recorded (or absent-≡-v0)


def test_unknown_null_version_fails_closed_no_rerun(tmp_path: Path) -> None:
    """A future null_version this replayer cannot forward must fail CLOSED:
    the rerun is NOT attempted (never silently replayed at 0.5 — the
    anti-conservative direction), the report carries a NAMED note, and the
    VERDICT caps at CANNOT_VERIFY — the artifact-only checks verify no
    null-dependent statistic, so composing them to REPRODUCED would clear
    the A2 hard gate for exactly the artifacts the withhold distrusts
    (fix-round: the confirmed BLOCKING fail-open)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    art["binom_null"] = {
        "null_version": "v9-future-unknown",
        "p0_discovery": 0.61,
        "p0_oos": 0.57,
    }
    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_performed is False
    assert report.rerun_status == "withheld"
    assert any("v9-future-unknown" in n for n in report.notes)
    assert report.verdict == "CANNOT_VERIFY"


def test_unknown_version_with_symmetric_p0_fails_closed(tmp_path: Path) -> None:
    """The VERSION check has independent teeth: an unknown version whose
    per-leg p0s are SYMMETRIC (the Stage-2 one-reference-per-family shape)
    is withheld on the version alone — the leg-symmetry check cannot save
    it (fix-round: mutation survivor Mg2)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    art["binom_null"] = {
        "null_version": "v1-structref",
        "p0_discovery": 0.61,
        "p0_oos": 0.61,
    }
    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_performed is False
    assert report.rerun_status == "withheld"
    assert any("v1-structref" in n for n in report.notes)
    assert report.verdict == "CANNOT_VERIFY"


def test_v0_half_value_invariant_fails_closed(tmp_path: Path) -> None:
    """ "v0-half" is DEFINED as the fixed 0.5 null on both legs — a record
    tagged v0-half at any other value is internally inconsistent and must
    be withheld, never forwarded at the tagged-but-false value (fix-round:
    population finding 4)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    art["binom_null"] = {"null_version": "v0-half", "p0_discovery": 0.7, "p0_oos": 0.7}
    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_performed is False
    assert report.rerun_status == "withheld"
    assert any("not forwardable" in n for n in report.notes)
    assert report.verdict == "CANNOT_VERIFY"


def test_null_field_drift_is_a_named_comparison() -> None:
    """A recorded-vs-fresh null mismatch is a NAMED finding — never a
    mystery 1e-6 binom_p mismatch (unit: the comparison rows themselves;
    the end-to-end asymmetric tamper is caught EARLIER by the fail-closed
    gate, pinned below)."""
    from optionsr.agents.research.replication import _compare_rerun

    recorded = {
        "binom_p": 0.04,
        "n_study": 1,
        "net_pnls": [],
        "oos_net_stopfill": [],
        "binom_null": {"null_version": "v0-half", "p0_discovery": 0.5, "p0_oos": 0.5},
    }
    fresh = dict(
        recorded, binom_null={"null_version": "v1-future", "p0_discovery": 0.6, "p0_oos": 0.5}
    )
    rows = {c.name: c for c in _compare_rerun(recorded, fresh) if c.name.startswith("binom_null.")}
    assert set(rows) == {
        "binom_null.null_version_match",
        "binom_null.p0_discovery",
        "binom_null.p0_oos",
    }
    assert not rows["binom_null.null_version_match"].within_tol
    assert not rows["binom_null.p0_discovery"].within_tol
    assert rows["binom_null.p0_oos"].within_tol
    # Absent blocks compare as v0 defaults (pre-Stage-1 artifacts).
    bare = {"binom_p": 0.04}
    clean = {c.name: c for c in _compare_rerun(bare, bare) if c.name.startswith("binom_null.")}
    assert all(c.within_tol for c in clean.values())


def test_asymmetric_recorded_p0_fails_closed(tmp_path: Path) -> None:
    """A v0 artifact whose recorded per-leg p0s DIFFER is not forwardable
    through the single-scalar ctor seam — the rerun is withheld with a
    named note (fail closed; never a silent 0.5 replay)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    art["binom_null"] = {"null_version": "v0-half", "p0_discovery": 0.5, "p0_oos": 0.499999}
    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_performed is False
    assert report.rerun_status == "withheld"
    assert any("not forwardable" in n for n in report.notes)
    assert report.verdict == "CANNOT_VERIFY"


# --- fix-round: the record -> forward chain at a value that is NOT 0.5 --------


def _make_null_aware_runner(
    disc: tuple[dt.date, dt.date],
    oos: tuple[dt.date, dt.date],
    art_dir: Path,
    *,
    drift_null: float,
) -> EdgeCampaignRunner:
    """The null-aware twin of :func:`_make_runner` — same loaders/sim, with
    the ctor ``drift_null`` seam exposed."""
    return EdgeCampaignRunner(
        discovery_window=disc,
        oos_window=oos,
        iv_loader=_grid_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        artifact_dir=art_dir,
        coverage_registry_path=art_dir / "absent_registry.yaml",
        drift_null=drift_null,
    )


def _record_campaign_at(tmp_path: Path, drift_null: float) -> dict:
    """Record the deterministic campaign under an injected non-default null."""
    runner = _make_null_aware_runner(_DISC, _OOS, tmp_path / "recorded", drift_null=drift_null)
    result = runner.run(_grid_hyp("CAMP-REPLTEST0061"), regime_conditioning=False)
    return load_artifact(result.artifact_uri.removeprefix("file://"))


def test_rerun_forwards_a_nonhalf_recorded_p0_end_to_end(tmp_path: Path) -> None:
    """The whole deliverable-2 chain at a value where a hardcoded 0.5 would
    be WRONG: a campaign recorded under an injected 0.61 null stamps
    v0-fixed/0.61, the replayer forwards exactly 0.61 to a null-aware
    factory, and the faithful rerun REPRODUCES (fix-round: mutation
    survivors Mh + Mf — at 0.5 the seam and a constant are
    indistinguishable)."""
    recorded = _record_campaign_at(tmp_path, 0.61)
    assert recorded["binom_null"] == {
        "null_version": "v0-fixed",
        "p0_discovery": 0.61,
        "p0_oos": 0.61,
    }
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    seen: dict[str, float] = {}

    def _factory(disc, oos, out_dir, *, drift_null):
        seen["drift_null"] = drift_null
        return _make_null_aware_runner(disc, oos, out_dir, drift_null=drift_null)

    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_factory,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert seen["drift_null"] == 0.61
    assert report.rerun_performed is True
    assert report.verdict == "REPRODUCED"


def test_kwargs_factory_receives_the_forward(tmp_path: Path) -> None:
    """A factory that is null-aware via ``**kwargs`` receives the recorded
    p0 too — signature detection covers VAR_KEYWORD, so the forward is
    never silently dropped on a kwargs seam (fix-round: engineering
    finding 8)."""
    recorded = _record_campaign_at(tmp_path, 0.61)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    seen: dict[str, object] = {}

    def _kw_factory(disc, oos, out_dir, **kwargs):
        seen["drift_null"] = kwargs.get("drift_null")
        return _make_null_aware_runner(disc, oos, out_dir, drift_null=kwargs["drift_null"])

    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_kw_factory,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert seen["drift_null"] == 0.61
    assert report.rerun_performed is True


def test_artifact_only_mode_fails_closed_on_an_unverifiable_null(tmp_path: Path) -> None:
    """The null trust gate runs WITHOUT a rerun too: the production A2
    consumer calls replicate(do_rerun=False), and the artifact-only checks
    (provenance, BH over RECORDED p-values, Sharpe/DSR recompute) verify no
    null-dependent statistic — so an unverifiable recorded null must cap
    the verdict at CANNOT_VERIFY on that path as well, never compose to
    REPRODUCED with zero notes (fix-round 2: the confirmed major found by
    both lenses)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)

    # Baseline: absent block (pre-Stage-1) and a consistent v0-fixed record
    # are TRUSTED in artifact-only mode — no cap, REPRODUCED as before.
    base = replicate(artifact=art, prereg=None, repo_root=repo_root, do_rerun=False)
    assert base.verdict == "REPRODUCED"
    assert base.rerun_status == "not_run"
    fixed = copy.deepcopy(art)
    fixed["binom_null"] = {"null_version": "v0-fixed", "p0_discovery": 0.61, "p0_oos": 0.61}
    assert (
        replicate(artifact=fixed, prereg=None, repo_root=repo_root, do_rerun=False).verdict
        == "REPRODUCED"
    )

    # The distrusted classes cap at CANNOT_VERIFY with a NAMED note. The
    # tag/value invariant cuts BOTH ways: v0-half away from 0.5 and v0-fixed
    # AT 0.5 (the tag is defined as "not 0.5") are equally self-contradictory,
    # and a bare v0-fixed block (p0 fields manufactured to the 0.5 default)
    # collapses to the same inconsistency (independent-verifier finding).
    for bad in (
        {"null_version": "v9-future-unknown", "p0_discovery": 0.61, "p0_oos": 0.57},
        {"null_version": "v0-half", "p0_discovery": 0.7, "p0_oos": 0.7},
        {"null_version": "v0-fixed", "p0_discovery": 0.5, "p0_oos": 0.5},
        {"null_version": "v0-fixed"},
    ):
        tampered = copy.deepcopy(art)
        tampered["binom_null"] = bad
        report = replicate(artifact=tampered, prereg=None, repo_root=repo_root, do_rerun=False)
        assert report.verdict == "CANNOT_VERIFY"
        assert report.rerun_performed is False
        assert report.rerun_status == "not_run"  # no rerun was requested to withhold
        assert any("not verifiable" in n for n in report.notes)


def test_withheld_rerun_plus_failed_check_stays_not_reproduced(tmp_path: Path) -> None:
    """Verdict-composition ORDER: a positive disagreement (tampered
    bh_fdr_pass -> selection recompute FAIL) beats the fail-closed
    CANNOT_VERIFY cap — a tampered artifact caught red-handed must stay
    NOT_REPRODUCED even when its null is also unverifiable (fix-round 2:
    mutation survivor Mv12; replicate_campaign.py exits 0 on
    CANNOT_VERIFY, so the demotion would let a caught tamper exit
    successfully)."""
    recorded = _record_campaign(tmp_path)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    art["grid"]["cells"][0]["bh_fdr_pass"] = not bool(art["grid"]["cells"][0]["bh_fdr_pass"])
    art["binom_null"] = {"null_version": "v9-alien", "p0_discovery": 0.55, "p0_oos": 0.55}
    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.selection_recompute.status == "FAIL"
    assert report.rerun_status == "withheld"
    assert report.verdict == "NOT_REPRODUCED"


def test_legacy_factory_cannot_receive_a_nonhalf_forward_fails_closed(tmp_path: Path) -> None:
    """A forwardable non-0.5 null with a factory that CANNOT accept it must
    be withheld — running anyway would silently replay at the 0.5 ctor
    default, the exact anti-conservative direction the seam forbids
    (fix-round: engineering finding 8, the fail-loud half)."""
    recorded = _record_campaign_at(tmp_path, 0.61)
    repo_root = tmp_path / "repo"
    art = _with_matching_provenance(recorded, repo_root)
    report = replicate(
        artifact=art,
        prereg=None,
        repo_root=repo_root,
        runner_factory=_make_runner,  # legacy 3-arg: no drift_null seam
        do_rerun=True,
        scratch_dir=tmp_path / "scratch",
    )
    assert report.rerun_performed is False
    assert report.rerun_status == "withheld"
    assert any("drift_null" in n for n in report.notes)
    assert report.verdict == "CANNOT_VERIFY"
