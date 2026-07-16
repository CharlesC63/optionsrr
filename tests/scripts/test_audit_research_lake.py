"""P1.5 audit driver — hermetic tests for the live-seam plumbing.

The dimension ENGINES are tested in ``tests/data/audit/``; this file pins the
driver's own contracts: the GATE-4 exit-code mapping, partial-run isolation,
the budget-charging client proxy (R4), the missing-key-vs-loud-error S3 read
semantics, the truncated-day disclosure parser, and the d5 sampler's
day-selection bounds. No S3 client is ever constructed.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError
from scripts import audit_research_lake as driver


# ---------------------------------------------------------------------------
# exit-code contract (GATE 4)
# ---------------------------------------------------------------------------
def test_exit_pass_full_run_is_zero() -> None:
    assert driver._exit_code("PASS", partial=False, budget_tripped=False) == 0


def test_exit_skips_is_two() -> None:
    assert driver._exit_code("PASS-WITH-SKIPS", partial=False, budget_tripped=False) == 2


def test_exit_partial_run_can_never_be_zero() -> None:
    assert driver._exit_code("PASS", partial=True, budget_tripped=False) == 2


def test_exit_fail_is_one() -> None:
    assert driver._exit_code("FAIL", partial=False, budget_tripped=False) == 1


def test_exit_budget_trip_forces_one_even_on_pass() -> None:
    assert driver._exit_code("PASS", partial=False, budget_tripped=True) == 1


def test_partial_out_dir_is_isolated_from_gate4_artifacts() -> None:
    keys = ["d1", "d2", "d3", "d4", "d5", "d6"]
    assert driver._out_dir_name("2026-07-12", keys, keys) == "DATA_AUDIT_703_2026-07-12"
    assert (
        driver._out_dir_name("2026-07-12", ["d1", "d4"], keys)
        == "DATA_AUDIT_703_2026-07-12__partial-d1-d4"
    )


# ---------------------------------------------------------------------------
# budgeted client proxy (R4)
# ---------------------------------------------------------------------------
class _StubS3:
    def __init__(self, body: bytes = b"x" * 10) -> None:
        self._body = body
        self.calls: list[str] = []

    def get_object(self, **kw: object) -> dict:
        self.calls.append("get_object")

        class _Body:
            def __init__(self, b: bytes) -> None:
                self._b = b

            def read(self) -> bytes:
                return self._b

        return {"Body": _Body(self._body), "ContentLength": len(self._body)}

    def list_objects_v2(self, **kw: object) -> dict:
        self.calls.append("list_objects_v2")
        return {"Contents": [], "IsTruncated": False}


def test_budgeted_client_charges_requests_and_bytes() -> None:
    budget = S3Budget(max_requests=10, max_bytes=1000)
    client = driver._BudgetedClient(_StubS3(b"x" * 100), budget)
    client.get_object(Bucket="b", Key="k")
    client.list_objects_v2(Bucket="b")
    snap = budget.snapshot()
    assert snap["requests"] == 2
    assert snap["bytes_moved"] == 100
    assert client.tripped is False


def test_budgeted_client_trips_and_raises_on_ceiling() -> None:
    budget = S3Budget(max_requests=1, max_bytes=1000)
    client = driver._BudgetedClient(_StubS3(), budget)
    client.list_objects_v2(Bucket="b")
    with pytest.raises(S3BudgetExceededError):
        client.get_object(Bucket="b", Key="k")
    assert client.tripped is True  # driver forces exit 1 even if a reader swallows


def test_budgeted_client_charges_bytes_before_read() -> None:
    # ContentLength alone must trip the byte ceiling — the body is never read.
    budget = S3Budget(max_requests=10, max_bytes=50)
    client = driver._BudgetedClient(_StubS3(b"x" * 100), budget)
    with pytest.raises(S3BudgetExceededError):
        client.get_object(Bucket="b", Key="k")
    assert client.tripped is True


# ---------------------------------------------------------------------------
# S3 read semantics: missing key -> None (SKIP); anything else -> LOUD
# ---------------------------------------------------------------------------
class _MissingKeyError(Exception):
    def __init__(self) -> None:
        self.response = {"Error": {"Code": "NoSuchKey"}}


class _AccessDeniedError(Exception):
    def __init__(self) -> None:
        self.response = {"Error": {"Code": "AccessDenied"}}


class _RaisingS3:
    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    def get_object(self, **kw: object) -> dict:
        raise self._exc


def test_s3_text_missing_key_returns_none() -> None:
    assert driver._s3_text(_RaisingS3(_MissingKeyError()), "b", "k") is None


def test_s3_text_access_denied_stays_loud() -> None:
    # A credentials/permission outage must NOT masquerade as a benign SKIP
    # (exit 2 'seams not built yet') — it raises.
    with pytest.raises(_AccessDeniedError):
        driver._s3_text(_RaisingS3(_AccessDeniedError()), "b", "k")


def test_s3_text_budget_error_never_swallowed() -> None:
    with pytest.raises(S3BudgetExceededError):
        driver._s3_text(_RaisingS3(S3BudgetExceededError("halt")), "b", "k")


# ---------------------------------------------------------------------------
# disclosure parser + sampler bounds
# ---------------------------------------------------------------------------
def test_disclosed_truncated_days_parses_and_skips_comments(tmp_path: Path) -> None:
    f = tmp_path / "days.txt"
    f.write_text("# header\n2013-04-19\n\n2021-12-17\n")
    assert driver._disclosed_truncated_days(f) == ("2013-04-19", "2021-12-17")


def test_disclosed_truncated_days_missing_file_is_empty(tmp_path: Path) -> None:
    assert driver._disclosed_truncated_days(tmp_path / "nope.txt") == ()


def test_pick_sample_days_excludes_disclosed_truncated_days() -> None:
    days = [date(2024, 1, d) for d in range(2, 12)]
    picked = driver._pick_sample_days(days, 5, excluded=["2024-01-03", "2024-01-04"])
    assert date(2024, 1, 3) not in picked
    assert date(2024, 1, 4) not in picked
    assert 0 < len(picked) <= 5


def test_pick_sample_days_all_excluded_is_empty() -> None:
    days = [date(2024, 1, 2)]
    assert driver._pick_sample_days(days, 5, excluded=["2024-01-02"]) == []


def test_split_event_allowlist_parses_and_normalizes(tmp_path: Path) -> None:
    # H-7: (ticker, date) pairs normalize to (UPPER, ISO string) even when
    # yaml parses an unquoted date scalar; malformed entries are dropped.
    f = tmp_path / "allow.yaml"
    f.write_text(
        "events:\n"
        "  - ticker: gme\n"
        "    date: 2021-01-26\n"
        '    evidence: "squeeze"\n'
        "  - ticker: OXY\n"
        '    date: "2020-03-09"\n'
        '    evidence: "oil war"\n'
        "  - not-a-mapping\n"
        "  - ticker: ''\n"
        '    date: "2020-01-01"\n'
    )
    assert driver._load_split_event_allowlist(f) == (
        ("GME", "2021-01-26"),
        ("OXY", "2020-03-09"),
    )


def test_split_event_allowlist_missing_file_is_empty(tmp_path: Path) -> None:
    assert driver._load_split_event_allowlist(tmp_path / "nope.yaml") == ()


def test_seeded_split_event_allowlist_carries_the_eight_adjudicated_pairs() -> None:
    # The committed config file is the pre-declared operator adjudication of
    # the run-2 event days (P15_RUN2_TRIAGE.md item 7) — pin its contents.
    pairs = driver._load_split_event_allowlist()
    assert len(pairs) == 8
    assert set(pairs) == {
        ("GME", "2021-01-26"),
        ("GME", "2021-02-24"),
        ("JNUG", "2020-03-13"),
        ("NUGT", "2020-03-13"),
        ("NUGT", "2020-03-18"),
        ("OXY", "2020-03-09"),
        ("SRPT", "2021-01-08"),
        ("UCO", "2020-03-09"),
    }


def test_recon_tickers_caps_by_total_rows() -> None:
    import pandas as pd

    manifest = pd.DataFrame(
        {
            "ticker": ["AAA", "AAA", "BBB", "CCC"],
            "yyyy": [2024, 2024, 2024, 2024],
            "mm": [1, 2, 1, 1],
            "n_days": [20, 19, 20, 20],
            "n_rows": [100, 100, 50, 10],
        }
    )
    assert driver._recon_tickers(manifest, cap=2) == frozenset({"AAA", "BBB"})


# ---------------------------------------------------------------------------
# raw day-file seam (d1/d6 raw-reconciliation)
# ---------------------------------------------------------------------------
def _gz(text: str) -> bytes:
    import gzip as _gzip

    return _gzip.compress(text.encode("utf-8"))


def test_raw_line_ticker_structural_header_detection() -> None:
    # Header detection is structural (second field non-numeric), never
    # name-based: any header variant is dropped, and a one-letter DATA ticker
    # like T (a real listed name) is never mistaken for a header.
    assert driver._raw_line_ticker("ticker,volume,open,close,high,low,ws,n") == ""
    assert driver._raw_line_ticker("Ticker,volume,open,close") == ""
    assert driver._raw_line_ticker("symbol,vol,o,c") == ""
    assert driver._raw_line_ticker("T,1000,22.1,22.3,22.5,22.0,1,5") == "T"
    assert driver._raw_line_ticker("") == ""
    assert driver._raw_line_ticker("LONE") == ""  # malformed single-field line


def test_raw_line_ticker_excludes_marker_names() -> None:
    # D-1 ingest contract: marker names are never ingested, so the FOLDED
    # seam must never report them — a folded CPK sourced from a CpK row would
    # create a FALSE 'provable loss' (derived CPK missing a day when only the
    # preferred traded). Ingestible names still fold like the lake keys
    # (safe_ticker: upper, '/'->'-').
    assert driver._raw_line_ticker("CpK,7,1,1,1,1,1,1") == ""
    assert driver._raw_line_ticker("PLMr,7,1,1,1,1,1,1") == ""
    assert driver._raw_line_ticker("aaciu,5,1,1,1,1,1,1") == ""
    assert driver._raw_line_ticker("brk.b,100,1,1,1,1,1,1") == ""  # lowercase = marker class
    assert driver._raw_line_ticker("BRK.B,100,1,1,1,1,1,1") == "BRK.B"
    assert driver._raw_line_ticker("ABR/PD,100,1,1,1,1,1,1") == "ABR-PD"


def test_raw_line_verbatim_keeps_marker_names_drops_headers() -> None:
    # The verbatim twin feeds the d2 collision check, which needs marker
    # names verbatim to count the D-1 exclusions; header detection stays
    # structural.
    assert driver._raw_line_verbatim("CpK,7,1,1,1,1,1,1") == "CpK"
    assert driver._raw_line_verbatim("T,1000,22.1,22.3,22.5,22.0,1,5") == "T"
    assert driver._raw_line_verbatim("ticker,volume,open,close") == ""
    assert driver._raw_line_verbatim("") == ""


def test_raw_line_close_parses_fourth_field_structurally() -> None:
    # d3 vendor-mirror seam: the close is the 4th CSV field
    # (ticker,volume,open,close,...) — NOT the 3rd (open) — and headers are
    # rejected by the same structural second-field rule; a malformed close
    # yields None (never a fabricated equality).
    assert driver._raw_line_close("AAPL,10,3.1,2.5,4,2,1,1") == 2.5
    assert driver._raw_line_close("ticker,volume,open,close,high,low,ws,n") is None
    assert driver._raw_line_close("T,1000,22.1,22.3,22.5,22.0,1,5") == 22.3
    assert driver._raw_line_close("AAPL,10,1") is None  # too few fields
    assert driver._raw_line_close("AAPL,10,1,notaclose,1,1,1,1") is None
    assert driver._raw_line_close("") is None


def test_raw_day_tickers_parses_memoizes_and_maps_missing_key() -> None:
    body = _gz(
        "ticker,volume,open,close,high,low,window_start,transactions\n"
        "AAPL,10,3.1,2.5,4,2,1,1\naaciu,5,1,1,1,1,1,1\nCpK,7,1,1,1,1,1,1\n"
    )
    stub = _StubS3(body=body)
    folded, verbatim, closes = driver._raw_day_tickers_factory(stub, "bucket")
    # Folded = INGESTIBLE namespace only (D-1): aaciu/CpK are marker names the
    # ingest drops, so they must not register as raw-present for d1/d6.
    assert folded(date(2023, 1, 5)) == {"AAPL"}
    # verbatim twin: same fetch, no fold, no exclusion — marker names stay
    # distinct so d2 can count them as D-1 exclusions.
    assert verbatim(date(2023, 1, 5)) == {"AAPL", "aaciu", "CpK"}
    # closes twin (d3 vendor mirror): same D-1 filter + fold as folded, close
    # = 4th field (2.5, not the 3.1 open); marker names never contribute.
    assert closes(date(2023, 1, 5)) == {"AAPL": 2.5}
    assert folded(date(2023, 1, 5)) == {"AAPL"}
    assert stub.calls.count("get_object") == 1  # one shared, memoized GET per day

    m_folded, m_verbatim, m_closes = driver._raw_day_tickers_factory(
        _RaisingS3(_MissingKeyError()), "bucket"
    )
    assert m_folded(date(2023, 1, 9)) is None  # absent file -> None (check FAILs it)
    assert m_verbatim(date(2023, 1, 9)) is None
    assert m_closes(date(2023, 1, 9)) is None  # absent file -> d3 keeps its FAIL


def test_raw_day_tickers_budget_and_loud_errors_propagate() -> None:
    budget_seam, _, _ = driver._raw_day_tickers_factory(
        _RaisingS3(S3BudgetExceededError("halt")), "bucket"
    )
    with pytest.raises(S3BudgetExceededError):
        budget_seam(date(2023, 1, 5))
    denied_seam, _, _ = driver._raw_day_tickers_factory(_RaisingS3(_AccessDeniedError()), "bucket")
    with pytest.raises(_AccessDeniedError):
        denied_seam(date(2023, 1, 5))
