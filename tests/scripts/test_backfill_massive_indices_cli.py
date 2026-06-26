"""CLI smoke tests for scripts/backfill_massive_indices.py."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backfill_massive_indices.py"


def _load_cli() -> ModuleType:
    spec = importlib.util.spec_from_file_location("backfill_massive_indices_cli", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@dataclass
class _StubSummary:
    days_processed: int = 1
    days_missing: int = 0
    partial_failures: int = 0
    partitions_written: int = 1
    partitions_unchanged: int = 0
    rows_written: int = 1
    symbols_requested: list[str] = field(default_factory=list)


def _patch_io(cli: ModuleType, monkeypatch: pytest.MonkeyPatch, calls: dict[str, int]) -> None:
    monkeypatch.setattr(
        cli,
        "ingest_indices",
        lambda *_a, **_k: calls.__setitem__("ingest", calls.get("ingest", 0) + 1)
        or _StubSummary(),
    )
    monkeypatch.setattr(cli, "write_manifest", lambda **_k: calls.__setitem__("manifest", 1) or 1)
    monkeypatch.setattr(cli, "latest_partition_year", lambda *_a, **_k: None)
    monkeypatch.setattr(cli, "_preflight_s3", lambda *_a, **_k: calls.__setitem__("preflight", 1) or 0)
    monkeypatch.setattr(
        cli.src,
        "make_dest_s3_client",
        lambda **_k: calls.__setitem__("dest", calls.get("dest", 0) + 1),
    )


def test_help_exits_cleanly() -> None:
    cli = _load_cli()
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0


def test_without_yes_is_dry_run_no_ingest(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    rc = cli.main(["--symbols", "^SPX,^VIX", "--start", "2024-01-01", "--end", "2024-01-03"])
    assert rc == 0
    assert calls.get("ingest", 0) == 0
    assert calls.get("dest", 0) == 0


def test_yes_reaches_ingest_and_manifest(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    rc = cli.main(["--yes", "--symbols", "^VIX", "--start", "2024-01-01", "--end", "2024-01-03"])
    assert rc == 0
    assert calls.get("preflight", 0) == 1
    assert calls.get("dest", 0) == 1
    assert calls.get("ingest", 0) == 1
    assert calls.get("manifest", 0) == 1


def test_manifest_only_skips_ingest(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    rc = cli.main(["--yes", "--manifest-only"])
    assert rc == 0
    assert calls.get("manifest", 0) == 1
    assert calls.get("ingest", 0) == 0


def test_incremental_no_new_year_returns_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    monkeypatch.setattr(cli, "_today", lambda: cli.date(2026, 6, 26))
    monkeypatch.setattr(cli, "latest_partition_year", lambda *_a, **_k: 2026)
    rc = cli.main(["--yes", "--incremental", "--symbols", "^VIX"])
    assert rc == 4
    assert calls.get("ingest", 0) == 0


def test_blank_symbols_fast_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    with pytest.raises(SystemExit):
        cli.main(["--symbols", ","])
    assert calls.get("ingest", 0) == 0
