"""The operator-dispatcher cycle-lock seam (audit wf_5fba81c9 follow-up).

Root cause on 2026-08-20: run_backlog_campaign held NO cycle lock, so the
transactional dispatch window needed an ad-hoc watcher to keep the daily
22:00Z tick from racing a live operator dispatch (concurrent run_cycle =
trial-manifest and prereg-commit races). The dispatcher now takes the SAME
lock the tick takes — mutual exclusion in both directions — through a thin
public seam over the tick's own ``_acquire_cycle_lock``: same live-pid
refusal, same stale-dead-pid cleanup, same SKIPPED_LOCKED ledger
disclosure, token-checked release.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from optionsr.agents.research.crash_recovery import acquire_dispatch_cycle_lock


def _paths(tmp_path: Path) -> dict[str, Path]:
    research = tmp_path / "research"
    research.mkdir()
    return {
        "lock": research / "CYCLE.lock",
        "ledger": research / "CYCLES_LEDGER.md",
        "activity": tmp_path / "activity",
        "repo": tmp_path,
    }


def _acquire(p: dict[str, Path], **over):
    kwargs = {
        "lock_path": p["lock"],
        "repo_root": p["repo"],
        "cycle_ledger_path": p["ledger"],
        "activity_root": p["activity"],
        "cid": "DISPATCH-test",
    }
    kwargs.update(over)
    return acquire_dispatch_cycle_lock(**kwargs)


def test_acquires_writes_own_pid_and_releases_clean(tmp_path: Path) -> None:
    p = _paths(tmp_path)
    lease, reason = _acquire(p)
    assert reason is None and lease is not None
    payload = json.loads(p["lock"].read_text(encoding="utf-8"))
    assert payload["pid"] == os.getpid()
    lease.release()
    assert not p["lock"].exists()
    # Re-acquirable after a clean release.
    lease2, reason2 = _acquire(p)
    assert reason2 is None and lease2 is not None
    lease2.release()


def test_refuses_when_held_by_a_live_pid_and_discloses(tmp_path: Path) -> None:
    p = _paths(tmp_path)
    p["lock"].write_text(json.dumps({"pid": 4242, "token": "t"}), encoding="utf-8")
    lease, reason = _acquire(p, pid_alive_fn=lambda _pid: True)
    assert lease is None
    assert reason is not None and "4242" in reason
    # The refusal is DISCLOSED on the cycle ledger, same as a tick's.
    assert "SKIPPED_LOCKED" in p["ledger"].read_text(encoding="utf-8")
    # And the held lock is untouched.
    assert json.loads(p["lock"].read_text(encoding="utf-8"))["pid"] == 4242


def test_cleans_a_stale_dead_pid_lock_and_acquires(tmp_path: Path) -> None:
    p = _paths(tmp_path)
    p["lock"].write_text(json.dumps({"pid": 4242, "token": "t"}), encoding="utf-8")
    lease, reason = _acquire(p, pid_alive_fn=lambda _pid: False)
    assert reason is None and lease is not None
    assert json.loads(p["lock"].read_text(encoding="utf-8"))["pid"] == os.getpid()
    ledger = p["ledger"].read_text(encoding="utf-8")
    assert "stale_cycle_lock_removed" in ledger
    lease.release()


def test_release_never_removes_a_foreign_lock(tmp_path: Path) -> None:
    p = _paths(tmp_path)
    lease, _ = _acquire(p)
    assert lease is not None
    # Another process re-wrote the lock (our token is gone): release must
    # leave the foreign lock in place, never clobber it.
    p["lock"].write_text(json.dumps({"pid": 999, "token": "foreign"}), encoding="utf-8")
    lease.release()
    assert json.loads(p["lock"].read_text(encoding="utf-8"))["token"] == "foreign"


def test_stale_cleanup_never_destroys_a_concurrently_created_live_lock(tmp_path: Path) -> None:
    """Review wf_94d97615 confirmed MAJOR (TOCTOU): between one acquirer's
    read of a stale payload and its removal, ANOTHER acquirer can clean the
    stale lock and O_EXCL-create its own LIVE lock at the same path — a
    blind unlink then destroys the live lock and BOTH callers hold leases
    (fail-open in the mutual-exclusion seam itself). The steal must be
    atomic-and-verified: on discovering the path no longer holds the exact
    stale payload it read, the acquirer restores it and REFUSES."""
    import json as _json

    p = _paths(tmp_path)
    p["lock"].write_text(_json.dumps({"pid": 4242, "token": "stale"}), encoding="utf-8")
    live = {"pid": os.getpid(), "token": "live-winner", "hostname": "x"}

    def _swap_then_dead(_pid: int) -> bool:
        # The reviewer's interleaving hook: the OTHER acquirer wins the
        # cleanup race inside our read->remove window.
        p["lock"].write_text(_json.dumps(live), encoding="utf-8")
        return False  # the stale pid 4242 is genuinely dead

    lease, reason = _acquire(p, pid_alive_fn=_swap_then_dead)
    assert lease is None
    assert reason is not None
    # The concurrently-created LIVE lock survives untouched.
    assert _json.loads(p["lock"].read_text(encoding="utf-8"))["token"] == "live-winner"
    # And no stolen residue is left claiming the path.
    strays = [f for f in p["lock"].parent.iterdir() if f.name != p["lock"].name]
    assert [f for f in strays if "CYCLES_LEDGER" not in f.name] == []


def test_dispatch_lock_events_carry_the_dispatch_actor(tmp_path: Path) -> None:
    """Review wf_94d97615 confirmed minor (x2): lock events routed through
    the dispatch seam were attributed to actor 'research_loop' — an
    OPERATOR dispatch refusal landing on the permanent activity record as
    autonomous-loop activity (§8a provenance). The seam's events carry the
    dispatch actor."""
    import json as _json

    p = _paths(tmp_path)
    p["lock"].write_text(_json.dumps({"pid": 4242, "token": "t"}), encoding="utf-8")
    lease, _ = _acquire(p, pid_alive_fn=lambda _pid: True)
    assert lease is None
    rows = [
        _json.loads(line)
        for f in sorted(p["activity"].rglob("*.jsonl"))
        for line in f.read_text(encoding="utf-8").splitlines()
    ]
    assert rows, "the refusal must be disclosed on the activity record"
    assert all(r["actor"] == "backlog_dispatch_operator" for r in rows)
