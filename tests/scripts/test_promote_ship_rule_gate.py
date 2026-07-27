"""``scripts/promote.py`` refuses a manifest whose metrics do not clear the ship rule.

Until this gate existed, NOTHING on the promotion path compared a metric to a
threshold. ``grep -n "gates\\|SHIP_" scripts/promote.py`` returned zero hits:
``promote.py`` checked only that the four metric KEYS were present and then cast
the values straight through to ``promote()`` unevaluated. A manifest carrying
``auc=0.41 / dsr=0.02 / net_sharpe=-1.2`` was accepted and written into
``models/registry.yaml``.

LOCK-002 makes a green ship rule a lifecycle CONDITION of entering
``current_paper``. These tests pin the first enforcement of it.

The thresholds are IMPORTED from ``optionsr.lib.afml.gates`` — LOCK-027 §7 bans
any module outside ``lib/afml/`` from hand-rolling an advancement verdict, so
this suite asserts the comparisons against the imported constants and never
against literals. That is deliberate: if a constant moves, these tests follow it
rather than silently pinning a stale number.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from optionsr.lib.afml.gates import (
    SHIP_AUC_MIN,
    SHIP_DSR_MIN,
    SHIP_PATH_IC_MIN,
    SHIP_SHARPE_MIN,
)

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "promote.py"

_NAN = float("nan")


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("promote_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit:  # pragma: no cover - argparse at import time
        pass
    return mod


def _gate(**overrides: float):
    """Run the gate on a passing baseline with the given overrides."""
    metrics: dict[str, object] = {
        "auc": SHIP_AUC_MIN + 0.03,
        "path_ic": SHIP_PATH_IC_MIN + 0.01,
        "dsr": SHIP_DSR_MIN + 0.02,
        "net_sharpe": SHIP_SHARPE_MIN + 0.4,
    }
    metrics.update(overrides)
    return _load()._assert_manifest_metrics_clear_ship_rule(metrics, key="ZZTEST")


def test_a_passing_manifest_is_accepted() -> None:
    _gate()  # must not raise


def test_the_manifest_that_is_accepted_today_is_refused() -> None:
    """The exact shape that reaches models/registry.yaml unchallenged today."""
    with pytest.raises(SystemExit) as exc:
        _gate(auc=0.41, path_ic=0.01, dsr=0.02, net_sharpe=-1.2)
    assert exc.value.code == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("auc", SHIP_AUC_MIN - 0.01),
        ("path_ic", SHIP_PATH_IC_MIN - 0.01),
        ("dsr", SHIP_DSR_MIN - 0.01),
        ("net_sharpe", SHIP_SHARPE_MIN - 0.01),
    ],
)
def test_each_leg_fails_independently(field: str, value: float) -> None:
    """One bad metric is enough — the legs are ANDed, as in stage_b_gate."""
    with pytest.raises(SystemExit):
        _gate(**{field: value})


def test_strict_greater_than_legs_reject_the_boundary() -> None:
    """gates.py:524-525 use STRICT ``>`` for net_sharpe and dsr.

    A manifest sitting exactly ON the threshold must be refused, or this gate
    would be looser than the deterministic gate it mirrors.
    """
    with pytest.raises(SystemExit):
        _gate(net_sharpe=SHIP_SHARPE_MIN)
    with pytest.raises(SystemExit):
        _gate(dsr=SHIP_DSR_MIN)


def test_inclusive_legs_accept_the_boundary() -> None:
    """gates.py:526-527 use ``>=`` for auc and path_ic — the boundary passes."""
    _gate(auc=SHIP_AUC_MIN)
    _gate(path_ic=SHIP_PATH_IC_MIN)


@pytest.mark.parametrize("field", ["auc", "path_ic", "dsr", "net_sharpe"])
def test_a_non_finite_metric_is_always_a_failure(field: str) -> None:
    """A NaN in ANY of the four is refused — the na_edge waiver is NOT inferable.

    Regression on a defect in this gate's first cut. ``gates.py`` derives its
    waiver from the EDGE ARRAY (``na_edge = _constant_edge(edge)`` at :449) —
    whether the trigger actually emits a constant value. A manifest carries no
    edge array, so the first version inferred the waiver from the submitted
    METRIC being NaN. That let any promotion write ``auc: .nan`` / ``path_ic:
    .nan`` and clear two of the four legs for ANY edge, with the exemption
    controlled by the very file being validated.

    A gate whose waiver is set by its own input is not a gate. If a genuine
    constant-edge promotion ever needs the LOCK-027 N/A-by-design treatment here,
    it must arrive as an explicit justified field in
    ``PromotionManifest.REQUIRED_FIELDS`` — an operator/LOCK decision.
    """
    with pytest.raises(SystemExit):
        _gate(**{field: _NAN})


def test_the_nan_waiver_cannot_be_self_declared() -> None:
    """The specific bypass shape: all-NaN on the two inclusive legs."""
    with pytest.raises(SystemExit):
        _gate(auc=_NAN, path_ic=_NAN)


def test_unparseable_metric_is_a_failure_not_a_crash() -> None:
    """A string where a float belongs must abort cleanly, not raise ValueError."""
    with pytest.raises(SystemExit):
        _gate(dsr="not-a-number")  # type: ignore[arg-type]


def test_gate_is_wired_into_the_merged_manifest_path() -> None:
    """The gate must be CALLED, not merely defined.

    A defined-but-unwired gate is the defect this whole change exists to remove,
    so pin the call site alongside the behaviour.
    """
    src = _SCRIPT.read_text(encoding="utf-8")
    assert "_assert_manifest_metrics_clear_ship_rule(metrics, key=key)" in src, (
        "the ship-rule gate is defined but no longer invoked on the "
        "merged-manifest promotion path"
    )


def test_thresholds_are_imported_not_redeclared() -> None:
    """LOCK-027 §7: the constants live ONLY in lib/afml/gates.py."""
    src = _SCRIPT.read_text(encoding="utf-8")
    assert "from optionsr.lib.afml.gates import" in src
    for literal in ("0.55", "0.04", "0.95"):
        assert f"= {literal}" not in src, (
            f"ship-rule threshold {literal} appears to be re-declared in promote.py; "
            "it must be imported from lib/afml/gates.py (LOCK-027 §7)"
        )
