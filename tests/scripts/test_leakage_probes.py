"""Hermetic tests for the P-6 leakage-probe harness (scripts/research/leakage_probes.py).

Two guarantees are pinned on a synthetic fixture (no real lake, no network):

  1. DETERMINISM — the seeded shuffle and both probes produce byte-identical
     numbers on a fixed fixture + seed (the report's reproducibility claim).
  2. NO LEDGER WRITE — running a probe writes ONLY campaign artifacts into the
     scratch dir and leaves ``trial_manifest.json`` /
     ``generated_trial_manifest.json`` byte-untouched (the null-probe rule).

The harness is loaded by path (``scripts`` is not an installed package), mirroring
``tests/scripts/test_run_loop_cycle.py``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pandas as pd

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "research" / "leakage_probes.py"

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_SEED = 4242
_UNIVERSE = ("SYN",)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("leakage_probes_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- synthetic fixture (fully hermetic; no lake, no chain, no bars) ------------
def _fixture_trigger_frame() -> pd.DataFrame:
    """12 discovery + 12 OOS business days with DISTINCT iv_pctile_1y values.

    Distinct values make the permutation observable (a shuffle reshuffles which
    dates carry which value); ~half exceed the 50 threshold in each window so both
    legs have events.
    """
    disc_dates = pd.bdate_range("2023-02-01", periods=12).date
    oos_dates = pd.bdate_range("2023-08-01", periods=12).date
    # Interleave above/below the 50 threshold, all distinct.
    disc_vals = [30.0, 70.0, 35.0, 75.0, 40.0, 80.0, 45.0, 85.0, 48.0, 90.0, 52.0, 95.0]
    oos_vals = [33.0, 72.0, 38.0, 77.0, 43.0, 82.0, 47.0, 87.0, 49.0, 92.0, 55.0, 97.0]
    return pd.DataFrame(
        {
            "trade_date": list(disc_dates) + list(oos_dates),
            "ticker": "SYN",
            "iv_pctile_1y": disc_vals + oos_vals,
        }
    )


def _fixture_iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if ticker.upper() != "SYN":
        return pd.DataFrame(columns=["trade_date", "ticker", "iv_pctile_1y"])
    df = _fixture_trigger_frame()
    d = pd.to_datetime(df["trade_date"]).dt.date
    return df.loc[(d >= start) & (d <= end)].reset_index(drop=True)


def _stub_sim(triggers: pd.DataFrame, **_kwargs: Any) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deterministic per-(ticker, trade_date) PnL — varied sign so the shuffle bites.

    Echoes the INPUT trade_date (the entry the runner hands the sim), exactly like
    every production sim, so the one-bar-shift wrapper's back-map is exercised.
    """
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [
        float(((pd.Timestamp(d).date().toordinal() * 7) % 23) - 11) for d in triggers["trade_date"]
    ]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _run_probe_a(mod: ModuleType, artifact_dir: Path, *, seed: int = _SEED) -> dict[str, Any]:
    return mod.probe_shuffled_trigger(
        universe=_UNIVERSE,
        iv_loader=_fixture_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        sim=_stub_sim,
        cost_model=None,
        artifact_dir=artifact_dir,
        seed=seed,
        discovery_window=_DISC,
        oos_window=_OOS,
    )


def _run_probe_b(mod: ModuleType, artifact_dir: Path) -> dict[str, Any]:
    return mod.probe_one_bar_shift(
        universe=_UNIVERSE,
        iv_loader=_fixture_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        sim=_stub_sim,
        cost_model=None,
        artifact_dir=artifact_dir,
        discovery_window=_DISC,
        oos_window=_OOS,
    )


