"""Rail-compliance guards for R5 payoff-transport (hermetic, static + one wire).

(a) R8 host-ban + no network-capable imports in the loop-reachable module;
(b) multiplicity — the driver increments the trial ledger exactly ONCE
    (transport alpha trial) and never for the baseline control;
(c) gates.py untouched — the module reads stage_b_gate only, no SHIP_* / no
    evaluate_gate;
(d) price_discovery_panel is an additive regression pin: its panel net_pnl
    equals run()'s discovery net_pnls for the same spec.
"""

from __future__ import annotations

import ast
import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.payoff_transport import PayoffTransportSpec
from optionsr.agents.research.types import Hypothesis

_REPO_ROOT = Path(__file__).resolve().parents[3]
_MODULE = _REPO_ROOT / "src" / "optionsr" / "agents" / "research" / "payoff_transport.py"
_DRIVER = _REPO_ROOT / "scripts" / "run_r5_payoff_transport.py"

_VENDOR_HOSTS = (
    "api.orats.io",
    "files.massive.com",
    "api.massive.com",
    "unusualwhales.com",
    "api.unusualwhales.com",
)
_NETWORK_MODULES = {
    "urllib",
    "urllib3",
    "requests",
    "httpx",
    "aiohttp",
    "http",
    "socket",
    "ftplib",
    "websockets",
    "boto3",
    "botocore",
}


# --------------------------------------------------------------------------- #
# (a) R8 host-ban + no network imports
# --------------------------------------------------------------------------- #
def test_module_references_no_vendor_host() -> None:
    text = _MODULE.read_text(encoding="utf-8")
    for host in _VENDOR_HOSTS:
        assert host not in text, f"payoff_transport.py references banned vendor host {host!r} (R8)"


def test_module_imports_no_network_capable_module() -> None:
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        roots: list[str] = []
        if isinstance(node, ast.Import):
            roots = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots = [node.module.split(".")[0]]
        bad = sorted(set(roots) & _NETWORK_MODULES)
        assert not bad, f"payoff_transport.py imports network-capable module(s) {bad} (R8)"


# --------------------------------------------------------------------------- #
# (b) multiplicity — one increment for the transport trial, none for the control
# --------------------------------------------------------------------------- #
def test_driver_increments_trial_ledger_exactly_once() -> None:
    text = _DRIVER.read_text(encoding="utf-8")
    assert text.count("--increment") == 1, "driver must increment the trial ledger EXACTLY once"
    # The baseline is a CONTROL: the source must say so and never increment for it.
    assert "control" in text.lower()


def test_core_module_never_touches_trial_ledger() -> None:
    text = _MODULE.read_text(encoding="utf-8")
    assert "log_trial" not in text
    assert "--increment" not in text


# --------------------------------------------------------------------------- #
# (c) gates.py read-only — stage_b_gate only, no SHIP_* / evaluate_gate
# --------------------------------------------------------------------------- #
def test_module_reads_gate_definitions_only() -> None:
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "gates" in node.module:
            imported |= {a.name for a in node.names}
    assert imported == {"stage_b_gate"}, f"module imports from gates: {sorted(imported)}"
    text = _MODULE.read_text(encoding="utf-8")
    assert "SHIP_" not in text, "module references a SHIP_* gate constant"
    assert "evaluate_gate" not in text, "module calls evaluate_gate (a verdict)"


# --------------------------------------------------------------------------- #
# (d) price_discovery_panel additive regression pin vs run()
# --------------------------------------------------------------------------- #
_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if ticker != "SPY" or dataset != "underlying_features":
        return pd.DataFrame(columns=["trade_date", "idio_vol_21d"])
    rows = [("2023-02-01", 0.9), ("2023-03-01", 0.8), ("2023-04-01", 0.85), ("2023-08-01", 0.7)]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "idio_vol_21d": [r[1] for r in rows]})


def _fake_ic_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    n = len(triggers)
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["entry_credit"] = [1.5] * n
    pnl["cost_dollars"] = [7.5] * n
    pnl["net_pnl"] = [40.0 if i % 2 == 0 else -20.0 for i in range(n)]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def test_price_discovery_panel_matches_run_discovery_net_pnls() -> None:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_ic_sim,
        binom_test=lambda _k, _n, _p: 0.04,
    )
    # An explicit universe is REQUIRED (LOCK-035 am-003 §4.1): there is no
    # default. "SPY" here is a synthetic fixture symbol served by _iv_loader,
    # not the production factor ticker.
    spec = PayoffTransportSpec(
        edge_id="R5-idio-vol-transport", trigger_threshold=0.5, universe=("SPY",)
    )
    hyp = Hypothesis(
        hypothesis_id="H-R5",
        sleeve_id="R5",
        edge_id=spec.edge_id,
        mechanism="idio vol predicts delta-hedged option returns",
        as_of=_NOW,
        params=spec.hypothesis_params(),
    )
    result = runner.run(hyp, regime_conditioning=False)
    panel, _skips = runner.price_discovery_panel(hyp)

    panel_net = sorted(float(x) for x in panel["net_pnl"].to_numpy())
    run_net = sorted(float(x) for x in result.net_pnls)
    assert panel_net == run_net  # additive seam: same priced discovery events
    assert len(run_net) == 3  # discovery (3), OOS row excluded from the panel
