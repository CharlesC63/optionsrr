"""Hermetic tests for the strikes_ext DF-2 derivation (LOCK-048 am-005).

A dict-backed fake S3 client (call-recording, per test_underlying_features) plus
LOCAL raw SMV zip fixtures (per test_strikes_transcode) exercise the full
stage -> assemble -> publish -> sidecar -> universe-manifest arc. No network, no
real bucket, no real lake. Includes the executable v1-strikes byte-stability
invariant (am-005 A1) and an IV bid/ask-spread derived-column golden.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from optionsr.ingest.orats.paths import MonthPartition
from optionsr.ingest.orats.strikes_ext import (
    MAX_BUDGET_REQUESTS,
    MAX_BUDGET_UPLOAD_BYTES,
    STRIKES_EXT_MANIFEST_KEY,
    BudgetCeilingError,
    DerivationVersionError,
    LocalInputMissingError,
    LocalOnlyClient,
    LocalOnlyDoctrineError,
    StageStateError,
    run_derivation,
    stage_fingerprint,
    stage_month,
    transform_day_ext,
)
from optionsr.ingest.orats.strikes_transcode import SMV_HEADER, read_smv_zip, transform_day
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

_BUCKET = "test-bucket"
_PK = ["trade_date", "ticker", "expir_date", "strike", "option_type"]


# --------------------------------------------------------------------------
# Synthetic SMV fixtures (per test_strikes_transcode._smv_row)
# --------------------------------------------------------------------------


def _smv_row(
    ticker: str,
    trade_date: str,  # M/D/YYYY
    expir_date: str,
    strike: float,
    *,
    delta: float = 0.30,
    c_oi: int = 10,
    p_oi: int = 20,
    c_vol: int = 5,
    p_vol: int = 7,
    c_mid_iv: float = 0.21,
    p_mid_iv: float = 0.22,
    c_bid_iv: float = 0.20,
    c_ask_iv: float = 0.25,
    p_bid_iv: float = 0.30,
    p_ask_iv: float = 0.38,
    smooth_smv_vol: float = 0.23,
    ext_vol: float = 0.24,
    i_rate: float = 4.5,
    div_rate: float = 1.2,
    residual: str = "x",
    stk_px: float = 100.0,
    spot_px: float = 100.5,
) -> dict[str, object]:
    row = dict.fromkeys(SMV_HEADER, 0.0)
    row.update(
        {
            "ticker": ticker,
            "cOpra": f"{ticker}C",
            "pOpra": f"{ticker}P",
            "stkPx": stk_px,
            "expirDate": expir_date,
            "yte": 0.08,
            "strike": strike,
            "cVolu": c_vol,
            "cOi": c_oi,
            "pVolu": p_vol,
            "pOi": p_oi,
            "cBidIv": c_bid_iv,
            "cAskIv": c_ask_iv,
            "pBidIv": p_bid_iv,
            "pAskIv": p_ask_iv,
            "cMidIv": c_mid_iv,
            "pMidIv": p_mid_iv,
            "smoothSmvVol": smooth_smv_vol,
            "extVol": ext_vol,
            "cValue": 1.5,
            "pValue": 1.6,
            "extCTheo": 1.55,
            "extPTheo": 1.65,
            "delta": delta,
            "gamma": 0.01,
            "theta": -0.02,
            "vega": 0.15,
            "rho": 0.03,
            "phi": -0.04,
            "driftlessTheta": -0.019,
            "iRate": i_rate,
            "divRate": div_rate,
            "residualRateData": residual,
            "spot_px": spot_px,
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


def _write_mirror(
    root: Path, day_rows: dict[dt.date, list[dict[str, object]]]
) -> dict[dt.date, Path]:
    """Write local SMV zips; return the {day -> path} map run_derivation expects."""
    root.mkdir(parents=True, exist_ok=True)
    out: dict[dt.date, Path] = {}
    for day, rows in day_rows.items():
        path = root / f"ORATS_SMV_Strikes_{day.strftime('%Y%m%d')}.zip"
        path.write_bytes(_smv_zip_bytes(rows))
        out[day] = path
    return out


class _FakeS3:
    """Dict-backed S3 (get/head/put) that records every call per method."""

    def __init__(self, objects: dict[str, bytes] | None = None) -> None:
        self.objects: dict[str, bytes] = dict(objects or {})
        self.get_keys: list[str] = []
        self.head_keys: list[str] = []
        self.put_keys: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.get_keys.append(Key)
        if Key not in self.objects:
            raise _no_such_key()
        return {"Body": io.BytesIO(self.objects[Key])}

    def head_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.head_keys.append(Key)
        if Key not in self.objects:
            raise _no_such_key()
        blob = self.objects[Key]
        return {"ContentLength": len(blob), "ETag": f'"{hashlib.md5(blob).hexdigest()}"'}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        self.put_keys.append(Key)
        self.objects[Key] = bytes(Body)
        return {}


def _no_such_key() -> Exception:
    exc = Exception("NoSuchKey")
    exc.response = {"Error": {"Code": "NoSuchKey"}}  # type: ignore[attr-defined]
    return exc


def _budget() -> S3Budget:
    return S3Budget(max_requests=10_000, max_bytes=10**9)


def _one_day_fixture() -> dict[dt.date, list[dict[str, object]]]:
    """One ticker AAA, one day, two strikes (both sides live)."""
    return {
        dt.date(2024, 1, 2): [
            _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, delta=0.70),
            _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, delta=0.30),
        ]
    }


def _run(fake: _FakeS3, mirror_root: Path, staging: Path, **kw: object):
    zip_paths = _write_mirror(mirror_root, kw.pop("day_rows", None) or _one_day_fixture())
    budget = kw.pop("budget", None) or _budget()
    return run_derivation(
        [(2024, 1)],
        tickers=kw.pop("tickers", ["AAA"]),
        smv_zip_paths=zip_paths,
        staging_root=staging,
        budget=budget,
        client_factory=lambda: fake,
        bucket=_BUCKET,
        **kw,  # type: ignore[arg-type]
    )


# --------------------------------------------------------------------------
# am-005 A1 — the executable v1-strikes byte-stability invariant
# --------------------------------------------------------------------------


def test_v1_strikes_byte_stability(tmp_path: Path) -> None:
    """The frozen strikes v1 partition is BYTE-IDENTICAL after a strikes_ext run,
    and EVERY PUT lands under a strikes_ext prefix — never a strikes one."""
    legacy = MonthPartition("AAA", "strikes", 2024, 1).s3_key("historical")
    fake = _FakeS3({legacy: b"FROZEN STRIKES V1 BYTES"})
    _run(fake, tmp_path / "smv", tmp_path / "staging")

    # (a) the frozen strikes partition is untouched.
    assert fake.objects[legacy] == b"FROZEN STRIKES V1 BYTES"
    # (b) no PUT under any historical/*/strikes/ prefix — every data/manifest PUT
    #     is either strikes_ext or the strikes_ext coverage manifest.
    assert not any("/strikes/" in k for k in fake.put_keys)
    assert any("/strikes_ext/" in k for k in fake.put_keys)
    ext_key = MonthPartition("AAA", "strikes_ext", 2024, 1).s3_key("historical")
    assert ext_key in fake.objects


def test_local_only_no_data_gets(tmp_path: Path) -> None:
    """The job never GETs a data object — its only legal GET is its manifest."""
    fake = _FakeS3()
    _run(fake, tmp_path / "smv", tmp_path / "staging")
    assert set(fake.get_keys) <= {STRIKES_EXT_MANIFEST_KEY}
    guarded = LocalOnlyClient(fake)
    with pytest.raises(LocalOnlyDoctrineError, match="LOCAL raw SMV"):
        guarded.get_object(Bucket=_BUCKET, Key="historical/AAA/strikes/whatever.parquet")


# --------------------------------------------------------------------------
# 1:1 join to strikes + derived-column golden
# --------------------------------------------------------------------------


def test_strikes_ext_joins_strikes_1to1() -> None:
    """strikes_ext ⋈ strikes on the PK is 1:1 — the shared side-skip predicate
    makes the same (strike, expiry, side) rows survive on both sides."""
    dead_p = _smv_row("AAA", "1/2/2024", "2/16/2024", 120.0, p_oi=0, p_vol=0)
    dead_p["pMidIv"] = ""  # NaN + oi 0 + vol 0 -> P side dropped on BOTH datasets
    rows = [
        _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, delta=0.70),
        _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, delta=0.30),
        dead_p,
    ]
    raw = read_smv_zip(_smv_zip_bytes(rows))
    strikes = transform_day(raw)
    ext = transform_day_ext(raw)

    # 5 rows: 2 strikes x 2 sides + 1 call-only (dead put dropped).
    assert len(strikes) == len(ext) == 5
    merged = strikes[_PK].merge(ext[_PK], on=_PK, how="outer", indicator=True)
    assert (merged["_merge"] == "both").all()  # no orphan on either side
    assert not ext.duplicated(subset=_PK).any()


def test_derived_column_golden() -> None:
    """iv_spread == per-side ask - bid IV; residual_rate_data preserved as string."""
    ext = transform_day_ext(
        read_smv_zip(
            _smv_zip_bytes([_smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, residual="0.123")])
        )
    )
    call = ext[ext["option_type"] == "C"].iloc[0]
    put = ext[ext["option_type"] == "P"].iloc[0]
    assert call["iv_spread"] == pytest.approx(0.25 - 0.20)  # cAskIv - cBidIv
    assert put["iv_spread"] == pytest.approx(0.38 - 0.30)  # pAskIv - pBidIv
    assert call["iv_bid"] == pytest.approx(0.20) and call["iv_ask"] == pytest.approx(0.25)
    # per-strike shared fields replicate on both sides
    assert call["smooth_smv_vol"] == put["smooth_smv_vol"] == pytest.approx(0.23)
    assert call["i_rate"] == put["i_rate"] == pytest.approx(4.5)
    # option-type-matched theoreticals
    assert call["theo_value"] == pytest.approx(1.5) and put["theo_value"] == pytest.approx(1.6)
    assert call["ext_theo"] == pytest.approx(1.55) and put["ext_theo"] == pytest.approx(1.65)
    # residual_rate_data kept as the raw vendor STRING (never coerced)
    assert isinstance(call["residual_rate_data"], str)
    assert call["residual_rate_data"] == "0.123"


def test_published_partition_round_trips_and_joins(tmp_path: Path) -> None:
    """The published strikes_ext parquet carries the pinned schema + PK, and its
    PK column set matches a strikes transcode of the SAME SMV fixture 1:1."""
    fake = _FakeS3()
    _run(fake, tmp_path / "smv", tmp_path / "staging")
    key = MonthPartition("AAA", "strikes_ext", 2024, 1).s3_key("historical")
    ext = pd.read_parquet(io.BytesIO(fake.objects[key]))
    from optionsr.ingest.orats.strikes_ext import OUT_COLUMNS

    assert list(ext.columns) == list(OUT_COLUMNS)
    strikes = transform_day(read_smv_zip(_smv_zip_bytes(_one_day_fixture()[dt.date(2024, 1, 2)])))
    merged = strikes[_PK].merge(ext[_PK], on=_PK, how="outer", indicator=True)
    assert (merged["_merge"] == "both").all()


# --------------------------------------------------------------------------
# Rails: resume, R3' version guard, R4 budget, honest-data gate
# --------------------------------------------------------------------------


def test_crash_resume_byte_identical(tmp_path: Path) -> None:
    """An incomplete ticker recomputes + republishes; identical bytes skip the PUT."""
    fake = _FakeS3()
    staging = tmp_path / "staging"
    _run(fake, tmp_path / "smv", staging)
    done_path = staging / "AAA.json"
    done = json.loads(done_path.read_text())
    done["complete"] = False  # simulate a crash after publish, before completion
    done_path.write_text(json.dumps(done))

    data_key = MonthPartition("AAA", "strikes_ext", 2024, 1).s3_key("historical")
    puts_before = fake.put_keys.count(data_key)
    totals = _run(fake, tmp_path / "smv", staging)
    assert totals["byte_identical"] == 1 and totals["published"] == 0
    assert fake.put_keys.count(data_key) == puts_before  # no re-upload


def test_version_guard_and_downgrade_refusal(tmp_path: Path) -> None:
    """Existing key + different bytes + same version -> hard error; a higher
    --derivation-version authorises; a downgrade is refused."""
    fake = _FakeS3()
    _run(fake, tmp_path / "smv1", tmp_path / "staging1")  # v1

    # The SMV source changes (e.g. a re-mirror rewrote a value) -> different bytes.
    changed = {
        dt.date(2024, 1, 2): [
            _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, delta=0.70, smooth_smv_vol=0.99),
            _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, delta=0.30, smooth_smv_vol=0.99),
        ]
    }
    with pytest.raises(DerivationVersionError, match="different bytes"):
        _run(fake, tmp_path / "smv2", tmp_path / "staging2", day_rows=changed)

    totals = _run(
        fake, tmp_path / "smv3", tmp_path / "staging3", day_rows=changed, derivation_version=2
    )
    assert totals["published"] >= 1
    key = MonthPartition("AAA", "strikes_ext", 2024, 1).s3_key("historical")
    got = pd.read_parquet(io.BytesIO(fake.objects[key]))
    assert got["smooth_smv_vol"].tolist() == pytest.approx([0.99] * len(got))  # v2 bytes
    uni = pd.read_parquet(io.BytesIO(fake.objects[STRIKES_EXT_MANIFEST_KEY]))
    assert uni.loc[uni["ticker"] == "AAA", "derivation_version"].tolist() == [2]

    with pytest.raises(DerivationVersionError, match="downgrade"):
        _run(fake, tmp_path / "smv4", tmp_path / "staging4", day_rows=changed, derivation_version=1)


def test_derivation_version_below_floor_refused(tmp_path: Path) -> None:
    fake = _FakeS3()
    with pytest.raises(DerivationVersionError, match="brand-new"):
        _run(fake, tmp_path / "smv", tmp_path / "staging", derivation_version=0)
    assert fake.put_keys == []


def test_budget_ceiling_and_halt(tmp_path: Path) -> None:
    """Above-ceiling budget can never start; mid-run exhaustion HALTs."""
    fake = _FakeS3()
    with pytest.raises(BudgetCeilingError, match="am-003"):
        _run(
            fake,
            tmp_path / "smv",
            tmp_path / "staging",
            budget=S3Budget(max_requests=MAX_BUDGET_REQUESTS + 1, max_bytes=1),
        )
    with pytest.raises(BudgetCeilingError, match="am-003"):
        _run(
            fake,
            tmp_path / "smv2",
            tmp_path / "staging2",
            budget=S3Budget(max_requests=1, max_bytes=MAX_BUDGET_UPLOAD_BYTES + 1),
        )
    assert fake.put_keys == [] and fake.get_keys == []  # refused before any S3 call

    with pytest.raises(S3BudgetExceededError, match="HALTED"):
        _run(
            fake,
            tmp_path / "smv3",
            tmp_path / "staging3",
            budget=S3Budget(max_requests=1, max_bytes=10**9),
        )


def test_local_input_missing_fails_loud(tmp_path: Path) -> None:
    """An empty local SMV mirror for the window is a HARD error (DF-1 gate)."""
    fake = _FakeS3()
    with pytest.raises(LocalInputMissingError, match="no local raw SMV"):
        run_derivation(
            [(2024, 1)],
            tickers=["AAA"],
            smv_zip_paths={},  # nothing mirrored
            staging_root=tmp_path / "staging",
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )
    assert fake.put_keys == []


# --------------------------------------------------------------------------
# Resume contract — heal-on-resume + the R3' orphan probe
# --------------------------------------------------------------------------


_EXT_KEY = MonthPartition("AAA", "strikes_ext", 2024, 1).s3_key("historical")


def _trade_dates(blob: bytes) -> list[str]:
    df = pd.read_parquet(io.BytesIO(blob))
    return sorted({str(d) for d in pd.to_datetime(df["trade_date"]).dt.date})


def test_healed_day_republishes_on_resume(tmp_path: Path) -> None:
    """A day that FAILED at source and later heals MUST reach S3 on the next run.

    Regression: run_ticker's `skipped_done` short-circuit fired on
    `prior.complete` alone, so a truncated vendor zip (the 2026-07-05/06 sync
    left ~80) that healed on a re-mirror was staged and assembled locally but
    NEVER republished — strikes_ext kept a permanent hole on a day `strikes`
    has, breaking the am-005 A1 1:1-join rail with no warning and a zero exit.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    d1, d2 = dt.date(2024, 1, 2), dt.date(2024, 1, 3)
    good1 = [_smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, delta=0.70)]
    good2 = [_smv_row("AAA", "1/3/2024", "2/16/2024", 95.0, delta=0.70)]

    # Run 1 — day 2 is a TRUNCATED vendor zip.
    zip_paths = _write_mirror(mirror, {d1: good1})
    broken = mirror / f"ORATS_SMV_Strikes_{d2.strftime('%Y%m%d')}.zip"
    broken.write_bytes(b"NOT A ZIP FILE")
    zip_paths[d2] = broken

    def _go() -> dict[str, int]:
        return run_derivation(
            [(2024, 1)],
            tickers=["AAA"],
            smv_zip_paths=zip_paths,
            staging_root=staging,
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )

    _go()
    assert _trade_dates(fake.objects[_EXT_KEY]) == ["2024-01-02"], "day 2 correctly absent"

    # Run 2 — the vendor re-mirrors day 2 intact. SAME window, SAME version.
    broken.write_bytes(_smv_zip_bytes(good2))
    totals = _go()

    assert _trade_dates(fake.objects[_EXT_KEY]) == ["2024-01-02", "2024-01-03"], (
        "the healed day MUST be republished — a complete done record may not "
        "outrank changed staged material"
    )
    assert totals["skipped_done"] == 0, "the ticker must reopen, not skip"
    assert totals["published"] == 1