# --- determinism ---------------------------------------------------------------
def test_shuffle_loader_same_seed_is_byte_identical_and_actually_permutes() -> None:
    mod = _load()
    shuf = mod.shuffle_trigger_loader(
        _fixture_iv_loader, trigger_column="iv_pctile_1y", windows=(_DISC, _OOS), seed=_SEED
    )
    a = shuf("SYN", "iv_surface", start=_DISC[0], end=_OOS[1])
    b = shuf("SYN", "iv_surface", start=_DISC[0], end=_OOS[1])
    base = _fixture_iv_loader("SYN", "iv_surface", start=_DISC[0], end=_OOS[1])
    # Same seed -> identical permuted frame.
    pd.testing.assert_frame_equal(a, b)
    # It is a genuine permutation: the multiset of values is preserved...
    assert sorted(a["iv_pctile_1y"]) == sorted(base["iv_pctile_1y"])
    # ...but the per-date assignment changed (the shuffle actually reshuffles).
    assert list(a["iv_pctile_1y"]) != list(base["iv_pctile_1y"])
    # Count of threshold crossings is preserved WITHIN each window (permutation).
    for lo, hi in (_DISC, _OOS):
        d_a = pd.to_datetime(a["trade_date"]).dt.date
        d_base = pd.to_datetime(base["trade_date"]).dt.date
        n_a = ((d_a >= lo) & (d_a <= hi) & (a["iv_pctile_1y"] > 50.0)).sum()
        n_base = ((d_base >= lo) & (d_base <= hi) & (base["iv_pctile_1y"] > 50.0)).sum()
        assert n_a == n_base


def test_shuffle_loader_different_seed_gives_different_permutation() -> None:
    mod = _load()
    a = mod.shuffle_trigger_loader(
        _fixture_iv_loader, trigger_column="iv_pctile_1y", windows=(_DISC, _OOS), seed=1
    )("SYN", "iv_surface", start=_DISC[0], end=_OOS[1])
    b = mod.shuffle_trigger_loader(
        _fixture_iv_loader, trigger_column="iv_pctile_1y", windows=(_DISC, _OOS), seed=2
    )("SYN", "iv_surface", start=_DISC[0], end=_OOS[1])
    assert list(a["iv_pctile_1y"]) != list(b["iv_pctile_1y"])


def test_probe_shuffled_trigger_is_deterministic(tmp_path: Path) -> None:
    mod = _load()
    r1 = _run_probe_a(mod, tmp_path / "a1")
    r2 = _run_probe_a(mod, tmp_path / "a2")
    assert r1 == r2
    # The shuffled null must not advance (the whole point of the probe).
    assert r1["shuffled"]["advanced"] is False
    assert r1["pass"] is True


def test_probe_one_bar_shift_is_deterministic(tmp_path: Path) -> None:
    mod = _load()
    r1 = _run_probe_b(mod, tmp_path / "b1")
    r2 = _run_probe_b(mod, tmp_path / "b2")
    assert r1 == r2
    # review_flags is a stable, sorted-by-construction list of literal strings.
    assert isinstance(r1["review_flags"], list)
    assert r1["shifted"]["advanced"] is False


# --- no-ledger-write guard -----------------------------------------------------
def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_probe_writes_only_campaign_artifacts_no_manifest(tmp_path: Path) -> None:
    """Running a probe must not create or mutate any trial manifest.

    A sentinel ``trial_manifest.json`` + ``generated_trial_manifest.json`` are
    placed beside the scratch tree; after the probe the ONLY files written are
    ``CAMPAIGN-*.json`` in the scratch artifact dir and the sentinels are
    byte-identical.
    """
    mod = _load()
    ledger_dir = tmp_path / "optionsr_logs"
    ledger_dir.mkdir(parents=True)
    manifests = {
        "trial_manifest.json": ledger_dir / "trial_manifest.json",
        "generated_trial_manifest.json": ledger_dir / "generated_trial_manifest.json",
    }
    for name, p in manifests.items():
        p.write_text(f'{{"sentinel": "{name}", "trials": []}}', encoding="utf-8")
    before = {name: _sha(p) for name, p in manifests.items()}

    artifact_dir = tmp_path / "scratch_artifacts"
    result = _run_probe_a(mod, artifact_dir)
    assert result["pass"] is True

    after = {name: _sha(p) for name, p in manifests.items()}
    assert before == after, "probe mutated a trial manifest (null probes must not)"

    # Only CAMPAIGN artifacts were written into the scratch dir.
    written = sorted(p.name for p in artifact_dir.glob("*"))
    assert written, "expected the runner to write campaign artifacts to the scratch dir"
    assert all(n.startswith("CAMPAIGN-") and n.endswith(".json") for n in written), written

    # No manifest file was created anywhere under the scratch tree.
    stray = [
        p
        for p in tmp_path.rglob("*trial_manifest*.json")
        if p.resolve() not in {m.resolve() for m in manifests.values()}
    ]
    assert stray == [], f"probe created a stray trial manifest: {stray}"
