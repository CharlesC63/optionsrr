"""Hermetic tests for the SMV strikes transcoder (O-1, rails R3/R4).

A dict-backed fake S3 client replaces boto3; a synthetic 2-ticker, 2-day SMV
month exercises the full stage -> assemble -> publish -> sidecar -> universe-
manifest arc. No network, no real bucket.
"""

from __future__ import annotations

import datetime as dt
import io
import zipfile
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from optionsr.ingest.orats.paths import MonthPartition
from optionsr.ingest.orats.strikes_transcode import (
    SMV_HEADER,
    UNIVERSE_MANIFEST_KEY,
    ForbiddenWindowError,
    SchemaDriftError,
    TranscodeSidecar,
    list_smv_zip_keys,
    read_smv_zip,
    run_month,
    transform_day,
)
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

_BUCKET = "test-bucket"


# --------------------------------------------------------------------------
# Synthetic SMV fixtures
# --------------------------------------------------------------------------


def _smv_row(
    ticker: str,
    trade_date: str,  # M/D/YYYY
    expir_date: str,
    strike: float,
    *,
    delta: float = 0.30,
    c_bid: float = 1.0,
    c_ask: float = 1.1,
    p_bid: float = 0.9,
    p_ask: float = 1.0,
    c_oi: int = 10,
    p_oi: int = 20,
    c_vol: int = 5,
    p_vol: int = 7,
    c_mid_iv: float = 0.21,
    p_mid_iv: float = 0.22,
) -> dict[str, object]:
    row = dict.fromkeys(SMV_HEADER, 0.0)
    row.update(
        {
            "ticker": ticker,
            "cOpra": f"{ticker}C",
            "pOpra": f"{ticker}P",
            "stkPx": 100.0,
            "expirDate": expir_date,
            "yte": 0.08,
            "strike": strike,
            "cVolu": c_vol,
            "cOi": c_oi,
            "pVolu": p_vol,
            "pOi": p_oi,
            "cBidPx": c_bid,
            "cAskPx": c_ask,
            "pBidPx": p_bid,
            "pAskPx": p_ask,
            "cMidIv": c_mid_iv,
            "pMidIv": p_mid_iv,
            "delta": delta,
            "gamma": 0.01,
            "theta": -0.02,
            "vega": 0.15,
            "residualRateData": "x",
            "spot_px": 100.0,
            "trade_date": trade_date,
        }
    )
    return row


def _smv_zip_bytes(rows: list[dict[str, object]]) -> bytes:
    df = pd.DataFrame(rows, columns=list(SMV_HEADER))
    csv_bytes = df.to_csv(index=False).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ORATS_SMV_Strikes_test.csv", csv_bytes)
    return buf.getvalue()


class _FakeS3:
    """Minimal dict-backed S3 client (list/head/get/put)."""

    def __init__(self, objects: dict[str, bytes] | None = None) -> None:
        self.objects: dict[str, bytes] = dict(objects or {})

    def list_objects_v2(self, *, Bucket: str, Prefix: str, **_kw: object) -> dict:  # noqa: N803
        keys = sorted(k for k in self.objects if k.startswith(Prefix))
        return {"Contents": [{"Key": k} for k in keys], "IsTruncated": False}

    def head_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        if Key not in self.objects:
            raise _no_such_key()
        return {"ContentLength": len(self.objects[Key])}

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        if Key not in self.objects:
            raise _no_such_key()
        return {"Body": io.BytesIO(self.objects[Key])}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, **_kw: object) -> dict:  # noqa: N803
        self.objects[Key] = bytes(Body)
        return {}


def _no_such_key() -> Exception:
    exc = Exception("NoSuchKey")
    exc.response = {"Error": {"Code": "NoSuchKey"}}  # type: ignore[attr-defined]
    return exc


def _month_fixture() -> _FakeS3:
    """Two trading days (2024-01-02, 2024-01-03), tickers AAA + BBB."""
    day1 = _smv_zip_bytes(
        [
            _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, delta=0.70),
            _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, delta=0.30),
            _smv_row("BBB", "1/2/2024", "2/16/2024", 50.0, delta=0.55),
        ]
    )
    day2 = _smv_zip_bytes(
        [
            _smv_row("AAA", "1/3/2024", "2/16/2024", 95.0, delta=0.69),
            _smv_row("BBB", "1/3/2024", "2/16/2024", 50.0, delta=0.54),
        ]
    )
    return _FakeS3(
        {
            "orats/smv_strikes/2024/ORATS_SMV_Strikes_20240102.zip": day1,
            "orats/smv_strikes/2024/ORATS_SMV_Strikes_20240103.zip": day2,
        }
    )