def test_unchanged_rerun_still_skips(tmp_path: Path) -> None:
    """The reopen signal must not defeat ordinary resume: an identical re-run
    still takes the fast path (otherwise every resume republishes the roster)."""
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _write_mirror(mirror, _one_day_fixture())

    def _go() -> dict[str, int]:
        return run_derivation(
            [(2024, 1)],
            tickers=["AAA"],
            smv_zip_paths=zip_paths,
            staging_root=staging,
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )

    assert _go()["published"] == 1
    second = _go()
    assert second["skipped_done"] == 1
    assert second["published"] == 0


def test_orphan_partition_refuses_silent_overwrite(tmp_path: Path) -> None:
    """A partition in S3 with NO coverage-manifest row is never blind-overwritten.

    Regression: the R3' existence probe was gated on `if recorded is not None`,
    so the exact state an R4 budget HALT produces — partition PUT, manifest not
    yet merged — let a later run overwrite different bytes at an UNCHANGED
    derivation_version, with no head_object and no log line.
    """
    fake = _FakeS3()
    mirror = tmp_path / "mirror"
    run_derivation(
        [(2024, 1)],
        tickers=["AAA"],
        smv_zip_paths=_write_mirror(mirror, _one_day_fixture()),
        staging_root=tmp_path / "stage1",
        budget=_budget(),
        client_factory=lambda: fake,
        bucket=_BUCKET,
    )
    before = fake.objects[_EXT_KEY]

    # Simulate the HALT: the partition is live, the manifest row never landed.
    fake.objects.pop(STRIKES_EXT_MANIFEST_KEY)

    # Different source bytes, fresh staging (operators clear data/cache/**),
    # SAME derivation_version.
    changed = {
        dt.date(2024, 1, 2): [
            _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, delta=0.70, smooth_smv_vol=0.99),
            _smv_row("AAA", "1/2/2024", "2/16/2024", 105.0, delta=0.30, smooth_smv_vol=0.99),
        ]
    }
    fake.head_keys.clear()
    with pytest.raises(DerivationVersionError, match="NO coverage-"):
        run_derivation(
            [(2024, 1)],
            tickers=["AAA"],
            smv_zip_paths=_write_mirror(mirror, changed),
            staging_root=tmp_path / "stage2",
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )
    assert _EXT_KEY in fake.head_keys, "the existence probe must be unconditional"
    assert fake.objects[_EXT_KEY] == before, "the orphan partition must be untouched"


