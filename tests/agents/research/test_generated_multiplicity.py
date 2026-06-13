"""Cumulative generated-family multiplicity deflation (PR-GATE-GLOBAL-MULTIPLICITY).

Hermetic coverage of the LOCK-035 machinery that deflates a GENERATED edge's gate
against the whole generative family it belongs to (PR-HYP-GEN-049), while leaving
every current (non-generated) edge byte-identical:

* the ``generated_manifest`` module (read / aggregate / family-count-including /
  increment, and the config-driven aggregation rule);
* the loop's read-before-gate sourcing of ``n_study`` and after-gate increment;
* the regression pin that a non-generated (or seam-less) cycle never touches the
  manifest and gates against its LOCAL n_study;
* the worked example: a synthetic edge that ADVANCEs at ``n_study = grid_size``
  but FAILs at ``n_study = family_count`` through the real four-metric gate — the
  deflation actually bites (the same numbers carried in the PR body).

No gate threshold literal (0.95 / 0.04 / 0.55) appears here — the worked example
asserts verdicts and the named SHIP_* metrics from lib/afml only.
"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from optionsr.agents.research import generated_manifest as gm
from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 6, 13, 12, 0, tzinfo=UTC)


# =====================================================================================
# generated_manifest module units
# =====================================================================================
def _config(tmp_path: Path, rule: str = "cumulative_configurations") -> Path:
    p = tmp_path / "generated_multiplicity.yaml"
    p.write_text(f"schema_version: 1\naggregation: {rule}\n", encoding="utf-8")
    return p


def test_read_missing_manifest_is_zero_and_does_not_create_it(tmp_path: Path) -> None:
    path = tmp_path / "generated_trial_manifest.json"
    m = gm.read_manifest(path)
    assert m == {"n_campaigns": 0, "n_configurations": 0, "history": []}
    assert not path.exists()  # a read never materialises the file (stays inert)


def test_read_corrupt_manifest_raises_rather_than_undercounting(tmp_path: Path) -> None:
    path = tmp_path / "generated_trial_manifest.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="unreadable/corrupt"):
        gm.read_manifest(path)


@pytest.mark.parametrize("blob", ["[1, 2, 3]", "42", '"hello"'])
def test_read_non_object_toplevel_raises(tmp_path: Path, blob: str) -> None:
    # A parseable-but-non-object manifest is an anomaly that would otherwise reach
    # aggregate()/increment() and undercount or crash — it must raise, not mask.
    path = tmp_path / "generated_trial_manifest.json"
    path.write_text(blob, encoding="utf-8")
    with pytest.raises(ValueError, match="top-level must be a JSON object"):
        gm.read_manifest(path)


def test_read_partial_dict_recovers_missing_keys(tmp_path: Path) -> None:
    # A present dict missing counter keys recovers via setdefault — and the
    # setdefault'd zero must NOT silently undercount the floor (mutation guard:
    # dropping the setdefaults makes aggregate() return 0 / KeyError on increment).
    path = tmp_path / "generated_trial_manifest.json"
    path.write_text('{"n_campaigns": 7}', encoding="utf-8")
    m = gm.read_manifest(path)
    assert m == {"n_campaigns": 7, "n_configurations": 0, "history": []}
    assert gm.aggregate(m, "cumulative_configurations") == 0
    assert gm.aggregate(m, "cumulative_campaigns") == 7


def test_aggregation_rule_loads_from_config(tmp_path: Path) -> None:
    assert gm.load_aggregation_rule(_config(tmp_path, "cumulative_configurations")) == (
        "cumulative_configurations"
    )
    assert gm.load_aggregation_rule(_config(tmp_path, "cumulative_campaigns")) == (
        "cumulative_campaigns"
    )


def test_aggregation_rule_fail_safe_default(tmp_path: Path) -> None:
    # Missing file -> conservative default; an unrecognised rule -> the same.
    assert gm.load_aggregation_rule(tmp_path / "absent.yaml") == "cumulative_configurations"
    bad = tmp_path / "bad.yaml"
    bad.write_text("aggregation: nonsense_rule\n", encoding="utf-8")
    assert gm.load_aggregation_rule(bad) == "cumulative_configurations"


def test_family_count_including_configurations_rule(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    cfg = _config(tmp_path, "cumulative_configurations")
    # Two prior generated campaigns: grids 5 and 3 -> 8 cumulative configurations.
    gm.increment_manifest(path, grid_size=5, now=_NOW, config_path=cfg)
    gm.increment_manifest(path, grid_size=3, now=_NOW, config_path=cfg)
    # Current campaign grid_size=4 -> 8 + 4 = 12, INCLUDING the current.
    assert gm.family_count_including(path, 4, config_path=cfg) == 12
    # A single-threshold current campaign contributes exactly 1 (the spec's "+1").
    assert gm.family_count_including(path, 1, config_path=cfg) == 9


def test_family_count_including_campaigns_rule(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    cfg = _config(tmp_path, "cumulative_campaigns")
    gm.increment_manifest(path, grid_size=5, now=_NOW, config_path=cfg)
    gm.increment_manifest(path, grid_size=3, now=_NOW, config_path=cfg)
    # 2 prior campaigns + the current one = 3 regardless of the current grid size.
    assert gm.family_count_including(path, 4, config_path=cfg) == 3
    assert gm.family_count_including(path, 1, config_path=cfg) == 3


def test_increment_records_provenance_and_returns_new_count(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    cfg = _config(tmp_path, "cumulative_configurations")
    n1 = gm.increment_manifest(
        path,
        grid_size=5,
        now=_NOW,
        edge_id="EDGE-GEN-001",
        correlation_id="CAMP-x",
        config_path=cfg,
    )
    assert n1 == 5
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["n_campaigns"] == 1
    assert data["n_configurations"] == 5
    entry = data["history"][-1]
    assert entry["grid_size"] == 5
    assert entry["edge_id"] == "EDGE-GEN-001"
    assert entry["correlation_id"] == "CAMP-x"
    n2 = gm.increment_manifest(path, grid_size=2, now=_NOW, config_path=cfg)
    assert n2 == 7  # 5 + 2 cumulative configurations


def test_grid_size_must_be_positive(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    with pytest.raises(ValueError, match="grid_size"):
        gm.family_count_including(path, 0)
    with pytest.raises(ValueError, match="grid_size"):
        gm.increment_manifest(path, grid_size=0, now=_NOW)


# =====================================================================================
# loop integration
# =====================================================================================
@dataclass
class _StubAgent:
    hyp: Hypothesis | None

    def propose(
        self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        return self.hyp


@dataclass
class _StubRunner:
    result: CampaignResult

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        return self.result


@dataclass
class _StubReviewer:
    verdict: str = "PASS"

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-GEN",
        sleeve_id="GEN",
        edge_id="EDGE-GEN-049-001",
        mechanism="a generated-edge mechanism statement for the hermetic test",
        as_of=_NOW,
    )


def _campaign(*, generated: bool, n_study: int) -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H-GEN",
        sleeve_id="GEN",
        correlation_id="CAMP-gen",
        artifact_uri="file://art",
        n_study=n_study,
        net_pnls=[0.01, -0.005, 0.02],
        edges=[0.6, 0.4, 0.7],
        event_times=[_NOW],
        oos_net_stopfill=[0.01],
        oos_event_times=[_NOW],
        binom_p=0.01,
        cells=[
            CampaignCell(
                cell_id="c1",
                signal_id="EDGE-GEN-049-001",
                sleeve_id="GEN",
                verdict="FAIL",
                p_value=0.4,
            )
        ],
        generated=generated,
    )


_FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.4, "dsr": 0.5},
)
_ADVANCE = GateOutcome(
    verdict="ADVANCE",
    advanced=True,
    underpowered=False,
    stage_b_verdict="ADVANCE",
    delta1_verdict="SURVIVE",
    metrics={"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4},
)
_UNDERPOWERED = GateOutcome(
    verdict="UNDERPOWERED",
    advanced=False,
    underpowered=True,
    stage_b_verdict="UNDERPOWERED",
    delta1_verdict="UNDERPOWERED",
    metrics={},
)


def _real_manifest_seams(manifest: Path, cfg_path: Path):
    """(count_fn, increment_fn) bound to a real tmp manifest — the production shape."""
    count_fn = lambda grid: gm.family_count_including(manifest, grid, config_path=cfg_path)  # noqa: E731
    increment_fn = lambda **k: gm.increment_manifest(  # noqa: E731
        manifest,
        grid_size=k["grid_size"],
        now=_NOW,
        edge_id=k["edge_id"],
        correlation_id=k["correlation_id"],
        config_path=cfg_path,
    )
    return count_fn, increment_fn


def _cfg(
    tmp_path: Path,
    *,
    campaign: CampaignResult,
    gate_fn,
    generated_family_count_fn=None,
    generated_trial_increment_fn=None,
) -> LoopConfig:
    return LoopConfig(
        hypothesis_agent=_StubAgent(_hyp()),  # type: ignore[arg-type]
        campaign_runner=_StubRunner(campaign),  # type: ignore[arg-type]
        reviewers={r: _StubReviewer() for r in ("auditor", "tester", "risk")},
        promote_fn=lambda **k: None,
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        ),
        backlog=["EDGE-GEN-049-001"],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=gate_fn,
        cid_factory=lambda: "CAMP-gen",
        now_fn=lambda: _NOW,
        generated_family_count_fn=generated_family_count_fn,
        generated_trial_increment_fn=generated_trial_increment_fn,
    )


def _boom(*_a, **_k):  # a seam that must never be called
    raise AssertionError("generated-family seam invoked for a non-generated / inert cycle")


def test_non_generated_campaign_is_byte_identical(tmp_path: Path) -> None:
    # generated=False -> the seams are never invoked (they would raise) and the
    # gate sees the campaign's LOCAL n_study unchanged.
    seen: list[int] = []
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=False, n_study=1),
        gate_fn=lambda c: (seen.append(c.n_study), _FAIL)[1],
        generated_family_count_fn=_boom,
        generated_trial_increment_fn=_boom,
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert seen == [1]  # gate saw the local n_study; no deflation, no seam call


def test_generated_with_no_seams_is_inert(tmp_path: Path) -> None:
    # generated=True but no seams wired (today's production-disabled default and
    # any hermetic config that omits them) -> no deflation, no crash, local n_study.
    seen: list[int] = []
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=True, n_study=5),
        gate_fn=lambda c: (seen.append(c.n_study), _FAIL)[1],
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert seen == [5]


def test_generated_campaign_deflates_to_family_floor(tmp_path: Path) -> None:
    # generated=True with a family count K=50 from the manifest -> the gate sees
    # max(local_grid_size=5, 50) = 50; the increment fires once, after the gate.
    seen: list[int] = []
    inc_calls: list[dict] = []
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=True, n_study=5),
        gate_fn=lambda c: (seen.append(c.n_study), _FAIL)[1],
        generated_family_count_fn=lambda grid: 50,
        generated_trial_increment_fn=lambda **k: inc_calls.append(k) or 50,
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert seen == [50]  # deflated to the family floor
    assert inc_calls == [
        {"grid_size": 5, "edge_id": "EDGE-GEN-049-001", "correlation_id": "CAMP-gen"}
    ]


def test_floor_is_max_of_grid_and_family(tmp_path: Path) -> None:
    # When the local grid (8) exceeds the family count (3), the floor is the grid:
    # max(8, 3) = 8 (the deflation never LOWERS a campaign's own grid multiplicity).
    seen: list[int] = []
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=True, n_study=8),
        gate_fn=lambda c: (seen.append(c.n_study), _FAIL)[1],
        generated_family_count_fn=lambda grid: 3,
        generated_trial_increment_fn=lambda **k: 3,
    )
    run_cycle(cfg)
    assert seen == [8]


def test_family_count_read_before_increment_for_current_cycle(tmp_path: Path) -> None:
    # The ordering pin (§5): with the REAL manifest helpers and 45 prior
    # configurations on disk, a generated grid-5 campaign's gate must see
    # 45 + 5 = 50 (count_before + current). If the increment ran BEFORE the read
    # (or the read mutated disk), the read would double-count to 55. After the
    # cycle, the manifest gains exactly one entry (50 cumulative configurations).
    manifest = tmp_path / "generated_trial_manifest.json"
    cfg_path = _config(tmp_path, "cumulative_configurations")
    # Seed 45 prior configurations across two adjudicated generated campaigns.
    gm.increment_manifest(manifest, grid_size=40, now=_NOW, config_path=cfg_path)
    gm.increment_manifest(manifest, grid_size=5, now=_NOW, config_path=cfg_path)
    assert json.loads(manifest.read_text())["n_configurations"] == 45

    seen: list[int] = []
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=True, n_study=5),
        gate_fn=lambda c: (seen.append(c.n_study), _FAIL)[1],
        generated_family_count_fn=lambda grid: gm.family_count_including(
            manifest, grid, config_path=cfg_path
        ),
        generated_trial_increment_fn=lambda **k: gm.increment_manifest(
            manifest,
            grid_size=k["grid_size"],
            now=_NOW,
            edge_id=k["edge_id"],
            correlation_id=k["correlation_id"],
            config_path=cfg_path,
        ),
    )
    run_cycle(cfg)
    assert seen == [50]  # 45 (on disk, before) + 5 (current, synthetic) — never 55
    data = json.loads(manifest.read_text())
    assert data["n_configurations"] == 50  # +5 persisted exactly once, after the gate
    assert data["n_campaigns"] == 3
    assert data["history"][-1]["edge_id"] == "EDGE-GEN-049-001"


def test_generated_advance_cycle_still_increments_manifest(tmp_path: Path) -> None:
    # A generated campaign is adjudicated (and so counted) regardless of verdict:
    # an ADVANCE (promoted) cycle MUST still increment the family manifest, else
    # subsequent generated edges under-deflate. Guards against a refactor that
    # moves step 7b into the FAIL branch (the suite would otherwise stay green).
    manifest = tmp_path / "generated_trial_manifest.json"
    cfg_path = _config(tmp_path, "cumulative_configurations")
    gm.increment_manifest(manifest, grid_size=10, now=_NOW, config_path=cfg_path)  # 10 prior
    count_fn, inc_fn = _real_manifest_seams(manifest, cfg_path)
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=True, n_study=5),
        gate_fn=lambda c: _ADVANCE,  # unanimous-PASS stub Board -> promotes
        generated_family_count_fn=count_fn,
        generated_trial_increment_fn=inc_fn,
    )
    out = run_cycle(cfg)
    assert out.stage == "promoted"
    data = json.loads(manifest.read_text())
    assert data["n_configurations"] == 15  # 10 + 5 recorded even on a promotion
    assert data["n_campaigns"] == 2


def test_generated_underpowered_cycle_still_increments_manifest(tmp_path: Path) -> None:
    # Same invariant on the UNDERPOWERED branch (no FAIL, no cemetery) — still adjudicated.
    manifest = tmp_path / "generated_trial_manifest.json"
    cfg_path = _config(tmp_path, "cumulative_configurations")
    count_fn, inc_fn = _real_manifest_seams(manifest, cfg_path)
    cfg = _cfg(
        tmp_path,
        campaign=_campaign(generated=True, n_study=3),
        gate_fn=lambda c: _UNDERPOWERED,
        generated_family_count_fn=count_fn,
        generated_trial_increment_fn=inc_fn,
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_underpowered"
    data = json.loads(manifest.read_text())
    assert data["n_configurations"] == 3  # fresh manifest 0 + 3 recorded
    assert data["n_campaigns"] == 1


# =====================================================================================
# worked example — the deflation actually bites (mirrors the PR body)
# =====================================================================================
def _worked_example_campaign(n_study: int, *, generated: bool) -> CampaignResult:
    """A synthetic GENERATED edge whose gate flips ADVANCE -> FAIL purely on the
    DSR deflation as n_study rises from its grid size (5) to the family floor (50).

    Constant edges => AUC / path-IC are N/A-by-design (a rule-based trigger,
    LOCK-027 §2), so the only metric the family multiplicity moves is the DSR;
    the OOS confirmatory leg is clean (SURVIVE) at both counts, so the FAIL is
    unambiguously the in-sample DSR floor biting, not an OOS artefact.
    """
    start = datetime(2016, 1, 4, tzinfo=UTC)
    times = [start + timedelta(days=10 * i) for i in range(200)]
    rng = random.Random(1)
    net = [0.6 + 3.0 * rng.gauss(0, 1) for _ in range(200)]  # net Sharpe ~1.6, DSR-sensitive
    edges = [1.0] * 200  # constant -> N/A-by-design
    rng2 = random.Random(7)
    oos = [0.5 + 0.4 * rng2.gauss(0, 1) for _ in range(200)]  # clean positive OOS
    return CampaignResult(
        hypothesis_id="H-WE",
        sleeve_id="GEN",
        correlation_id="CAMP-we",
        artifact_uri="file://we",
        n_study=n_study,
        net_pnls=net,
        edges=edges,
        event_times=times,
        oos_net_stopfill=oos,
        oos_event_times=times,
        binom_p=0.0001,
        cells=[
            CampaignCell(
                cell_id="c",
                signal_id="EDGE-GEN-049-001",
                sleeve_id="GEN",
                verdict="FAIL",
                p_value=0.0001,
            )
        ],
        generated=generated,
    )


def test_worked_example_advances_at_grid_size_directly() -> None:
    # The control: at the LOCAL grid size (5), the real four-metric gate ADVANCEs.
    g = evaluate_gate(_worked_example_campaign(5, generated=True))
    assert g.verdict == "ADVANCE"
    assert g.stage_b_verdict == "ADVANCE"
    assert g.delta1_verdict == "SURVIVE"


def test_worked_example_fails_at_family_count_directly() -> None:
    # The deflation bites: at the family floor (50) the same series FAILs — the
    # DSR drops below the ship threshold while the sample stays POWERED (200
    # events >= minBTL), so it is a true FAIL, not UNDERPOWERED.
    g = evaluate_gate(_worked_example_campaign(50, generated=True))
    assert g.verdict == "FAIL"
    assert g.stage_b_verdict == "FAIL"
    assert g.delta1_verdict == "SURVIVE"  # the OOS leg is clean; only DSR moved


def test_worked_example_flips_through_the_loop(tmp_path: Path) -> None:
    # End-to-end through the loop with the REAL gate + REAL manifest: a grid-5
    # generated campaign that would ADVANCE on its own is deflated to the family
    # floor (45 prior + 5 = 50) and FAILs — buried once in the cemetery.
    manifest = tmp_path / "generated_trial_manifest.json"
    cfg_path = _config(tmp_path, "cumulative_configurations")
    gm.increment_manifest(manifest, grid_size=45, now=_NOW, config_path=cfg_path)

    cfg = _cfg(
        tmp_path,
        campaign=_worked_example_campaign(5, generated=True),
        gate_fn=evaluate_gate,  # the REAL binding gate
        generated_family_count_fn=lambda grid: gm.family_count_including(
            manifest, grid, config_path=cfg_path
        ),
        generated_trial_increment_fn=lambda **k: gm.increment_manifest(
            manifest,
            grid_size=k["grid_size"],
            now=_NOW,
            edge_id=k["edge_id"],
            correlation_id=k["correlation_id"],
            config_path=cfg_path,
        ),
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert out.gate is not None and out.gate.verdict == "FAIL"
    # The same campaign, undeflated at its grid size, WOULD have advanced.
    assert evaluate_gate(_worked_example_campaign(5, generated=True)).verdict == "ADVANCE"
    # The generated campaign was recorded once, after the gate.
    assert json.loads(manifest.read_text())["n_configurations"] == 50
