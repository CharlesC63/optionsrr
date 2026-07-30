"""Tests for the P2.5 window/embargo derivation (R9+R10).

Covers: coverage-registry loading (fail-LOUD), the R10 embargo + tail
inequalities, coverage-bound checks, auto-derivation from a synthetic registry,
env-override validation (all-four vs partial vs invalid), and the horizon
ceiling constant.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

import optionsr.agents.research.windows as windows_mod
from optionsr.agents.research.windows import (
    MANAGEMENT_HOLD_BUFFER_DAYS,
    MAX_LABEL_HORIZON_DAYS,
    MAX_TARGET_DTE_HIGH,
    DatasetCoverage,
    WindowDerivationError,
    derive_windows,
    load_dataset_coverage,
    oos_span_days_in_force,
    resolve_windows,
    validate_windows,
)
from optionsr.lib.afml.research_windows import ResearchWindowsConfigError, load_oos_span_days

_BINDING = ("iv_surface", "strikes", "bars")


def _write_registry(
    path: Path,
    *,
    iv=("2022-01-03", "2026-06-24"),
    strikes=("2007-01-03", "2026-06-24"),
    bars=("2016-07-05", "2026-07-02"),
    extra: str = "",
) -> Path:
    body = f"""schema_version: "1.0"
datasets:
  iv_surface:
    coverage_start: "{iv[0]}"
    coverage_end: "{iv[1]}"
  strikes:
    coverage_start: "{strikes[0]}"
    coverage_end: "{strikes[1]}"
  bars:
    coverage_start: "{bars[0]}"
    coverage_end: "{bars[1]}"
{extra}
"""
    path.write_text(body, encoding="utf-8")
    return path


# --- horizon ceiling ---------------------------------------------------------
def test_horizon_ceiling_is_max_dte_plus_management_buffer() -> None:
    assert MAX_LABEL_HORIZON_DAYS == MAX_TARGET_DTE_HIGH + MANAGEMENT_HOLD_BUFFER_DAYS
    assert MAX_TARGET_DTE_HIGH == 60  # H3 position book widest expiry (30-45(-60) DTE)


# --- load_dataset_coverage: fail-LOUD ----------------------------------------
def test_load_missing_registry_raises(tmp_path: Path) -> None:
    with pytest.raises(WindowDerivationError, match="missing"):
        load_dataset_coverage(tmp_path / "absent.yaml")


def test_load_malformed_registry_raises(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text("this: [unclosed", encoding="utf-8")
    with pytest.raises(WindowDerivationError, match="unreadable/malformed"):
        load_dataset_coverage(p)


def test_load_missing_binding_dataset_raises(tmp_path: Path) -> None:
    p = tmp_path / "reg.yaml"
    p.write_text(
        'datasets:\n  iv_surface:\n    coverage_start: "2022-01-03"\n'
        '    coverage_end: "2026-06-24"\n',
        encoding="utf-8",
    )
    with pytest.raises(WindowDerivationError, match="binding dataset 'strikes' missing"):
        load_dataset_coverage(p)


def test_load_inverted_stamp_raises(tmp_path: Path) -> None:
    p = _write_registry(tmp_path / "reg.yaml", iv=("2026-06-24", "2022-01-03"))
    with pytest.raises(WindowDerivationError, match="coverage_start .* > coverage_end"):
        load_dataset_coverage(p)


def test_load_no_datasets_block_raises(tmp_path: Path) -> None:
    p = tmp_path / "reg.yaml"
    p.write_text("gaps: []\n", encoding="utf-8")
    with pytest.raises(WindowDerivationError, match="no non-empty 'datasets:'"):
        load_dataset_coverage(p)


def test_load_reads_the_real_repo_registry() -> None:
    cov = load_dataset_coverage(Path("config") / "data_coverage.yaml")
    assert set(cov) == set(_BINDING)
    assert isinstance(cov["iv_surface"], DatasetCoverage)


# --- validate_windows: R10 inequalities --------------------------------------
def _cov():
    return {"start": date(2022, 1, 3), "end": date(2026, 6, 24)}


def test_validate_accepts_a_compliant_layout() -> None:
    validate_windows(
        (date(2022, 1, 3), date(2025, 2, 14)),
        (date(2025, 4, 21), date(2026, 4, 20)),
        coverage_start=date(2022, 1, 3),
        coverage_end=date(2026, 6, 24),
        horizon_days=65,
    )


def test_validate_rejects_short_embargo() -> None:
    # OOS starts only 10 days after discovery ends -> < 65-day horizon.
    with pytest.raises(WindowDerivationError, match="embargo violated"):
        validate_windows(
            (date(2024, 1, 1), date(2024, 6, 30)),
            (date(2024, 7, 10), date(2025, 6, 30)),
            coverage_start=date(2022, 1, 1),
            coverage_end=date(2026, 6, 24),
            horizon_days=65,
        )


def test_validate_rejects_short_tail() -> None:
    # OOS ends only 10 days before coverage_end -> < 65-day tail buffer.
    with pytest.raises(WindowDerivationError, match="tail buffer violated"):
        validate_windows(
            (date(2022, 1, 1), date(2024, 1, 1)),
            (date(2024, 6, 1), date(2026, 6, 14)),
            coverage_start=date(2022, 1, 1),
            coverage_end=date(2026, 6, 24),
            horizon_days=65,
        )


def test_validate_rejects_out_of_coverage() -> None:
    with pytest.raises(WindowDerivationError, match="precedes coverage_start"):
        validate_windows(
            (date(2021, 1, 1), date(2024, 1, 1)),
            (date(2024, 6, 1), date(2025, 1, 1)),
            coverage_start=date(2022, 1, 1),
            coverage_end=date(2026, 6, 24),
            horizon_days=65,
        )
    with pytest.raises(WindowDerivationError, match="exceeds coverage_end"):
        validate_windows(
            (date(2022, 1, 1), date(2024, 1, 1)),
            (date(2024, 6, 1), date(2027, 1, 1)),
            coverage_start=date(2022, 1, 1),
            coverage_end=date(2026, 6, 24),
            horizon_days=65,
        )


def test_validate_rejects_non_disjoint_windows() -> None:
    with pytest.raises(WindowDerivationError, match="disjoint"):
        validate_windows(
            (date(2022, 1, 1), date(2024, 7, 1)),
            (date(2024, 6, 1), date(2025, 1, 1)),
            coverage_start=date(2022, 1, 1),
            coverage_end=date(2026, 6, 24),
            horizon_days=65,
        )


# --- derive_windows ----------------------------------------------------------
def test_derive_produces_r10_valid_windows() -> None:
    cov = {
        "iv_surface": DatasetCoverage("iv_surface", date(2022, 1, 3), date(2026, 6, 24)),
        "strikes": DatasetCoverage("strikes", date(2007, 1, 3), date(2026, 6, 24)),
        "bars": DatasetCoverage("bars", date(2016, 7, 5), date(2026, 7, 2)),
    }
    w = derive_windows(cov, horizon_days=65, oos_span_days=365)
    # Intersection: start = max(2022-01-03, ...) ; end = min(2026-06-24, ...).
    assert w.coverage_start == date(2022, 1, 3)
    assert w.coverage_end == date(2026, 6, 24)
    # R10 both directions hold on the derived layout.
    assert (w.oos[0] - w.discovery[1]).days >= 65
    assert (w.coverage_end - w.oos[1]).days >= 65
    assert w.discovery[0] < w.discovery[1] < w.oos[0] < w.oos[1]
    assert w.source == "derived"


def test_derive_fails_loud_when_span_too_short() -> None:
    # A ~9-month intersection cannot fit a 365d OOS + 2*65d embargo/tail.
    cov = {
        "iv_surface": DatasetCoverage("iv_surface", date(2025, 1, 1), date(2025, 9, 30)),
        "strikes": DatasetCoverage("strikes", date(2007, 1, 3), date(2026, 6, 24)),
        "bars": DatasetCoverage("bars", date(2016, 7, 5), date(2026, 7, 2)),
    }
    with pytest.raises(WindowDerivationError, match="too short"):
        derive_windows(cov, horizon_days=65, oos_span_days=365)


def test_derive_fails_loud_on_empty_intersection() -> None:
    cov = {
        "iv_surface": DatasetCoverage("iv_surface", date(2025, 1, 1), date(2026, 1, 1)),
        "strikes": DatasetCoverage("strikes", date(2007, 1, 3), date(2010, 1, 1)),
        "bars": DatasetCoverage("bars", date(2016, 7, 5), date(2026, 7, 2)),
    }
    with pytest.raises(WindowDerivationError, match="empty/degenerate"):
        derive_windows(cov, horizon_days=65, oos_span_days=365)


# --- resolve_windows: derive vs env override ---------------------------------
def test_resolve_auto_derives_with_no_env(tmp_path: Path) -> None:
    p = _write_registry(tmp_path / "reg.yaml")
    w = resolve_windows(p, env={})
    assert w.source == "derived"
    assert (w.oos[0] - w.discovery[1]).days >= MAX_LABEL_HORIZON_DAYS


def test_resolve_accepts_valid_all_four_env_override(tmp_path: Path) -> None:
    p = _write_registry(tmp_path / "reg.yaml")
    env = {
        "RESEARCH_DISCOVERY_START": "2022-01-03",
        "RESEARCH_DISCOVERY_END": "2024-06-30",
        "RESEARCH_OOS_START": "2024-10-01",  # 93 days after -> >= 65
        "RESEARCH_OOS_END": "2025-06-30",
    }
    w = resolve_windows(p, env=env)
    assert w.source == "env-override"
    assert w.discovery == (date(2022, 1, 3), date(2024, 6, 30))
    assert w.oos == (date(2024, 10, 1), date(2025, 6, 30))


def test_resolve_rejects_env_override_that_breaks_embargo(tmp_path: Path) -> None:
    p = _write_registry(tmp_path / "reg.yaml")
    env = {
        "RESEARCH_DISCOVERY_START": "2022-01-03",
        "RESEARCH_DISCOVERY_END": "2024-06-30",
        "RESEARCH_OOS_START": "2024-07-10",  # only 10 days after -> < 65
        "RESEARCH_OOS_END": "2025-06-30",
    }
    with pytest.raises(WindowDerivationError, match="embargo violated"):
        resolve_windows(p, env=env)


def test_resolve_rejects_partial_env_override(tmp_path: Path) -> None:
    p = _write_registry(tmp_path / "reg.yaml")
    env = {
        "RESEARCH_DISCOVERY_START": "2022-01-03",
        "RESEARCH_OOS_END": "2025-06-30",
    }
    with pytest.raises(WindowDerivationError, match="partial window env override"):
        resolve_windows(p, env=env)


def test_resolve_env_override_must_stay_within_coverage(tmp_path: Path) -> None:
    p = _write_registry(tmp_path / "reg.yaml")
    env = {
        "RESEARCH_DISCOVERY_START": "2021-01-01",  # before coverage_start 2022-01-03
        "RESEARCH_DISCOVERY_END": "2024-06-30",
        "RESEARCH_OOS_START": "2024-10-01",
        "RESEARCH_OOS_END": "2025-06-30",
    }
    with pytest.raises(WindowDerivationError, match="precedes coverage_start"):
        resolve_windows(p, env=env)


def test_resolve_fails_loud_on_unreadable_registry(tmp_path: Path) -> None:
    with pytest.raises(WindowDerivationError):
        resolve_windows(tmp_path / "nope.yaml", env={})


def test_resolve_over_the_real_repo_registry() -> None:
    w = resolve_windows(Path("config") / "data_coverage.yaml", env={})
    assert w.source == "derived"
    assert (w.oos[0] - w.discovery[1]).days >= MAX_LABEL_HORIZON_DAYS
    assert (w.coverage_end - w.oos[1]).days >= MAX_LABEL_HORIZON_DAYS


# --- oos_span_days from config (LOCK-027 am-002 D3.1) ------------------------
def test_default_span_comes_from_the_research_windows_config() -> None:
    """No-arg derivation lays out EXACTLY the span the config carries.

    The value itself is deliberately unpinned (365 shipped, 1095 proposed —
    the operator flips the config in the am-002 ratifying merge and this suite
    must hold under both states); the WIRING is what is pinned: default-path
    derivation == explicit derivation at the config's own value.
    """
    span = oos_span_days_in_force()
    assert span == load_oos_span_days()
    cov = load_dataset_coverage(Path("config") / "data_coverage.yaml")
    w_default = derive_windows(cov)
    w_explicit = derive_windows(cov, oos_span_days=span)
    assert w_default == w_explicit
    assert (w_default.oos[1] - w_default.oos[0]).days == span - 1


@pytest.mark.parametrize("span_days", [365, 1095])
def test_derivation_fits_both_the_shipped_and_the_proposed_span(span_days: int) -> None:
    """Both am-002 states — 365 in force and 1095 proposed — derive R10-valid
    windows from the REAL repo registry, with the exact requested OOS length
    and the documented discovery cost (a longer OOS eats discovery tail)."""
    cov = load_dataset_coverage(Path("config") / "data_coverage.yaml")
    w = derive_windows(cov, oos_span_days=span_days)
    assert (w.oos[1] - w.oos[0]).days == span_days - 1
    assert (w.oos[0] - w.discovery[1]).days >= MAX_LABEL_HORIZON_DAYS
    assert (w.coverage_end - w.oos[1]).days >= MAX_LABEL_HORIZON_DAYS
    assert w.discovery[0] < w.discovery[1] < w.oos[0] < w.oos[1]


def test_a_longer_oos_span_shifts_discovery_not_the_tail() -> None:
    """The honest cost inscribed in am-002: OOS_end is pinned to the coverage
    edge minus the tail buffer, so every extra OOS day comes out of the
    DISCOVERY span, day for day."""
    cov = load_dataset_coverage(Path("config") / "data_coverage.yaml")
    w365 = derive_windows(cov, oos_span_days=365)
    w1095 = derive_windows(cov, oos_span_days=1095)
    assert w365.oos[1] == w1095.oos[1]  # tail-pinned OOS end does not move
    assert w365.discovery[0] == w1095.discovery[0]  # discovery start is coverage start
    lost = (w365.discovery[1] - w1095.discovery[1]).days
    assert lost == 1095 - 365  # 730 days of discovery, day for day


def test_config_error_translates_to_window_derivation_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A broken span config must refuse the loop the same way a broken coverage
    registry does — WindowDerivationError, no fallback."""

    def _boom(config_path: object = None) -> int:
        raise ResearchWindowsConfigError("synthetic config failure")

    monkeypatch.setattr(windows_mod, "load_oos_span_days", _boom)
    cov = load_dataset_coverage(Path("config") / "data_coverage.yaml")
    with pytest.raises(WindowDerivationError, match="cannot resolve oos_span_days"):
        derive_windows(cov)
    # An EXPLICIT span never touches the config and still derives.
    assert derive_windows(cov, oos_span_days=365).source == "derived"


def test_env_override_path_does_not_read_the_span_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An all-four env override supplies its own window; the span config is not
    consulted, so a broken config cannot block an explicit override."""

    def _boom(config_path: object = None) -> int:
        raise ResearchWindowsConfigError("synthetic config failure")

    monkeypatch.setattr(windows_mod, "load_oos_span_days", _boom)
    p = _write_registry(tmp_path / "reg.yaml")
    env = {
        "RESEARCH_DISCOVERY_START": "2022-01-03",
        "RESEARCH_DISCOVERY_END": "2024-06-30",
        "RESEARCH_OOS_START": "2024-10-01",
        "RESEARCH_OOS_END": "2025-06-30",
    }
    w = resolve_windows(p, env=env)
    assert w.source == "env-override"


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
