"""CLI governance guard + --tickers parsing for scripts/backfill_massive_bars.py.

Locks the safety-critical polarity of the full-backfill guard (review #10) and
the blank-ticker fast-fail (review #11). Loads the script by path (scripts/ is
not an importable package) and monkeypatches all I/O so nothing touches S3.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backfill_massive_bars.py"


def _load_cli() -> ModuleType:
    spec = importlib.util.spec_from_file_location("backfill_massive_bars_cli", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@dataclass
class _StubReport:
    years_processed: list[int] = field(default_factory=list)
    years_skipped: list[int] = field(default_factory=list)
    day_files: int = 0
    forbidden_days: int = 0
    partitions_written: int = 0
    rows_written: int = 0


def _patch_io(cli: ModuleType, monkeypatch: pytest.MonkeyPatch, calls: dict[str, int]) -> None:
    monkeypatch.setattr(
        cli,
        "ingest_bars",
        lambda **_k: calls.__setitem__("ingest", calls.get("ingest", 0) + 1) or _StubReport(),
    )
    monkeypatch.setattr(cli, "ingest_corporate_actions", lambda **_k: {})
    monkeypatch.setattr(
        cli.src,
        "make_dest_s3_client",
        lambda **_k: calls.__setitem__("dest", calls.get("dest", 0) + 1),
    )
    monkeypatch.setattr(
        cli.src, "load_env_file", lambda *_a, **_k: {}
    )  # no API key -> skip corpactions


def test_guard_refuses_full_s3_without_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    # Default config lake is s3://, no --yes/--smoke/--tickers -> REFUSE (rc 2).
    rc = cli.main(["--what", "bars"])
    assert rc == 2
    assert calls.get("ingest", 0) == 0  # never reached ingest
    assert calls.get("dest", 0) == 0  # never built a dest S3 client


@pytest.mark.parametrize("argv", [["--yes"], ["--smoke"], ["--tickers", "NVDA"]])
def test_guard_is_bypassed(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    rc = cli.main([*argv, "--what", "bars"])
    assert rc == 0
    assert calls.get("ingest", 0) == 1  # reached the ingest path


def test_blank_tickers_fast_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    # ',' parses to no real tickers -> argparse error -> SystemExit, not a silent no-op.
    with pytest.raises(SystemExit):
        cli.main(["--tickers", ","])
    assert calls.get("ingest", 0) == 0


def test_fresh_refuses_nonempty_lake(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    # Seed a bars/ partition so --fresh (skip-merge) must refuse to overwrite.
    part = tmp_path / "bars" / "X" / "year=2024" / "X_bars_2024.parquet"
    part.parent.mkdir(parents=True, exist_ok=True)
    part.write_bytes(b"PAR1")
    with pytest.raises(SystemExit):
        cli.main(["--fresh", "--local-root", str(tmp_path), "--tickers", "X", "--what", "bars"])
    assert calls.get("ingest", 0) == 0  # refused before ingest


def test_fresh_ok_on_empty_lake(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    rc = cli.main(["--fresh", "--local-root", str(tmp_path), "--tickers", "X", "--what", "bars"])
    assert rc == 0
    assert calls.get("ingest", 0) == 1  # empty lake -> --fresh proceeds


def test_fresh_refuses_lake_with_only_done_markers(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    # A surviving done-marker (no parquet) must still block --fresh on local FS,
    # matching the S3 branch — else the per-year skip would drop those years.
    cli = _load_cli()
    calls: dict[str, int] = {}
    _patch_io(cli, monkeypatch, calls)
    marker = tmp_path / "bars" / "_ingest_state" / "year=2016.done"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("{}")
    with pytest.raises(SystemExit):
        cli.main(["--fresh", "--local-root", str(tmp_path), "--tickers", "X", "--what", "bars"])
    assert calls.get("ingest", 0) == 0
