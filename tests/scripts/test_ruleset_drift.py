"""ARCH-9: the committed branch-protection ruleset export mirrors the enforced
governance state, and the drift detector is non-vacuous.

The live ruleset ``main-protection`` (id ``16496621``) is compared against the
in-repo export by ``scripts/ci/check_ruleset_drift.py``, which the operator runs
by hand. There is no scheduled or CI consumer: ``grep -rn check_ruleset_drift
.github/`` returns nothing, so no workflow invokes it. The script's own docstring
states the reason at ``scripts/ci/check_ruleset_drift.py:12-14`` — reading a
ruleset needs an admin-scoped token the default CI ``GITHUB_TOKEN`` lacks.

This test needs NO network: it pins the committed export's invariants so it
can't be silently weakened, and proves the pure diff + the CLI exit contract
catch drift.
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

#: The 20 required status-check contexts this export pins. Adding or removing
#: one is governance drift.
#:
#: MERGE ORDER — READ THIS BEFORE BELIEVING THE NUMBER 20. This export was
#: widened from 9 contexts to 20 on 2026-07-27. The live ruleset is changed only
#: by an out-of-band GitHub API ``PUT``, which no PR can contain, so the operator
#: performs that PUT BEFORE this change merges (docs/architecture/promotion_flow.md,
#: "Reconciliation rule"). At the time this comment was written the live ruleset
#: 16496621 still pinned 9 contexts (``updated_at`` 2026-07-13T01:22:47.941-04:00),
#: and ``scripts/ci/check_ruleset_drift.py`` therefore exited 1 against this
#: export, printing a diff whose only content was the 11 added contexts. That is
#: the intended signal of the PUT-first ordering, not a defect. This file asserts
#: only against the committed export; it makes no assertion about the live
#: ruleset.
#:
#: What the 11 additions buy: all 20 contexts already RUN on every PR to main —
#: 19 of the 20 workflows declare ``on: pull_request`` with ``branches: [main]``
#: and ``pytest.yml:3-5`` declares ``pull_request`` with no branch filter — but
#: 11 of them did not BLOCK a merge, ``secret_scan`` among them. No credential is
#: known to have slipped through that gap: as of 2026-07-27, ``success`` was the
#: ONLY conclusion value ``secret_scan`` had ever recorded. No run COUNT is pinned
#: here, deliberately — the total grows with every PR, so any integer written down
#: is stale before it is read, and a decayed number inside a CI-enforced file is
#: exactly how a true claim becomes a false one. Reproduce with
#: ``gh api repos/CharlesC63/optionsrr/actions/workflows/secret_scan.yml/runs
#: --paginate --jq '.workflow_runs[].conclusion' | sort | uniq -c``; the claim is
#: that the output has exactly one row and that row reads ``success``.
#:
#: ``check write_scope against charter`` is INCLUDED here, which is what
#: discharges LOCK-041 §D3 (:94-98) — it enumerates the required PR check set and
#: names this workflow, ``2. **NEW: `quant-write-scope`**``, as the quant-specific
#: addition. Pin the JOB name (quant_write_scope.yml:14), NOT the workflow-level
#: ``quant-write-scope`` at :1; the job name is what GitHub reports as the status
#: context. ``grep -Hn '^    name:' .github/workflows/*.yml`` returns exactly that
#: one line, so it is the only workflow in the repo carrying a job-level ``name:``
#: key. Requiring it costs nothing operationally:
#:   * it fires on every PR to main (quant_write_scope.yml:5-7);
#:   * it needs only ``permissions: contents: read`` (:9-10);
#:   * it exits 0 on any head branch not matching
#:     ``^quant/[a-z][a-z0-9_-]{1,30}$`` (:31-34);
#:   * its linter steps are gated by STEP-level ``if:`` (:42, :48, :52), and
#:     ``grep -Hn '^    if:' .github/workflows/*.yml`` returns nothing — no
#:     workflow has a job-level ``if:`` — so the job always runs and always
#:     REPORTS a status, never pending-forever.
#: Observed green on PR #306's branch: run 30294436139, workflow
#: ``quant-write-scope``, headBranch ``fix/strikes-ext-directional-reopen``,
#: conclusion ``success``.
#:
#: NOT REQUIRED, deliberately. There are 22 workflow files; two are absent from
#: the set above.
#:   * ``chaos-replay`` has no ``pull_request`` trigger at all (chaos-replay.yml
#:     :7-11 — ``schedule`` plus ``workflow_dispatch``), so it can never produce a
#:     PR status context and could not be required even in principle.
#:   * ``evidence_chain`` DOES run on every PR to main (evidence_chain.yml:13-15)
#:     but is excluded, because a required check that cannot fail is worse than an
#:     absent one — it manufactures assurance. Its verifier step carries BOTH
#:     ``continue-on-error: true`` (:38) and ``python
#:     scripts/verify_evidence_chain.py || true`` (:41), so no verifier finding can
#:     turn the job red; its checkout / setup-python / ``pip install`` steps
#:     (:24-35) carry no such guard and CAN still fail on infrastructure.
#:     It is also input-starved in CI: its ledger directory
#:     ``optionsr_logs/activity/`` is gitignored (``.gitignore:80``) and has ZERO
#:     tracked files on main, so a CI checkout never has one. Running the verifier
#:     in a clean checkout on 2026-07-27 printed
#:     ``INFO: activity directory not found ... no ledger records to check``,
#:     ``OK[b]: no prereg_committed events found (nothing to check)`` — check (b)
#:     vacuously green — and ``FINDING[a]: manifest n=22 > unique trial_logged
#:     event count=0`` — check (a) red in substance regardless of which preregs are
#:     committed. It may be added only after the ``continue-on-error``/``|| true``
#:     pair is removed AND its ledger input is reachable from a CI checkout.
#:
#: WHAT THE REQUIRED SET DOES AND DOES NOT GATE. No aggregate count is given
#: here: "asserts against PR content" has no sharp boundary (a PR that breaks
#: ``pyproject.toml`` can redden every uv-based job), and a confident number over
#: a fuzzy predicate is worse than none. What follows are the specific limits,
#: each checked against the file it cites.
#:   * ``ship-rule`` does not execute the four-metric gate in CI today. The step
#:     short-circuits ``exit 0`` (ship-rule.yml:90-94) unless ``data/_features``
#:     contains a subdirectory, and ``data/_features`` has ZERO tracked files on
#:     main. Its diff-driven relevance step (:33-49) still runs; what never runs
#:     is ``scripts/compute_ship_metrics.py`` (:100), i.e. the AUC / path-IC /
#:     DSR / Sharpe comparison itself.
#:   * ``check write_scope against charter`` never runs its linter today. The job
#:     exits 0 on any head branch failing the regex above (:31-34), and the
#:     enforcement population is empty:
#:     ``git ls-remote --heads origin 'refs/heads/quant/*'``
#:     returns nothing, and a repo-wide ``find`` for a file named ``charter.yaml``
#:     (excluding ``.git``) returns nothing. The only registered quant is
#:     ``hermes``, recorded ``status: retired  # never instantiated; retired per
#:     LOCK-050 D1.3`` at ``quants/_registry.yaml:7``; the only charter artifact
#:     under ``quants/`` is ``quants/_template/charter.yaml.template``. The linter
#:     reads ``quants/<id>/charter.yaml``
#:     (``scripts/lint_quant_write_scope.py:87``). So it is population-empty, not
#:     structurally unfailable — it fails correctly on the input it was written
#:     for, and the first live charter cannot land un-gated.
#:   * ``guild_hook`` does not enforce guild scope on a PR. LOCK-040 amendment 003
#:     K40.6 states the limit exactly: "`.github/workflows/guild_hook.yml` runs
#:     only the guild-check *tests* (`:33`, `:36`); it never evaluates the PR's own
#:     changed paths against a guild allowlist."
#:     (``optionsr_logs/decisions/LOCK-040_amendment_003_enforcement_surfaces_operator_only.md``
#:     :229-231.) Note the qualifier — the check is NOT unfailable. Those tests
#:     execute ``.claude/hooks/guild-check.sh``
#:     (``tests/hooks/test_guild_check.sh:14``, :24, :26); they load
#:     ``.claude/guild_allowlists.yaml`` via ``gc.load_allowlists()``
#:     (``src/optionsr/agents/swarm/guild_check.py:52``) and assert set-equality
#:     against a spec pinned in the test file
#:     (``tests/swarm/test_allowlists_match_claude_md.py:96-100``, spec at ``:38``);
#:     and they read ``CLAUDE.md`` (:135). A PR editing any of those CAN turn this
#:     check red. What requiring it buys is a regression lock on the firewall, not
#:     enforcement of the firewall.
#:   * ``registry_guard``, ``trial_manifest_guard`` and
#:     ``generated_trial_manifest_guard`` DO bind on their paths, and each starts
#:     from the PR's own diff — a path-scoped ``git log --format=%H
#:     "origin/<base>..HEAD" -- <path>`` at registry_guard.yml:36 /
#:     trial_manifest_guard.yml:39 / generated_trial_manifest_guard.yml:41 (the
#:     base ref is a workflow expression in the real files). They no-op
#:     (``exit 0``) when the path
#:     is untouched (:39 / :42 / :44) and exit 1 when it is touched without the
#:     required trailer (:54 / :57 / :59). What they do NOT do is authenticate the
#:     writer: the trailer is an ordinary commit-message line any author can type,
#:     so they attribute a write rather than restrict who may make it.
#:
#: And ``bypass_actors`` retains RepositoryRole 5 / ``bypass_mode: always``, so
#: requiring a check converts a silent red into a deliberate, auditable bypass —
#: it is not a bar on the merger.
_EXPECTED_CONTEXTS = {
    "autonomy_test_label_guard",
    "check write_scope against charter",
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

#: Pinned separately so a copy/paste that silently drops a context fails loudly
#: rather than quietly agreeing with a shrunken export.
_EXPECTED_CONTEXT_COUNT = 20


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
    assert len(_EXPECTED_CONTEXTS) == _EXPECTED_CONTEXT_COUNT
    assert len(rsc["contexts"]) == _EXPECTED_CONTEXT_COUNT
    assert set(rsc["contexts"]) == _EXPECTED_CONTEXTS
    assert rsc["contexts"] == sorted(rsc["contexts"]), "contexts must be sorted (stable)"

    # LOCK-041 §D3 compliance: the quant write_scope check must be required, and
    # pinned by its JOB name (quant_write_scope.yml:14), never the workflow name.
    assert "check write_scope against charter" in rsc["contexts"]
    assert "quant-write-scope" not in rsc["contexts"]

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
