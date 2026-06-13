"""Git-durable, monotonic, fail-closed generated-family counter (PR-GEN-MANIFEST-DURABILITY).

Hermetic coverage of the LOCK-036 machinery that makes the generated-family trial
counter (the n_study floor for GENERATED edges, LOCK-035) durable and fail-closed:

* the high-water mark read across durable refs (``committed_high_water``) and the
  fail-closed monotonic guard (``check_not_regressed``), including the canonical
  ``git reset --hard`` signature where HEAD + the working-tree file are rewound
  together but ``refs/heads/research-evidence`` survives;
* ``family_count_including(..., repo_root=...)`` raising on a regression while the
  hermetic ``repo_root=None`` path stays byte-identical to LOCK-035;
* the sole writer ``scripts/log_generated_trial.py`` — commits with the required
  trailer, advances the evidence ref, and REFUSES a regressed working tree;
* the production seams in ``run_loop_cycle`` — bound to the dedicated generated
  manifest (NOT the global trial manifest), the read seam fail-closed, the
  increment seam routed through the sole writer;
* the two-cycle end-to-end loop: the count persists and floors the gate across
  cycles, and a simulated reset between cycles HALTS the loop with a critical
  anomaly instead of silently under-deflating.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest

from optionsr.agents.research import generated_manifest as gm
from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 6, 14, 12, 0, tzinfo=UTC)
_REPO = Path(__file__).resolve().parents[3]
_SCRIPT = _REPO / "scripts" / "log_generated_trial.py"
_TRAILER = "X-Generated-Trial-Logged-By: log_generated_trial.py"


# =====================================================================================
# tmp-git-repo helpers
# =====================================================================================
def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(tmp_path: Path) -> Path:
    """A throwaway git repo with config + an initial commit (so HEAD exists)."""
    repo = tmp_path / "repo"
    (repo / "optionsr_logs").mkdir(parents=True)
    (repo / "config").mkdir(parents=True)
    _git(repo.parent, "init", "-q", "repo")
    _git(repo, "config", "user.email", "t@t.test")
    _git(repo, "config", "user.name", "t")
    _git(repo, "config", "commit.gpgsign", "false")
    cfg = repo / "config" / "generated_multiplicity.yaml"
    cfg.write_text("schema_version: 1\naggregation: cumulative_configurations\n", encoding="utf-8")
    _git(repo, "add", "config/generated_multiplicity.yaml")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _manifest_of(repo: Path) -> Path:
    return repo / "optionsr_logs" / "generated_trial_manifest.json"


def _write_and_commit_manifest(
    repo: Path, *, n_campaigns: int, n_configurations: int, evidence_ref: bool = True
) -> str:
    """Write a manifest with the given counters, commit it, and (by default)
    advance refs/heads/research-evidence to the new HEAD. Returns the new SHA."""
    manifest = _manifest_of(repo)
    manifest.write_text(
        json.dumps(
            {"n_campaigns": n_campaigns, "n_configurations": n_configurations, "history": []},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    rel = "optionsr_logs/generated_trial_manifest.json"
    _git(repo, "add", rel)
    _git(
        repo,
        "commit",
        "-q",
        "-m",
        f"generated-trial: n={n_configurations}\n\n{_TRAILER}",
        "--",
        rel,
    )
    if evidence_ref:
        _git(repo, "update-ref", "refs/heads/research-evidence", "HEAD")
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


# =====================================================================================
# committed_high_water + check_not_regressed
# =====================================================================================
def test_high_water_none_when_never_committed(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    # A working-tree manifest that was never committed has no durable witness.
    _manifest_of(repo).write_text('{"n_campaigns": 3, "n_configurations": 9, "history": []}')
    assert gm.committed_high_water(_manifest_of(repo), repo_root=repo) is None
    # ...so the fail-closed guard tolerates it (the legitimate pre-first-commit state).
    gm.check_not_regressed(_manifest_of(repo), repo_root=repo)  # no raise


def test_high_water_reads_committed_counters(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=2, n_configurations=8)
    assert gm.committed_high_water(_manifest_of(repo), repo_root=repo) == {
        "n_campaigns": 2,
        "n_configurations": 8,
    }


def test_check_not_regressed_passes_when_equal_or_higher(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=2, n_configurations=8)
    gm.check_not_regressed(_manifest_of(repo), repo_root=repo)  # equal -> no raise
    # A working tree AHEAD of the committed mark is fine (mid-increment).
    _manifest_of(repo).write_text('{"n_campaigns": 3, "n_configurations": 12, "history": []}')
    gm.check_not_regressed(_manifest_of(repo), repo_root=repo)  # higher -> no raise


def test_check_not_regressed_raises_when_below(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=2, n_configurations=8)
    # Drift the working tree below the committed high-water mark.
    _manifest_of(repo).write_text('{"n_campaigns": 1, "n_configurations": 3, "history": []}')
    with pytest.raises(gm.GeneratedManifestResetError, match="regressed"):
        gm.check_not_regressed(_manifest_of(repo), repo_root=repo)


def test_research_evidence_survives_reset_hard(tmp_path: Path) -> None:
    # The canonical reset signature: a generated trial is committed and the
    # evidence ref advanced; then `git reset --hard` rewinds HEAD AND the
    # working-tree manifest together. HEAD no longer shows the count, but
    # refs/heads/research-evidence still does -> the belt fires.
    repo = _init_repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _write_and_commit_manifest(repo, n_campaigns=2, n_configurations=45)
    _git(repo, "reset", "--hard", base)  # rewinds HEAD + working tree to the manifest-less base
    assert not _manifest_of(repo).exists()  # working tree reverted
    # HEAD alone would say "no manifest" (None), but research-evidence preserves 45.
    assert gm.committed_high_water(_manifest_of(repo), repo_root=repo) == {
        "n_campaigns": 2,
        "n_configurations": 45,
    }
    with pytest.raises(gm.GeneratedManifestResetError, match="regressed"):
        gm.check_not_regressed(_manifest_of(repo), repo_root=repo)


def test_corrupt_working_tree_still_raises(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=1, n_configurations=5)
    _manifest_of(repo).write_text("{not json", encoding="utf-8")
    # Honest failure over a too-low floor (LOCK-035 read_manifest contract).
    with pytest.raises(ValueError, match="unreadable/corrupt"):
        gm.check_not_regressed(_manifest_of(repo), repo_root=repo)


def test_high_water_graceful_when_not_a_git_repo(tmp_path: Path) -> None:
    # repo_root is a plain dir (no git) -> no durable witness -> tolerate.
    plain = tmp_path / "plain"
    (plain / "optionsr_logs").mkdir(parents=True)
    manifest = plain / "optionsr_logs" / "generated_trial_manifest.json"
    manifest.write_text('{"n_campaigns": 0, "n_configurations": 0, "history": []}')
    assert gm.committed_high_water(manifest, repo_root=plain) is None
    gm.check_not_regressed(manifest, repo_root=plain)  # no raise


# =====================================================================================
# family_count_including: fail-closed with repo_root, byte-identical without
# =====================================================================================
def test_family_count_including_fail_closed_with_repo_root(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=10, n_configurations=50)
    _manifest_of(repo).unlink()  # simulate a fresh clone that dropped the working file
    cfg = repo / "config" / "generated_multiplicity.yaml"
    with pytest.raises(gm.GeneratedManifestResetError):
        gm.family_count_including(_manifest_of(repo), 5, config_path=cfg, repo_root=repo)


def test_family_count_including_repo_root_none_is_byte_identical(tmp_path: Path) -> None:
    # Same regressed on-disk state, but the hermetic (repo_root=None) caller skips
    # the git belt entirely -> byte-identical to LOCK-035 (no raise, plain count).
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=10, n_configurations=50)
    _manifest_of(repo).unlink()
    cfg = repo / "config" / "generated_multiplicity.yaml"
    assert gm.family_count_including(_manifest_of(repo), 5, config_path=cfg) == 5  # 0 on disk + 5


# =====================================================================================
# sole-writer script (subprocess, OPTIONSRR_GENERATED_* overrides -> tmp repo)
# =====================================================================================
def _script_env(repo: Path) -> dict[str, str]:
    import os

    env = dict(os.environ)
    env["OPTIONSRR_GENERATED_REPO_ROOT"] = str(repo)
    env["OPTIONSRR_GENERATED_MANIFEST"] = str(_manifest_of(repo))
    env["OPTIONSRR_GENERATED_CONFIG"] = str(repo / "config" / "generated_multiplicity.yaml")
    # The package is on pytest's pythonpath (src), not pip-installed -> the
    # subprocess needs src on PYTHONPATH to import optionsr.
    env["PYTHONPATH"] = str(_REPO / "src") + os.pathsep + env.get("PYTHONPATH", "")
    return env


def _run_script(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SCRIPT), *args],
        capture_output=True,
        text=True,
        env=_script_env(repo),
        cwd=str(repo),
    )


def test_script_increment_commits_with_trailer(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    res = _run_script(
        repo, "--increment", "--grid-size", "5", "--edge-id", "EDGE-GEN-1", "--cid", "CAMP-1"
    )
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip().splitlines()[-1] == "5"  # cumulative family count
    assert _TRAILER in res.stderr  # trailer hint emitted
    # The increment was committed with the sole-writer trailer.
    head_msg = _git(repo, "log", "-1", "--format=%B").stdout
    assert _TRAILER in head_msg
    # The evidence ref was advanced to the new HEAD (durability witness).
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    ev = _git(repo, "rev-parse", "refs/heads/research-evidence").stdout.strip()
    assert ev == head
    # The committed manifest carries the count.
    data = json.loads(_manifest_of(repo).read_text())
    assert data["n_configurations"] == 5 and data["n_campaigns"] == 1


def test_script_increment_refuses_on_regression(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _write_and_commit_manifest(repo, n_campaigns=4, n_configurations=40)
    _manifest_of(repo).write_text('{"n_campaigns": 1, "n_configurations": 2, "history": []}')
    res = _run_script(repo, "--increment", "--grid-size", "5", "--cid", "CAMP-x")
    assert res.returncode == 1
    assert "REFUSE" in res.stderr and "regressed" in res.stderr


def test_script_read_prints_cumulative_count(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _run_script(repo, "--increment", "--grid-size", "5", "--cid", "CAMP-1")
    _run_script(repo, "--increment", "--grid-size", "3", "--cid", "CAMP-2")
    res = _run_script(repo, "--read")
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() == "8"  # 5 + 3 cumulative configurations


# =====================================================================================
# seam-binding (LOCK-035 Board follow-up #2)
# =====================================================================================
def _load_run_loop_cycle() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "run_loop_cycle_durability_under_test", _REPO / "scripts" / "research" / "run_loop_cycle.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_seam_binds_dedicated_generated_manifest_not_global() -> None:
    mod = _load_run_loop_cycle()
    assert mod._GENERATED_TRIAL_MANIFEST.name == "generated_trial_manifest.json"
    # Explicitly NOT the LOCK-011 global trial manifest (the reviewer-flagged mis-wire).
    assert mod._GENERATED_TRIAL_MANIFEST.name != "trial_manifest.json"
    assert mod._GENERATED_TRIAL_MANIFEST != mod._REPO_ROOT / "optionsr_logs" / "trial_manifest.json"
    assert _SCRIPT.is_file()


def test_count_seam_is_fail_closed_passes_repo_root(monkeypatch) -> None:
    mod = _load_run_loop_cycle()
    captured: dict = {}

    def _fake_family_count(path, grid, *, config_path=None, repo_root=None):
        captured["path"] = path
        captured["repo_root"] = repo_root
        captured["config_path"] = config_path
        return 99

    monkeypatch.setattr(gm, "family_count_including", _fake_family_count)
    count_fn, _ = mod._make_generated_family_seams()
    assert count_fn(5) == 99
    # The read seam must thread repo_root (fail-closed) and the dedicated manifest.
    assert captured["repo_root"] == mod._REPO_ROOT
    assert captured["path"].name == "generated_trial_manifest.json"
    assert captured["config_path"] == mod._GENERATED_MULTIPLICITY_CONFIG


def test_increment_seam_routes_through_sole_writer(monkeypatch) -> None:
    mod = _load_run_loop_cycle()
    calls: list[list[str]] = []

    class _Result:
        stdout = "7\n"

    def _fake_run(argv, **kwargs):
        calls.append(argv)
        assert kwargs.get("check") is True  # a write-time refusal must surface as a hard error
        return _Result()

    monkeypatch.setattr(mod.subprocess, "run", _fake_run)
    _, inc_fn = mod._make_generated_family_seams()
    assert inc_fn(grid_size=5, edge_id="E", correlation_id="C") == 7
    argv = calls[-1]
    assert any("log_generated_trial.py" in str(a) for a in argv)
    assert "--increment" in argv and "--grid-size" in argv
    # Routed to the GENERATED sole writer, never the global log_trial.py.
    assert not any("log_trial.py" in str(a) and "generated" not in str(a) for a in argv)


# =====================================================================================
# two-cycle end-to-end loop: persist + floor across cycles, then reset -> halt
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


_FAIL = GateOutcome(
    verdict="FAIL",
    advanced=False,
    underpowered=False,
    stage_b_verdict="FAIL",
    delta1_verdict="FAIL",
    metrics={"auc": 0.4, "dsr": 0.5},
)


def _hyp(edge_id: str) -> Hypothesis:
    return Hypothesis(
        hypothesis_id=f"H-{edge_id}",
        sleeve_id="GEN",
        edge_id=edge_id,
        mechanism="a generated-edge mechanism statement for the durability e2e test",
        as_of=_NOW,
    )


def _campaign(n_study: int, edge_id: str) -> CampaignResult:
    return CampaignResult(
        hypothesis_id=f"H-{edge_id}",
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
                cell_id="c1", signal_id=edge_id, sleeve_id="GEN", verdict="FAIL", p_value=0.4
            )
        ],
        generated=True,
    )


def _committing_increment(repo: Path, cfg_path: Path):
    """An increment seam that mirrors the sole writer: atomic increment + commit
    with the trailer + advance research-evidence (so the high-water belt sees it)."""

    def _inc(*, grid_size: int, edge_id: str = "", correlation_id: str = "") -> int:
        manifest = _manifest_of(repo)
        new_count = gm.increment_manifest(
            manifest,
            grid_size=grid_size,
            now=_NOW,
            edge_id=edge_id,
            correlation_id=correlation_id,
            config_path=cfg_path,
        )
        rel = "optionsr_logs/generated_trial_manifest.json"
        _git(repo, "add", rel)
        _git(repo, "commit", "-q", "-m", f"generated-trial: n={new_count}\n\n{_TRAILER}", "--", rel)
        _git(repo, "update-ref", "refs/heads/research-evidence", "HEAD")
        return new_count

    return _inc


def _e2e_cfg(tmp_path: Path, repo: Path, *, n_study: int, edge_id: str) -> LoopConfig:
    cfg_path = repo / "config" / "generated_multiplicity.yaml"
    return LoopConfig(
        hypothesis_agent=_StubAgent(_hyp(edge_id)),  # type: ignore[arg-type]
        campaign_runner=_StubRunner(_campaign(n_study, edge_id)),  # type: ignore[arg-type]
        reviewers={r: _StubReviewer() for r in ("auditor", "tester", "risk")},
        promote_fn=lambda **k: None,
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        ),
        backlog=[edge_id],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: _FAIL,
        cid_factory=lambda: "CAMP-gen",
        now_fn=lambda: _NOW,
        generated_family_count_fn=lambda grid: gm.family_count_including(
            _manifest_of(repo), grid, config_path=cfg_path, repo_root=repo
        ),
        generated_trial_increment_fn=_committing_increment(repo, cfg_path),
    )


def test_two_cycle_e2e_persists_floors_then_halts_on_reset(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()

    # Cycle 1: a generated grid-40 campaign. Gate sees 40; manifest -> 40 configs.
    # (Distinct generated edge ids across cycles — each generative proposal is its
    # own edge — so a FAIL burial never dedups the next cycle via the cemetery.)
    out1 = run_cycle(_e2e_cfg(tmp_path, repo, n_study=40, edge_id="EDGE-GEN-049-001"))
    assert out1.stage == "gate_fail"
    assert json.loads(_manifest_of(repo).read_text())["n_configurations"] == 40

    # Cycle 2: a generated grid-5 campaign. The persisted family count FLOORS the
    # gate to max(5, 40 + 5) = 45 (the count read counts itself); manifest -> 45.
    seen: list[int] = []
    cfg2 = _e2e_cfg(tmp_path, repo, n_study=5, edge_id="EDGE-GEN-049-002")
    cfg2.gate_fn = lambda c: (seen.append(c.n_study), _FAIL)[1]  # type: ignore[assignment]
    out2 = run_cycle(cfg2)
    assert out2.stage == "gate_fail"
    assert seen == [45]  # the floor bit: grid-5 deflated to the cumulative family count
    assert json.loads(_manifest_of(repo).read_text())["n_configurations"] == 45

    # Simulate the activation-time risk: a `git reset --hard` to before any
    # generated trial rewinds HEAD + the working-tree manifest to empty, but
    # refs/heads/research-evidence still witnesses 45 configurations.
    _git(repo, "reset", "--hard", base)
    assert not _manifest_of(repo).exists()

    # Cycle 3: the read-before-gate belt detects working-tree(0) < committed(45)
    # and the loop HALTS with a CRITICAL anomaly instead of gating a generated
    # edge against a collapsed n_study floor. No silent under-deflation.
    cfg3 = _e2e_cfg(tmp_path, repo, n_study=5, edge_id="EDGE-GEN-049-003")
    out3 = run_cycle(cfg3)
    assert out3.stage == "halted"
    assert out3.halt_reason is not None and "regressed" in out3.halt_reason
    assert cfg3.controls.anomaly.should_halt()
    crit = [e for e in cfg3.controls.anomaly.events if e["critical"] == "True"]
    assert crit and crit[-1]["kind"] == "generated_manifest_reset"
    # Fail-closed: the manifest was NOT written/advanced during the halted cycle.
    assert not _manifest_of(repo).exists()
