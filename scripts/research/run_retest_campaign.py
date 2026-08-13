#!/usr/bin/env python3
"""Operator-run dispatcher for a RE-ARMED retest-queue campaign (LOCK-052 D3.4).

The retest queue is a SKIP set only — no in-loop path dispatches a re-armed
retest (RETEST_DISPATCH_PACKET_2026-08-06.md §1, four-probe complete). This
driver is the sanctioned $0 route: it rebuilds the Hypothesis VERBATIM from
the committed prereg record and feeds it through ``loop.run_cycle`` via the
``PrebuiltHypothesisAgent`` seam the army itself uses, keeping EVERY
governance invariant (prereg-first git order, deterministic gate, trial
accounting, manifest row, edge report). No LLM sets any value: every number
below is the operator-reproduced 2026-07-17 preregistered record
(git f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md).

Run (operator, main checkout, repo root; ANTHROPIC_API_KEY unset -> $0: the
Board fires only on ADVANCE and degrades to board_blocked/NEEDS-REVIEW; the
literature call degrades to an honest weak-prior note)::

    RESEARCH_DISCOVERY_START=2016-07-05 RESEARCH_DISCOVERY_END=2025-02-14 \\
    RESEARCH_OOS_START=2025-04-21 RESEARCH_OOS_END=2026-04-20 \\
    PYTHONPATH=src .venv/bin/python scripts/research/run_retest_campaign.py

The window overrides are MANDATORY: they are the recorded retest windows
(data/cemetery_lifts.yaml retest_condition / retest_queue.md entry), validated
to pass the R10 inequalities under the registry's coverage_end 2026-06-24.

Disclosure: one ``log_activity`` call at run START (event
``research.retest_campaign_run``) so even a crashed run is disclosed.
Worktree guard per the run_economics_screen.py precedent: refuses to run
outside the main checkout (activity-root trap).
"""

from __future__ import annotations

# ruff: noqa: RUF001, I001 — the mechanism string is the VERBATIM 2026-07-17
# prereg record (en-dashes and all; byte fidelity beats lint), and the import
# block is ordered by the sys.path bootstrap the run_loop_cycle import needs.

import os
import sys
from datetime import UTC, datetime
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

if ".claude" in _REPO.parts or "worktrees" in _REPO.parts:
    sys.stderr.write(
        "run_retest_campaign: refusing to run from a worktree — the activity\n"
        "ledger and statistical record must land in the main checkout.\n"
    )
    sys.exit(2)

_REQUIRED_ENV = {
    "RESEARCH_DISCOVERY_START": "2016-07-05",
    "RESEARCH_DISCOVERY_END": "2025-02-14",
    "RESEARCH_OOS_START": "2025-04-21",
    "RESEARCH_OOS_END": "2026-04-20",
}


