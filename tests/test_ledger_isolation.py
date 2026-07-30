"""Meta-tests for the suite-wide durable-ledger isolation (tests/conftest.py).

These assert the autouse ``_isolate_durable_ledgers`` fixture actually
redirects both env seams and that the production writers honour them — the
regression the fixture exists to prevent appended 18 fabricated rows to the
real spend ledger on 2026-07-30 (census:
``optionsr_logs/memos/LEDGER_POLLUTION_CENSUS_2026-07-30.md``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from optionsr.agents.research.spend_ledger import (
    DEFAULT_SPEND_LEDGER_PATH,
    LlmSpendLedger,
    resolve_spend_ledger_path,
)
from optionsr.lib import activity_log


def _stamp(path: Path) -> tuple[int, float] | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return (stat.st_size, stat.st_mtime)


def test_ledger_env_seams_point_under_pytest_tmp(tmp_path: Path) -> None:
    # tmp_path is function-scoped and cached per test, so this is the same
    # instance the autouse conftest fixture wrote the env vars from.
    assert os.environ["RESEARCH_LLM_SPEND_LEDGER"] == str(tmp_path / "llm_spend_ledger.jsonl")
    assert os.environ["OPTIONSRR_ACTIVITY_ROOT"] == str(tmp_path / "activity")
    assert resolve_spend_ledger_path() == tmp_path / "llm_spend_ledger.jsonl"
    assert resolve_spend_ledger_path() != DEFAULT_SPEND_LEDGER_PATH


def test_spend_append_lands_in_sentinel_not_real_ledger(tmp_path: Path) -> None:
    real_before = _stamp(DEFAULT_SPEND_LEDGER_PATH)

    # The production writer pattern (auth.py / quant_runner.py): resolve the
    # path through the env seam at call time, then append.
    LlmSpendLedger(resolve_spend_ledger_path()).append_turn(
        role="generator",
        model="claude-test-model",
        correlation_id="TEST-LEDGER-ISOLATION",
        usage_input=1,
        usage_output=1,
        usage_cached_input=0,
        cost_usd_estimate=0.0,
        pricing_known=True,
        prompt_sha256="0" * 64,
    )

    sentinel = tmp_path / "llm_spend_ledger.jsonl"
    assert sentinel.exists()
    rows = [json.loads(line) for line in sentinel.read_text().splitlines() if line.strip()]
    assert len(rows) == 1
    assert rows[0]["correlation_id"] == "TEST-LEDGER-ISOLATION"

    assert _stamp(DEFAULT_SPEND_LEDGER_PATH) == real_before


def test_log_activity_lands_in_sentinel_not_real_root(tmp_path: Path) -> None:
    real_domain_dir = activity_log.ACTIVITY_ROOT / "research"
    real_before = {p: _stamp(p) for p in real_domain_dir.glob("*.jsonl")}

    activity_log.log_activity(
        "test.ledger_isolation_probe",
        domain="research",
        env="test",
        actor="pytest",
        correlation_id="TEST-LEDGER-ISOLATION",
    )

    sentinel_files = list((tmp_path / "activity").rglob("*.jsonl"))
    assert len(sentinel_files) == 1
    (record,) = (
        json.loads(line) for line in sentinel_files[0].read_text().splitlines() if line.strip()
    )
    assert record["event"] == "test.ledger_isolation_probe"
    assert record["correlation_id"] == "TEST-LEDGER-ISOLATION"

    assert {p: _stamp(p) for p in real_domain_dir.glob("*.jsonl")} == real_before