def _budget() -> S3Budget:
    return S3Budget(max_requests=10_000, max_bytes=10**9)


def _run(fake: _FakeS3, tmp_path: Path, **kw: object) -> TranscodeSidecar:
    budget = kw.pop("budget", None) or _budget()
    zip_keys = list_smv_zip_keys(fake, [2024], bucket=_BUCKET, budget=budget)
    return run_month(
        2024,
        1,
        zip_keys=zip_keys,
        staging_root=tmp_path / "staging",
        budget=budget,
        bucket=_BUCKET,
        client_factory=lambda: fake,
        **kw,  # type: ignore[arg-type]
    )


# --------------------------------------------------------------------------
# Transform contract (O-0)
# --------------------------------------------------------------------------


def test_transform_splits_sides_and_derives_put_delta() -> None:
    df = read_smv_zip(_smv_zip_bytes([_smv_row("AAA", "1/2/2024", "2/16/2024", 105.0)]))
    out = transform_day(df)
    assert len(out) == 2
    call = out[out["option_type"] == "C"].iloc[0]
    put = out[out["option_type"] == "P"].iloc[0]
    assert call["delta"] == pytest.approx(0.30)
    assert put["delta"] == pytest.approx(0.30 - 1.0)
    assert call["bid"] == 1.0 and call["ask"] == 1.1
    assert put["bid"] == 0.9 and put["ask"] == 1.0
    assert call["trade_date"] == "2024-01-02"  # M/D/YYYY -> ISO
    assert call["expir_date"] == "2024-02-16"
    assert call["open_interest"] == 10 and put["open_interest"] == 20
    assert call["volume"] == 5 and put["volume"] == 7
    # shared greeks land on both sides
    assert call["gamma"] == put["gamma"] == pytest.approx(0.01)


def test_transform_side_skip_rule_matches_legacy_parser() -> None:
    # P side dead (mid_iv NaN + oi 0 + vol 0) -> only the C row survives.
    row = _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, p_oi=0, p_vol=0)
    row["pMidIv"] = ""  # parses to NaN
    out = transform_day(read_smv_zip(_smv_zip_bytes([row])))
    assert list(out["option_type"]) == ["C"]


def test_header_drift_is_a_hard_error() -> None:
    good = _smv_zip_bytes([_smv_row("AAA", "1/2/2024", "2/16/2024", 105.0)])
    with zipfile.ZipFile(io.BytesIO(good)) as zf:
        csv = zf.read(zf.namelist()[0]).decode()
    drifted = csv.replace("smoothSmvVol", "smoothVol", 1)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.csv", drifted)
    with pytest.raises(SchemaDriftError, match="drift"):
        read_smv_zip(buf.getvalue())


# --------------------------------------------------------------------------
# Month run: publish, sidecar, resume, guards (R3/R4)
# --------------------------------------------------------------------------


def test_run_month_publishes_lake_partitions_and_sidecar(tmp_path: Path) -> None:
    fake = _month_fixture()
    sidecar = _run(fake, tmp_path)

    assert sidecar.complete
    assert sidecar.published == {"AAA": 6, "BBB": 4}  # (2+1 rows, 1+1 rows) x 2 sides

    part = MonthPartition("AAA", "strikes", 2024, 1)
    data_key = part.s3_key("historical")
    assert data_key in fake.objects
    df = pd.read_parquet(io.BytesIO(fake.objects[data_key]))
    assert list(df.columns) == [
        "trade_date", "ticker", "expir_date", "strike", "option_type",
        "bid", "ask", "mid_iv", "delta", "gamma", "theta", "vega",
        "open_interest", "volume",
    ]  # fmt: skip
    assert set(df["trade_date"]) == {"2024-01-02", "2024-01-03"}
    assert df["open_interest"].dtype == "int64"
    # manifest json alongside
    assert part.s3_key("historical", manifest=True) in fake.objects
    # month sidecar + universe manifest published
    assert "orats/_manifests/strikes_transcode/2024-01.json" in fake.objects
    uni = pd.read_parquet(io.BytesIO(fake.objects[UNIVERSE_MANIFEST_KEY]))
    assert set(zip(uni["ticker"], uni["yyyy"], uni["mm"], strict=False)) == {
        ("AAA", 2024, 1),
        ("BBB", 2024, 1),
    }
    assert uni.set_index("ticker")["n_days"].to_dict() == {"AAA": 2, "BBB": 2}


