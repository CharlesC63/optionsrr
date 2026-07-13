"""Tests for the research-artifact S3 mirror (PERSIST-034, LOCK-034).

All tests are hermetic: no AWS credentials, no network, no boto3 import
required.  S3 is replaced by a lightweight fake that records put_object
calls and raises on any other method access.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from optionsr.lib.activity_log import read_activity
from optionsr.lib.persist import (
    _redact_error,
    mirror_artifacts,
    push_evidence_ref,
)

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Fake S3 client — records put_object calls; raises on any other attribute
# access so tests immediately notice if delete/copy/etc. is called.
# ---------------------------------------------------------------------------


class _StrictFakeS3:
    """Fake boto3 S3 client that accepts only put_object."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def put_object(self, *, Bucket: str, Key: str, Body: bytes | str) -> dict[str, Any]:  # noqa: N803
        self.calls.append({"Bucket": Bucket, "Key": Key, "Body": Body})
        return {"ResponseMetadata": {"HTTPStatusCode": 200}}

    def __getattr__(self, name: str) -> Any:
        raise AttributeError(
            f"_StrictFakeS3: unexpected method '{name}' called — "
            "persist.py must never call S3 delete/copy/list/head."
        )


def _make_repo(tmp_path: Path) -> Path:
    """Scaffold a minimal repo-like tree under tmp_path."""
    repo = tmp_path / "repo"
    # Create the directories mirror_artifacts looks for.
    (repo / "optionsr_logs" / "reports").mkdir(parents=True)
    (repo / "optionsr_logs" / "activity" / "research").mkdir(parents=True)
    (repo / "optionsr_logs" / "research" / "prereg").mkdir(parents=True)
    (repo / "optionsr_logs" / "research" / "auto_promo").mkdir(parents=True)
    (repo / "optionsr_logs" / "research" / "needs_human_review").mkdir(parents=True)
    (repo / "optionsr_logs" / "audits").mkdir(parents=True)
    (repo / "optionsr_logs" / "decisions").mkdir(parents=True)
    (repo / "data").mkdir(parents=True)
    return repo


def _make_factory(fake: _StrictFakeS3) -> Callable[[], Any]:
    return lambda: fake


# ---------------------------------------------------------------------------
# Basic upload tests
# ---------------------------------------------------------------------------


def test_upload_files_and_record_state(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    # Plant a file in a mirrored directory.
    report = repo / "optionsr_logs" / "reports" / "edge_report.md"
    report.write_text("# Report", encoding="utf-8")

    state_path = tmp_path / "state.json"
    fake = _StrictFakeS3()

    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="test-host",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-upload",
    )

    assert result.ok
    assert result.uploaded >= 1
    assert result.total_bytes > 0
    # State file written.
    assert state_path.is_file()
    state = json.loads(state_path.read_text(encoding="utf-8"))
    # The report's relative path should be in state.
    assert any("edge_report.md" in k for k in state)
    # Only put_object was called (no deletes).
    for call in fake.calls:
        assert "test-host" in call["Key"]


def test_llm_spend_ledger_is_mirrored(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    ledger = repo / "optionsr_logs" / "research" / "llm_spend_ledger.jsonl"
    ledger.write_text('{"event":"research.llm_spend","cost_usd_estimate":1.23}\n')
    fake = _StrictFakeS3()

    result = mirror_artifacts(
        repo_root=repo,
        state_path=tmp_path / "state.json",
        hostname="host",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-ledger",
    )

    assert result.ok
    keys = [c["Key"] for c in fake.calls]
    assert any(k.endswith("optionsr_logs/research/llm_spend_ledger.jsonl") for k in keys)


def test_cycles_ledger_is_mirrored(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    ledger = repo / "optionsr_logs" / "research" / "CYCLES_LEDGER.md"
    ledger.write_text(
        "| ts_utc | cid | disposition | event | detail |\n"
        "|---|---|---|---|---|\n"
        "| 2026-07-13T00:00:00Z | RECOVERY-test | CLEANED | stale_cycle_lock_removed | ok |\n",
        encoding="utf-8",
    )
    fake = _StrictFakeS3()

    result = mirror_artifacts(
        repo_root=repo,
        state_path=tmp_path / "state.json",
        hostname="host",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-cycles-ledger",
    )

    assert result.ok
    keys = [c["Key"] for c in fake.calls]
    assert any(k.endswith("optionsr_logs/research/CYCLES_LEDGER.md") for k in keys)


def test_skip_unchanged_on_second_run(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    report = repo / "optionsr_logs" / "reports" / "stable.md"
    report.write_text("stable content", encoding="utf-8")
    state_path = tmp_path / "state.json"

    fake1 = _StrictFakeS3()
    r1 = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake1),
        activity_root=tmp_path / "activity",
        correlation_id="cid-1",
    )
    assert r1.ok

    # Second run — file unchanged.
    fake2 = _StrictFakeS3()
    r2 = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake2),
        activity_root=tmp_path / "activity",
        correlation_id="cid-2",
    )
    assert r2.ok
    assert r2.uploaded == 0  # nothing re-uploaded
    assert len(fake2.calls) == 0


