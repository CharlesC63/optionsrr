"""Driver-flag wiring tests for ``scripts/ingest/derive_iv_surface_v2.py``.

The library behavior lives in ``tests/ingest/orats/test_iv_surface_v2.py``;
these tests pin the DRIVER seams the dv3 resume needs: the mirror-off publish
flag (``--no-local-mirror`` decouples the hardcoded ``local_mirror=
args.lake_cache`` while ``--lake-cache`` keeps serving the strikes/financing
READS) and the standalone ``--reconcile-orphans`` repair mode. Hermetic: the
validation harness, the derivation and the reconciliation are monkeypatched
out — no S3, no lake, no network.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

_DRIVER_PATH = (
    Path(__file__).resolve().parents[3] / "scripts" / "ingest" / "derive_iv_surface_v2.py"
)
_spec = importlib.util.spec_from_file_location("derive_iv_surface_v2_driver", _DRIVER_PATH)
assert _spec is not None and _spec.loader is not None
DRIVER = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DRIVER)


def _patch_validation_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        DRIVER, "run_validation_v2", lambda **kw: SimpleNamespace(passed=True, report={})
    )


def _publish_argv(tmp_path: Path, *extra: str) -> list[str]:
    return [
        "--start-month", "2024-01", "--end-month", "2024-01",
        "--budget-requests", "1000", "--budget-gb", "1",
        "--lake-cache", str(tmp_path / "lake"),
        *extra,
    ]  # fmt: skip


def test_publish_mirrors_to_lake_cache_by_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Default behavior unchanged: the publish mirrors into --lake-cache."""
    _patch_validation_pass(monkeypatch)
    captured: dict[str, object] = {}
    monkeypatch.setattr(DRIVER, "run_derivation_v2", lambda months, **kw: captured.update(kw) or {})
    assert DRIVER.main(_publish_argv(tmp_path)) == 0
    assert captured["local_mirror"] == tmp_path / "lake"
    assert captured["lake_cache"] == tmp_path / "lake"


def test_no_local_mirror_flag_decouples_mirror_from_lake_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Defect (d): --no-local-mirror publishes with local_mirror=None while
    --lake-cache continues to serve the strikes READS."""
    _patch_validation_pass(monkeypatch)
    captured: dict[str, object] = {}
    monkeypatch.setattr(DRIVER, "run_derivation_v2", lambda months, **kw: captured.update(kw) or {})
    assert DRIVER.main(_publish_argv(tmp_path, "--no-local-mirror")) == 0
    assert captured["local_mirror"] is None
    assert captured["lake_cache"] == tmp_path / "lake"  # reads untouched


def test_reconcile_orphans_flag_runs_standalone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Defect (c) wiring: --reconcile-orphans repairs the record and exits —
    no validation harness, no derivation, budget threaded through (R4)."""

    def _must_not_run(**kw: object) -> None:
        raise AssertionError("derivation/validation must not run in reconcile mode")

    monkeypatch.setattr(DRIVER, "run_validation_v2", _must_not_run)
    monkeypatch.setattr(DRIVER, "run_derivation_v2", _must_not_run)
    called: dict[str, object] = {}
    monkeypatch.setattr(
        DRIVER, "reconcile_orphans", lambda **kw: called.update(kw) or {"adopted": 0}
    )
    rc = DRIVER.main(
        [
            "--start-month",
            "2007-01",
            "--end-month",
            "2026-06",
            "--reconcile-orphans",
            "--budget-requests",
            "1000",
            "--budget-gb",
            "1",
            "--staging",
            str(tmp_path / "staging"),
        ]  # fmt: skip
    )
    assert rc == 0
    assert called["staging_root"] == tmp_path / "staging"
    budget = called["budget"]
    assert budget.max_requests == 1000 and budget.max_bytes == 10**9


def test_reconcile_orphans_requires_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rail R4: reconciliation spends S3 requests, so it demands a budget."""
    monkeypatch.setattr(DRIVER, "reconcile_orphans", lambda **kw: {})
    with pytest.raises(SystemExit):
        DRIVER.main(["--start-month", "2007-01", "--end-month", "2026-06", "--reconcile-orphans"])


def test_publish_workers_default_is_serial(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """uf convention (commit 9bc874a): --publish-workers defaults to 1 =
    serial = byte-identical; the operator dials up via the supervisor."""
    _patch_validation_pass(monkeypatch)
    captured: dict[str, object] = {}
    monkeypatch.setattr(DRIVER, "run_derivation_v2", lambda months, **kw: captured.update(kw) or {})
    assert DRIVER.main(_publish_argv(tmp_path)) == 0
    assert captured["publish_workers"] == 1


def test_publish_workers_flag_forwards(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _patch_validation_pass(monkeypatch)
    captured: dict[str, object] = {}
    monkeypatch.setattr(DRIVER, "run_derivation_v2", lambda months, **kw: captured.update(kw) or {})
    assert DRIVER.main(_publish_argv(tmp_path, "--publish-workers", "16")) == 0
    assert captured["publish_workers"] == 16


def test_publish_workers_rejects_non_positive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _patch_validation_pass(monkeypatch)
    monkeypatch.setattr(DRIVER, "run_derivation_v2", lambda months, **kw: {})
    with pytest.raises(SystemExit):
        DRIVER.main(_publish_argv(tmp_path, "--publish-workers", "0"))
