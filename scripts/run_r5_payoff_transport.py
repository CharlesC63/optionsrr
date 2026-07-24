#!/usr/bin/env python
"""R5 — payoff-transport validation campaign driver (OPERATOR-RUN, report-only).

NOT wired into the autonomous loop and carrying NO arming authority: it never
writes models/registry.yaml, the launchd plist, ENABLED, or KILL, never promotes
or buries, and never flips any cap state. It runs the pre-registered R5 family
against the LOCAL bucket / ORATS lake (idio_vol_21d is bars-derived; there is no
vendor endpoint reachable from here) and emits a Board-visible transport report.

Prereg discipline (git order):
  1. resolve R10-embargo-valid discovery/OOS from coverage (windows.resolve_windows);
  2. abort if the idio_vol edge is under a cemetery moratorium;
  3. write + commit the PREREG-*.md FIRST (before the campaign runs);
  4. increment the standalone trial ledger EXACTLY ONCE for the single transport
     alpha trial (the delta-hedged baseline is a CONTROL -> no increment);
  5. build the transport Hypothesis, construct EdgeCampaignRunner, run the
     canonical runner.run() campaign FIRST (it is the only path that applies the
     DF-1 honest data-gate) and ABORT on a blocked status;
  6. only then compute run_payoff_transport;
  7. write the transport report; print the NON-BINDING survival descriptor.

A universe is REQUIRED (--universe / --universe-policy): there is no default,
because the old ("SPY",) default is the FACTOR ticker whose idio_vol_21d is
identically 0.0 and could never trigger. See LOCK-035 amendment 003.

Everything is report-only: nothing here reads the survival descriptor into a
gate, Board promotion, cemetery, or registry path (config binding:false default).
"""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner  # noqa: E402
from optionsr.agents.research.cemetery import dead_signal_ids  # noqa: E402
from optionsr.agents.research.payoff_transport import (  # noqa: E402
    PayoffTransportSpec,
    load_payoff_transport_config,
    render_transport_markdown,
    run_payoff_transport,
    survival_descriptor,
)
from optionsr.agents.research.types import Hypothesis  # noqa: E402
from optionsr.agents.research.windows import resolve_windows  # noqa: E402
from optionsr.ingest.massive_bars.underlying_features import FACTOR_TICKER  # noqa: E402

_EDGE_ID = "R5-idio-vol-transport"
_MECHANISM = (
    "Idiosyncratic volatility (idio_vol_21d, Cao & Han 2013) predicts delta-hedged "
    "option returns; R5 reproduces the delta-hedged sign as a control and asks "
    "whether the edge SURVIVES transport to a defined-risk structure at real fills."
)


def _repo_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT, text=True
        ).strip()
    except Exception:  # pragma: no cover - io
        return "unknown"


def _write_prereg(cid: str, hypothesis: Hypothesis, prereg_dir: Path) -> Path:
    prereg_dir.mkdir(parents=True, exist_ok=True)
    path = prereg_dir / f"PREREG-{cid}.md"
    body = (
        f"# PREREG {cid} (R5 payoff transport)\n\n"
        f"**Committed:** {dt.datetime.now(dt.UTC).isoformat()}\n"
        f"**Hypothesis:** {hypothesis.hypothesis_id}\n"
        f"**Sleeve:** {hypothesis.sleeve_id}\n"
        f"**Edge:** {hypothesis.edge_id}\n"
        f"**Repo HEAD (campaign start):** {_repo_head()}\n\n"
        f"## Mechanism (required)\n{hypothesis.mechanism}\n\n"
        f"## Params\n{hypothesis.params}\n\n"
        "ONE pre-registered family (idio_vol_21d anchor); ONE alpha trial (the "
        "defined-risk transport structure). The delta-hedged mid-quote baseline "
        "is a CONTROL that consumes no standalone trial (LOCK-035). Report-only; "
        "the deterministic four-metric gate is untouched and this driver has zero "
        "trading authority.\n"
    )
    path.write_text(body, encoding="utf-8")
    return path