def test_run_month_resume_skips_completed_month(tmp_path: Path) -> None:
    fake = _month_fixture()
    budget1 = _budget()
    _run(fake, tmp_path, budget=budget1)
    spent = budget1.snapshot()["requests"]

    budget2 = _budget()
    sidecar = _run(fake, tmp_path, budget=budget2)
    assert sidecar.complete
    # only the discovery LIST is charged on resume; no re-stage, no re-publish
    assert budget2.snapshot()["requests"] < spent
    assert budget2.snapshot()["requests"] <= 2


def test_run_month_resumes_missing_days_from_sidecar(tmp_path: Path) -> None:
    fake = _month_fixture()
    budget = _budget()
    zip_keys = list_smv_zip_keys(fake, [2024], bucket=_BUCKET, budget=budget)
    staging = tmp_path / "staging"

    # Simulate a crash after day 1: pre-stage day 1 only, no publish.
    sidecar = run_month(
        2024, 1, zip_keys={dt.date(2024, 1, 2): zip_keys[dt.date(2024, 1, 2)]},
        staging_root=staging, budget=budget, bucket=_BUCKET,
        client_factory=lambda: fake, publish=False,
    )  # fmt: skip
    assert not sidecar.complete
    assert list(sidecar.days_staged) == ["2024-01-02"]

    # Full resume: stages ONLY the missing day, then publishes everything.
    sidecar2 = run_month(
        2024, 1, zip_keys=zip_keys, staging_root=staging, budget=budget,
        bucket=_BUCKET, client_factory=lambda: fake,
    )  # fmt: skip
    assert sidecar2.complete
    assert sorted(sidecar2.days_staged) == ["2024-01-02", "2024-01-03"]


def test_forbidden_window_guard_refuses_the_month(tmp_path: Path) -> None:
    fake = _month_fixture()
    with pytest.raises(ForbiddenWindowError, match="forbidden"):
        _run(fake, tmp_path, forbid=(dt.date(2022, 1, 1), dt.date(2099, 12, 31)))
    # nothing was staged or published
    assert not any("historical/" in k for k in fake.objects)


def test_budget_ceiling_halts_the_run(tmp_path: Path) -> None:
    fake = _month_fixture()
    tiny = S3Budget(max_requests=3, max_bytes=10**9)
    with pytest.raises(S3BudgetExceededError, match="HALTED"):
        _run(fake, tmp_path, budget=tiny)


def test_ticker_allowlist_limits_publish(tmp_path: Path) -> None:
    fake = _month_fixture()
    sidecar = _run(fake, tmp_path, tickers={"BBB"})
    assert not sidecar.complete  # slices never mark completion (resume-poison guard)
    assert set(sidecar.published) == {"BBB"}
    assert MonthPartition("AAA", "strikes", 2024, 1).s3_key("historical") not in fake.objects


def test_skip_partitions_protects_legacy_builds(tmp_path: Path) -> None:
    fake = _month_fixture()
    legacy_key = MonthPartition("AAA", "strikes", 2024, 1).s3_key("historical")
    fake.objects[legacy_key] = b"LEGACY BYTES"
    sidecar = _run(fake, tmp_path, skip_partitions={("AAA", 2024, 1)})
    assert sidecar.complete
    assert fake.objects[legacy_key] == b"LEGACY BYTES"  # untouched
    assert "AAA" not in sidecar.published
    assert "BBB" in sidecar.published


def test_local_mirror_writes_reader_layout(tmp_path: Path) -> None:
    fake = _month_fixture()
    mirror = tmp_path / "mirror"
    _run(fake, tmp_path, local_lake_mirror=mirror)
    local = MonthPartition("AAA", "strikes", 2024, 1).local_path(mirror)
    assert local.exists()
    assert pq.read_table(local).num_rows == 6


