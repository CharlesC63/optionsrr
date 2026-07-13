"""Writer/reader parity for the station-⑤ promotion manifest.

``src/optionsr/agents/research/promotion_manifest.py`` is the pinned writer
used by the bridge; ``scripts/promote.py`` deliberately stays standalone and
mirrors its field names instead of importing ``optionsr.*``. These tests make
that duplication explicit so a future schema edit cannot drift silently.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.agents.research import promotion_manifest as writer

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "promote.py"


def _load_promote():
    spec = importlib.util.spec_from_file_location("promote_manifest_parity", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["promote_manifest_parity"] = mod
    spec.loader.exec_module(mod)
    return mod


promote_mod = _load_promote()


def test_manifest_constants_match_promote_reader() -> None:
    assert promote_mod.MANIFEST_RELDIR == writer.MANIFEST_RELDIR
    assert promote_mod.MANIFEST_SCHEMA_VERSION == writer.SCHEMA_VERSION
    assert promote_mod.MANIFEST_REQUIRED_FIELDS == writer.REQUIRED_FIELDS
    assert promote_mod.MANIFEST_FOUR_METRIC_KEYS == writer.FOUR_METRIC_KEYS


def test_rendered_manifest_round_trips_through_promote_reader(tmp_path: Path) -> None:
    artifacts: list[Path] = []
    for rel, text in (
        ("optionsr_logs/research/held_promotions/EDGE-123.json", "{}\n"),
        ("optionsr_logs/reports/promotion/EDGE-123/A1.md", "# A1\n"),
        ("optionsr_logs/research/memos/CAMP-123_promoted.md", "# memo\n"),
        ("optionsr_logs/research/auto_promo/AUTO-PROMO-CAMP-123.md", "# votes\n"),
    ):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        artifacts.append(path)

    manifest = writer.build_manifest(
        key="EDGE-123",
        correlation_id="CAMP-123",
        lock_ref="LOCK-030",
        initiated_by="research_loop",
        metrics={
            "auc": 0.612,
            "path_ic": 0.052,
            "dsr": 0.971,
            "net_sharpe": 1.42,
            "oos_dsr": 0.99,
        },
        artifact_paths=artifacts,
        repo_root=tmp_path,
        board_votes_digest="b" * 64,
        artifact_uri="s3://optionsrr-703-research-569016464204/artifacts/EDGE-123.json",
        now=datetime(2026, 7, 13, 12, 0, tzinfo=UTC),
    )
    rendered = writer.render_manifest(manifest)

    parsed_by_writer = writer.parse_manifest(rendered)
    parsed_by_promote = promote_mod._parse_merged_manifest("EDGE-123", rendered.encode("utf-8"))

    assert parsed_by_promote["key"] == parsed_by_writer.key
    assert parsed_by_promote["correlation_id"] == parsed_by_writer.correlation_id
    assert parsed_by_promote["lock_ref"] == parsed_by_writer.lock_ref
    assert parsed_by_promote["initiated_by"] == parsed_by_writer.initiated_by
    assert parsed_by_promote["artifact_uri"] == parsed_by_writer.artifact_uri
    assert parsed_by_promote["board_votes_digest"] == parsed_by_writer.board_votes_digest
    assert {k: float(parsed_by_promote["metrics"][k]) for k in writer.FOUR_METRIC_KEYS} == {
        k: parsed_by_writer.metrics[k] for k in writer.FOUR_METRIC_KEYS
    }
    assert parsed_by_promote["artifacts"] == [
        {"relpath": a.relpath, "sha256": a.sha256} for a in parsed_by_writer.artifacts
    ]


def test_promote_reader_rejects_writer_required_field_deletion(tmp_path: Path, capsys) -> None:
    path = tmp_path / "artifact.txt"
    path.write_text("payload", encoding="utf-8")
    manifest = writer.build_manifest(
        key="EDGE-123",
        correlation_id="CAMP-123",
        lock_ref="LOCK-030",
        initiated_by="research_loop",
        metrics={"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4},
        artifact_paths=[path],
        repo_root=tmp_path,
        board_votes_digest="b" * 64,
        now=datetime(2026, 7, 13, 12, 0, tzinfo=UTC),
    )
    rendered = writer.render_manifest(manifest)
    broken = "\n".join(line for line in rendered.splitlines() if not line.startswith("lock_ref:"))

    with pytest.raises(SystemExit) as exc_info:
        promote_mod._parse_merged_manifest("EDGE-123", broken.encode("utf-8"))

    assert exc_info.value.code == 1
    assert "missing required fields" in capsys.readouterr().err