def test_changed_file_reuploads(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    report = repo / "optionsr_logs" / "reports" / "changing.md"
    report.write_text("v1", encoding="utf-8")
    state_path = tmp_path / "state.json"

    fake1 = _StrictFakeS3()
    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake1),
        activity_root=tmp_path / "activity",
        correlation_id="c1",
    )

    report.write_text("v2 changed content", encoding="utf-8")

    fake2 = _StrictFakeS3()
    r2 = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake2),
        activity_root=tmp_path / "activity",
        correlation_id="c2",
    )
    assert r2.ok
    assert r2.uploaded >= 1
    assert len(fake2.calls) >= 1


# ---------------------------------------------------------------------------
# Versioned artifact tests (cemetery + trial_manifest)
# ---------------------------------------------------------------------------


def test_versioned_cemetery_uploads_versioned_and_latest_keys(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    cemetery = repo / "data" / "cemetery.parquet"
    cemetery.write_bytes(b"PAR1fake_parquet_bytes")
    state_path = tmp_path / "state.json"

    fake = _StrictFakeS3()
    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="mac",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-cem",
    )
    assert result.ok

    keys = [c["Key"] for c in fake.calls]
    # Must have a versioned key (contains a UTC timestamp like 20260610T...)
    versioned = [k for k in keys if "cemetery_" in k and "T" in k and k.endswith(".parquet")]
    assert len(versioned) >= 1, f"no versioned cemetery key found in {keys}"
    # Must have a latest pointer
    latest = [k for k in keys if k.endswith("cemetery.parquet.latest")]
    assert len(latest) >= 1, f"no latest key found in {keys}"
    # Latest pointer body is the versioned key string
    latest_call = next(c for c in fake.calls if c["Key"].endswith("cemetery.parquet.latest"))
    assert latest_call["Body"].decode("utf-8") == versioned[0]


def test_versioned_trial_manifest_uploads_versioned_and_latest(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    manifest = repo / "optionsr_logs" / "trial_manifest.json"
    manifest.write_text('{"total_trials": 5}', encoding="utf-8")
    state_path = tmp_path / "state.json"

    fake = _StrictFakeS3()
    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="mac",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-manifest",
    )
    assert result.ok
    keys = [c["Key"] for c in fake.calls]
    versioned = [k for k in keys if "trial_manifest_" in k and k.endswith(".json")]
    assert len(versioned) >= 1, f"no versioned manifest key in {keys}"
    latest = [k for k in keys if k.endswith("trial_manifest.json.latest")]
    assert len(latest) >= 1


def test_versioned_file_not_reuploaded_when_unchanged(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    cemetery = repo / "data" / "cemetery.parquet"
    cemetery.write_bytes(b"unchanging parquet bytes")
    state_path = tmp_path / "state.json"

    fake1 = _StrictFakeS3()
    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="mac",
        client_factory=_make_factory(fake1),
        activity_root=tmp_path / "activity",
        correlation_id="c1",
    )
    fake2 = _StrictFakeS3()
    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="mac",
        client_factory=_make_factory(fake2),
        activity_root=tmp_path / "activity",
        correlation_id="c2",
    )
    cemetery_calls_2 = [c for c in fake2.calls if "cemetery" in c["Key"]]
    assert len(cemetery_calls_2) == 0, "unchanged cemetery should not be re-uploaded"


# ---------------------------------------------------------------------------
# Dry-run tests
# ---------------------------------------------------------------------------


