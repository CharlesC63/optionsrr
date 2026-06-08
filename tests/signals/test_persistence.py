"""Tests for ``optionsr.signals._persistence``.

Resolves the testing side of Phase 6 deviation (i): the math primitive
``find_min_d`` is pure, this helper is the disk-write contract for
signal sleeves.

All tests use ``tmp_path`` — no real per_ticker files are touched.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from optionsr.signals._persistence import (
    FracDiffEntryDict,
    read_per_ticker,
    write_frac_diff_d,
)


def _seed(tmp_path: Path, ticker: str = "SPY", version: str = "v1-test") -> Path:
    """Seed a minimum-valid per_ticker file and return the directory."""
    path = tmp_path / f"{ticker}.yaml"
    payload = {
        "ticker": ticker,
        "universe_version": version,
        "last_updated": "2026-05-17",
        "frac_diff": {},
        "calibration": {},
        "regime_tags": {},
    }
    with path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(payload, fh, sort_keys=False)
    return tmp_path


def _entry(d: float = 0.42) -> FracDiffEntryDict:
    return {
        "d": d,
        "adf_threshold": 0.01,
        "adf_pvalue": 0.005,
        "series_label": "log_aggressive_flow",
        "fit_window": {"start": "2024-01-02", "end": "2026-04-30", "n_obs": 12345},
        "fit_timestamp": "2026-05-17T08:29:14Z",
        "mlfinpy_thresh": 1e-5,
        "notes": None,
    }


def test_write_then_read(tmp_path: Path) -> None:
    d = _seed(tmp_path)
    write_frac_diff_d(d, "SPY", "f8", _entry())
    got = read_per_ticker(d, "SPY")
    assert got["frac_diff"]["f8"]["d"] == pytest.approx(0.42)
    assert got["frac_diff"]["f8"]["series_label"] == "log_aggressive_flow"


def test_write_is_idempotent(tmp_path: Path) -> None:
    d = _seed(tmp_path)
    write_frac_diff_d(d, "SPY", "f8", _entry(0.4))
    write_frac_diff_d(d, "SPY", "f8", _entry(0.5))  # overwrite
    got = read_per_ticker(d, "SPY")
    assert got["frac_diff"]["f8"]["d"] == pytest.approx(0.5)


def test_multiple_features_coexist(tmp_path: Path) -> None:
    d = _seed(tmp_path)
    write_frac_diff_d(d, "SPY", "f8", _entry(0.42))
    write_frac_diff_d(d, "SPY", "f9", _entry(0.51))
    got = read_per_ticker(d, "SPY")
    assert set(got["frac_diff"].keys()) == {"f8", "f9"}


def test_calibration_and_regime_preserved(tmp_path: Path) -> None:
    d = _seed(tmp_path)
    # Hand-edit calibration to simulate Phase 8+ writes.
    path = d / "SPY.yaml"
    raw = yaml.safe_load(path.read_text())
    raw["calibration"] = {"phase_8": "hello"}
    raw["regime_tags"] = {"trend_up": 0.6}
    path.write_text(yaml.safe_dump(raw, sort_keys=False))

    write_frac_diff_d(d, "SPY", "f8", _entry())

    got = read_per_ticker(d, "SPY")
    assert got["calibration"] == {"phase_8": "hello"}
    assert got["regime_tags"] == {"trend_up": 0.6}


def test_last_updated_advances(tmp_path: Path) -> None:
    d = _seed(tmp_path)
    write_frac_diff_d(d, "SPY", "f8", _entry())
    got = read_per_ticker(d, "SPY")
    assert got["last_updated"] != "2026-05-17"  # bumped to ISO timestamp


def test_universe_version_override(tmp_path: Path) -> None:
    d = _seed(tmp_path, version="v0-stale")
    write_frac_diff_d(d, "SPY", "f8", _entry(), universe_version="v1-test")
    got = read_per_ticker(d, "SPY")
    assert got["universe_version"] == "v1-test"


def test_universe_version_preserved_when_unset(tmp_path: Path) -> None:
    d = _seed(tmp_path, version="v1-test")
    write_frac_diff_d(d, "SPY", "f8", _entry())  # no universe_version arg
    got = read_per_ticker(d, "SPY")
    assert got["universe_version"] == "v1-test"


def test_refuses_to_create_new_file(tmp_path: Path) -> None:
    # Nothing seeded — must refuse.
    with pytest.raises(FileNotFoundError, match="refusing to create"):
        write_frac_diff_d(tmp_path, "SPY", "f8", _entry())


def test_ticker_mismatch_raises(tmp_path: Path) -> None:
    d = _seed(tmp_path, ticker="SPY")
    # Try to write under filename SPY.yaml but pass ticker="AAPL" — write goes
    # to SPY.yaml but the file's ticker field is "SPY", so ValueError.
    with pytest.raises(ValueError, match="does not match"):
        # First seed an AAPL file with mismatched internal ticker.
        bad = d / "AAPL.yaml"
        bad.write_text(
            yaml.safe_dump(
                {
                    "ticker": "SPY",  # mismatch with filename
                    "universe_version": "v1-test",
                    "last_updated": "2026-05-17",
                },
                sort_keys=False,
            )
        )
        write_frac_diff_d(d, "AAPL", "f8", _entry())


def test_read_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_per_ticker(tmp_path, "DOES_NOT_EXIST")


def test_round_trip_preserves_yaml_structure(tmp_path: Path) -> None:
    """After write, the file must still parse as the same top-level shape."""
    d = _seed(tmp_path)
    write_frac_diff_d(d, "SPY", "f8", _entry())
    raw = yaml.safe_load((d / "SPY.yaml").read_text())
    assert set(raw.keys()) >= {
        "ticker",
        "universe_version",
        "last_updated",
        "frac_diff",
        "calibration",
        "regime_tags",
    }