# --------------------------------------------------------------------------
# Reopen DIRECTION — growth heals, loss is refused (the PR #296 inverse defect)
# --------------------------------------------------------------------------


def _two_day_mirror(mirror: Path) -> dict[dt.date, Path]:
    """AAA on 2024-01-02 and 2024-01-03 — a complete two-day month."""
    return _write_mirror(
        mirror,
        {
            dt.date(2024, 1, 2): [_smv_row("AAA", "1/2/2024", "2/16/2024", 95.0)],
            dt.date(2024, 1, 3): [_smv_row("AAA", "1/3/2024", "2/16/2024", 95.0)],
        },
    )


def _go(fake: _FakeS3, zip_paths: dict, staging: Path, **kw: object) -> dict[str, int]:
    return run_derivation(
        [(2024, 1)],
        tickers=["AAA"],
        smv_zip_paths=zip_paths,
        staging_root=staging,
        budget=_budget(),
        client_factory=lambda: fake,
        bucket=_BUCKET,
        **kw,  # type: ignore[arg-type]
    )


def _lose_day_two(staging: Path, zip_paths: dict) -> None:
    """A staged day vanishes and its source zip is no longer mirrored.

    The partial-staging-clear / interrupted-stage / disk-loss shape: the sidecar
    still LISTS the day, but its parquet is gone, so assemble_month silently
    drops it from the month table.
    """
    staged = staging / "2024-01" / "day_20240103.parquet"
    assert staged.exists()
    staged.unlink()
    del zip_paths[dt.date(2024, 1, 3)]


