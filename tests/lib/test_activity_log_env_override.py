"""Tests for the OPTIONSRR_ACTIVITY_ROOT env override in activity_log (AUDIT-DURABILITY).

Verifies that log_activity and read_activity resolve the root at write/read time
so monkeypatch.setenv works correctly without an import reload.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.lib.activity_log import log_activity, read_activity


def test_env_override_routes_writes_to_override_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When OPTIONSRR_ACTIVITY_ROOT is set, log_activity writes there."""
    override = tmp_path / "override_activity"
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(override))

    log_activity(
        "test.env_override",
        domain="persist",
        env="test",
        actor="test_actor",
        correlation_id="cid-env-override",
        payload="hello",
    )

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    # Confirm event landed in the override dir.
    records = read_activity("persist", today, activity_root=override)
    assert any(
        r.get("event") == "test.env_override" for r in records
    ), f"event not found in override dir; records={records}"

    # Confirm the event did NOT land in the hard-coded ACTIVITY_ROOT constant.
    # Pass activity_root= explicitly so _resolve_activity_root uses the constant
    # path regardless of the monkeypatched env var.
    from optionsr.lib.activity_log import ACTIVITY_ROOT

    default_records = [
        r
        for r in read_activity("persist", today, activity_root=ACTIVITY_ROOT)
        if r.get("correlation_id") == "cid-env-override"
    ]
    assert not default_records, "env override: event must NOT land in default ACTIVITY_ROOT"


def test_env_override_read_activity_uses_override_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """read_activity respects OPTIONSRR_ACTIVITY_ROOT when activity_root=None."""
    override = tmp_path / "read_override"
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    jsonl = override / "research" / f"{today}.jsonl"
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    import json

    jsonl.write_text(
        json.dumps(
            {
                "ts": "2026-06-10T00:00:00.000Z",
                "event": "research.trial_logged",
                "env": "research",
                "actor": "research_loop",
                "correlation_id": "cid-read-test",
                "n": 42,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(override))
    records = read_activity("research", today)  # no activity_root kwarg
    assert any(r.get("n") == 42 for r in records), f"expected n=42 from override dir; got {records}"


def test_unset_env_uses_default_activity_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When OPTIONSRR_ACTIVITY_ROOT is unset, _resolve_activity_root returns ACTIVITY_ROOT."""
    monkeypatch.delenv("OPTIONSRR_ACTIVITY_ROOT", raising=False)
    from optionsr.lib.activity_log import ACTIVITY_ROOT, _resolve_activity_root

    assert _resolve_activity_root() == ACTIVITY_ROOT


def test_explicit_activity_root_kwarg_wins_over_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Explicit activity_root= kwarg takes priority over OPTIONSRR_ACTIVITY_ROOT."""
    env_dir = tmp_path / "env_dir"
    explicit_dir = tmp_path / "explicit_dir"
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(env_dir))

    log_activity(
        "test.explicit_override",
        domain="persist",
        env="test",
        actor="test_actor",
        correlation_id="cid-explicit",
        activity_root=explicit_dir,
    )

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    # Event lands in explicit_dir, not env_dir.
    records = read_activity("persist", today, activity_root=explicit_dir)
    assert any(r.get("event") == "test.explicit_override" for r in records)
    # env_dir must be empty.
    assert not (env_dir / "persist" / f"{today}.jsonl").exists()
