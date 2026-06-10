"""Hermetic tests for the system-score registry (PR-SYS-CORE-042).

The registry is the ``system:`` dataset seam: an explicit literal dict mapping
system ids to score-frame functions, plus a ``load_iv``-shaped adapter the
campaign runner's default system loader calls. No score functions are
registered in this PR — the routing/fail-safe contract is what is pinned here.
"""

from __future__ import annotations

import datetime as dt
import re

import pandas as pd
import pytest

from optionsr.sleeves import registry
from optionsr.sleeves.registry import (
    SYSTEM_DATASET_PREFIX,
    SYSTEM_SCORES,
    load_system_scores,
    system_id_for,
)

_SYSTEM_ID_RE = re.compile(r"^[a-z0-9_]+$")


def test_system_id_for_parses_prefixed_datasets() -> None:
    assert system_id_for("system:squeeze_ultra") == "squeeze_ultra"
    assert system_id_for("system:toy_sys") == "toy_sys"


def test_system_id_for_none_on_lake_datasets() -> None:
    for dataset in ("monies_forecast", "cores", "summaries", "uw_gex", ""):
        assert system_id_for(dataset) is None


def test_system_id_for_none_on_blank_id() -> None:
    assert system_id_for("system:") is None
    assert system_id_for("system:   ") is None


def test_load_unknown_system_id_raises_keyerror_not_silent() -> None:
    with pytest.raises(KeyError, match="not registered in SYSTEM_SCORES"):
        load_system_scores(
            "SPY", "system:no_such_system", start=dt.date(2023, 1, 1), end=dt.date(2023, 2, 1)
        )


def test_load_non_system_dataset_raises_keyerror() -> None:
    with pytest.raises(KeyError, match="not a system dataset"):
        load_system_scores(
            "SPY", "monies_forecast", start=dt.date(2023, 1, 1), end=dt.date(2023, 2, 1)
        )


def test_registered_system_routes_with_load_iv_calling_convention(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dt.date, dt.date]] = []

    def _toy_score(ticker: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        calls.append((ticker, start, end))
        return pd.DataFrame({"trade_date": ["2023-02-01"], "system_score": [0.9]})

    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", _toy_score)
    out = load_system_scores(
        "SPY", "system:toy_sys", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1)
    )
    assert calls == [("SPY", dt.date(2023, 1, 1), dt.date(2023, 3, 1))]
    assert list(out.columns) == ["trade_date", "system_score"]


def test_roster_discipline_shape() -> None:
    # Registration is an explicit literal dict (LOCK-034 D1): snake_case system
    # ids mapping to callables. System PRs extend it; nothing auto-discovers.
    assert isinstance(SYSTEM_SCORES, dict)
    for system_id, score_fn in SYSTEM_SCORES.items():
        assert _SYSTEM_ID_RE.match(system_id), system_id
        assert callable(score_fn), system_id


def test_prefix_constant_is_the_module_contract() -> None:
    # campaign_runner + edge_backlog import this constant; pin its value so a
    # rename cannot silently desync the dataset convention.
    assert SYSTEM_DATASET_PREFIX == "system:"
    assert registry.SYSTEM_DATASET_PREFIX is SYSTEM_DATASET_PREFIX
