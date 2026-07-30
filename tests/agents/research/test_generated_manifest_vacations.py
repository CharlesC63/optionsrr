"""LOCK-052 trial vacations: aggregation-time subtraction, never a record rewind.

The vacation mechanism must (1) subtract ratified totals from the family count
at gate-read, (2) leave the on-disk manifest and the LOCK-036 monotonic guard
untouched, (3) fail SAFE — any malformed entry contributes nothing, so an
invalid vacation can never lower the deflation.
"""

from __future__ import annotations

from pathlib import Path

from optionsr.agents.research.generated_manifest import (
    family_count_including,
    increment_manifest,
    load_vacations,
    read_manifest,
)

_MANIFEST_THREE_CAMPAIGNS = """\
{"n_campaigns": 3, "n_configurations": 12, "history": []}
"""


def _write_manifest(tmp_path: Path) -> Path:
    p = tmp_path / "generated_trial_manifest.json"
    p.write_text(_MANIFEST_THREE_CAMPAIGNS, encoding="utf-8")
    return p


def _write_config(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "generated_multiplicity.yaml"
    p.write_text(body, encoding="utf-8")
    return p


def test_no_vacations_block_is_byte_identical(tmp_path: Path) -> None:
    manifest = _write_manifest(tmp_path)
    config = _write_config(tmp_path, "schema_version: 1\naggregation: cumulative_configurations\n")
    assert load_vacations(config) == {"n_configurations": 0, "n_campaigns": 0}
    assert family_count_including(manifest, 4, config_path=config) == 16


def test_vacation_subtracts_under_both_rules(tmp_path: Path) -> None:
    manifest = _write_manifest(tmp_path)
    body = """\
schema_version: 1
aggregation: {rule}
vacations:
  - edge_id: GEN-a
    n_configurations: 5
    n_campaigns: 1
    authority: "LOCK-052 D3"
  - edge_id: GEN-b
    n_configurations: 4
    n_campaigns: 1
    authority: "LOCK-052 D3"
"""
    cfg = _write_config(tmp_path, body.format(rule="cumulative_configurations"))
    # 12 on disk - 9 vacated + 4 current = 7
    assert family_count_including(manifest, 4, config_path=cfg) == 7
    cfg2 = _write_config(tmp_path, body.format(rule="cumulative_campaigns"))
    # 3 campaigns - 2 vacated + 1 current = 2
    assert family_count_including(manifest, 4, config_path=cfg2) == 2


def test_vacation_floors_at_zero_before_adding_current(tmp_path: Path) -> None:
    manifest = _write_manifest(tmp_path)
    cfg = _write_config(
        tmp_path,
        """\
schema_version: 1
aggregation: cumulative_configurations
vacations:
  - edge_id: GEN-a
    n_configurations: 99
    n_campaigns: 9
    authority: "LOCK-052 D3"
""",
    )
    # max(0, 12-99) + 4 = 4: the current campaign always charges itself.
    assert family_count_including(manifest, 4, config_path=cfg) == 4


def test_malformed_entries_contribute_nothing(tmp_path: Path) -> None:
    cfg = _write_config(
        tmp_path,
        """\
schema_version: 1
aggregation: cumulative_configurations
vacations:
  - edge_id: GEN-missing-authority
    n_configurations: 5
    n_campaigns: 1
  - edge_id: GEN-negative
    n_configurations: -3
    n_campaigns: 1
    authority: "LOCK-052 D3"
  - edge_id: GEN-non-int
    n_configurations: "5"
    n_campaigns: 1
    authority: "LOCK-052 D3"
  - edge_id: GEN-bool
    n_configurations: true
    n_campaigns: 1
    authority: "LOCK-052 D3"
  - not-a-mapping
  - edge_id: GEN-valid
    n_configurations: 2
    n_campaigns: 1
    authority: "LOCK-052 D3"
""",
    )
    assert load_vacations(cfg) == {"n_configurations": 2, "n_campaigns": 1}


def test_missing_or_malformed_config_contributes_nothing(tmp_path: Path) -> None:
    assert load_vacations(tmp_path / "absent.yaml") == {"n_configurations": 0, "n_campaigns": 0}
    bad = _write_config(tmp_path, ":: not yaml ::[")
    assert load_vacations(bad) == {"n_configurations": 0, "n_campaigns": 0}


def test_manifest_record_is_never_mutated_by_vacation(tmp_path: Path) -> None:
    manifest = _write_manifest(tmp_path)
    cfg = _write_config(
        tmp_path,
        """\
schema_version: 1
aggregation: cumulative_configurations
vacations:
  - edge_id: GEN-a
    n_configurations: 12
    n_campaigns: 3
    authority: "LOCK-052 D3"
""",
    )
    before = read_manifest(manifest)
    family_count_including(manifest, 4, config_path=cfg)
    assert read_manifest(manifest) == before
    # increment still appends on the RAW record: 12 + 2 = 14 configurations.
    import datetime as dt

    new_count = increment_manifest(
        manifest,
        grid_size=2,
        edge_id="GEN-c",
        correlation_id="CAMP-x",
        config_path=cfg,
        now=dt.datetime(2026, 7, 29, tzinfo=dt.UTC),
    )
    raw = read_manifest(manifest)
    assert raw["n_configurations"] == 14
    assert raw["n_campaigns"] == 4
    assert new_count == raw["n_configurations"]


def test_repo_config_vacates_the_july_batch() -> None:
    """The shipped config vacates exactly the 7 manifest campaigns (27 configs)."""
    repo_cfg = Path(__file__).resolve().parents[3] / "config" / "generated_multiplicity.yaml"
    totals = load_vacations(repo_cfg)
    assert totals == {"n_configurations": 27, "n_campaigns": 7}