def test_lost_staged_day_refuses_republish(tmp_path: Path) -> None:
    """A republish that DROPS trading days may not overwrite its partition.

    Regression (the inverse of test_healed_day_republishes_on_resume): the
    reopen authorisation keyed on `stage_fingerprint`, a one-way hash of the
    staged-day SET — so it moved identically whether a day ARRIVED or VANISHED.
    A partial staging clear therefore republished a complete month MISSING a
    trading day, at an UNCHANGED derivation_version, exit 0, WARNING only —
    breaching the same am-005 A1 1:1-join rail PR #296 set out to protect.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _two_day_mirror(mirror)

    _go(fake, zip_paths, staging)
    before = fake.objects[_EXT_KEY]
    assert _trade_dates(before) == ["2024-01-02", "2024-01-03"]

    _lose_day_two(staging, zip_paths)
    fake.put_keys.clear()
    with pytest.raises(DerivationVersionError, match="would DROP 1 trading day"):
        _go(fake, zip_paths, staging)

    assert fake.objects[_EXT_KEY] == before, "the complete partition must be untouched"
    assert fake.put_keys == [], "nothing is written on the way to the refusal"


def test_day_loss_is_refused_even_with_no_manifest_row(tmp_path: Path) -> None:
    """The day-loss guard still binds in the R4-HALT orphan state.

    A partition published but never merged into the coverage manifest has no
    recorded n_days to compare against. The guard must not quietly lapse there:
    the orphan refusal takes over, so the shortened republish is still refused.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _two_day_mirror(mirror)
    _go(fake, zip_paths, staging)
    before = fake.objects[_EXT_KEY]

    fake.objects.pop(STRIKES_EXT_MANIFEST_KEY)  # the HALT: manifest row never landed
    (staging / "AAA.json").unlink()  # ...and the local done record went with the cache
    _lose_day_two(staging, zip_paths)

    with pytest.raises(DerivationVersionError, match="NO coverage-"):
        _go(fake, zip_paths, staging)
    assert fake.objects[_EXT_KEY] == before


