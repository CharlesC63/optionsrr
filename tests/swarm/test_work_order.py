"""Hermetic tests for the WorkOrder schema (Phase A1.1)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from optionsr.agents.swarm.work_order import GUILDS, WorkOrder


def _wo(**kw: object) -> WorkOrder:
    base: dict[str, object] = dict(
        kind="spec_amend",
        payload={"sleeve": "EDGE-99-test"},
        guild="lead-platform",
        owner_lead="lead-platform",
        source_correlation_id="t",
    )
    base.update(kw)
    return WorkOrder(**base)  # type: ignore[arg-type]


def test_defaults_are_filled() -> None:
    wo = _wo()
    assert wo.id and len(wo.id) == 36  # uuid4
    assert wo.status == "queued"
    assert wo.created_at.endswith("Z") and "T" in wo.created_at
    assert wo.result is None and wo.failure_reason is None


def test_owner_must_match_guild() -> None:
    with pytest.raises(ValidationError, match="must match guild"):
        _wo(guild="lead-a", owner_lead="lead-b")


def test_six_guilds_are_the_swarm_identities() -> None:
    assert GUILDS == ("lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime")


def test_json_roundtrip_is_strict() -> None:
    wo = _wo(created_at="2026-06-09T05:00:00Z")
    again = WorkOrder.from_json(wo.to_json())
    assert again == wo


def test_unknown_field_rejected() -> None:
    raw = (
        '{"kind":"bug_report","guild":"lead-a","owner_lead":"lead-a",'
        '"source_correlation_id":"t","bogus":1}'
    )
    with pytest.raises(ValidationError):
        WorkOrder.from_json(raw)


def test_bad_kind_rejected() -> None:
    with pytest.raises(ValidationError):
        _wo(kind="not_a_kind")


def test_with_status_is_a_copy() -> None:
    wo = _wo()
    moved = wo.with_status("failed", failure_reason="requires_other_guild: infra/ -> lead-infra")
    assert wo.status == "queued"  # original untouched (frozen)
    assert moved.status == "failed"
    assert moved.failure_reason and "requires_other_guild" in moved.failure_reason
    assert moved.id == wo.id
