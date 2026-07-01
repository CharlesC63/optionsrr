from __future__ import annotations

import json
import zipfile
from pathlib import Path

from scripts import probe_orats_bulk

BASE_COLUMNS = [
    "ticker",
    "trade_date",
    "expirDate",
    "stkPx",
    "strike",
    "yte",
    "cMidIv",
    "pMidIv",
    "smoothSmvVol",
    "cBidPx",
    "cAskPx",
    "pBidPx",
    "pAskPx",
    *[f"field_{index}" for index in range(13, 37)],
]
HEADER_37 = BASE_COLUMNS
HEADER_39 = ["ticker", "cOpra", "pOpra", *BASE_COLUMNS[1:]]


def _zip_path(root: Path, yyyymmdd: str) -> Path:
    year_dir = root / yyyymmdd[:4]
    year_dir.mkdir(parents=True, exist_ok=True)
    return year_dir / f"ORATS_SMV_Strikes_{yyyymmdd}.zip"


def _csv_for(header: list[str], trade_date: str, *, ticker: str = "AAPL") -> str:
    values = {
        "cAskPx": "1.10",
        "cBidPx": "1.00",
        "cMidIv": "0.21",
        "cOpra": "AAPL210319C00100000",
        "expirDate": "3/19/2021",
        "pAskPx": "1.20",
        "pBidPx": "1.05",
        "pMidIv": "0.22",
        "pOpra": "AAPL210319P00100000",
        "smoothSmvVol": "0.20",
        "stkPx": "100.50",
        "strike": "100.00",
        "ticker": ticker,
        "trade_date": trade_date,
        "yte": "0.05",
    }
    row = [values.get(column, "1") for column in header]
    return ",".join(header) + "\n" + ",".join(row) + "\n"


def _write_zip(path: Path, members: dict[str, str | bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member_name, content in members.items():
            info = zipfile.ZipInfo(member_name)
            info.date_time = (2026, 6, 29, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)


def _write_good_zip(
    root: Path,
    yyyymmdd: str,
    header: list[str],
    trade_date: str,
    *,
    ticker: str = "AAPL",
) -> Path:
    path = _zip_path(root, yyyymmdd)
    _write_zip(path, {f"ORATS_SMV_Strikes_{yyyymmdd}.csv": _csv_for(header, trade_date, ticker=ticker)})
    return path


def _run(root: Path, output_dir: Path) -> list[dict[str, object]]:
    outputs = probe_orats_bulk.run_probe(root, output_dir, workers=1, numeric_sample_count=50)
    return [json.loads(line) for line in outputs.jsonl_path.read_text().splitlines()]


def test_probe_idempotent(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_good_zip(bulk, "20070103", HEADER_37, "1/3/2007")
    _write_good_zip(bulk, "20210312", HEADER_39, "3/12/2021")
    (bad_zip := _zip_path(bulk, "20210313")).write_bytes(b"not a zip")
    _write_zip(_zip_path(bulk, "20210314"), {"empty.csv": b""})
    _write_zip(
        _zip_path(bulk, "20210315"),
        {"one.csv": _csv_for(HEADER_37, "3/15/2021"), "two.csv": _csv_for(HEADER_37, "3/15/2021")},
    )
    assert bad_zip.exists()

    first = probe_orats_bulk.run_probe(bulk, tmp_path / "out1", workers=1, numeric_sample_count=50)
    second = probe_orats_bulk.run_probe(bulk, tmp_path / "out2", workers=1, numeric_sample_count=50)

    assert first.jsonl_path.read_bytes() == second.jsonl_path.read_bytes()
    assert first.header_signatures_path.read_bytes() == second.header_signatures_path.read_bytes()
    assert first.markdown_path.read_bytes() == second.markdown_path.read_bytes()


def test_probe_handles_37col_csv(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_good_zip(bulk, "20070103", HEADER_37, "1/3/2007")

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "ok"
    assert record["width"] == 37
    assert record["has_cOpra"] is False
    assert record["has_pOpra"] is False


def test_probe_handles_39col_csv(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_good_zip(bulk, "20210312", HEADER_39, "3/12/2021")

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "ok"
    assert record["width"] == 39
    assert record["has_cOpra"] is True
    assert record["has_pOpra"] is True
    assert record["cOpra_pos"] == 1
    assert record["pOpra_pos"] == 2


def test_probe_handles_bad_zip(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _zip_path(bulk, "20210313").write_bytes(b"not a zip")

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "dead_letter"
    assert str(record["dead_letter_reason"]).startswith("bad_zip")


def test_probe_handles_empty_csv(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_zip(_zip_path(bulk, "20220806"), {"empty.csv": b""})

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "dead_letter"
    assert record["dead_letter_reason"] == "empty_csv_member"


def test_probe_handles_multi_member(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_zip(
        _zip_path(bulk, "20210315"),
        {"one.csv": _csv_for(HEADER_37, "3/15/2021"), "two.csv": _csv_for(HEADER_37, "3/15/2021")},
    )

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "dead_letter"
    assert str(record["dead_letter_reason"]).startswith("expected 1 csv member")


def test_probe_ignores_macos_appledouble_sidecar(tmp_path: Path) -> None:
    """A healthy single-CSV zip carrying a ``__MACOSX/._*.csv`` AppleDouble
    sidecar must still parse as ok — the sidecar is filesystem metadata, not a
    second data member. Mirrors real bulk file ORATS_SMV_Strikes_20130419.zip."""
    bulk = tmp_path / "bulk"
    _write_zip(
        _zip_path(bulk, "20130419"),
        {
            "ORATS_SMV_Strikes_20130419.csv": _csv_for(HEADER_37, "4/19/2013"),
            "__MACOSX/._ORATS_SMV_Strikes_20130419.csv": b"\x00\x05\x16\x07Mac OS X resource fork",
        },
    )

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "ok"
    assert record["width"] == 37
    assert record["inner_csv_member"] == "ORATS_SMV_Strikes_20130419.csv"
    assert record["dead_letter_reason"] is None


def test_probe_detects_filename_date_mismatch(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_good_zip(bulk, "20210315", HEADER_39, "3/16/2021")

    [record] = _run(bulk, tmp_path / "out")

    assert record["status"] == "dead_letter"
    assert record["dead_letter_reason"] == "date_mismatch"
    assert record["filename_date_match"] is False
    assert record["internal_trade_date"] == "3/16/2021"


def test_header_signature_grouping(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_good_zip(bulk, "20070103", HEADER_37, "1/3/2007", ticker="AAPL")
    _write_good_zip(bulk, "20070104", HEADER_37, "1/4/2007", ticker="MSFT")

    outputs = probe_orats_bulk.run_probe(bulk, tmp_path / "out", workers=1, numeric_sample_count=50)
    signatures = [json.loads(line) for line in outputs.header_signatures_path.read_text().splitlines()]

    assert len(signatures) == 1
    assert signatures[0]["column_count"] == 37
    assert signatures[0]["occurrence_count"] == 2
    assert signatures[0]["first_seen_date"] == "2007-01-03"
    assert signatures[0]["last_seen_date"] == "2007-01-04"


def test_jsonl_deterministic_sort(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk"
    _write_good_zip(bulk, "20210316", HEADER_39, "3/16/2021")
    _write_good_zip(bulk, "20210314", HEADER_39, "3/14/2021")
    _write_good_zip(bulk, "20210315", HEADER_39, "3/15/2021")

    records = _run(bulk, tmp_path / "out")

    assert [record["file_date"] for record in records] == [
        "2021-03-14",
        "2021-03-15",
        "2021-03-16",
    ]