def test_fresh_staging_root_cannot_shorten_a_published_month(tmp_path: Path) -> None:
    """A fresh staging root plus a PARTIAL re-mirror may not shorten S3.

    Three ordinary runs, no tampering. This is the scenario that killed the
    staging-side design: a watermark records what was STAGED, so a pass that
    staged nothing for January records an empty floor for it while S3 still
    holds a complete January. A later partial re-mirror is then a strict
    superset of that empty floor and reads as "growth". Judging direction on the
    manifest's published n_days instead is immune — there is no floor to
    regress. Reproduced against both the staged-day-set design and the code
    before it; refused here.
    """
    fake = _FakeS3()
    mirror = tmp_path / "mirror"
    d1, d2, feb = dt.date(2024, 1, 2), dt.date(2024, 1, 3), dt.date(2024, 2, 1)
    zips = _write_mirror(
        mirror,
        {
            d1: [_smv_row("AAA", "1/2/2024", "2/16/2024", 95.0)],
            d2: [_smv_row("AAA", "1/3/2024", "2/16/2024", 95.0)],
            feb: [_smv_row("AAA", "2/1/2024", "3/15/2024", 95.0)],
        },
    )

    def go(zip_paths: dict, staging: Path) -> dict[str, int]:
        return run_derivation(
            [(2024, 1), (2024, 2)],
            tickers=["AAA"],
            smv_zip_paths=zip_paths,
            staging_root=staging,
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )

    go(dict(zips), tmp_path / "stageA")
    complete = fake.objects[_EXT_KEY]
    assert _trade_dates(complete) == ["2024-01-02", "2024-01-03"]

    # The operator clears data/cache/** and re-runs from a FRESH staging root at
    # a moment when only February is on local disk. January publishes nothing.
    stage_b = tmp_path / "stageB"
    feb_only = {feb: zips[feb]}
    go(feb_only, stage_b)
    assert fake.objects[_EXT_KEY] == complete, "January is untouched by a pass that skipped it"

    # January is re-mirrored — but only ONE of its two days comes back.
    with pytest.raises(DerivationVersionError, match="would DROP 1 trading day"):
        go({**feb_only, d1: zips[d1]}, stage_b)
    assert fake.objects[_EXT_KEY] == complete, "the complete January must survive"


