"""Budget-flag semantics for the underlying_features publish driver.

Pins the LOCK-048 am-003 ceiling wording and the DECIMAL-GB (10^9 bytes) flag
parsing. The GiB bug parsed ``--budget-gb`` as 2^30 bytes against a decimal-GB
(10^9) module ceiling, so ``--budget-gb 15`` (15 * 2^30 = 16.1e9) exceeded the
15e9 ceiling and printed the confusing "15.0 exceeds ... 14 GB" refusal. After
the fix ``--budget-gb 15`` lands exactly at the ceiling, and an over-ceiling
budget is refused with a message that names am-003 and states GB units.
"""

from __future__ import annotations

import pytest

import scripts.ingest.derive_underlying_features as driver

_MONTHS = ["--start-month", "2016-07", "--end-month", "2016-07"]


def _stub_run_derivation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Short-circuit the real derivation so accepted-budget paths need no lake."""
    monkeypatch.setattr(driver, "run_derivation", lambda *a, **k: {"stub": 0})


def test_budget_gb_15_lands_at_the_decimal_ceiling(monkeypatch: pytest.MonkeyPatch) -> None:
    """--budget-gb 15 == the 15 GB (10^9) module ceiling exactly -> accepted.

    Under the old GiB parsing (15 * 1024**3 = 16.1e9) this exceeded the 15e9
    ceiling and was refused; the decimal-GB fix admits it.
    """
    _stub_run_derivation(monkeypatch)
    assert driver.MAX_BUDGET_UPLOAD_BYTES == 15 * 10**9
    rc = driver.main([*_MONTHS, "--budget-requests", "4000000", "--budget-gb", "15"])
    assert rc == 0


def test_budget_gb_over_ceiling_refused_with_am003_and_units(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_run_derivation(monkeypatch)
    with pytest.raises(SystemExit) as exc:
        driver.main([*_MONTHS, "--budget-requests", "4000000", "--budget-gb", "15.1"])
    assert exc.value.code == 2  # argparse parser.error exit code
    err = capsys.readouterr().err
    assert "am-003" in err
    assert "am-002" not in err  # the stale cite is gone
    assert "15 GB" in err  # decimal ceiling display, not the old "14 GB"
    assert "decimal" in err  # units stated explicitly


def test_budget_requests_over_ceiling_refused_with_am003(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_run_derivation(monkeypatch)
    with pytest.raises(SystemExit) as exc:
        driver.main([*_MONTHS, "--budget-requests", "4000001", "--budget-gb", "15"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "am-003" in err
    assert "am-002" not in err
