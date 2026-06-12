"""Truth table for the deterministic coverage predicate (PR-DATA-TRUST-048).

Hermetic: tmp-path registries only, no lake, no network. The fail-safe direction
is pinned hard: UNKNOWN -> covered=True (bury, the pre-048 behaviour); only a
POSITIVELY KNOWN gap flips covered to False.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from optionsr.agents.research.data_coverage import (
    CoverageReport,
    weekday_count,
    window_covered,
    windows_fully_covered,
)

_DISC = (date(2023, 1, 1), date(2024, 6, 30))
_OOS = (date(2024, 7, 1), date(2025, 6, 30))
_U4 = ("SPY", "QQQ", "IWM", "DIA")


def _registry(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "data_coverage.yaml"
    p.write_text(body, encoding="utf-8")
    return p


_SEEDED = """
schema_version: "1.0"
gaps:
  - id: summaries-tail
    dataset: summaries
    tickers: "*"
    gap_start: "2025-05-01"
    gap_end: "2025-06-30"
    status: open
  - id: fcst-blind-tail
    dataset: monies_forecast
    tickers: ["SPY", "QQQ", "IWM", "DIA"]
    gap_start: "2025-05-01"
    gap_end: "2025-06-30"
    status: open
"""


# --- truth table ------------------------------------------------------------


def test_gapped_window_is_not_covered(tmp_path: Path) -> None:
    reg = _registry(tmp_path, _SEEDED)
    out = windows_fully_covered("monies_forecast", _U4, _DISC, _OOS, registry_path=reg)
    assert isinstance(out, CoverageReport)
    assert out.covered is False
    assert out.status == "gapped"
    assert [g["id"] for g in out.gaps] == ["fcst-blind-tail"]
    # 2025-05-01..2025-06-30 inclusive: 43 weekdays (holiday-naive convention);
    # discovery never touches the gap.
    assert out.blind_trading_days == {"discovery": 0, "oos": 43}
    assert out.gaps[0]["overlap"] == {"oos": ["2025-05-01", "2025-06-30"]}


def test_window_before_gap_is_covered(tmp_path: Path) -> None:
    reg = _registry(tmp_path, _SEEDED)
    early_oos = (date(2024, 7, 1), date(2025, 4, 30))
    out = windows_fully_covered("monies_forecast", _U4, _DISC, early_oos, registry_path=reg)
    assert out.covered is True
    assert out.status == "covered"  # the dataset IS described by the registry
    assert out.gaps == []
    assert out.blind_trading_days == {"discovery": 0, "oos": 0}


def test_unknown_dataset_fails_safe_to_covered(tmp_path: Path) -> None:
    reg = _registry(tmp_path, _SEEDED)
    out = windows_fully_covered("system:squeeze_ultra", _U4, _DISC, _OOS, registry_path=reg)
    assert out.covered is True
    assert out.status == "unknown"  # neither registry nor runtime knows it -> bury


def test_missing_registry_fails_safe_to_unknown_covered(tmp_path: Path) -> None:
    out = windows_fully_covered(
        "monies_forecast", _U4, _DISC, _OOS, registry_path=tmp_path / "absent.yaml"
    )
    assert out.covered is True
    assert out.status == "unknown"


def test_closed_gap_does_not_match(tmp_path: Path) -> None:
    reg = _registry(tmp_path, _SEEDED.replace("status: open", "status: closed"))
    out = windows_fully_covered("monies_forecast", _U4, _DISC, _OOS, registry_path=reg)
    assert out.covered is True  # harvest PR closed the gaps -> re-armed


def test_ticker_scoping_misses_disjoint_universe(tmp_path: Path) -> None:
    reg = _registry(tmp_path, _SEEDED)
    out = windows_fully_covered("monies_forecast", ("XLE", "XLK"), _DISC, _OOS, registry_path=reg)
    # fcst-blind-tail lists only the four index ETFs; XLE/XLK are not affected.
    assert out.covered is True
    # but the "*" summaries gap matches ANY universe:
    out2 = windows_fully_covered("summaries", ("XLE",), _DISC, _OOS, registry_path=reg)
    assert out2.covered is False


def test_runtime_tripwire_attr_flags_blind_tail_without_registry(tmp_path: Path) -> None:
    out = windows_fully_covered(
        "monies_forecast",
        _U4,
        _DISC,
        _OOS,
        registry_path=tmp_path / "absent.yaml",
        runtime_coverage_end={"iv_fcst_ratio_coverage_end": "2025-04-30"},
    )
    assert out.covered is False
    assert out.status == "gapped"
    assert out.gaps[0]["id"] == "runtime:iv_fcst_ratio_coverage_end"
    # blind tail = 2025-05-01..2025-06-30 within the OOS window
    assert out.blind_trading_days == {"discovery": 0, "oos": 43}


def test_runtime_attr_at_window_end_is_covered(tmp_path: Path) -> None:
    out = windows_fully_covered(
        "monies_forecast",
        _U4,
        _DISC,
        _OOS,
        registry_path=tmp_path / "absent.yaml",
        runtime_coverage_end={"iv_fcst_ratio_coverage_end": "2025-06-30"},
    )
    assert out.covered is True
    assert out.status == "covered"  # the runtime attr was seen -> not unknown


def test_overlapping_gaps_do_not_double_count(tmp_path: Path) -> None:
    reg = _registry(
        tmp_path,
        """
