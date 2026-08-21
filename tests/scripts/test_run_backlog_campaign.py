"""Hermetic tests for the F6 admitted-backlog dispatcher (run_backlog_campaign.py).

FIFTY_DOLLAR_POSTMORTEM_2026-08-06 FIX 2: 18 edges (12 admitted generated + 6
runnable curated) permanently fence the trigger surface yet are unreachable by
any in-loop path — the retest queue is a skip set with no dispatcher, and
memo_submit rejects their ids/triggers. The dispatcher generalizes the
run_retest_campaign.py precedent to any admitted backlog edge at $0 LLM.

These tests cover only the DETERMINISTIC resolution/refusal layer: id
resolution from the durable records, the fail-closed window_covered gap
refusal, the exact-Hypothesis reconstruction (golden dict), and the
governance guards. The run_cycle dispatch itself is the operator's act (it
CHARGES A TRIAL) and is never exercised here.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

from optionsr.agents.research import generated_hypothesis as gh
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.hypothesis import spec_to_params

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "research" / "run_backlog_campaign.py"

_DISC = (dt.date(2016, 7, 5), dt.date(2025, 2, 14))
_OOS = (dt.date(2025, 4, 21), dt.date(2026, 4, 20))

_FIXTURE_MECH = (
    "Longer-tenor ATM vol on liquid ETFs is bid by mandate-constrained hedgers who must roll "
    "protection regardless of price; the marginal seller harvests the roll premium. It persists "
    "because the hedging demand is inelastic and the counter-position carries left-tail risk. "
    "Falsifiable: conditional post-cost expectancy of defined-risk short spreads is positive."
)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_backlog_campaign_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_generated_fixtures(tmp_path: Path) -> tuple[Path, Path]:
    """The durable pair of records a GEN edge dispatch rebuilds from:

    * ``generated_edges.json`` — the admitted-edge registry
      (``append_generated_registry`` shape: trigger identity, grid, structure,
      universe — VERBATIM);
    * the ``EDGE_BACKLOG.md`` generated section — written here through the
      REAL admission writer (``gh.append_edge_backlog``) so the dispatcher's
      parser is pinned to the actual production format (title / family /
      mechanism / sample target).
    """
    registry = tmp_path / "generated_edges.json"
    registry.write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "admitted_at": "2026-08-01T12:00:00Z",
                        "correlation_id": "QNT-fixture",
                        "dataset": "iv_surface",
                        "edge_id": "GEN-test-backlog-pcs-01",
                        "structure": "put_credit_vertical",
                        "trigger_column": "atm_iv_60d",
                        "trigger_op": ">=",
                        "trigger_threshold_grid": [0.28, 0.3],
                        "universe": ["SPY", "QQQ"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    backlog_md = tmp_path / "EDGE_BACKLOG.md"
    proposal = gh.GeneratedEdgeProposal(
        edge_id="GEN-test-backlog-pcs-01",
        title="Backlog dispatch fixture edge",
        family="vol_pricing",
        mechanism=_FIXTURE_MECH,
        dataset="iv_surface",
        trigger_column="atm_iv_60d",
        trigger_op=">=",
        trigger_threshold_grid=(0.28, 0.3),
        structure="put_credit_vertical",
        universe=("SPY", "QQQ"),
        sample_target=400,
        expected_events_per_year=(10.0, 40.0),
    )
    gh.append_edge_backlog(
        backlog_md,
        proposal,
        correlation_id="QNT-fixture",
        now=dt.datetime(2026, 8, 1, 12, 0, tzinfo=dt.UTC),
    )
    return registry, backlog_md


def _coverage_registry(tmp_path: Path, *, open_gap_dataset: str | None = None) -> Path:
    """A gap registry where iv_surface + cores are KNOWN (closed history) and
    optionally one dataset carries an OPEN gap overlapping the windows."""
    gaps = [
        {
            "id": "iv-surface-history",
            "dataset": "iv_surface",
            "status": "closed",
            "gap_start": "2026-06-25",
            "gap_end": "2026-07-31",
            "tickers": "*",
        },
        {
            "id": "cores-history",
            "dataset": "cores",
            "status": "closed",
            "gap_start": "2024-07-01",
            "gap_end": "2024-12-31",
            "tickers": "*",
        },
    ]
    if open_gap_dataset is not None:
        gaps.append(
            {
                "id": f"{open_gap_dataset}-open",
                "dataset": open_gap_dataset,
                "status": "open",
                "gap_start": "2020-01-01",
                "gap_end": "2020-06-30",
                "tickers": "*",
            }
        )
    path = tmp_path / "data_coverage.yaml"
    import yaml

    path.write_text(yaml.safe_dump({"last_updated": "2026-08-06", "gaps": gaps}), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# refusal: unknown ids (fail-closed — the dispatcher runs ONLY admitted edges)
# ---------------------------------------------------------------------------


def test_unknown_ids_are_refused(tmp_path: Path) -> None:
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    with pytest.raises(mod.BacklogDispatchError, match="not an admitted generated edge"):
        mod.resolve_edge_spec(
            "GEN-never-admitted-01", registry_path=registry, backlog_md_path=backlog_md
        )
    with pytest.raises(mod.BacklogDispatchError, match="not in the curated EDGE_SPECS"):
        mod.resolve_edge_spec("EDGE-99-nope", registry_path=registry, backlog_md_path=backlog_md)
    with pytest.raises(mod.BacklogDispatchError, match="unrecognized edge id"):
        mod.resolve_edge_spec("H1-something", registry_path=registry, backlog_md_path=backlog_md)


def test_registry_entry_without_backlog_block_is_refused(tmp_path: Path) -> None:
    """A GEN id must be VERBATIM-reconstructable from BOTH durable records;
    a missing/renamed backlog section fails closed, never guesses."""
    mod = _load()
    registry, _backlog_md = _write_generated_fixtures(tmp_path)
    with pytest.raises(mod.BacklogDispatchError, match="EDGE_BACKLOG"):
        mod.resolve_edge_spec(
            "GEN-test-backlog-pcs-01",
            registry_path=registry,
            backlog_md_path=tmp_path / "absent_backlog.md",
        )


def test_blocked_curated_edge_is_refused(tmp_path: Path) -> None:
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    with pytest.raises(mod.BacklogDispatchError, match="blocked"):
        mod.resolve_edge_spec(
            "EDGE-03-termstructure-calendar", registry_path=registry, backlog_md_path=backlog_md
        )


# ---------------------------------------------------------------------------
# refusal: open overlapping gap (reuse window_covered — fail-closed)
# ---------------------------------------------------------------------------


def test_gap_open_edge_is_refused(tmp_path: Path) -> None:
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    spec = mod.resolve_edge_spec(
        "GEN-test-backlog-pcs-01", registry_path=registry, backlog_md_path=backlog_md
    )
    open_registry = _coverage_registry(tmp_path, open_gap_dataset="iv_surface")
    reason = mod.coverage_refusal(spec, _DISC, _OOS, registry_path=open_registry)
    assert reason is not None
    assert "iv_surface" in reason
    # window_covered is FAIL-CLOSED: a dataset the registry's gap section has
    # never described is refused too — nothing dispatches by silence.
    unknown_registry = _coverage_registry(tmp_path)
    curated = mod.resolve_edge_spec(
        "EDGE-01-ivfcst-revert-short", registry_path=registry, backlog_md_path=backlog_md
    )
    assert curated.dataset == "monies_forecast"  # absent from the fixture gaps
    reason = mod.coverage_refusal(curated, _DISC, _OOS, registry_path=unknown_registry)
    assert reason is not None
    assert "monies_forecast" in reason


def test_covered_edge_passes_the_gap_check(tmp_path: Path) -> None:
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    spec = mod.resolve_edge_spec(
        "GEN-test-backlog-pcs-01", registry_path=registry, backlog_md_path=backlog_md
    )
    covered_registry = _coverage_registry(tmp_path)  # iv_surface known, no open gap
    assert mod.coverage_refusal(spec, _DISC, _OOS, registry_path=covered_registry) is None


# ---------------------------------------------------------------------------
# the exact Hypothesis (golden dict)
# ---------------------------------------------------------------------------


def test_known_covered_generated_edge_constructs_the_exact_hypothesis(tmp_path: Path) -> None:
    """Golden pin: the rebuilt Hypothesis is byte-exact against the durable
    records — params in the spec_to_params shape (the same constructor the
    production admission path uses), mechanism VERBATIM from the backlog
    block, deterministic hypothesis_id, sleeve==edge id."""
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    spec = mod.resolve_edge_spec(
        "GEN-test-backlog-pcs-01", registry_path=registry, backlog_md_path=backlog_md
    )
    now = dt.datetime(2026, 8, 7, 9, 0, tzinfo=dt.UTC)
    hyp = mod.build_backlog_hypothesis(spec, now=now)

    golden_params = {
        "edge_id": "GEN-test-backlog-pcs-01",
        "family": "vol_pricing",
        "readiness": "runnable",
        "dataset": "iv_surface",
        "trigger_column": "atm_iv_60d",
        "trigger_op": ">=",
        "trigger_threshold": None,
        "trigger": "iv_surface.atm_iv_60d >= grid[0.28, 0.3]",
        "structure": "put_credit_vertical",
        "confirmation": "(generated edge — no confirmation declared)",
        "stops": "(generated edge — sim's own hold/exit semantics)",
        "sample_target": 400,
        "universe": ["SPY", "QQQ"],
        "trigger_threshold_grid": [0.28, 0.3],
        "generated": True,
        "title": "Backlog dispatch fixture edge",
    }
    assert hyp.params == golden_params
    assert hyp.mechanism == _FIXTURE_MECH
    assert hyp.sleeve_id == hyp.edge_id == "GEN-test-backlog-pcs-01"
    expected_id = f"H-{hashlib.sha256(b'GEN-test-backlog-pcs-01').hexdigest()[:8]}-BACKLOG"
    assert hyp.hypothesis_id == expected_id
    assert hyp.as_of == now


def test_curated_edge_params_match_the_production_constructor(tmp_path: Path) -> None:
    """EDGE-NN ids resolve from the curated EDGE_SPECS table and flatten
    through the SAME spec_to_params the curated proposer uses."""
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    spec = mod.resolve_edge_spec(
        "EDGE-02-ivpctile-extreme-short", registry_path=registry, backlog_md_path=backlog_md
    )
    assert spec is spec_for("EDGE-02-ivpctile-extreme-short")
    hyp = mod.build_backlog_hypothesis(spec, now=dt.datetime(2026, 8, 7, 9, 0, tzinfo=dt.UTC))
    assert hyp.params == spec_to_params(spec)
    assert hyp.mechanism == spec.mechanism
    assert hyp.sleeve_id == hyp.edge_id == "EDGE-02-ivpctile-extreme-short"


# ---------------------------------------------------------------------------
# governance guards (the run_retest_campaign.py seams, testable)
# ---------------------------------------------------------------------------


def test_worktree_guard_refuses_this_checkout() -> None:
    """This suite runs INSIDE an isolated worktree in CI-of-the-fix itself is
    not guaranteed — so pin both directions against explicit paths."""
    mod = _load()
    assert mod._worktree_refusal(Path("/repo/.claude/worktrees/wt-1/scripts")) is not None
    assert mod._worktree_refusal(Path("/Users/op/Documents/Projects/optionsrr")) is None


def test_main_refuses_api_key_and_worktree_before_any_resolution(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    mod = _load()

    def _boom(*_a: object, **_kw: object) -> object:
        raise AssertionError("refusals must precede edge resolution")

    monkeypatch.setattr(mod, "resolve_edge_spec", _boom)
    # worktree guard first
    monkeypatch.setattr(mod, "_worktree_refusal", lambda repo=None: "worktree refusal (test)")
    assert mod.main(["--edge-id", "GEN-x"]) == 2
    # then the $0 contract: ANTHROPIC_API_KEY must be unset
    monkeypatch.setattr(mod, "_worktree_refusal", lambda repo=None: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert mod.main(["--edge-id", "GEN-x"]) == 2
    err = capsys.readouterr().err
    assert "ANTHROPIC_API_KEY" in err


def test_blocked_operator_system_seed_is_refused_naming_the_blanks(tmp_path: Path) -> None:
    """P0 fix (f) — the three new system seeds land with OPERATOR-SETS blanks
    and a BLOCKED_OPERATOR readiness that the dispatcher refuses fail-closed:
    a registered system CANNOT make an operator-pending seed dispatchable
    (D6.1 — the numbers are the operator's to set, and dispatching frozen
    defaults instead would charge a permanent trial on an untaught variant)."""
    mod = _load()
    registry, backlog_md = _write_generated_fixtures(tmp_path)
    for edge_id in (
        "EDGE-16-true-momentum-system",
        "EDGE-17-monster-momo-system",
        "EDGE-18-tenx-system",
    ):
        with pytest.raises(mod.BacklogDispatchError, match="OPERATOR-SETS"):
            mod.resolve_edge_spec(edge_id, registry_path=registry, backlog_md_path=backlog_md)


# ---------------------------------------------------------------------------
# the managed-dispatch seam (R1; SESSION-28 handoff audit finding — task #10a)
# ---------------------------------------------------------------------------


def test_parse_args_managed_defaults_false() -> None:
    mod = _load()
    assert mod._parse_args(["--edge-id", "EDGE-15-weekly-wires-system"]).managed is False
    assert mod._parse_args(["--edge-id", "EDGE-15-weekly-wires-system", "--managed"]).managed


def test_managed_dispatch_params_resolves_the_ruled_policy() -> None:
    """The dispatcher loads the RULED policy for the spec's system verbatim
    from config/exit_policies.yaml — the same loader + canonicalization the
    runner and the artifact use (single source, zero mirrored values)."""
    from optionsr.agents.research.exit_policies import load_exit_policy_dict

    mod = _load()
    resolved = mod.managed_dispatch_params(spec_for("EDGE-15-weekly-wires-system"))
    expected_dict, expected_sha = load_exit_policy_dict("weekly_wires")
    assert resolved.system == "weekly_wires"
    assert resolved.policy_dict == expected_dict
    assert resolved.policy_sha256 == expected_sha


def test_managed_hypothesis_params_register_policy_and_flag() -> None:
    """params managed:true + the exit_policy dict ride the Hypothesis, so the
    prereg registers policy+hash BEFORE dispatch and the runner's B2 identity
    reconciliation passes (declared == config, verbatim)."""
    from optionsr.agents.research.exit_policies import load_exit_policy_dict

    mod = _load()
    spec = spec_for("EDGE-13-squeeze-ultra-system")
    now = dt.datetime(2026, 8, 14, 9, 0, tzinfo=dt.UTC)
    hyp = mod.build_backlog_hypothesis(
        spec, now=now, managed_policy=mod.managed_dispatch_params(spec)
    )
    assert hyp.params["managed"] is True
    assert hyp.params["exit_policy"] == load_exit_policy_dict("squeeze_ultra")[0]
    # The seam ADDS exactly its two keys; everything else stays byte-identical
    # to the unmanaged construction (the file's conditional-emission rule).
    unmanaged = mod.build_backlog_hypothesis(spec, now=now).params
    assert "managed" not in unmanaged and "exit_policy" not in unmanaged
    assert {k: v for k, v in hyp.params.items() if k not in ("managed", "exit_policy")} == (
        unmanaged
    )


def test_managed_dispatch_refuses_a_non_system_dataset() -> None:
    """Fail-closed BEFORE any prereg/trial side effect: a lake dataset
    resolves no system id, so there is no ruled policy to register."""
    mod = _load()
    with pytest.raises(mod.BacklogDispatchError, match="system"):
        mod.managed_dispatch_params(spec_for("EDGE-02-ivpctile-extreme-short"))


def test_managed_dispatch_refuses_an_unruled_system() -> None:
    """EDGE-17 monster_momo has NO ruled exit policy — the dispatcher refuses
    instead of dispatching a campaign doomed to blocked_on_engine (and never
    invents a policy: D6.1). (Moved off EDGE-14 when raf_full's policy was
    ruled — SESSION-30 add.9 ruling 4.)"""
    mod = _load()
    # Verifier fix (mutation M10) preserved: pin the DISPATCHER'S OWN naming
    # of the system. The chained {exc} interpolates the loader's KeyError,
    # which also names the system — so the pin targets the dispatcher's
    # distinct phrasing ("... in config/exit_policies.yaml", vs the loader's
    # "... in policies (config/...)").
    with pytest.raises(
        mod.BacklogDispatchError,
        match=r"for system 'monster_momo' in config/exit_policies\.yaml",
    ):
        mod.managed_dispatch_params(spec_for("EDGE-17-monster-momo-system"))


def test_managed_dispatch_resolves_the_ruled_raf_full_policy() -> None:
    """SESSION-30 add.9 ruling 4 (operator-selected, D6.1): raf_full's ruled
    pure-ATR-proxy policy resolves for EDGE-14 — system id, the verbatim
    operator-set dict pinned VALUE-BY-VALUE, and the sha256 the B2 prereg
    registration will carry. The 21-EMA half-off leg is transcribed as its
    ruled +1.0-ATR PROXY; no stop rule (the deck prints none)."""
    mod = _load()
    policy = mod.managed_dispatch_params(spec_for("EDGE-14-raf-full-system"))
    assert policy.system == "raf_full"
    assert policy.policy_dict["reference_lots"] == 2
    assert policy.policy_dict["favorable_direction"] == 1
    assert policy.policy_dict["rules"] == [
        {"kind": "atr_target", "atr_period": 14, "atr_multiple": 1.0, "lots": 1},
        {"kind": "atr_target", "atr_period": 14, "atr_multiple": 2.0, "lots": 1},
    ]
    assert len(policy.policy_sha256) == 64


def test_managed_dispatch_refuses_an_unsupported_structure() -> None:
    """The runner's managed-entry mapping covers _MANAGED_STRUCTURES only;
    the dispatcher mirrors that refusal pre-dispatch via the SAME set."""
    mod = _load()
    spec = dataclasses.replace(spec_for("EDGE-15-weekly-wires-system"), structure="iron_condor")
    with pytest.raises(mod.BacklogDispatchError, match="structure"):
        mod.managed_dispatch_params(spec)


def test_main_refuses_a_managed_non_system_edge_before_any_side_effect(monkeypatch, capsys) -> None:
    """--managed on a non-system edge REFUSES (exit 2) after spec resolution
    but BEFORE windows/coverage/activity-log/prereg — no side effect lands."""
    mod = _load()
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(mod, "_worktree_refusal", lambda repo=None: None)

    def _boom(*_a: object, **_kw: object) -> object:
        raise AssertionError("managed refusal must precede the coverage/window path")

    monkeypatch.setattr(mod, "coverage_refusal", _boom)
    assert mod.main(["--edge-id", "EDGE-02-ivpctile-extreme-short", "--managed"]) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and "managed" in err.lower()


def test_dispatch_detail_discloses_the_managed_policy() -> None:
    """The activity-ledger detail line names the managed dispatch, its system,
    and the policy sha256 (the disclosure rides the ledger row); the
    unmanaged detail stays byte-identical to the pre-seam wording."""
    mod = _load()
    spec = spec_for("EDGE-15-weekly-wires-system")
    managed = mod.managed_dispatch_params(spec)
    detail = mod._dispatch_detail(spec, _DISC, _OOS, managed)
    assert "MANAGED dispatch" in detail
    assert "weekly_wires" in detail
    assert managed.policy_sha256 in detail
    # Review fix (registration lens): the ledger row is written BEFORE
    # run_cycle, which can halt before the prereg exists — the disclosure
    # must state what params DECLARE (true at write time), never assert a
    # registration that has not happened yet.
    assert "registered in the prereg BEFORE dispatch" not in detail
    assert "params declare" in detail
    assert "at campaign start" in detail
    assert "MANAGED" not in mod._dispatch_detail(spec, _DISC, _OOS, None)


def test_managed_dispatch_refuses_an_unbuildable_policy(tmp_path: Path) -> None:
    """Review fix (both lenses): a policy that LOADS but cannot BUILD (unknown
    rule kind / zero rules) must refuse at the dispatcher — never after the
    prereg side effect ('a doomed managed campaign never writes a prereg')."""
    mod = _load()
    bad = tmp_path / "exit_policies.yaml"
    bad.write_text(
        "policies:\n"
        "  weekly_wires:\n"
        "    reference_lots: 1\n"
        "    favorable_direction: 1\n"
        "    rules:\n"
        "      - kind: proft_target\n"  # typo'd kind: loads, cannot build
        "        fraction: 0.80\n",
        encoding="utf-8",
    )
    with pytest.raises(mod.BacklogDispatchError, match="proft_target"):
        mod.managed_dispatch_params(spec_for("EDGE-15-weekly-wires-system"), config_path=bad)


def test_managed_dispatch_refuses_an_unbuildable_sensitivity_policy(tmp_path: Path) -> None:
    """The runner builds the sensitivity policy OUTSIDE its KeyError catch, so
    a malformed sensitivity entry would crash mid-run — the dispatcher
    pre-flights it too (absent stays fine: KeyError -> no sensitivity leg)."""
    mod = _load()
    bad = tmp_path / "exit_policies.yaml"
    bad.write_text(
        "policies:\n"
        "  weekly_wires:\n"
        "    reference_lots: 1\n"
        "    favorable_direction: 1\n"
        "    rules:\n"
        "      - kind: profit_target\n"
        "        fraction: 0.80\n"
        "sensitivity_policies:\n"
        "  weekly_wires:\n"
        "    reference_lots: 1\n"
        "    favorable_direction: 1\n"
        "    rules:\n"
        "      - kind: not_a_rule\n",
        encoding="utf-8",
    )
    with pytest.raises(mod.BacklogDispatchError, match="not_a_rule"):
        mod.managed_dispatch_params(spec_for("EDGE-15-weekly-wires-system"), config_path=bad)


def test_managed_dispatch_refuses_a_missing_or_malformed_config(tmp_path: Path) -> None:
    """Review fix (engineering lens): ExitPolicyConfigError becomes the clean
    fail-closed refusal (exit-2 REFUSED path), never a raw traceback."""
    mod = _load()
    spec = spec_for("EDGE-15-weekly-wires-system")
    with pytest.raises(mod.BacklogDispatchError, match="exit-policy config"):
        mod.managed_dispatch_params(spec, config_path=tmp_path / "absent.yaml")
    malformed = tmp_path / "malformed.yaml"
    malformed.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(mod.BacklogDispatchError, match="exit-policy config"):
        mod.managed_dispatch_params(spec, config_path=malformed)


# --- audit wf_5fba81c9 follow-up: the dispatcher takes the tick's cycle lock --


def _lockable_main(monkeypatch):
    """Load the script with the environment guards stubbed for a main() run."""
    mod = _load()
    monkeypatch.setattr(mod, "_worktree_refusal", lambda repo=None: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return mod


def test_lock_refusal_precedes_windows_activity_and_cycle(monkeypatch) -> None:
    """A lock held by a live pid refuses the dispatch BEFORE window
    resolution, the activity row, and run_cycle — mirror of the tick's
    SKIPPED_LOCKED, zero side effects (the script's refusal doctrine)."""
    import sys as _sys
    from types import ModuleType as _Mod

    mod = _lockable_main(monkeypatch)
    monkeypatch.setattr(
        mod,
        "acquire_dispatch_cycle_lock",
        lambda **_kw: (None, "cycle lock held by live pid 4242: X"),
    )
    poisoned = _Mod("run_loop_cycle")

    def _boom() -> None:
        raise AssertionError("window resolution reached past a lock refusal")

    poisoned._loop_windows = _boom
    poisoned.build_loop_config = _boom
    monkeypatch.setitem(_sys.modules, "run_loop_cycle", poisoned)
    import optionsr.lib.activity_log as _al

    activity_calls: list = []
    monkeypatch.setattr(_al, "log_activity", lambda *a, **k: activity_calls.append(a))
    assert mod.main(["--edge-id", "EDGE-13-squeeze-ultra-system"]) == 2
    assert activity_calls == []


def test_lease_is_held_across_run_cycle_and_always_released(monkeypatch) -> None:
    """The lease wraps run_cycle (held while the cycle runs) and releases on
    the way out — success AND raise paths both release (a leaked lock would
    SKIPPED_LOCKED every future tick until manual cleanup)."""
    import sys as _sys
    from types import ModuleType as _Mod
    from types import SimpleNamespace

    mod = _lockable_main(monkeypatch)
    state = {"released": 0, "held_during_cycle": None}

    class _Lease:
        def release(self) -> None:
            state["released"] += 1

    monkeypatch.setattr(mod, "acquire_dispatch_cycle_lock", lambda **_kw: (_Lease(), None))
    monkeypatch.setattr(mod, "coverage_refusal", lambda *a, **k: None)
    stub = _Mod("run_loop_cycle")
    stub._loop_windows = lambda: SimpleNamespace(discovery=_DISC, oos=_OOS)
    stub.build_loop_config = lambda **kw: {"cfg": "stub"}
    monkeypatch.setitem(_sys.modules, "run_loop_cycle", stub)
    import optionsr.agents.research.loop as _loop
    import optionsr.lib.activity_log as _al

    monkeypatch.setattr(_al, "log_activity", lambda *a, **k: None)

    def _fake_run_cycle(_cfg):
        state["held_during_cycle"] = state["released"] == 0
        return SimpleNamespace(stage="stub-ok", correlation_id="CAMP-STUB")

    monkeypatch.setattr(_loop, "run_cycle", _fake_run_cycle)
    assert mod.main(["--edge-id", "EDGE-13-squeeze-ultra-system"]) == 0
    assert state["held_during_cycle"] is True
    assert state["released"] == 1

    # The raise path releases too.
    state["released"] = 0

    def _raising_run_cycle(_cfg):
        raise RuntimeError("cycle exploded")

    monkeypatch.setattr(_loop, "run_cycle", _raising_run_cycle)
    with pytest.raises(RuntimeError, match="cycle exploded"):
        mod.main(["--edge-id", "EDGE-13-squeeze-ultra-system"])
    assert state["released"] == 1
