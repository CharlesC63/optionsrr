"""Hermetic tests for the D-1 re-derivation driver (rederive_collision_keys).

Pass-1 scan logic, plan construction, the pass-2 collect + rebuild path, and
the manifest read-modify-write are exercised on stub clients and ``file://``
lakes — no live S3, no network, no boto3 client ever constructed.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError
from scripts.ingest import rederive_collision_keys as rk

_HEADER = "ticker,volume,open,close,high,low,window_start,transactions"
_WS = 946684800000000000  # provenance epoch only; date must come from the key


def _line(ticker: str, close: float) -> str:
    return f"{ticker},1000.5,{close},{close},{close},{close},{_WS},7"


def _gz_day(*lines: str) -> bytes:
    text = "\n".join([_HEADER, *lines]) + "\n"
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(text.encode())
    return buf.getvalue()


PREFIX = "massive/us_stocks_sip/day_aggs_v1"


def _day_key(d: str) -> str:
    y, m, _ = d.split("-")
    return f"{PREFIX}/{y}/{m}/{d}.csv.gz"


class _FakePaginator:
    def __init__(self, keys: list[str]) -> None:
        self._keys = keys

    def paginate(self, *, Bucket: str, Prefix: str):  # noqa: N803 (boto3 kwarg name)
        yield {"Contents": [{"Key": k} for k in self._keys if k.startswith(Prefix)]}


class _FakeSource:
    """Minimal raw-mirror stand-in (list + get, byte bodies)."""

    def __init__(self, days: dict[str, bytes]) -> None:
        self._days = days
        self.gets = 0

    def get_paginator(self, _name: str) -> _FakePaginator:
        return _FakePaginator(sorted(self._days))

    def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
        self.gets += 1
        return {"Body": io.BytesIO(self._days[Key])}


def _stub_mirror() -> _FakeSource:
    """Two 2023 sessions + one 2024 marker-only session.

    Collision classes covered: CPK (common + CpK pref, plus a 2024 pref-only
    year), PLMR (notation drift PLMR/PLMr), ABR-PD (two INGESTIBLE variants —
    the unresolvable slash class). AAPL never collides.
    """
    return _FakeSource(
        {
            _day_key("2023-06-06"): _gz_day(
                _line("AAPL", 190.0),
                _line("CPK", 117.0),
                _line("CpK", 25.0),
                _line("PLMR", 60.0),
            ),
            _day_key("2023-06-07"): _gz_day(
                _line("AAPL", 191.0),
                _line("CPK", 118.0),
                _line("PLMr", 1.5),
                _line("ABR/PD", 20.0),
                _line("ABR-PD", 21.0),
            ),
            _day_key("2024-01-03"): _gz_day(
                _line("AAPL", 195.0),
                _line("CpK", 25.5),
            ),
        }
    )


# ---------------------------------------------------------------------------
# line parsing
# ---------------------------------------------------------------------------
def test_line_verbatim_ticker_structural_and_verbatim() -> None:
    # Structural header detection; NO fold and NO D-1 exclusion — the scan
    # needs marker names verbatim to enumerate collision variants.
    assert rk._line_verbatim_ticker(_HEADER) == ""
    assert rk._line_verbatim_ticker("Ticker,volume,open,close") == ""
    assert rk._line_verbatim_ticker("") == ""
    assert rk._line_verbatim_ticker("LONE") == ""
    assert rk._line_verbatim_ticker(_line("T", 22.1)) == "T"
    assert rk._line_verbatim_ticker(_line("CpK", 25.0)) == "CpK"


# ---------------------------------------------------------------------------
# pass 1: scan + affected keys + artifact
# ---------------------------------------------------------------------------
def test_scan_collision_keys_builds_variant_stats() -> None:
    stats, n_files = rk.scan_collision_keys(
        _stub_mirror(), "bucket", PREFIX, date(2023, 1, 1), date(2024, 12, 31)
    )
    assert n_files == 3
    cpk = stats["CPK"]
    assert set(cpk) == {"CPK", "CpK"}
    assert cpk["CPK"].first_day == "2023-06-06"
    assert cpk["CPK"].last_day == "2023-06-07"
    assert cpk["CPK"].n_days == 2
    assert cpk["CPK"].years == {2023: 2}
    assert cpk["CpK"].n_days == 2
    assert cpk["CpK"].years == {2023: 1, 2024: 1}
    assert set(stats["PLMR"]) == {"PLMR", "PLMr"}
    assert set(stats["ABR-PD"]) == {"ABR-PD", "ABR/PD"}
    assert set(stats["AAPL"]) == {"AAPL"}


def test_scan_respects_the_date_window() -> None:
    stats, n_files = rk.scan_collision_keys(
        _stub_mirror(), "bucket", PREFIX, date(2023, 1, 1), date(2023, 12, 31)
    )
    assert n_files == 2  # the 2024 day file is never fetched
    assert stats["CPK"]["CpK"].years == {2023: 1}


def test_affected_keys_are_multi_variant_only_sorted() -> None:
    stats, _ = rk.scan_collision_keys(
        _stub_mirror(), "bucket", PREFIX, date(2023, 1, 1), date(2024, 12, 31)
    )
    affected = rk.affected_collision_keys(stats)
    assert list(affected) == ["ABR-PD", "CPK", "PLMR"]  # AAPL (1 variant) is out


def test_enumeration_artifact_shape() -> None:
    stats, n_files = rk.scan_collision_keys(
        _stub_mirror(), "bucket", PREFIX, date(2023, 1, 1), date(2024, 12, 31)
    )
    affected = rk.affected_collision_keys(stats)
    art = rk.enumeration_artifact(
        affected, start=date(2023, 1, 1), end=date(2024, 12, 31), n_day_files=n_files
    )
    assert art["window"] == {"start": "2023-01-01", "end": "2024-12-31"}
    assert art["n_day_files_scanned"] == 3
    assert art["n_affected_keys"] == 3
    assert list(art["keys"]) == ["ABR-PD", "CPK", "PLMR"]
    cpk = art["keys"]["CPK"]["variants"]
    assert list(cpk) == ["CPK", "CpK"]  # sorted variants
    assert cpk["CpK"] == {
        "first_day": "2023-06-06",
        "last_day": "2024-01-03",
        "n_days": 2,
        "ingestible": False,
    }
    assert cpk["CPK"]["ingestible"] is True
    json.dumps(art)  # must be JSON-serialisable as written


# ---------------------------------------------------------------------------
# plan construction
# ---------------------------------------------------------------------------
def _plan() -> list[rk.PlanItem]:
    stats, _ = rk.scan_collision_keys(
        _stub_mirror(), "bucket", PREFIX, date(2023, 1, 1), date(2024, 12, 31)
    )
    return rk.build_plan(rk.affected_collision_keys(stats))


def test_build_plan_actions() -> None:
    plan = _plan()
    by_target = {(i.key, i.year): i for i in plan}
    assert set(by_target) == {("ABR-PD", 2023), ("CPK", 2023), ("CPK", 2024), ("PLMR", 2023)}
    # One ingestible + one marker variant -> equity-only rebuild.
    cpk23 = by_target[("CPK", 2023)]
    assert cpk23.action == rk.REBUILD
    assert cpk23.ingestible_variants == ("CPK",)
    assert cpk23.marker_variants == ("CpK",)
    # Marker-only year -> the stale partition (pure preferred bars) goes away.
    assert by_target[("CPK", 2024)].action == rk.DELETE_IF_PRESENT
    assert by_target[("CPK", 2024)].ingestible_variants == ()
    # Two INGESTIBLE variants -> not repairable by marker exclusion.
    assert by_target[("ABR-PD", 2023)].action == rk.SKIP_UNRESOLVABLE
    assert by_target[("PLMR", 2023)].action == rk.REBUILD


# ---------------------------------------------------------------------------
# pass 2: collect (through the D-1-filtered ingest read path)
# ---------------------------------------------------------------------------
def test_collect_affected_rows_applies_the_d1_filter() -> None:
    rows = rk.collect_affected_rows(
        _stub_mirror(),
        "bucket",
        PREFIX,
        date(2023, 1, 1),
        date(2024, 12, 31),
        {"CPK", "PLMR", "ABR-PD"},
    )
    cpk_2023 = pd.concat(rows["CPK"][2023], ignore_index=True)
    assert sorted(cpk_2023["ticker"].unique()) == ["CPK"]  # CpK dropped at source
    assert sorted(cpk_2023["close"]) == [117.0, 118.0]
    assert 2024 not in rows["CPK"]  # the pref-only 2024 session yields no equity rows
    plmr_2023 = pd.concat(rows["PLMR"][2023], ignore_index=True)
    assert sorted(plmr_2023["ticker"].unique()) == ["PLMR"]  # PLMr dropped
    assert "AAPL" not in rows  # unaffected keys are never accumulated


# ---------------------------------------------------------------------------
# manifest read-modify-write
# ---------------------------------------------------------------------------
def _digest(tag: bytes) -> str:
    return hashlib.sha256(tag).hexdigest()


def test_update_manifest_lines_touches_only_affected_lines() -> None:
    keep = f"{_digest(b'keep')}  massive-stocks/by-ticker/AAPL/2023.parquet"
    old = f"{_digest(b'old')}  massive-stocks/by-ticker/CPK/2023.parquet"
    gone = f"{_digest(b'gone')}  massive-stocks/by-ticker/CPK/2024.parquet"
    text = "\n".join([keep, old, gone]) + "\n"
    new = rk.update_manifest_lines(
        text,
        {
            "massive-stocks/by-ticker/CPK/2023.parquet": _digest(b"new"),
            "massive-stocks/by-ticker/CPK/2024.parquet": None,  # deleted partition
            "massive-stocks/by-ticker/ZZZ/2023.parquet": _digest(b"add"),
        },
    )
    lines = new.splitlines()
    assert keep in lines  # untouched line passes through byte-identical
    assert f"{_digest(b'new')}  massive-stocks/by-ticker/CPK/2023.parquet" in lines
    assert all("CPK/2024" not in ln for ln in lines)
    assert lines == sorted(lines, key=lambda ln: ln.split("  ", 1)[1])
    assert new.endswith("\n")
    # no-op update reproduces the text byte-identically (resume-safe)
    assert rk.update_manifest_lines(new, {}) == new


def test_update_manifest_lines_rejects_malformed_lines() -> None:
    with pytest.raises(ValueError, match="malformed manifest line"):
        rk.update_manifest_lines("nothex  some/key\n", {})
    with pytest.raises(ValueError, match="malformed manifest line"):
        rk.update_manifest_lines("deadbeef-single-space key\n", {})


# ---------------------------------------------------------------------------
# re-derive end-to-end on a file:// lake (still no S3)
# ---------------------------------------------------------------------------
def test_rederive_rebuilds_deletes_and_updates_manifest(tmp_path: Path) -> None:
    lake_uri = f"file://{tmp_path}"
    corrupt = b"corrupt-interleaved-partition"
    stale = b"stale-pref-only-partition"
    cpk23_rel = "massive-stocks/by-ticker/CPK/2023.parquet"
    cpk24_rel = "massive-stocks/by-ticker/CPK/2024.parquet"
    keep_rel = "massive-stocks/by-ticker/AAPL/2023.parquet"
    for rel, body in ((cpk23_rel, corrupt), (cpk24_rel, stale), (keep_rel, b"aapl")):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
    manifest = tmp_path / "_manifests" / "massive-stocks.sha256"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        "\n".join(
            f"{_digest(b)}  {rel}"
            for rel, b in sorted([(cpk23_rel, corrupt), (cpk24_rel, stale), (keep_rel, b"aapl")])
        )
        + "\n"
    )

    plan = _plan()
    rows = rk.collect_affected_rows(
        _stub_mirror(),
        "bucket",
        PREFIX,
        date(2023, 1, 1),
        date(2024, 12, 31),
        {"CPK", "PLMR", "ABR-PD"},
    )
    summary, updates = rk.rederive(
        plan, rows, lake_uri=lake_uri, dest_client=None, storage_class=None
    )
    assert summary == {
        "rebuilt": 2,  # CPK/2023 (was corrupt) + PLMR/2023 (was absent)
        "unchanged": 0,
        "deleted": 1,  # CPK/2024 pref-only
        "delete_absent": 0,
        "skipped_unresolvable": 1,  # ABR-PD/2023
    }
    # The rebuilt partition is equity-only, canonical dedup, BARS_SCHEMA dtypes.
    rebuilt = pd.read_parquet(tmp_path / cpk23_rel)
    assert list(rebuilt["ticker"].unique()) == ["CPK"]
    assert sorted(rebuilt["close"]) == [117.0, 118.0]
    assert str(rebuilt["volume"].dtype) == "float64"
    assert not (tmp_path / cpk24_rel).exists()
    # ABR-PD was never written (unresolvable), AAPL untouched.
    assert not (tmp_path / "massive-stocks/by-ticker/ABR-PD").exists()
    assert (tmp_path / keep_rel).read_bytes() == b"aapl"

    assert rk.apply_manifest_updates(lake_uri, None, updates) is True
    lines = manifest.read_text().splitlines()
    assert f"{_digest(b'aapl')}  {keep_rel}" in lines  # untouched line intact
    assert all(cpk24_rel not in ln for ln in lines)  # deleted line removed
    new_hash = hashlib.sha256((tmp_path / cpk23_rel).read_bytes()).hexdigest()
    assert f"{new_hash}  {cpk23_rel}" in lines

    # Resume: a second run finds every rebuilt file byte-identical -> no writes.
    summary2, updates2 = rk.rederive(
        plan, rows, lake_uri=lake_uri, dest_client=None, storage_class=None
    )
    assert summary2["rebuilt"] == 0
    assert summary2["unchanged"] == 2
    assert summary2["delete_absent"] == 1
    assert rk.apply_manifest_updates(lake_uri, None, updates2) is False  # manifest current


def test_rederive_raises_on_plan_vs_collect_drift(tmp_path: Path) -> None:
    plan = [
        rk.PlanItem(key="CPK", year=2023, ingestible_variants=("CPK",), marker_variants=("CpK",))
    ]
    with pytest.raises(RuntimeError, match="pass-2 drift"):
        rk.rederive(plan, {}, lake_uri=f"file://{tmp_path}", dest_client=None, storage_class=None)


# ---------------------------------------------------------------------------
# rails: defaults + budget proxy
# ---------------------------------------------------------------------------
def test_cli_defaults_match_the_d1_spec() -> None:
    assert rk.DEFAULT_START == date(2016, 7, 5)
    assert rk.DEFAULT_END == date(2026, 7, 2)
    assert rk.DEFAULT_BUDGET_REQUESTS == 10_000
    assert rk.DEFAULT_BUDGET_GB == 4.0
    assert rk.DEFAULT_ARTIFACT.as_posix().endswith(
        "optionsr_logs/build_2026_07_10/D1_COLLISION_KEYS.json"
    )


def test_budgeted_client_charges_every_call_class() -> None:
    class _Inner:
        def get_object(self, **kw):
            return {"Body": io.BytesIO(b"x" * 10), "ContentLength": 10}

        def put_object(self, **kw):
            return {}

        def delete_object(self, **kw):
            return {}

        def head_object(self, **kw):
            return {}

        def get_paginator(self, _name):
            class _P:
                def paginate(self, **kw):
                    yield {"Contents": []}

            return _P()

    budget = S3Budget(max_requests=5, max_bytes=1000)
    client = rk.BudgetedS3Client(_Inner(), budget)
    client.get_object(Bucket="b", Key="k")
    client.put_object(Bucket="b", Key="k", Body=b"yy")
    client.delete_object(Bucket="b", Key="k")
    list(client.get_paginator("list_objects_v2").paginate(Bucket="b", Prefix="p"))
    snap = budget.snapshot()
    assert snap["requests"] == 4
    assert snap["bytes_moved"] == 12  # 10 GET + 2 PUT
    with pytest.raises(S3BudgetExceededError):
        client.head_object(Bucket="b", Key="k")
        client.head_object(Bucket="b", Key="k")