def test_dry_run_returns_plan_with_zero_client_calls(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("x", encoding="utf-8")
    state_path = tmp_path / "state.json"

    client_constructed = []

    def _boom_factory() -> Any:
        client_constructed.append(True)
        raise AssertionError("client_factory must not be called in dry_run mode")

    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_boom_factory,
        dry_run=True,
        correlation_id="dry",
    )
    assert result.ok
    assert result.uploaded == 0
    assert len(result.plan) >= 1
    assert not client_constructed


def test_dry_run_does_not_mutate_state(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("content", encoding="utf-8")
    state_path = tmp_path / "state.json"

    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="h",
        client_factory=lambda: None,
        dry_run=True,
    )
    # State file must NOT be written by a dry-run.
    assert not state_path.is_file()


# ---------------------------------------------------------------------------
# No-delete invariant
# ---------------------------------------------------------------------------


def test_no_delete_ever_called(tmp_path: Path) -> None:
    """The fake raises on any method other than put_object — confirms no deletes."""
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("data", encoding="utf-8")
    (repo / "data" / "cemetery.parquet").write_bytes(b"PAR1")
    state_path = tmp_path / "state.json"

    fake = _StrictFakeS3()
    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="h",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="nodelete",
    )
    assert result.ok
    # If delete_object or any other method were called, the fake would have
    # raised AttributeError which mirror_artifacts would catch and return ok=False.


# ---------------------------------------------------------------------------
# Failure / never-raises tests
# ---------------------------------------------------------------------------


def test_mirror_failure_never_raises(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("data", encoding="utf-8")
    state_path = tmp_path / "state.json"

    def _raising_factory() -> Any:
        raise ConnectionError("S3 unreachable: simulated network failure")

    # Must not raise.
    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_raising_factory,
        activity_root=tmp_path / "activity",
        correlation_id="cid-fail",
    )
    assert not result.ok
    assert result.uploaded == 0


def test_mirror_failed_event_lands_in_activity_log(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("data", encoding="utf-8")
    state_path = tmp_path / "state.json"
    activity_root = tmp_path / "activity"

    def _raising_factory() -> Any:
        raise ConnectionError("S3 unreachable")

    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_raising_factory,
        activity_root=activity_root,
        correlation_id="cid-fail-event",
    )

    records = read_activity("persist", _TODAY, activity_root=activity_root)
    assert any(r["event"] == "persist.mirror_failed" for r in records)
    fail_rec = next(r for r in records if r["event"] == "persist.mirror_failed")
    assert fail_rec["correlation_id"] == "cid-fail-event"


def test_mirror_ok_event_lands_in_activity_log(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("data", encoding="utf-8")
    state_path = tmp_path / "state.json"
    activity_root = tmp_path / "activity"

    fake = _StrictFakeS3()
    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake),
        activity_root=activity_root,
        correlation_id="cid-ok",
    )

    records = read_activity("persist", _TODAY, activity_root=activity_root)
    assert any(r["event"] == "persist.mirror_ok" for r in records)
    ok_rec = next(r for r in records if r["event"] == "persist.mirror_ok")
    assert ok_rec["correlation_id"] == "cid-ok"
    assert "uploaded" in ok_rec


# ---------------------------------------------------------------------------
# Error string redaction test
# ---------------------------------------------------------------------------


def test_error_string_redacted_before_logging(tmp_path: Path) -> None:
    """A secret embedded in the S3 error must not reach the activity log."""
    repo = _make_repo(tmp_path)
    (repo / "optionsr_logs" / "reports" / "r.md").write_text("data", encoding="utf-8")
    state_path = tmp_path / "state.json"
    activity_root = tmp_path / "activity"

    # Plant an AKIA-shaped key in the error message.
    # AKIAIOSFODNN7EXAMPLE is AWS's own documented placeholder (allowlisted by
    # secret_scan via its EXAMPLE suffix) — we use it to exercise the scrubber.
    secret_key = "AKIAIOSFODNN7EXAMPLE"

    def _raising_factory() -> Any:
        raise ConnectionError(f"Access denied: key={secret_key} bucket=optionsrr-data-123")

    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_raising_factory,
        activity_root=activity_root,
        correlation_id="cid-redact",
    )

    records = read_activity("persist", _TODAY, activity_root=activity_root)
    fail_events = [r for r in records if r["event"] == "persist.mirror_failed"]
    assert len(fail_events) >= 1
    raw_bytes = (activity_root / "persist" / f"{_TODAY}.jsonl").read_text(encoding="utf-8")
    # The secret must not appear in the raw bytes on disk.
    assert secret_key not in raw_bytes, "AKIA key leaked to activity log"


