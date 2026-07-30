"""Suite-wide isolation of the durable production ledgers (Phase-0 hygiene).

Three production surfaces are append-only, gitignored (pollution is invisible
in ``git status``), and S3-mirrored (``lib/persist.py`` ships them off-machine):

* the LLM spend ledger ``optionsr_logs/research/llm_spend_ledger.jsonl``
  (safety ledger behind the P3.3 monthly budget rail),
* the activity log ``optionsr_logs/activity/<domain>/<date>.jsonl``,
* the campaign artifact census ``optionsr_logs/research/artifacts/``.

On 2026-07-30 an unisolated ``pytest`` run of
``tests/agents/research/test_generated_hypothesis.py`` appended 18 fabricated
spend rows to the PRODUCTION spend ledger; 756 phantom rows ($1.3230) had
accumulated the same way since 2026-07-13, inflating the spend the monthly
rail reports (census: ``optionsr_logs/memos/LEDGER_POLLUTION_CENSUS_2026-07-30.md``).
The fixtures below route every write to per-test tmp paths so a bare
``pytest`` is hermetic; per-file fixtures that set their own paths override
harmlessly.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from optionsr.agents.research import campaign_runner as _campaign_runner
from optionsr.agents.research.spend_ledger import DEFAULT_SPEND_LEDGER_PATH


@pytest.fixture(autouse=True)
def _isolate_durable_ledgers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point both durable-ledger env seams at per-test tmp paths.

    Both seams are resolved at call time (``resolve_spend_ledger_path`` /
    ``_resolve_activity_root``), so ``monkeypatch.setenv`` needs no module
    reload — and, unlike a ``setattr``, the env vars survive into spawned
    subprocesses that build their env from ``dict(os.environ)``.
    """
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", str(tmp_path / "llm_spend_ledger.jsonl"))
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))


@pytest.fixture(autouse=True)
def _isolate_campaign_artifact_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Repoint the campaign artifact census default at a per-test tmp path.

    Every ``EdgeCampaignRunner`` constructed without an explicit
    ``artifact_dir`` falls back to ``campaign_runner._DEFAULT_ARTIFACT_DIR``
    — the REAL ``optionsr_logs/research/artifacts/`` census. Most
    constructions in the suite omit the argument, so any test that reaches
    ``_write_artifact`` deposited a ``CAMPAIGN-*.json`` fixture into the live
    directory (35 residue files had accumulated by 2026-07-29, and a prior
    session's campaign census was corrupted by them). Relocated here from
    ``tests/agents/research/conftest.py`` on 2026-07-30 so that directories
    with no conftest of their own (e.g. ``tests/sleeves``) are covered too.
    Tests that assert on artifact emission keep passing their own
    ``artifact_dir`` explicitly.
    """
    monkeypatch.setattr(_campaign_runner, "_DEFAULT_ARTIFACT_DIR", tmp_path / "artifacts")


def _spend_ledger_stamp() -> tuple[int, float] | None:
    try:
        stat = DEFAULT_SPEND_LEDGER_PATH.stat()
    except FileNotFoundError:
        return None
    return (stat.st_size, stat.st_mtime)


@pytest.fixture(autouse=True, scope="session")
def _real_spend_ledger_regression_guard() -> Iterator[None]:
    """Fail the session if the REAL spend ledger changed while tests ran.

    The env-seam fixture above cannot cover two bypass classes:

    * a bare ``LlmSpendLedger()`` — the constructor default
      (``spend_ledger.py`` :101) is ``DEFAULT_SPEND_LEDGER_PATH`` and never
      consults ``RESEARCH_LLM_SPEND_LEDGER`` (no such call site exists today;
      this guard keeps it that way),
    * a subprocess spawned with a scrubbed env (one that does not inherit
      ``os.environ``).

    Caveat: a concurrent NON-test writer — the research loop, currently
    HARD-PAUSED — appending to the ledger mid-session would trip this guard
    even though no test misbehaved. If the loop is ever live while tests run,
    a failure here needs manual triage before blaming the suite.
    """
    before = _spend_ledger_stamp()
    yield
    after = _spend_ledger_stamp()
    assert after == before, (
        "REAL LLM spend ledger changed during the test session "
        f"({DEFAULT_SPEND_LEDGER_PATH}: {before} -> {after}). Some test wrote "
        "to the production safety ledger, bypassing the RESEARCH_LLM_SPEND_LEDGER "
        "env seam — look for a bare LlmSpendLedger() using the constructor "
        "default (spend_ledger.py:101) or a subprocess spawned with a scrubbed "
        "env. The ledger is append-only: report the rows to the operator, do "
        "not delete them."
    )