def test_published_partition_round_trips_through_wide_chain_pivot(tmp_path: Path) -> None:
    """The transcoded long frame must feed the sim's wide-chain pivot."""
    from optionsr.agents.research.campaign_runner import _lake_long_to_wide_chain

    fake = _month_fixture()
    _run(fake, tmp_path)
    key = MonthPartition("AAA", "strikes", 2024, 1).s3_key("historical")
    long_df = pd.read_parquet(io.BytesIO(fake.objects[key]))
    day = long_df[long_df["trade_date"] == "2024-01-02"]
    wide = _lake_long_to_wide_chain(day, dt.date(2024, 1, 2))
    assert wide is not None and len(wide) == 2  # two strikes
    row = wide[wide["strike"] == 105.0].iloc[0]
    assert row["delta"] == pytest.approx(0.30)  # call delta drives selection
    assert row["callBidPrice"] == 1.0 and row["putAskPrice"] == 1.0
    assert row["dte"] == 45


def test_allowlist_run_never_marks_month_complete(tmp_path: Path) -> None:
    """An O-1.5-style ticker slice must not poison the full-market resume.

    Regression: the AAPL smoke slice marked 2024-01 complete, which would have
    made the O-2 full-market run skip the month entirely.
    """
    fake = _month_fixture()
    sidecar = _run(fake, tmp_path, tickers={"AAA"})
    assert not sidecar.complete
    # ...and a later FULL run of the same staging dir completes normally.
    sidecar2 = _run(fake, tmp_path)
    assert sidecar2.complete
    assert set(sidecar2.published) == {"AAA", "BBB"}


def test_corrupt_source_day_is_recorded_and_skipped(tmp_path: Path) -> None:
    """A truncated vendor-mirror zip must not block the month (live 2022-2026
    finding: ~80 truncated day zips). The gap is recorded in the sidecar."""
    fake = _month_fixture()
    fake.objects["orats/smv_strikes/2024/ORATS_SMV_Strikes_20240104.zip"] = b"PK\x03\x04truncated"
    sidecar = _run(fake, tmp_path)
    assert sidecar.complete
    assert list(sidecar.days_failed) == ["2024-01-04"]
    assert "BadZipFile" in sidecar.days_failed["2024-01-04"]
    assert sorted(sidecar.days_staged) == ["2024-01-02", "2024-01-03"]
    assert set(sidecar.published) == {"AAA", "BBB"}
    # the published S3 sidecar carries the failure record
    import json as _json

    remote = _json.loads(fake.objects["orats/_manifests/strikes_transcode/2024-01.json"])
    assert remote["days_failed"] == {"2024-01-04": sidecar.days_failed["2024-01-04"]}


def test_index_subroots_rekey_to_opra_root() -> None:
    """SPX monthlies + SPXW weeklies share ticker=SPX in the SMV files and
    collide on third-Friday keys (live 2022-01: 146,952 PK dups). The lake
    ticker is the OPRA root, so both series survive in separate partitions."""
    spx = _smv_row("SPX", "1/3/2022", "1/21/2022", 200.0, delta=0.99)
    spx["cOpra"] = "SPX220121C00200000"
    spxw = _smv_row("SPX", "1/3/2022", "1/21/2022", 200.0, delta=0.98)
    spxw["cOpra"] = "SPXW220121C00200000"
    out = transform_day(read_smv_zip(_smv_zip_bytes([spx, spxw])))
    assert set(out["ticker"]) == {"SPX", "SPXW"}
    pk = ["trade_date", "ticker", "expir_date", "strike", "option_type"]
    assert not out.duplicated(subset=pk).any()
    assert len(out) == 4  # both series, both sides


def test_unparseable_copra_falls_back_to_csv_ticker() -> None:
    row = _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0)
    row["cOpra"] = "not-an-opra-symbol"
    out = transform_day(read_smv_zip(_smv_zip_bytes([row])))
    assert set(out["ticker"]) == {"AAA"}


# --------------------------------------------------------------------------
# O-3b / P1.2: the 37-col vintage header (SMV_HEADER_V1)
# --------------------------------------------------------------------------


def _smv_v1_zip_bytes(rows: list[dict[str, object]]) -> bytes:
    """A vintage-header day zip: the SAME rows minus the OPRA symbol columns."""
    from optionsr.ingest.orats.strikes_transcode import SMV_HEADER_V1

    df = pd.DataFrame(rows, columns=list(SMV_HEADER))[list(SMV_HEADER_V1)]
    csv_bytes = df.to_csv(index=False).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ORATS_SMV_Strikes_test.csv", csv_bytes)
    return buf.getvalue()