def test_redact_error_strips_akia() -> None:
    result = _redact_error("key AKIAIOSFODNN7EXAMPLE used for upload")
    assert "AKIAIOSFODNN7EXAMPLE" not in result
    assert "<redacted>" in result


def test_redact_error_strips_token_value() -> None:
    result = _redact_error("token=MY_SECRET_TOKEN_VALUE bucket=x")
    assert "MY_SECRET_TOKEN_VALUE" not in result


# ---------------------------------------------------------------------------
# Push evidence ref tests
# ---------------------------------------------------------------------------


def test_push_evidence_ref_uses_correct_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """push_evidence_ref must call 'git push origin HEAD:refs/heads/research-evidence'
    with no --force flag."""
    import subprocess

    captured: list[list[str]] = []

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        captured.append(cmd)
        result = subprocess.CompletedProcess(cmd, 0)
        return result

    monkeypatch.setattr("subprocess.run", _fake_run)

    success = push_evidence_ref(
        repo_root=tmp_path,
        activity_root=tmp_path / "activity",
        correlation_id="push-test",
    )

    assert success
    assert len(captured) == 1
    cmd = captured[0]
    assert "git" in cmd
    assert "push" in cmd
    assert "refs/heads/research-evidence" in " ".join(cmd)
    assert "--force" not in cmd
    assert "-f" not in cmd


def test_push_evidence_ref_no_force_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Belt-and-suspenders: assert '--force' string is absent from every argv element."""
    import subprocess

    captured_argv: list[str] = []

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        captured_argv.extend(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr("subprocess.run", _fake_run)
    push_evidence_ref(repo_root=tmp_path, correlation_id="no-force")
    for arg in captured_argv:
        assert "--force" not in arg
        assert arg != "-f"


def test_push_failure_swallowed_and_logged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    def _failing_run(cmd: list[str], **kwargs: Any) -> Any:
        raise subprocess.CalledProcessError(1, cmd, stderr=b"remote: permission denied")

    monkeypatch.setattr("subprocess.run", _failing_run)
    activity_root = tmp_path / "activity"

    # Must not raise.
    result = push_evidence_ref(
        repo_root=tmp_path,
        activity_root=activity_root,
        correlation_id="push-fail",
    )
    assert result is False

    records = read_activity("persist", _TODAY, activity_root=activity_root)
    assert any(r["event"] == "persist.push_failed" for r in records)


# ---------------------------------------------------------------------------
# State file not mirrored
# ---------------------------------------------------------------------------


def test_state_file_not_included_in_mirror(tmp_path: Path) -> None:
    """The .persist_mirror_state.json file must never appear in an upload."""
    repo = _make_repo(tmp_path)
    state_path = repo / "optionsr_logs" / ".persist_mirror_state.json"
    # Pre-populate state file so it exists.
    state_path.write_text('{"existing": "hash"}', encoding="utf-8")

    fake = _StrictFakeS3()
    mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-nostate",
    )
    keys = [c["Key"] for c in fake.calls]
    for key in keys:
        assert ".persist_mirror_state.json" not in key, f"state file leaked into upload: {key}"


# ---------------------------------------------------------------------------
# Tolerate missing dirs
# ---------------------------------------------------------------------------


def test_tolerates_missing_mirror_dirs(tmp_path: Path) -> None:
    """mirror_artifacts must not crash when mirrored directories don't exist."""
    repo = tmp_path / "bare_repo"
    repo.mkdir()
    state_path = tmp_path / "state.json"

    fake = _StrictFakeS3()
    result = mirror_artifacts(
        repo_root=repo,
        state_path=state_path,
        hostname="host",
        client_factory=_make_factory(fake),
        activity_root=tmp_path / "activity",
        correlation_id="cid-missing",
    )
    # Nothing to upload (no dirs), but must succeed.
    assert result.ok
    assert result.uploaded == 0
