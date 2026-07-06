"""LOCK-045 am-003 — canonical bucket module contract."""

from __future__ import annotations

import importlib
import sys


def test_default_bucket_name() -> None:
    from optionsr.lib import buckets

    assert buckets.OPTIONSRR_RESEARCH_BUCKET == "optionsrr-703-research-569016464204"


def test_env_override(monkeypatch) -> None:
    monkeypatch.setenv("OPTIONSRR_RESEARCH_BUCKET", "scratch-bucket-for-dev")
    sys.modules.pop("optionsr.lib.buckets", None)
    mod = importlib.import_module("optionsr.lib.buckets")
    try:
        assert mod.OPTIONSRR_RESEARCH_BUCKET == "scratch-bucket-for-dev"
    finally:
        sys.modules.pop("optionsr.lib.buckets", None)
