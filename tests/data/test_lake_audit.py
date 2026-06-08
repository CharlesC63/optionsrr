"""Hermetic tests for the lake integrity audit (``optionsr.data.lake_audit``).

Loaders are injected as plain functions returning fixture frames — no S3.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from optionsr.data.adjusted import Split
from optionsr.data.lake_audit import audit_lake, coverage_manifest, render_markdown


def _iv_frame(ticker: str, n: int = 3) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "trade_date": pd.date_range("2024-01-02", periods=n).strftime("%Y-%m-%d"),
            "ticker": [ticker] * n,
            "mid_iv": [0.2] * n,
        }
    )


def _bars(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """Build a (trade_date, ticker) panel with a 'close' column."""
    idx = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), tk) for d, tk, _ in rows], names=["trade_date", "ticker"]
    )
    return pd.DataFrame({"close": [c for *_, c in rows]}, index=idx)


def _make_load_iv(chain_has_data: bool = True):
    def load_iv(ticker: str, dataset: str, *, start: date, end: date) -> pd.DataFrame:
        if dataset == "strikes" and not chain_has_data:
            return pd.DataFrame()
        return _iv_frame(ticker)

    return load_iv


class TestAuditLake:
    def test_green_when_all_clean(self) -> None:
        result = audit_lake(
            chain_tickers=["SPY", "QQQ"],
            single_names=["AAPL"],
            index_tickers=["^VIX"],
            datasets=["cores", "strikes"],
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            load_iv=lambda t, d, *, start, end: (
                pd.DataFrame() if (d == "strikes" and t == "AAPL") else _iv_frame(t)
            ),
            load_bars=lambda tickers, *, start, end: _bars(
                [("2024-01-02", tk, 100.0) for tk in tickers]
                + [("2024-01-03", tk, 100.5) for tk in tickers]
            ),
            actions={},
            as_of="2026-06-08",
        )
        assert result.verdict == "GREEN"
        assert result.findings == []
        # coverage: 2 chain tickers x 2 datasets
        assert len(result.coverage) == 4

    def test_single_name_missing_dailies_flagged(self) -> None:
        # Single name with empty 'dailies' → AMBER (the audit checks dailies, never
        # strikes, for non-chain names — so it never trips NonChainTickerError).
        result = audit_lake(
            chain_tickers=[],
            single_names=["AAPL"],
            index_tickers=[],
            datasets=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            load_iv=lambda t, d, *, start, end: pd.DataFrame(),
            load_bars=lambda tickers, *, start, end: _bars([("2024-01-02", "X", 1.0)]),
            actions={},
            as_of="2026-06-08",
        )
        assert any(f.category == "single_name_no_dailies" for f in result.findings)

    def test_red_when_chain_missing(self) -> None:
        result = audit_lake(
            chain_tickers=["SPY"],
            single_names=[],
            index_tickers=[],
            datasets=["strikes"],
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            load_iv=_make_load_iv(chain_has_data=False),
            load_bars=lambda tickers, *, start, end: _bars([("2024-01-02", "SPY", 100.0)]),
            actions={},
            as_of="2026-06-08",
        )
        assert result.verdict == "RED"
        assert any(f.category == "chain_missing" for f in result.findings)

    def test_red_on_unregistered_split_jump(self) -> None:
        # A ~0.5 close jump for a ticker with NO registered action → flagged.
        bars = _bars([("2024-03-01", "SPY", 240.0), ("2024-03-04", "SPY", 120.0)])
        result = audit_lake(
            chain_tickers=["SPY"],
            single_names=[],
            index_tickers=[],
            datasets=["cores"],
            start=date(2024, 3, 1),
            end=date(2024, 3, 31),
            load_iv=lambda t, d, *, start, end: _iv_frame(t),
            load_bars=lambda tickers, *, start, end: bars,
            actions={},
            as_of="2026-06-08",
        )
        assert result.verdict == "RED"
        assert any(f.category == "unregistered_split" for f in result.findings)

    def test_registered_split_is_not_flagged_but_counted(self) -> None:
        bars = _bars([("2023-05-04", "SMH", 240.0), ("2023-05-05", "SMH", 120.0)])
        actions = {"SMH": [Split("SMH", date(2023, 5, 5), 2.0)]}
        captured: dict[str, object] = {}

        def load_bars(tickers, *, start, end):  # type: ignore[no-untyped-def]
            captured["start"] = start
            return bars

        result = audit_lake(
            chain_tickers=["SMH"],
            single_names=[],
            index_tickers=[],
            datasets=["cores"],
            start=date(2023, 5, 1),
            end=date(2023, 5, 31),
            load_iv=lambda t, d, *, start, end: _iv_frame(t),
            load_bars=load_bars,
            actions=actions,
            as_of="2026-06-08",
            split_scan_start=date(2016, 1, 1),  # full-history scan window
        )
        # The split-band jump IS detected but registered → not a finding, and the
        # summary records it as registered.
        assert not any(f.category == "unregistered_split" for f in result.findings)
        assert result.split_scan == {"jumps_total": 1, "registered": 1, "unregistered": 0}
        # The scan uses the full-history window, not the coverage start.
        assert captured["start"] == date(2016, 1, 1)

    def test_render_and_manifest(self) -> None:
        result = audit_lake(
            chain_tickers=["SPY"],
            single_names=[],
            index_tickers=[],
            datasets=["cores"],
            start=date(2024, 1, 1),
            end=date(2024, 1, 31),
            load_iv=lambda t, d, *, start, end: _iv_frame(t),
            load_bars=lambda tickers, *, start, end: _bars([("2024-01-02", "SPY", 1.0)]),
            actions={},
            as_of="2026-06-08",
        )
        md = render_markdown(result)
        assert "Research Lake Integrity Audit — 2026-06-08" in md
        assert f"Verdict: {result.verdict}" in md
        manifest = coverage_manifest(result)
        assert manifest["verdict"] == result.verdict
        assert manifest["coverage"][0]["ticker"] == "SPY"
