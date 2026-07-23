"""Hermetic tests for scripts/purge_stale_orats_cache.py (DF-1, §12A).

Builds a synthetic ``data/cache/orats_lake`` mirroring the real SESSION-16
asymmetry (SPY warm on ``hvs``/``dailies``; ``iv_surface``/``strikes`` broad) and
pins that the purge selects only the S3-absent datasets, never deletes on
dry-run, and leaves the legitimate mirrors alone.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "purge_stale_orats_cache.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("purge_stale_orats_cache", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_cache(root: Path) -> Path:
    layout = {
        "SPY": ["hvs", "dailies", "iv_surface", "strikes"],  # SPY over-warm (the trap)
        "AAPL": ["iv_surface", "strikes"],  # single names: only the real S3 datasets
    }
    for ticker, datasets in layout.items():
        for ds in datasets:
            d = root / "historical" / ticker / ds
            d.mkdir(parents=True)
            (d / "2023.parquet").write_bytes(b"x" * 16)
    return root


def test_discover_cached_datasets(tmp_path: Path) -> None:
    mod = _load()
    _make_cache(tmp_path)
    cached = mod.discover_cached_datasets(tmp_path)
    assert set(cached) == {"hvs", "dailies", "iv_surface", "strikes"}
    assert {p.parent.name for p in cached["iv_surface"]} == {"SPY", "AAPL"}
    assert {p.parent.name for p in cached["hvs"]} == {"SPY"}


def test_discover_absent_cache_is_noop(tmp_path: Path) -> None:
    mod = _load()
    assert mod.discover_cached_datasets(tmp_path / "nope") == {}


def test_select_stale_uses_probe(tmp_path: Path) -> None:
    mod = _load()
    _make_cache(tmp_path)
    cached = mod.discover_cached_datasets(tmp_path)
    present = {"iv_surface", "strikes"}  # materialised in S3

    def probe(dataset: str, _tickers: tuple[str, ...]) -> tuple[bool, str]:
        return (dataset in present, f"{dataset}: fake probe")

    stale = mod.select_stale(cached, probe=probe, explicit=None)
    assert set(stale) == {"hvs", "dailies"}  # only the S3-absent datasets


def test_select_stale_explicit_skips_probe(tmp_path: Path) -> None:
    mod = _load()
    _make_cache(tmp_path)
    cached = mod.discover_cached_datasets(tmp_path)
    called: list[str] = []

    def probe(dataset: str, _tickers: tuple[str, ...]) -> tuple[bool, str]:
        called.append(dataset)
        return (True, "")

    stale = mod.select_stale(cached, probe=probe, explicit=frozenset({"hvs"}))
    assert set(stale) == {"hvs"}
    assert called == []  # explicit selection never probes S3


def test_purge_dry_run_deletes_nothing(tmp_path: Path) -> None:
    mod = _load()
    _make_cache(tmp_path)
    cached = mod.discover_cached_datasets(tmp_path)
    stale = {"hvs": ("absent from S3", cached["hvs"])}
    n_dirs, n_bytes = mod.purge(stale, apply=False)
    assert n_dirs == 1
    assert n_bytes > 0
    assert (tmp_path / "historical" / "SPY" / "hvs").is_dir()  # NOT deleted on dry-run


def test_purge_apply_deletes_only_stale(tmp_path: Path) -> None:
    mod = _load()
    _make_cache(tmp_path)
    cached = mod.discover_cached_datasets(tmp_path)
    stale = {
        "hvs": ("absent from S3", cached["hvs"]),
        "dailies": ("absent from S3", cached["dailies"]),
    }
    mod.purge(stale, apply=True)
    assert not (tmp_path / "historical" / "SPY" / "hvs").exists()
    assert not (tmp_path / "historical" / "SPY" / "dailies").exists()
    # Legitimate S3 mirrors are untouched.
    assert (tmp_path / "historical" / "SPY" / "iv_surface").is_dir()
    assert (tmp_path / "historical" / "AAPL" / "strikes").is_dir()


def test_purge_apply_is_idempotent(tmp_path: Path) -> None:
    mod = _load()
    _make_cache(tmp_path)
    cached = mod.discover_cached_datasets(tmp_path)
    stale = {"hvs": ("absent from S3", cached["hvs"])}
    mod.purge(stale, apply=True)
    n_dirs, _n_bytes = mod.purge(stale, apply=True)  # dirs already gone
    assert n_dirs == 0
