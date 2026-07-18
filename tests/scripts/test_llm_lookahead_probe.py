"""Hermetic smoke tests for the look-ahead probe CLI (scripts/research/llm_lookahead_probe.py).

Loaded by path (``scripts`` is not an installed package), mirroring
``tests/scripts/test_leakage_probes.py``. Two guarantees:

  1. FAIL-LOUD — an unsourced cutoff with no --cutoff exits non-zero.
  2. READ-ONLY — a successful run writes ONLY the report files it is told to and
     leaves the (synthetic) input artifact byte-unchanged.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
from types import ModuleType

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "research" / "llm_lookahead_probe.py"
_UTC = dt.UTC


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("llm_lookahead_probe_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _times(start: dt.date, n: int) -> list[str]:
    return [
        (
            dt.datetime(start.year, start.month, start.day, tzinfo=_UTC) + dt.timedelta(days=i)
        ).isoformat()
        for i in range(n)
    ]


def _artifact(tmp_path: Path) -> Path:
    n = 40
    pos = [0.9, 1.0, 1.1, 1.05, 0.95] * (n // 5)
    neg = [-x for x in pos]
    cell = {
        "threshold": 95.0,
        "per_trial": {
            "discovery": {"net_pnls": pos, "event_times": _times(dt.date(2019, 6, 3), n)},
            "oos": {"net_pnls": neg, "event_times": _times(dt.date(2023, 6, 5), n)},
        },
    }
    art = {
        "correlation_id": "CAMP-SYN",
        "edge_id": "GEN-syn",
        "grid": {
            "n_study": 3,
            "gate_threshold": 95.0,
            "selected_threshold": 95.0,
            "thresholds": [95.0],
            "cells": [cell],
        },
    }
    p = tmp_path / "CAMPAIGN-CAMP-SYN.json"
    p.write_text(json.dumps(art), encoding="utf-8")
    return p


def _cfg(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "cutoffs.yaml"
    p.write_text(body, encoding="utf-8")
    return p


def test_cli_fails_loud_without_cutoff(tmp_path: Path) -> None:
    mod = _load()
    art = _artifact(tmp_path)
    cfg = _cfg(tmp_path, "cutoffs:\n  m1:\n    knowledge_cutoff: null\n")
    rc = mod.main(["--artifact-path", str(art), "--model-id", "m1", "--config", str(cfg)])
    assert rc == 2


def test_cli_runs_read_only(tmp_path: Path) -> None:
    mod = _load()
    art = _artifact(tmp_path)
    before = hashlib.sha256(art.read_bytes()).hexdigest()
    out_json = tmp_path / "out" / "report.json"
    out_md = tmp_path / "out" / "report.md"
    rc = mod.main(
        [
            "--artifact-path",
            str(art),
            "--model-id",
            "m1",
            "--cutoff",
            "2021-01-01",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ]
    )
    assert rc == 0
    # Input artifact untouched.
    assert hashlib.sha256(art.read_bytes()).hexdigest() == before
    # Reports written where instructed, and the planted memorization edge flagged.
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["post_cutoff_probe"]["verdict"] == "MEMORIZATION_SUSPECTED"
    assert out_md.read_text(encoding="utf-8").strip()
