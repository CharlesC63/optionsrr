"""LOCK-045 lake access allowlist for research-lake boto3 writer surfaces."""

from __future__ import annotations

from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

LAKE_ACCESS_ALLOWLIST = {
    "scripts/backfill_massive_bars.py",
    "scripts/backfill_massive_indices.py",
    "src/optionsr/ingest/massive_bars/source.py",
    "src/optionsr/ingest/massive_indices/source.py",
}


def test_massive_indices_writer_paths_are_allowlisted() -> None:
    assert "scripts/backfill_massive_indices.py" in LAKE_ACCESS_ALLOWLIST
    assert "src/optionsr/ingest/massive_indices/source.py" in LAKE_ACCESS_ALLOWLIST


def test_allowlisted_lake_access_paths_exist() -> None:
    missing = [path for path in sorted(LAKE_ACCESS_ALLOWLIST) if not (_REPO / path).is_file()]
    assert missing == []


def test_destination_client_factories_stay_in_allowlisted_sources() -> None:
    offenders: list[str] = []
    for path in (_REPO / "src").rglob("*.py"):
        rel = path.relative_to(_REPO).as_posix()
        text = path.read_text(encoding="utf-8")
        if "def make_dest_s3_client" in text or "def make_dest_sts_client" in text:
            if rel not in LAKE_ACCESS_ALLOWLIST:
                offenders.append(rel)
    assert offenders == []