def test_day_loss_is_refused_from_the_local_record_when_the_manifest_is_behind(
    tmp_path: Path,
) -> None:
    """With the manifest row lost but the done record intact, the guard still binds.

    merge_universe_manifest runs every `merge_every` tickers, so the manifest
    legitimately lags the partitions. The day-count floor must therefore also be
    readable from the per-ticker done record, or the guard lapses in exactly the
    window an R4 HALT leaves behind.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _two_day_mirror(mirror)
    _go(fake, zip_paths, staging)
    before = fake.objects[_EXT_KEY]

    fake.objects.pop(STRIKES_EXT_MANIFEST_KEY)  # manifest behind; done record survives
    _lose_day_two(staging, zip_paths)

    with pytest.raises(DerivationVersionError, match="would DROP 1 trading day"):
        _go(fake, zip_paths, staging)
    assert fake.objects[_EXT_KEY] == before


def test_day_loss_is_refused_per_ticker_when_the_month_grows(tmp_path: Path) -> None:
    """One ticker losing a day is refused even as the MONTH gains one.

    The authorisation is per PARTITION, not per month: a month-level staged-day
    superset says nothing about whether ticker T kept its trade dates. Here a
    new day arrives carrying only AAA while a re-staged day drops BBB — the
    month's day set strictly grows, yet BBB's partition would lose a day.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    d1, d2, d3 = dt.date(2024, 1, 2), dt.date(2024, 1, 3), dt.date(2024, 1, 4)
    both = [
        _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0),
        _smv_row("BBB", "1/2/2024", "2/16/2024", 95.0),
    ]
    zip_paths = _write_mirror(
        mirror,
        {
            d1: both,
            d2: [
                _smv_row("AAA", "1/3/2024", "2/16/2024", 95.0),
                _smv_row("BBB", "1/3/2024", "2/16/2024", 95.0),
            ],
        },
    )

    def go() -> dict[str, int]:
        return run_derivation(
            [(2024, 1)],
            tickers=["AAA", "BBB"],
            smv_zip_paths=zip_paths,
            staging_root=staging,
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )

    go()
    bbb_key = MonthPartition("BBB", "strikes_ext", 2024, 1).s3_key("historical")
    assert _trade_dates(fake.objects[bbb_key]) == ["2024-01-02", "2024-01-03"]

    # Day 2 is re-issued WITHOUT BBB, and a brand-new day 4 arrives with AAA
    # only: the month's day KEY set grows 2 -> 3 while BBB drops to one day.
    (staging / "2024-01" / "day_20240103.parquet").unlink()
    zip_paths[d2].write_bytes(_smv_zip_bytes([_smv_row("AAA", "1/3/2024", "2/16/2024", 95.0)]))
    zip_paths.update(_write_mirror(mirror, {d3: [_smv_row("AAA", "1/4/2024", "2/16/2024", 95.0)]}))

    with pytest.raises(DerivationVersionError, match="would DROP 1 trading day"):
        go()
    assert _trade_dates(fake.objects[bbb_key]) == ["2024-01-02", "2024-01-03"]


def test_lost_staged_day_publishes_under_an_explicit_version_bump(tmp_path: Path) -> None:
    """The day-loss refusal is a version-bump gate, not a dead end.

    A vendor that genuinely withdraws a day is an explicit, logged
    re-derivation (R3') — exactly what --derivation-version exists for.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _two_day_mirror(mirror)
    _go(fake, zip_paths, staging)
    _lose_day_two(staging, zip_paths)

    totals = _go(fake, zip_paths, staging, derivation_version=2)
    assert totals["published"] == 1
    assert _trade_dates(fake.objects[_EXT_KEY]) == ["2024-01-02"]
    uni = pd.read_parquet(io.BytesIO(fake.objects[STRIKES_EXT_MANIFEST_KEY]))
    assert uni.loc[uni["ticker"] == "AAA", "derivation_version"].tolist() == [2]


def test_restated_day_bytes_need_a_version_bump(tmp_path: Path) -> None:
    """Same day SET, different staged bytes, is a re-derivation — not a heal.

    The reopen path exists to complete an under-complete month. A vendor
    RESTATEMENT of a day already published changes no day key, so it must fall
    through to the ordinary R3' version demand rather than ride the reopen
    authorisation to a silent same-version overwrite.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _two_day_mirror(mirror)
    _go(fake, zip_paths, staging)
    before = fake.objects[_EXT_KEY]

    # The vendor re-issues day 2 with a corrected value; the operator clears the
    # stale staged day so it re-stages from the corrected zip.
    (staging / "2024-01" / "day_20240103.parquet").unlink()
    zip_paths[dt.date(2024, 1, 3)].write_bytes(
        _smv_zip_bytes([_smv_row("AAA", "1/3/2024", "2/16/2024", 95.0, smooth_smv_vol=0.99)])
    )

    with pytest.raises(DerivationVersionError, match="vendor restatement, not a heal"):
        _go(fake, zip_paths, staging)
    assert fake.objects[_EXT_KEY] == before


