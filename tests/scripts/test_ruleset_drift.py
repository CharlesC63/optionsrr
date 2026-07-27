"""ARCH-9: the committed branch-protection ruleset export mirrors the enforced
governance state, and the drift detector is non-vacuous.

The live ruleset ``main-protection`` (id ``16496621``) is verified against the
in-repo export by ``scripts/ci/check_ruleset_drift.py`` at session start / on a
schedule (reading a ruleset needs an admin token the default CI ``GITHUB_TOKEN``
lacks — see ARCH-1). This test needs NO network: it pins the committed export's
invariants so it can't be silently weakened, and proves the pure diff + the CLI
exit contract catch drift.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
from types import ModuleType

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "ci" / "check_ruleset_drift.py"
_EXPORT = _REPO / "docs" / "architecture" / "rulesets" / "main-protection.json"

#: The 19 required status checks the live ruleset pins. Adding/removing one is
#: governance drift.
#:
#: Widened 9 -> 19 on 2026-07-27 (governance-perimeter remediation, operator
#: authority granted in-session). Before that, 11 of 20 checks RAN on every PR
#: but did not block a merge — including ``secret_scan``, so a PR leaking a
#: credential merged on red. That single fact carries this change.
#:
#: DELIBERATELY EXCLUDED, both because a required check that cannot fail is
#: worse than an absent one — it manufactures assurance:
#:   * ``evidence_chain`` — evidence_chain.yml carries BOTH
#:     ``continue-on-error: true`` and ``python scripts/verify_evidence_chain.py
#:     || true``, so it is structurally incapable of failing on any input. It
#:     may be added only after those are removed AND it is observed genuinely
#:     green on real PRs (now possible: the preregs it resolves are committed).
#:   * ``check write_scope against charter`` (quant_write_scope.yml, job name at
#:     :14 — NOT the workflow-level ``quant-write-scope`` at :1) — DEFERRED, not
#:     rejected. quant_write_scope.yml:31 skips any branch not matching
#:     ``^quant/<id>$``; no ``quant/*`` branch and no ``quants/<id>/charter.yaml``
#:     exists, so it is green-by-construction on 100% of PRs today. Unlike
#:     evidence_chain it is population-empty, not structurally unfailable: it
#:     fails correctly on the input it was written for, and that input has never
#:     occurred. LOCK-041 §D3 mandates it by name, so this deferral leaves that
#:     mandate UNMET and is recorded as doctrinal debt. Trigger to require it:
#:     the first live charter, in the same PR that creates it.
#:
#: Honest note on what this set is worth: 13 of the 19 assert against PR content.
#: Three (registry_guard, trial_manifest_guard, generated_trial_manifest_guard)
#: authenticate a sole-writer claim by grepping the commit message for a typeable
#: trailer and never inspect the diff. ``guild_hook`` runs the guild-check unit
#: tests and never evaluates the PR's own changed paths (LOCK-040 am-003 §A1
#: states this verbatim), so requiring it does NOT make the swarm firewall bind.
#: ``ship-rule`` cannot fail until its submitted-evidence gate lands. And
#: ``bypass_actors`` retains RepositoryRole 5 / ``bypass_mode: always``, so a red
#: required check converts a silent red into a deliberate, auditable bypass —
#: it is not a bar on the merger.
_EXPECTED_CONTEXTS = {
    "autonomy_test_label_guard",
    "contract-compat",
    "generated_trial_manifest_guard",
    "guild_hook",
    "import_linter",
    "lint-doctrine-numbering",
    "lint-doctrine-promotion",
    "lock-ledger-disk-sync",
    "lock-ratification-completeness",
    "lock_integrity",
    "lock_manifest_history",
    "per_ticker_guard",
    "promo_branch_guard",
    "pytest",
    "registry_guard",
    "secret_scan",
    "ship-rule",
    "trial_manifest_guard",
    "universe_lock",
}


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_ruleset_drift_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _export() -> dict:
    return json.loads(_EXPORT.read_text(encoding="utf-8"))


def test_export_present_and_wellformed() -> None:
    assert _EXPORT.is_file(), f"missing canonical ruleset export at {_EXPORT}"
    d = _export()
    assert d["id"] == 16496621
    assert d["name"] == "main-protection"
    assert d["enforcement"] == "active"
    assert d["target"] == "branch"


def test_export_pins_the_enforced_governance_state() -> None:
    """These are the promotion-flow guarantees; weakening any of them is drift."""
    d = _export()
    assert d["conditions"]["ref_name"]["include"] == ["refs/heads/main"]

    rules = d["rules"]
    assert rules["required_linear_history"] is True
    assert rules["non_fast_forward"] is True  # no force-push
    assert rules["deletion"] is True  # no branch deletion

    rsc = rules["required_status_checks"]
    assert rsc["strict_required_status_checks_policy"] is True
    assert set(rsc["contexts"]) == _EXPECTED_CONTEXTS
    assert rsc["contexts"] == sorted(rsc["contexts"]), "contexts must be sorted (stable)"

    pr = rules["pull_request"]
    assert sorted(pr["allowed_merge_methods"]) == ["rebase", "squash"]
    assert pr["required_approving_review_count"] == 0  # self-review impossible (ARCH-S2)

    # Sole bypass actor = admin RepositoryRole, always (ARCH-S1 structural residual).
    assert d["bypass_actors"] == [
        {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}
    ]


def test_projection_normalizes_raw_payload() -> None:
    """project() turns a raw API payload (rules as LIST) into the sorted export."""
    mod = _load()
    raw = {
        "id": 1,
        "name": "x",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/main"], "exclude": []}},
        "rules": [
            {"type": "deletion"},
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": True,
                    "do_not_enforce_on_create": False,
                    "required_status_checks": [{"context": "b"}, {"context": "a"}],
                },
            },
        ],
        "bypass_actors": [],
    }
    proj = mod.project(raw)
    assert isinstance(proj["rules"], dict)
    assert proj["rules"]["deletion"] is True
    assert proj["rules"]["non_fast_forward"] is False  # absent rule -> False
    assert proj["rules"]["required_status_checks"]["contexts"] == ["a", "b"]  # sorted


def test_drift_detector_is_non_vacuous() -> None:
    """The pure diff returns [] for identical projections and flags every kind of
    governance weakening."""
    mod = _load()
    committed = _export()
    assert mod.diff_projections(committed, copy.deepcopy(committed)) == []

    drop_check = copy.deepcopy(committed)
    drop_check["rules"]["required_status_checks"]["contexts"].remove("pytest")
    assert mod.diff_projections(committed, drop_check), "dropping a required check not flagged"

    weaken_linear = copy.deepcopy(committed)
    weaken_linear["rules"]["required_linear_history"] = False
    assert mod.diff_projections(committed, weaken_linear), "weakened linear history not flagged"

    add_bypass = copy.deepcopy(committed)
    add_bypass["bypass_actors"].append(
        {"actor_id": 99, "actor_type": "Integration", "bypass_mode": "always"}
    )
    assert mod.diff_projections(committed, add_bypass), "new bypass actor not flagged"


def test_cli_exit_codes(monkeypatch) -> None:
    """main(): 0 on match, 1 on drift, 2 when the live ruleset cannot be fetched."""
    mod = _load()
    committed = _export()

    # Treat the fetched payload as already-projected so we isolate main()'s
    # control flow from project() (covered separately above).
    monkeypatch.setattr(mod, "project", lambda raw: raw)

    monkeypatch.setattr(mod, "fetch_live", lambda repo, rid: copy.deepcopy(committed))
    assert mod.main([]) == 0

    drift = copy.deepcopy(committed)
    drift["rules"]["required_status_checks"]["contexts"].remove("pytest")
    monkeypatch.setattr(mod, "fetch_live", lambda repo, rid: drift)
    assert mod.main([]) == 1

    def _boom(repo: str, rid: int) -> dict:
        raise RuntimeError("gh unavailable")

    monkeypatch.setattr(mod, "fetch_live", _boom)
    assert mod.main([]) == 2
