"""config: radar assembly = DEFAULT_RADAR_TICKERS + operator watchlist."""

from __future__ import annotations

from pathlib import Path

from optionsr.dashboard.backend.config import (
    DEFAULT_RADAR_TICKERS,
    ScanConfig,
    load_config,
    load_watchlist,
)


def test_load_watchlist_missing_file(tmp_path: Path) -> None:
    assert load_watchlist(tmp_path / "absent.yaml") == ()


def test_load_watchlist_dedup_and_upper(tmp_path: Path) -> None:
    path = tmp_path / "wl.yaml"
    path.write_text("tickers:\n  - arkk\n  - AAPL\n  - aapl\n")
    assert load_watchlist(path) == ("ARKK", "AAPL")


def test_load_watchlist_operator_edit_shapes(tmp_path: Path) -> None:
    # Bare top-level list (no "tickers:" mapping)
    bare = tmp_path / "bare.yaml"
    bare.write_text("- spy\n- qqq\n")
    assert load_watchlist(bare) == ("SPY", "QQQ")
    # Scalar under tickers
    scalar = tmp_path / "scalar.yaml"
    scalar.write_text("tickers: nvda\n")
    assert load_watchlist(scalar) == ("NVDA",)
    # Garbage shapes never raise
    junk = tmp_path / "junk.yaml"
    junk.write_text("42\n")
    assert load_watchlist(junk) == ()


def test_load_watchlist_rejects_invalid_symbols(tmp_path: Path) -> None:
    path = tmp_path / "wl.yaml"
    path.write_text('tickers: ["<script>", "BRK.B", "BF-B", "WAYTOOLONGSYMBOL", "SPY"]\n')
    assert load_watchlist(path) == ("BRK.B", "BF-B", "SPY")


def test_cadence_garbage_names_the_env_var(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(ValueError, match="DASHBOARD_CADENCE_SECONDS"):
        load_config(
            {"DASHBOARD_CADENCE_SECONDS": "60s", "DASHBOARD_WATCHLIST": str(tmp_path / "x")}
        )


def test_load_config_merges_default_radar_and_watchlist(tmp_path: Path) -> None:
    path = tmp_path / "wl.yaml"
    path.write_text("tickers: [ARKK, SPY]\n")  # SPY already in the default radar set
    config = load_config(
        {
            "DASHBOARD_WATCHLIST": str(path),
            "DASHBOARD_CACHE_ROOT": str(tmp_path / "cache"),
            "DASHBOARD_CADENCE_SECONDS": "30",
        }
    )
    assert set(DEFAULT_RADAR_TICKERS) <= set(config.universe)
    assert len(config.universe) == len(DEFAULT_RADAR_TICKERS) + 1  # ARKK added, SPY deduped
    assert config.universe[-1] == "ARKK"
    assert config.cadence_seconds == 30
    assert config.cache_root == tmp_path / "cache"


def test_default_radar_is_decoupled_from_retired_chain_universe() -> None:
    # The radar default is a UI watchlist. It deliberately does NOT import the
    # retired-as-universe orats_lake.CHAIN_UNIVERSE (LOCK-048 D2 / P0.4) — but
    # today it covers the same 22 legacy ETF names, pinned here so an
    # accidental divergence is a conscious decision, not a typo.
    from optionsr.data.orats_lake import CHAIN_UNIVERSE

    assert set(DEFAULT_RADAR_TICKERS) == set(CHAIN_UNIVERSE)
    assert len(DEFAULT_RADAR_TICKERS) == 22


def test_cadence_floor() -> None:
    config = load_config({"DASHBOARD_CADENCE_SECONDS": "1", "DASHBOARD_WATCHLIST": "/dev/null"})
    assert config.cadence_seconds == 5


def test_repo_watchlist_file_is_valid() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    watchlist = load_watchlist(repo_root / "config" / "dashboard_watchlist.yaml")
    assert "ARKK" in watchlist
    assert all(t == t.upper() for t in watchlist)


def test_cache_paths() -> None:
    config = ScanConfig(universe=("SPY",), cache_root=Path("data/cache"))
    assert config.massive_cache_dir == Path("data/cache/massive")
    assert config.massive_lake_root == Path("data/cache/massive_lake/historical")
    assert config.orats_cores_root == Path("data/cache/orats/hist-eod-cores")