def main() -> int:
    for key, expected in _REQUIRED_ENV.items():
        got = os.environ.get(key)
        if got != expected:
            sys.stderr.write(
                f"run_retest_campaign: {key}={got!r} != recorded retest window "
                f"{expected!r} — set the four RESEARCH_* overrides exactly "
                "(they are the preregistered record, not tunables).\n"
            )
            return 2
    if os.environ.get("ANTHROPIC_API_KEY"):
        sys.stderr.write(
            "run_retest_campaign: ANTHROPIC_API_KEY is set — unset it; the $0 "
            "contract requires zero vendor-call capability.\n"
        )
        return 2

    sys.path.insert(0, str(_REPO / "scripts" / "research"))
    from run_loop_cycle import build_loop_config

    from optionsr.agents.research.loop import run_cycle
    from optionsr.agents.research.quant_runner import (
        PrebuiltHypothesisAgent,
    )
    from optionsr.agents.research.types import Hypothesis
    from optionsr.lib.activity_log import log_activity

    # VERBATIM from the committed prereg (git f7de4f0:optionsr_logs/research/
    # prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md) — reproduced, not chosen.
    mechanism = (
        "(1) Economic mechanism: When a liquid name's 30d ATM IV sits in the "
        "upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the "
        "front of the vol surface is priced off acute, near-dated hedging "
        "demand during drawdowns/stress — the variance risk premium at short "
        "tenors is widest precisely in these states because protection buyers "
        "demand immediacy. Realized volatility over the following 2–4 sessions "
        "systematically undershoots what the stressed front IV implies, and "
        "spot tends to stabilize or rebound as forced hedging flow abates. "
        "Selling defined-risk OTM put spreads at 3–7 DTE monetizes both the "
        "elevated conditional credit and the stabilization. (2) Who loses and "
        "why they transact anyway: mandate-constrained institutional hedgers "
        "— VaR-limit desks, drawdown-covenant funds, structured-product delta "
        "hedgers — who MUST buy near-dated puts into stress regardless of "
        "price; they knowingly overpay for immediacy because breaching risk "
        "limits is costlier to them than the insurance premium. (3) "
        "Persistence: this hedging demand is inelastic and recurrent; the "
        "counter-position requires selling downside into visible stress, "
        "which carries genuine left-tail risk and margin-spiral exposure, so "
        "arbitrage capital supplying it is structurally limited — the edge is "
        "compensation for insurance provision at stress points, not a pricing "
        "error competition removes. (4) Falsifiable prediction: conditional "
        "on EOD iv_pctile_1y ≥ threshold, 3–7 DTE put credit verticals (short "
        "~25Δ / long ~10Δ) held to expiry show positive post-cost expectancy "
        "clearing LOCK-027 gates (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, "
        "post-cost Sharpe > 1.0 plus disjoint-OOS delta-1 leg); the mechanism "
        "is falsified if conditional realized downside over the hold matches "
        "or exceeds the credit-implied breakeven rate — i.e., if high "
        "front-IV percentile does NOT predict implied-over-realized richness "
        "at short tenor. Known biases documented ex ante, not discovered post "
        "hoc: (a) high-IV-percentile states coinciding with scheduled "
        "earnings are a contamination channel — earnings-aware features are "
        "banned (LOCK-045 OD-A) so no earnings filter is applied; universe "
        "includes three index ETFs (SPY/QQQ/IWM) with no earnings channel, "
        "and earnings contamination can only hurt, not flatter, the "
        "hypothesis; (b) short American-style equity puts carry unmodeled "
        "early-assignment risk (engine settles at expiry) — bias documented "
        "per SHARED charter; (c) frozen-universe liquidity-momentum bias per "
        "P1.4 standing flag. Cost realism: entries at per-leg bid/ask MIDs "
        "with CostModel fees + half-spread charged per leg (B4 convention, "
        "SESSION-27 add.18; pre-B4 text said crossed spread) and the "
        "per-strike liquidity gate at both legs; the conditional credit at "
        "upper-tail front IV is the explicit margin intended to clear costs "
        "at a 2–4 day/expiry hold; no regime restriction beyond the trigger "
        "itself."
    )
    params = {
        "edge_id": "GEN-ivstress-pcs-01",
        "family": "vol_pricing",
        "readiness": "runnable",
        "dataset": "iv_surface",
        "trigger_column": "iv_pctile_1y",
        "trigger_op": ">=",
        "trigger_threshold": None,
        "trigger": "iv_surface.iv_pctile_1y >= grid[70.0, 80.0, 90.0, 95.0]",
        "structure": "put_credit_vertical",
        "confirmation": "(generated edge — no confirmation declared)",
        "stops": (
            "Hold to expiry (3-7 DTE nearest expiry ≥ intended 2-4 day hold); "
            "no intraperiod stop — engine settles at expiry against RAW "
            "underlying close; max loss structurally bounded by vertical "
            "width minus credit; early-assignment bias on short American "
            "puts documented in mechanism."
        ),
        "sample_target": 800,
        "universe": [
            "SPY",
            "QQQ",
            "IWM",
            "AAPL",
            "MSFT",
            "NVDA",
            "AMD",
            "AMZN",
            "META",
            "GOOGL",
            "TSLA",
            "JPM",
            "XOM",
            "BAC",
            "GS",
            "CAT",
            "BA",
            "NFLX",
            "AVGO",
            "CRM",
        ],
        "trigger_threshold_grid": [70.0, 80.0, 90.0, 95.0],
        "generated": True,
        "title": (
            "Front-IV stress percentile → short-dated put credit verticals "
            "(stress-premium supply, 2-4 day resolution)"
        ),
        "long_delta": 0.1,
        "short_delta": 0.25,
        "target_dte": 5,
        "target_dte_low": 3,
        "target_dte_high": 7,
        "book": "H1",
        "cemetery_ack": [],
    }
    hyp = Hypothesis(
        hypothesis_id="H-d2342ed2-RETEST",
        sleeve_id="GEN-ivstress-pcs-01",
        edge_id="GEN-ivstress-pcs-01",
        mechanism=mechanism,
        as_of=datetime.now(UTC),
        params=params,
    )

    log_activity(
        "research.retest_campaign_run",
        domain="research",
        env="research",
        actor="retest_dispatch_operator",
        correlation_id=hyp.hypothesis_id,
        detail=(
            "operator-run GEN-ivstress-pcs-01 retest dispatch (LOCK-052 D2.1 "
            "lift; windows env-overridden to the recorded retest record; "
            "ANTHROPIC_API_KEY unset; CREDIT_HALT standing by operator ruling "
            "2026-08-06)"
        ),
    )
    outcome = run_cycle(
        build_loop_config(enabled=True, hypothesis_agent=PrebuiltHypothesisAgent(hyp))
    )
    print(f"retest outcome: stage={outcome.stage} cid={outcome.correlation_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