def test_growth_does_not_launder_a_concurrent_restatement(tmp_path: Path) -> None:
    """A gained day carries a same-run restatement of a retained day with it.

    This is the documented limit of an n_days-based authorisation: it proves no
    trading day was lost, not that the retained days are unchanged. The rail is
    that the overwrite is LOGGED with both counts, never that it is prevented.
    Pinned as a test so the limitation cannot regress into a silent surprise.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    d1, d2 = dt.date(2024, 1, 2), dt.date(2024, 1, 3)
    zip_paths = _write_mirror(mirror, {d1: [_smv_row("AAA", "1/2/2024", "2/16/2024", 95.0)]})
    _go(fake, zip_paths, staging)
    assert _trade_dates(fake.objects[_EXT_KEY]) == ["2024-01-02"]

    # Day 1 is restated AND day 2 arrives, in the same pass.
    (staging / "2024-01" / "day_20240102.parquet").unlink()
    zip_paths[d1].write_bytes(
        _smv_zip_bytes([_smv_row("AAA", "1/2/2024", "2/16/2024", 95.0, smooth_smv_vol=0.99)])
    )
    zip_paths.update(_write_mirror(mirror, {d2: [_smv_row("AAA", "1/3/2024", "2/16/2024", 95.0)]}))

    totals = _go(fake, zip_paths, staging)
    assert totals["published"] == 1
    got = pd.read_parquet(io.BytesIO(fake.objects[_EXT_KEY]))
    assert _trade_dates(fake.objects[_EXT_KEY]) == ["2024-01-02", "2024-01-03"]
    day1 = got[pd.to_datetime(got["trade_date"]).dt.date == dt.date(2024, 1, 2)]
    assert day1["smooth_smv_vol"].tolist() == pytest.approx(
        [0.99] * len(day1)
    ), "the restated day rode in on the growth — documented, and logged with both counts"


def test_stale_month_does_not_reopen_untouched_tickers(tmp_path: Path) -> None:
    """A stale month reopens only the tickers that month actually carries.

    `stale_months` was tested as a non-empty SET, so one changed month
    suppressed the resume fast path for the ENTIRE roster — every ticker paying
    a HEAD on every month in the window for a change that reached one of them.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    d_jan, d_feb, d_feb2 = dt.date(2024, 1, 2), dt.date(2024, 2, 1), dt.date(2024, 2, 2)
    zip_paths = _write_mirror(
        mirror,
        {
            # January carries BOTH tickers; February carries AAA only.
            d_jan: [
                _smv_row("AAA", "1/2/2024", "2/16/2024", 95.0),
                _smv_row("BBB", "1/2/2024", "2/16/2024", 95.0),
            ],
            d_feb: [_smv_row("AAA", "2/1/2024", "3/15/2024", 95.0)],
        },
    )

    def go() -> dict[str, int]:
        return run_derivation(
            [(2024, 1), (2024, 2)],
            tickers=["AAA", "BBB"],
            smv_zip_paths=zip_paths,
            staging_root=staging,
            budget=_budget(),
            client_factory=lambda: fake,
            bucket=_BUCKET,
        )

    go()
    # A brand-new February day arrives — AAA only. February goes stale; January
    # does not, and BBB has no February rows at all.
    zip_paths.update(
        _write_mirror(mirror, {d_feb2: [_smv_row("AAA", "2/2/2024", "3/15/2024", 95.0)]})
    )
    totals = go()

    assert totals["skipped_done"] == 1, "BBB touches no stale month — it must keep the fast path"
    assert totals["published"] == 1, "only AAA's February partition changed"
    assert totals["byte_identical"] == 1, "AAA's January partition reopens and resolves identical"