def test_v1_header_is_modern_minus_opra() -> None:
    from optionsr.ingest.orats.strikes_transcode import SMV_HEADER_V1

    assert len(SMV_HEADER_V1) == 37
    assert tuple(c for c in SMV_HEADER if c not in ("cOpra", "pOpra")) == SMV_HEADER_V1


def test_v1_zip_parses_and_transforms_with_ticker_fallback(tmp_path: Path) -> None:
    """A vintage day round-trips: OPRA columns injected as nulls, lake ticker
    falls back to the CSV ticker, output byte-shape identical to a V2 day."""
    rows = [
        _smv_row("AAA", "1/3/2007", "2/16/2007", 95.0, delta=0.70),
        _smv_row("BBB", "1/3/2007", "2/16/2007", 50.0, delta=0.55),
    ]
    v1 = read_smv_zip(_smv_v1_zip_bytes(rows))
    assert v1.attrs["smv_header_version"] == 1
    assert v1["cOpra"].isna().all() and v1["pOpra"].isna().all()
    out = transform_day(v1)
    assert set(out["ticker"]) == {"AAA", "BBB"}
    assert len(out) == 4  # C + P per row
    pk = ["trade_date", "ticker", "expir_date", "strike", "option_type"]
    assert not out.duplicated(subset=pk).any()
    # V2 parse of the same rows tags version 2
    v2 = read_smv_zip(_smv_zip_bytes(rows))
    assert v2.attrs["smv_header_version"] == 2
    assert list(transform_day(v2).columns) == list(out.columns)


def test_37_cols_with_wrong_names_still_refuses() -> None:
    from optionsr.ingest.orats.strikes_transcode import SMV_HEADER_V1

    rows = [_smv_row("AAA", "1/3/2007", "2/16/2007", 95.0)]
    good = _smv_v1_zip_bytes(rows)
    with zipfile.ZipFile(io.BytesIO(good)) as zf:
        csv = zf.read(zf.namelist()[0]).decode()
    assert csv.startswith(",".join(SMV_HEADER_V1[:3]))
    drifted = csv.replace("smoothSmvVol", "smoothVol", 1)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.csv", drifted)
    with pytest.raises(SchemaDriftError, match="drift"):
        read_smv_zip(buf.getvalue())


def test_staged_day_records_header_version(tmp_path: Path) -> None:
    fake = _month_fixture()
    # replace day 2 with a VINTAGE-header zip of the same rows
    fake.objects["orats/smv_strikes/2024/ORATS_SMV_Strikes_20240103.zip"] = _smv_v1_zip_bytes(
        [
            _smv_row("AAA", "1/3/2024", "2/16/2024", 95.0, delta=0.69),
            _smv_row("BBB", "1/3/2024", "2/16/2024", 50.0, delta=0.54),
        ]
    )
    sidecar = _run(fake, tmp_path)
    assert sidecar.complete
    assert sidecar.days_staged["2024-01-02"]["header_version"] == 2
    assert sidecar.days_staged["2024-01-03"]["header_version"] == 1


def test_complete_month_with_failed_days_reopens_and_heals(tmp_path: Path) -> None:
    """The heal-on-resume contract (O-3b): a month marked complete WITH failed
    days re-opens on the next run; a healed source day stages and clears its
    days_failed entry; a still-broken day just re-records."""
    fake = _month_fixture()
    good_day2 = fake.objects["orats/smv_strikes/2024/ORATS_SMV_Strikes_20240103.zip"]
    fake.objects["orats/smv_strikes/2024/ORATS_SMV_Strikes_20240103.zip"] = b"PK\x03\x04broken"
    first = _run(fake, tmp_path)
    assert first.complete and list(first.days_failed) == ["2024-01-03"]
    # source day heals (e.g. operator re-mirror); a PLAIN re-run must retry it
    fake.objects["orats/smv_strikes/2024/ORATS_SMV_Strikes_20240103.zip"] = good_day2
    second = _run(fake, tmp_path)
    assert second.complete
    assert second.days_failed == {}
    assert sorted(second.days_staged) == ["2024-01-02", "2024-01-03"]
