"""Shared fixtures for the research-agent suite.

Every ``EdgeCampaignRunner`` constructed without an explicit ``artifact_dir``
falls back to ``campaign_runner._DEFAULT_ARTIFACT_DIR`` — the REAL
``optionsr_logs/research/artifacts/`` census. 32 of the 35 constructions in
this suite omit the argument, so any test that reaches ``_write_artifact``
deposited a ``CAMPAIGN-*.json`` fixture into the live directory (35 residue
files had accumulated by 2026-07-29, and a prior session's campaign census
was corrupted by them). The autouse fixture below repoints the default at a
per-test tmp path so the real census is only ever written by production
runners; tests that assert on artifact emission keep passing their own
``artifact_dir`` explicitly.
"""

from __future__ import annotations

import pytest

from optionsr.agents.research import campaign_runner as _campaign_runner


@pytest.fixture(autouse=True)
def _isolate_campaign_artifact_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(_campaign_runner, "_DEFAULT_ARTIFACT_DIR", tmp_path / "artifacts")
