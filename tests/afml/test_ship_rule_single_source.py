"""R3 single-source guard for the four-metric ship-rule thresholds.

The canonical thresholds live ONCE, in ``optionsr.lib.afml.gates`` (LOCK-027 §7,
CLAUDE.md hard rules). Python consumers import them; the two artifacts that
*cannot* import — ``config/ship_rule.yaml`` (parsed by the promotion gate) and
``.claude/hooks/ship-rule-check.sh`` (an awk shell hook) — are pinned to the
canonical values by the drift tests here, so CI fails the moment either copy
diverges.

It also pins the DSR **boundary**: the rule is strict-greater (DSR > 0.95), so a
DSR of exactly 0.95 must FAIL at every evaluation site — gates.stage_b_gate,
gates.delta1_oos_verdict, and promotion.gate — matching the awk hook's ``<= 0.95``
fail-condition. (The one historical drift was ``ship_metrics``' ``< 0.95``, which
let an exact-0.95 DSR pass; that site's boundary test lives beside its heavy
fixtures in ``tests/pipeline/test_ship_metrics_gate.py``.)
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.lib.afml import gates as g
from optionsr.lib.afml.gates import (
    SHIP_AUC_MIN,
    SHIP_DSR_MIN,
    SHIP_PATH_IC_MIN,
    SHIP_SHARPE_MIN,
)
from optionsr.promotion import gate as promotion_gate
from optionsr.promotion.gate import (
    PromotionInputs,
    check_promotion_eligibility,
    load_ship_rule,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_HOOK = _REPO_ROOT / ".claude" / "hooks" / "ship-rule-check.sh"
_YAML = _REPO_ROOT / "config" / "ship_rule.yaml"


def _times(n: int, years: float = 2.0) -> pd.Series:
    return pd.Series(pd.date_range("2024-06-03", periods=n, freq=f"{years * 365.25 / n}D"))


# --- config/ship_rule.yaml drift (parsed via the production loader) ----------


def test_yaml_thresholds_match_gates() -> None:
    """config/ship_rule.yaml carries the SAME four thresholds as gates.py."""
    assert _YAML.is_file()
    sr = load_ship_rule()  # default path == config/ship_rule.yaml
    assert sr.auc_min == SHIP_AUC_MIN
    assert sr.path_ic_min == SHIP_PATH_IC_MIN
    assert sr.dsr_min == SHIP_DSR_MIN
    assert sr.post_cost_sharpe_min == SHIP_SHARPE_MIN


# --- .claude/hooks/ship-rule-check.sh drift ----------------------------------

# Each awk fail-condition is `if (v+0 <op> <value>)`; the metric is named by the
# `v="$VAR"` binding on the same line. `>=` rules fail on `<`; strict-`>` rules
# (DSR, Sharpe) fail on `<=`.
_EXPECTED_HOOK = {
    "AUC": (SHIP_AUC_MIN, "<"),
    "IC": (SHIP_PATH_IC_MIN, "<"),
    "DSR": (SHIP_DSR_MIN, "<="),
    "SHARPE": (SHIP_SHARPE_MIN, "<="),
}
_HOOK_LINE = re.compile(r'v="\$(?P<var>\w+)".*?if \(v\+0 (?P<op>(?:<=|>=|<|>)) (?P<val>[0-9.]+)\)')


def test_hook_thresholds_match_gates() -> None:
    """The shell hook's four awk hurdles carry the canonical values AND the
    correct boundary operator (strict-greater for DSR + Sharpe)."""
    assert _HOOK.is_file()
    found: dict[str, tuple[float, str]] = {}
    for m in _HOOK_LINE.finditer(_HOOK.read_text()):
        found[m.group("var")] = (float(m.group("val")), m.group("op"))
    assert set(found) == set(_EXPECTED_HOOK), f"hook metrics drifted: {sorted(found)}"
    for var, (exp_val, exp_op) in _EXPECTED_HOOK.items():
        val, op = found[var]
        assert val == exp_val, f"{var}: hook literal {val} != gates {exp_val}"
        assert op == exp_op, f"{var}: hook operator {op!r} != expected {exp_op!r}"


# --- DSR boundary: strict-greater everywhere (dsr == 0.95 FAILS) -------------


def test_dsr_boundary_strict_in_stage_b_gate(monkeypatch) -> None:
    """gates.stage_b_gate: an exact-0.95 DSR fails the advancement gate. Reuses
    the constant-edge ADVANCE fixture (test_gates.py) — only DSR is pinned to
    the boundary, so the verdict flips ADVANCE -> FAIL."""
    monkeypatch.setattr(g, "deflated_sharpe", lambda *a, **k: SHIP_DSR_MIN)
    net = np.random.default_rng(2).normal(0.02, 0.01, 200)
    r = g.stage_b_gate(
        net_pnls=net, edges=np.full(200, 1.0), event_times=_times(200, 4.0), n_study=2
    )
    assert r.dsr == SHIP_DSR_MIN
    assert not r.underpowered  # isolates the DSR leg (not a power failure)
    assert r.verdict == "FAIL" and not r.advanced


def test_dsr_boundary_strict_in_delta1_verdict(monkeypatch) -> None:
    """gates.delta1_oos_verdict: an exact-0.95 DSR fails the crit_delta1 leg, so
    an otherwise-SURVIVE cell flips to FAIL."""
    monkeypatch.setattr(g, "deflated_sharpe", lambda *a, **k: SHIP_DSR_MIN)
    net = np.random.default_rng(5).normal(0.004, 0.001, 200)
    v = g.delta1_oos_verdict(
        net_stopfill=net, binom_p=0.001, event_times=_times(200, 4.0), n_trials=2
    )
    assert v.dsr == SHIP_DSR_MIN
    assert not v.underpowered and not v.crit_delta1
    assert v.verdict == "FAIL"


def test_dsr_boundary_strict_in_promotion_gate(monkeypatch) -> None:
    """promotion.gate: an exact-0.95 DSR appends the strict-greater DSR failure
    and blocks eligibility, even with every other hurdle cleared."""
    monkeypatch.setattr(promotion_gate, "deflated_sharpe", lambda *a, **k: SHIP_DSR_MIN)
    inputs = PromotionInputs(
        auc=0.65,
        path_ic=0.08,
        returns=pd.Series(np.random.default_rng(0).normal(0.01, 1.0, 400)),
        post_cost_sharpe=1.5,
        trial_count=5,
        confluence_grade="triple-stack",
        history_days=504,
    )
    result = check_promotion_eligibility(inputs, "current_paper", load_ship_rule())
    assert result.metrics["dsr"] == SHIP_DSR_MIN
    assert not result.eligible
    assert any("DSR" in f for f in result.failures)