def _git_commit(paths: list[Path], message: str) -> None:
    subprocess.run(["git", "add", *[str(p) for p in paths]], cwd=_REPO_ROOT, check=True)
    subprocess.run(
        ["git", "-c", "commit.gpgSign=false", "commit", "--no-verify", "-m", message],
        cwd=_REPO_ROOT,
        check=True,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="R5 payoff-transport campaign (operator-run).")
    ap.add_argument("--threshold", type=float, required=True, help="idio_vol_21d trigger threshold")
    ap.add_argument("--coverage-registry", type=Path, default=None)
    ap.add_argument("--no-commit", action="store_true", help="skip the prereg git commit")
    ap.add_argument("--no-increment", action="store_true", help="skip the trial-ledger increment")
    ap.add_argument(
        "--universe",
        default=None,
        help="comma-separated tickers (REQUIRED unless --universe-policy is given)",
    )
    ap.add_argument(
        "--universe-policy",
        default=None,
        help="e.g. liquid_chain; resolved as-of the discovery-window end",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="rehearsal: write no prereg file and no report (implies --no-commit/--no-increment)",
    )
    args = ap.parse_args(argv)

    # LOCK-035 am-003 §4.1/§4.2 — there is NO default universe. The old default
    # was SPY, which is FACTOR_TICKER: its idio_vol_21d is pinned to 0.0 by the
    # structural tripwire in ingest/massive_bars/underlying_features.py, so a
    # default run triggered on nothing and reported a vacuous negative.
    if args.universe and args.universe_policy:
        ap.error("--universe and --universe-policy are mutually exclusive")
    if not args.universe and not args.universe_policy:
        ap.error("one of --universe / --universe-policy is REQUIRED (there is no default universe)")
    uni = (
        tuple(t.strip().upper() for t in args.universe.split(",") if t.strip())
        if args.universe
        else ()
    )
    if FACTOR_TICKER in uni:
        ap.error(
            f"{FACTOR_TICKER} is the factor ticker: its idio_vol_21d is identically 0.0 "
            f"(underlying_features._check_factor_self_consistency), so it can never satisfy "
            f"idio_vol_21d > threshold and would yield a vacuous result."
        )
    if args.dry_run:
        args.no_commit = True
        args.no_increment = True

    cfg = load_payoff_transport_config()
    spec = PayoffTransportSpec.from_config(
        _EDGE_ID,
        cfg,
        trigger_threshold=args.threshold,
        universe=uni,
        universe_policy=args.universe_policy,
    )

    # (1) R10-embargo-valid windows from coverage.
    windows = resolve_windows(
        args.coverage_registry or (_REPO_ROOT / "config" / "data_coverage.yaml")
    )

    # (2) cemetery moratorium check (idio_vol edge). Abort if under moratorium.
    cemetery = _REPO_ROOT / "data" / "cemetery.parquet"
    dead = dead_signal_ids(cemetery)
    if _EDGE_ID in dead or spec.trigger_column in dead:
        print(f"ABORT: {_EDGE_ID}/{spec.trigger_column} under cemetery moratorium; no campaign.")
        return 2

    cid = f"CAMP-R5-{dt.datetime.now(dt.UTC):%Y%m%d%H%M%S}"
    hypothesis = Hypothesis(
        hypothesis_id=f"H-{cid}",
        sleeve_id="R5",
        edge_id=_EDGE_ID,
        mechanism=_MECHANISM,
        as_of=dt.datetime.now(dt.UTC),
        params=spec.hypothesis_params(),
    )

    # (3) prereg FIRST (git order), before the campaign runs. --dry-run writes
    # nothing at all (rehearsal), so nothing is pre-registered for a run that
    # will not be reported.
    prereg_path: Path | None = None
    if not args.dry_run:
        prereg_dir = _REPO_ROOT / "optionsr_logs" / "research" / "prereg"
        prereg_path = _write_prereg(cid, hypothesis, prereg_dir)
    if prereg_path is not None and not args.no_commit:
        _git_commit([prereg_path], f"prereg(R5): {cid} payoff-transport (idio_vol_21d)")

    # (4) increment the trial ledger ONCE (the single transport alpha trial). The
    # delta-hedged baseline is a control -> NO increment.
    if not args.no_increment:
        subprocess.run(
            [
                sys.executable,
                str(_REPO_ROOT / "scripts" / "log_trial.py"),
                "--increment",
                "--cid",
                cid,
            ],
            cwd=_REPO_ROOT,
            check=True,
        )

    # (5) build the runner (run() enforces R9/windows/blocked/gate).
    runner = EdgeCampaignRunner(
        discovery_window=windows.discovery,
        oos_window=windows.oos,
        cost_bps=spec.cost_bps,
        coverage_registry_path=args.coverage_registry,
    )
    # (6) Canonical rails-compliant campaign artifact FIRST (regime_conditioning
    # is the required keyword-only arg; OFF for this report-only run).
    #
    # ORDER IS LOAD-BEARING (LOCK-035 am-003 §4.3): only run() applies the DF-1
    # honest data-gate (campaign_runner._materialization_block, called inside
    # run()); price_discovery_panel — the only lake path run_payoff_transport
    # uses — does NOT. Running the transport report first and discarding run()'s
    # verdict let R5 price a panel off a partially-materialised dataset while the
    # BLOCKED verdict was computed and thrown away. Abort before any transport
    # number exists.
    campaign = runner.run(hypothesis, regime_conditioning=False)
    if campaign.status != "ok":
        print(f"ABORT: DF-1 honest data-gate says {campaign.status}: {campaign.blocked_reason}")
        print("No transport report was computed. R5 is BLOCKED-ON-DATA, not DOES_NOT_TRANSPORT.")
        return 3

    report = run_payoff_transport(
        spec,
        runner,
        hypothesis=hypothesis,
        chain_loader=runner._default_chain_loader(),
        underlying_loader=runner._default_underlying_loader(),
        cfg=cfg,
    )

    # (7) write the Board-visible report (skipped on a --dry-run rehearsal).
    if args.dry_run:
        print("DRY RUN: no prereg, no ledger increment, no report written.")
    else:
        reports_dir = _REPO_ROOT / "optionsr_logs" / "research" / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        report_path = reports_dir / f"R5-payoff-transport-{cid}.md"
        report_path.write_text("\n".join(render_transport_markdown(report, cfg)), encoding="utf-8")
        print(f"R5 transport report -> {report_path}")

    # (8) print the NON-BINDING survival descriptor.
    print(f"NON-BINDING survival descriptor: {survival_descriptor(report, cfg)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
