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
  5. build the transport Hypothesis, construct EdgeCampaignRunner, run
     run_payoff_transport + the canonical runner.run() rails-compliant campaign;
  6. write the transport report; print the NON-BINDING survival descriptor.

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
    args = ap.parse_args(argv)

    cfg = load_payoff_transport_config()
    spec = PayoffTransportSpec.from_config(_EDGE_ID, cfg, trigger_threshold=args.threshold)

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

    # (3) prereg FIRST (git order), before the campaign runs.
    prereg_dir = _REPO_ROOT / "optionsr_logs" / "research" / "prereg"
    prereg_path = _write_prereg(cid, hypothesis, prereg_dir)
    if not args.no_commit:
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

    # (5) build the runner and run BOTH the transport report and the canonical
    # rails-compliant campaign artifact (run() enforces R9/windows/blocked/gate).
    runner = EdgeCampaignRunner(
        discovery_window=windows.discovery,
        oos_window=windows.oos,
        cost_bps=spec.cost_bps,
        coverage_registry_path=args.coverage_registry,
    )
    report = run_payoff_transport(
        spec,
        runner,
        hypothesis=hypothesis,
        chain_loader=runner._default_chain_loader(),
        underlying_loader=runner._default_underlying_loader(),
        cfg=cfg,
    )
    # Canonical rails-compliant campaign artifact (regime_conditioning is the
    # required keyword-only arg; OFF for this report-only run).
    runner.run(hypothesis, regime_conditioning=False)

    # (7) write the Board-visible report.
    reports_dir = _REPO_ROOT / "optionsr_logs" / "research" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / f"R5-payoff-transport-{cid}.md"
    report_path.write_text("\n".join(render_transport_markdown(report, cfg)), encoding="utf-8")

    # (8) print the NON-BINDING survival descriptor.
    print(f"R5 transport report -> {report_path}")
    print(f"NON-BINDING survival descriptor: {survival_descriptor(report, cfg)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
