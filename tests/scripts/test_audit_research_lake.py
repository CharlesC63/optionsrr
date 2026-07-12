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