gaps:
  - {id: a, dataset: d, tickers: "*", gap_start: "2025-05-01", gap_end: "2025-06-15"}
  - {id: b, dataset: d, tickers: "*", gap_start: "2025-06-01", gap_end: "2025-06-30"}
""",
    )
    out = windows_fully_covered("d", _U4, _DISC, _OOS, registry_path=reg)
    assert len(out.gaps) == 2
    assert out.blind_trading_days["oos"] == 43  # merged union, not 33 + 22


def test_as_dict_round_trips_json_serialisable(tmp_path: Path) -> None:
    import json

    reg = _registry(tmp_path, _SEEDED)
    d = windows_fully_covered("monies_forecast", _U4, _DISC, _OOS, registry_path=reg).as_dict()
    assert json.loads(json.dumps(d)) == d
    assert d["dataset"] == "monies_forecast"
    assert d["oos_window"] == ["2024-07-01", "2025-06-30"]


# --- weekday convention -----------------------------------------------------


def test_weekday_count_is_holiday_naive_inclusive() -> None:
    assert weekday_count(date(2025, 5, 1), date(2025, 6, 30)) == 43
    assert weekday_count(date(2025, 5, 3), date(2025, 5, 4)) == 0  # Sat..Sun
    assert weekday_count(date(2025, 5, 5), date(2025, 5, 5)) == 1
    assert weekday_count(date(2025, 5, 6), date(2025, 5, 5)) == 0  # empty


# --- the retest-condition check ----------------------------------------------


def test_window_covered_tracks_registry_state(tmp_path: Path) -> None:
    reg = _registry(tmp_path, _SEEDED)
    assert window_covered(["monies_forecast", "summaries"], _U4, _OOS, registry_path=reg) is False
    reg2 = _registry(tmp_path, _SEEDED.replace("status: open", "status: closed"))
    assert window_covered(["monies_forecast", "summaries"], _U4, _OOS, registry_path=reg2) is True


def test_window_covered_fails_closed_for_registry_unknown_datasets(tmp_path: Path) -> None:
    """Re-arm/lift direction: a dataset the registry has never described is NOT
    covered — an edge parked on a runtime-tripwire-only gap (or against a
    missing registry) stays parked; nothing re-arms by silence."""
    reg = _registry(tmp_path, _SEEDED)
    assert window_covered(["system:x"], _U4, _OOS, registry_path=reg) is False
    assert window_covered(["cores"], _U4, _OOS, registry_path=tmp_path / "absent.yaml") is False
    # a malformed registry is treated like a missing one (fail-closed here too)
    bad = tmp_path / "bad.yaml"
    bad.write_text("gaps: [: nope", encoding="utf-8")
    assert window_covered(["summaries"], _U4, _OOS, registry_path=bad) is False


def test_wildcard_tickers_as_list_matches_everything(tmp_path: Path) -> None:
    reg = _registry(
        tmp_path,
        """
gaps:
  - {id: g, dataset: summaries, tickers: ["*"],
     gap_start: "2025-05-01", gap_end: "2025-06-30", status: open}
""",
    )
    out = windows_fully_covered("summaries", ("XOP",), _DISC, _OOS, registry_path=reg)
    assert out.covered is False  # ["*"] is the wildcard, same as "*"
