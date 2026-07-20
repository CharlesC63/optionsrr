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

#: The 9 required status checks the live ruleset pins (LOCK-041 + the
#: promo_branch_guard follow-up). Adding/removing one is governance drift.
_EXPECTED_CONTEXTS = {
    "contract-compat",
    "import_linter",
    "lock_integrity",
    "per_ticker_guard",
    "promo_branch_guard",
    "pytest",
    "registry_guard",
    "ship-rule",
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