def test_corrupt_stage_state_fails_loud(tmp_path: Path) -> None:
    """An unreadable reopen watermark HALTs; it never reads as 'no prior pass'.

    Returning {} on a corrupt watermark made every month look unchanged, so
    every already-complete ticker took the skip fast path AND the run then
    re-advanced the watermark over the damage — silently converting a truncated
    staging directory into "everything current".
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _two_day_mirror(mirror)
    _go(fake, zip_paths, staging)

    state = staging / "_stage_state.json"
    original = state.read_text()
    state.write_text('{"fingerprints": {"2024-01": ')  # truncated mid-write
    fake.put_keys.clear()
    with pytest.raises(StageStateError, match="unreadable"):
        _go(fake, zip_paths, staging)
    assert fake.put_keys == [], "the watermark is read before any S3 work"
    assert state.read_text() != original, "sanity: the corruption is what was read"


def test_narrow_rerun_preserves_the_watermark_for_other_months(tmp_path: Path) -> None:
    """A one-month re-run must not erase the watermark for months it never saw.

    save_stage_state replaced the whole file with the current window's
    fingerprints, so a narrow re-run left every other month with no comparable
    prior pass — and a month with no prior day set can no longer be direction-
    checked at all.
    """
    fake = _FakeS3()
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _write_mirror(
        mirror,
        {
            dt.date(2024, 1, 2): [_smv_row("AAA", "1/2/2024", "2/16/2024", 95.0)],
            dt.date(2024, 2, 1): [_smv_row("AAA", "2/1/2024", "3/15/2024", 95.0)],
        },
    )
    run_derivation(
        [(2024, 1), (2024, 2)],
        tickers=["AAA"],
        smv_zip_paths=zip_paths,
        staging_root=staging,
        budget=_budget(),
        client_factory=lambda: fake,
        bucket=_BUCKET,
    )
    _go(fake, zip_paths, staging)  # narrow re-run: January only

    state = json.loads((staging / "_stage_state.json").read_text())
    assert "2024-02" in state["fingerprints"], "February's fingerprint survived"
    assert state["fingerprints"]["2024-02"] != "", "and it is a real fingerprint, not a blank"


# --------------------------------------------------------------------------
# stage_fingerprint / stage_day_set unit contracts
# --------------------------------------------------------------------------


_FIXED_MTIME_NS = 1_700_000_000_000_000_000


def _hand_stage(staging: Path, month: str, days: dict[str, bytes], *, digest: bool = True) -> None:
    """Write a minimal staged month by hand: {day_key: staged file bytes}.

    Every staged file is stamped with the SAME mtime so a fingerprint
    comparison across two hand-staged dirs isolates CONTENT — otherwise the
    mtime term alone would separate them and the assertion would pass for the
    wrong reason.
    """
    d = staging / month
    d.mkdir(parents=True, exist_ok=True)
    entries: dict[str, dict[str, object]] = {}
    for day_key, blob in days.items():
        name = f"day_{day_key.replace('-', '')}.parquet"
        (d / name).write_bytes(blob)
        os.utime(d / name, ns=(_FIXED_MTIME_NS, _FIXED_MTIME_NS))
        entries[day_key] = {"file": name, "rows": 2, "smv_header_version": 2}
        if digest:
            entries[day_key]["sha256"] = hashlib.sha256(blob).hexdigest()
    (d / "sidecar.json").write_text(
        json.dumps({"month": month, "days_staged": entries, "days_failed": {}, "assembled": True})
    )


def test_stage_fingerprint_is_content_addressed(tmp_path: Path) -> None:
    """Equal rows + header + SIZE with different BYTES must not collide.

    The fingerprint hashed `day_key:rows:smv_header_version:size` — no content
    digest at all — so a same-shape, same-length rewrite produced an IDENTICAL
    fingerprint and the month never reopened.
    """
    a, b = tmp_path / "a", tmp_path / "b"
    _hand_stage(a, "2024-01", {"2024-01-02": b"AAAAAAAA"})
    _hand_stage(b, "2024-01", {"2024-01-02": b"BBBBBBBB"})  # same length, different bytes
    assert (a / "2024-01" / "day_20240102.parquet").stat().st_size == (
        b / "2024-01" / "day_20240102.parquet"
    ).stat().st_size
    assert stage_fingerprint(2024, 1, staging_root=a) != stage_fingerprint(
        2024, 1, staging_root=b
    ), "a same-rows/same-header/same-size rewrite must move the fingerprint"


def test_stage_fingerprint_hashes_legacy_sidecars_on_demand(tmp_path: Path) -> None:
    """A sidecar staged before digests were recorded is hashed, not trusted."""
    a, b = tmp_path / "a", tmp_path / "b"
    _hand_stage(a, "2024-01", {"2024-01-02": b"AAAAAAAA"}, digest=False)
    _hand_stage(b, "2024-01", {"2024-01-02": b"BBBBBBBB"}, digest=False)
    assert stage_fingerprint(2024, 1, staging_root=a) != stage_fingerprint(2024, 1, staging_root=b)


def test_stage_month_backfills_a_missing_digest_once(tmp_path: Path) -> None:
    """A pre-digest staged day is repaired in the sidecar, not re-hashed forever.

    stage_fingerprint falls back to hashing such a file on demand. If nothing
    ever writes the digest back, that fallback is permanent — the opposite of
    the O(1)-per-day contract the docstring states.
    """
    mirror, staging = tmp_path / "mirror", tmp_path / "stage"
    zip_paths = _write_mirror(mirror, _one_day_fixture())
    stage_month(2024, 1, zip_paths=zip_paths, staging_root=staging)

    sidecar_path = staging / "2024-01" / "sidecar.json"
    sidecar = json.loads(sidecar_path.read_text())
    del sidecar["days_staged"]["2024-01-02"]["sha256"]  # simulate a pre-change sidecar
    sidecar_path.write_text(json.dumps(sidecar))

    stage_month(2024, 1, zip_paths=zip_paths, staging_root=staging)
    repaired = json.loads(sidecar_path.read_text())
    assert "sha256" in repaired["days_staged"]["2024-01-02"], "the digest is backfilled in place"
