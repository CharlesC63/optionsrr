"""Independent-replication validator (institutional GAPs 4/7, Phase E #4).

Re-runs a *completed* campaign from its durable pre-registration + artifact and
asserts the recorded statistics **reproduce** within a pre-declared tolerance.
This is the promotion-path reproducibility + nonstandard-error check an
institution runs before blessing a survivor -- but it needs NO survivor: it
validates reproducibility on ANY completed campaign, including a gate_fail.

The check is layered so it degrades honestly when a full lake re-run is not
available (no data mounted, or the artifact predates a provenance pin):

1. **Provenance** (:func:`check_provenance`). Does the campaign's recorded
   ``config/costs.yaml`` sha256 + git HEAD commit match the current tree? P-3
   pins these in the durable **prereg** (``**Repo HEAD (campaign start):**`` /
   ``**config/costs.yaml sha256 (LOCK-005):**``); the completed artifact does not
   carry a ``provenance`` block, so the pins are read from the artifact when it
   has them and fall back to the parsed prereg otherwise. A MISMATCH (or neither
   source recording the pins -> UNKNOWN) means the code/data moved since the
   campaign ran, so bit-for-bit reproduction cannot be *asserted* -- the honest
   verdict is ``CANNOT_VERIFY``, never a false PASS.

2. **Selection recompute** (:func:`recompute_selection`). For a grid campaign,
   re-derive the Benjamini-Hochberg survivor mask, the selected/gate threshold,
   and the gate basis from the artifact's *recorded* per-cell discovery
   p-values, using the SAME canonical helper the runner uses
   (``lib.afml.gates.benjamini_hochberg`` at ``BH_FDR_Q`` -- imported, never
   copied; LOCK-027 §7). A recomputation that disagrees with the recorded
   ``bh_fdr_pass`` / ``selected_threshold`` / ``gate_basis`` flags a tampered or
   stale artifact. Needs no lake.

3. **Per-trial cross-check** (:func:`crosscheck_per_trial`). The nonstandard-
   error test: recompute each leg's per-event Sharpe from the persisted
   ``per_trial`` net-PnL array and confirm it agrees with the recorded
   ``sharpe_per_event`` -- a *second* computation of the same statistic. When a
   leg carries >= 30 events the DSR is recomputed too (``lib.afml.dsr``). Skipped
   honestly when the artifact predates ``per_trial`` persistence.

4. **Full re-run** (:func:`replicate` with ``do_rerun``). Re-instantiate
   :class:`EdgeCampaignRunner` with the SAME windows + loaders (injectable seam;
   the production default reads the read-only lake) and re-run ``.run()``, then
   compare the fresh per-cell statistics against the recorded artifact within
   tolerance. A re-run that comes back *blocked* / empty (data not mounted) is
   reported INCONCLUSIVE, not a reproduction failure. The null-versioning
   fail-closed gate runs on EVERY replication, artifact-only mode included: a
   recorded null this replayer cannot verify (unknown version, internally
   inconsistent v0-half, per-leg split) caps the verdict at CANNOT_VERIFY
   whether a rerun was requested (withheld) or not (the production A2 consumer
   calls do_rerun=False) — the artifact-only checks verify no null-dependent
   statistic, so they may never compose to REPRODUCED around an unverifiable
   null.

Everything here is read-only against the completed artifact/prereg + the
validator's own scratch output. It NEVER writes a production artifact, ledger,
registry row, or gate constant, and it computes no advancement verdict of its
own: it compares the recorded-vs-fresh artifact fields (event counts, per-cell
binomial p-values, BH mask, selected/gate thresholds) and reproduces the gate
*routing* via :func:`recompute_selection`. It does NOT re-invoke the loop's
``evaluate_gate`` -- the artifact does not persist the four gate metrics (AUC /
path-IC / DSR / net Sharpe) or a verdict, which that gate (not the runner)
computes, so the "verdict reproduces" guarantee is met indirectly, by
reproducing the FAIL routing (``gate_basis`` / ``gate_threshold`` / forwarded
``binom_p``) rather than by a metric-level comparison the artifact cannot support.
"""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import re
import subprocess
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from optionsr.agents.research.binom_null import NULL_VERSION_V0, NULL_VERSION_V0_FIXED
from optionsr.agents.research.types import Hypothesis
from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE

__all__ = [
    "MetricComparison",
    "PerTrialCrossCheck",
    "PreregParse",
    "ProvenanceCheck",
    "ReplicationReport",
    "SelectionRecompute",
    "check_provenance",
    "crosscheck_per_trial",
    "default_tolerances",
    "hypothesis_from_artifact",
    "load_artifact",
    "parse_prereg",
    "recompute_selection",
    "replicate",
    "report_to_markdown",
]

# -- tolerance policy ---------------------------------------------------------
# Pre-declared tolerances (the whole point of a reproducibility check is that
# the bar is fixed BEFORE the fresh numbers are seen). Rationale per class:
#
#  * ``exact`` (0.0) for integer event/trigger counts, boolean BH masks, the
#    selected/gate threshold, the gate basis, and the gate verdict -- these are
#    the products of deterministic dedup / slicing / step-up selection, so a
#    faithful re-run reproduces them bit-for-bit or something moved.
#  * ``1e-9`` relative for a statistic recomputed from the SAME persisted array
#    (the per-trial Sharpe cross-check): identical inputs through the identical
#    two-pass mean/std formula must agree to ~machine epsilon.
#  * ``1e-6`` relative for a statistic recomputed by a fresh *re-run* through
#    scipy/numpy (binomial p, Sharpe, DSR, path-IC, AUC): deterministic, but a
#    library/BLAS build can differ in the last few ULPs -- 1e-6 is far tighter
#    than any gate margin (the loosest gate hurdle is path-IC 0.04) yet immune
#    to cross-platform float noise.
_TOL_EXACT = 0.0
_TOL_RECOMPUTE = 1e-9
_TOL_RERUN = 1e-6

_TOL_RATIONALE = (
    "exact (0.0) for integer counts / boolean BH masks / thresholds / gate "
    "basis / verdict (deterministic dedup+selection); 1e-9 relative for a "
    "statistic recomputed from the SAME persisted array (identical formula -> "
    "machine epsilon); 1e-6 relative for a fresh-re-run float statistic "
    "(deterministic scipy/numpy, immune to last-ULP cross-platform noise, and "
    "far tighter than any gate margin)."
)


def default_tolerances() -> dict[str, float]:
    """The pre-declared per-class tolerances (see module docstring)."""
    return {
        "counts": _TOL_EXACT,
        "bool_mask": _TOL_EXACT,
        "threshold": _TOL_EXACT,
        "recompute_float": _TOL_RECOMPUTE,
        "rerun_float": _TOL_RERUN,
    }


# -- report dataclasses -------------------------------------------------------
@dataclass(frozen=True)
class MetricComparison:
    """One recorded-vs-fresh numeric comparison against a declared tolerance."""

    name: str
    recorded: float | None
    fresh: float | None
    tol: float
    within_tol: bool
    abs_diff: float | None = None
    rel_diff: float | None = None
    note: str = ""


@dataclass(frozen=True)
class ProvenanceCheck:
    """Does the recorded costs.yaml sha + HEAD commit match the current tree?"""

    status: str  # MATCH | MISMATCH | UNKNOWN
    recorded_costs_sha256: str | None
    current_costs_sha256: str | None
    recorded_head_commit: str | None
    current_head_commit: str | None
    detail: str


@dataclass(frozen=True)
class SelectionRecompute:
    """Independent re-derivation of a grid campaign's BH selection + gate cell."""

    status: str  # PASS | FAIL | SKIPPED
    recorded_bh_pass: list[bool] = field(default_factory=list)
    recomputed_bh_pass: list[bool] = field(default_factory=list)
    recorded_selected_threshold: float | None = None
    recomputed_selected_threshold: float | None = None
    recorded_gate_threshold: float | None = None
    recomputed_gate_threshold: float | None = None
    recorded_gate_basis: str | None = None
    recomputed_gate_basis: str | None = None
    recorded_forwarded_binom_p: float | None = None
    recomputed_forwarded_binom_p: float | None = None
    detail: str = ""


@dataclass(frozen=True)
class PerTrialCrossCheck:
    """Nonstandard-error cross-check: recompute Sharpe/DSR from per_trial arrays."""

    status: str  # PASS | FAIL | SKIPPED
    legs: dict[str, dict[str, Any]] = field(default_factory=dict)
    detail: str = ""


@dataclass(frozen=True)
class PreregParse:
    """The reconstructable spec fields parsed from a durable pre-registration."""

    correlation_id: str | None
    hypothesis_id: str | None
    sleeve_id: str | None
    edge_id: str | None
    mechanism: str
    params: dict[str, Any]
    # P-3 provenance pins (recorded in the prereg, not the artifact). None when
    # the prereg predates the pin.
    head_commit: str | None = None
    costs_yaml_sha256: str | None = None


@dataclass(frozen=True)
class ReplicationReport:
    """The PASS/FAIL reproducibility report (JSON + md driver both render this)."""

    correlation_id: str
    edge_id: str
    hypothesis_id: str
    sleeve_id: str
    verdict: str  # REPRODUCED | NOT_REPRODUCED | CANNOT_VERIFY
    generated_at: str
    provenance: ProvenanceCheck
    selection_recompute: SelectionRecompute
    per_trial_crosscheck: PerTrialCrossCheck
    rerun_performed: bool
    rerun_status: str  # ok | inconclusive | not_run | error | withheld
    metric_comparisons: list[MetricComparison] = field(default_factory=list)
    tolerance_policy: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# -- artifact / prereg loading ------------------------------------------------
def load_artifact(path: str | Path) -> dict[str, Any]:
    """Read a completed campaign artifact JSON (read-only)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"artifact {path} is not a JSON object")
    return data


_PARAMS_HEADER_RE = re.compile(r"^##\s+Params\s*$", re.MULTILINE)
_FIELD_RE = re.compile(r"^\*\*(?P<key>[A-Za-z]+):\*\*\s*(?P<val>.+?)\s*$", re.MULTILINE)
# P-3 provenance pins: multi-word bold keys the single-word _FIELD_RE cannot
# match. Captured with dedicated patterns so they land in PreregParse and feed
# the provenance check's prereg fallback (the artifact has no provenance block).
_HEAD_PIN_RE = re.compile(
    r"^\*\*Repo HEAD \(campaign start\):\*\*\s*(?P<val>[0-9a-fA-F]+)\s*$", re.MULTILINE
)
_COSTS_PIN_RE = re.compile(
    r"^\*\*config/costs\.yaml sha256 \(LOCK-005\):\*\*\s*(?P<val>[0-9a-fA-F]+)\s*$",
    re.MULTILINE,
)


def parse_prereg(path: str | Path) -> PreregParse:
    """Parse a ``PREREG-CAMP-*.md`` document back into reconstructable fields.

    The ``## Params`` block is a Python-dict literal written verbatim from the
    hypothesis params (the git-order discipline: the prereg is committed FIRST,
    from these exact params). It is parsed with :func:`ast.literal_eval` -- never
    ``eval`` -- so a malformed prereg raises rather than executing anything.
    """
    text = Path(path).read_text(encoding="utf-8")
    correlation_id: str | None = None
    m_cid = re.search(r"PREREG[-\s]+(CAMP-[0-9a-zA-Z]+)", text)
    if m_cid:
        correlation_id = m_cid.group(1)

    fields = {m.group("key").lower(): m.group("val").strip() for m in _FIELD_RE.finditer(text)}
    hypothesis_id = fields.get("hypothesis")
    sleeve_id = fields.get("sleeve")
    edge_id = fields.get("edge")

    m_head = _HEAD_PIN_RE.search(text)
    head_commit = m_head.group("val").strip() if m_head else None
    m_costs = _COSTS_PIN_RE.search(text)
    costs_yaml_sha256 = m_costs.group("val").strip() if m_costs else None

    params: dict[str, Any] = {}
    m = _PARAMS_HEADER_RE.search(text)
    if m:
        tail = text[m.end() :]
        brace = tail.find("{")
        if brace != -1:
            depth = 0
            end = -1
            for i in range(brace, len(tail)):
                if tail[i] == "{":
                    depth += 1
                elif tail[i] == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            if end != -1:
                parsed = ast.literal_eval(tail[brace:end])
                if not isinstance(parsed, dict):
                    raise ValueError(f"prereg {path}: Params block is not a dict literal")
                params = parsed

    # Mechanism section (everything between the '## Mechanism' header and the
    # next '## ' header) -- Hypothesis requires it non-empty.
    mechanism = ""
    m_mech = re.search(r"##\s+Mechanism[^\n]*\n(.*?)(?:\n##\s+|\Z)", text, re.DOTALL)
    if m_mech:
        mechanism = m_mech.group(1).strip()

    return PreregParse(
        correlation_id=correlation_id,
        hypothesis_id=hypothesis_id,
        sleeve_id=sleeve_id,
        edge_id=edge_id,
        mechanism=mechanism or "(mechanism reconstructed for replication)",
        params=params,
        head_commit=head_commit,
        costs_yaml_sha256=costs_yaml_sha256,
    )


def _parse_trigger(trigger: str) -> tuple[str, str, str]:
    """Split ``"<dataset>.<col> <op> <rhs>"`` -> ``(dataset, column, op)``.

    The rhs (a scalar or ``grid[...]``) is ignored -- thresholds are sourced
    structurally from the artifact's ``grid.thresholds`` / ``trigger`` scalar so
    a float never round-trips through a string.
    """
    op = ">"
    for candidate in (">=", "<=", ">", "<"):
        if f" {candidate} " in trigger:
            op = candidate
            break
    left = trigger.split(f" {op} ", 1)[0].strip()
    dataset, _, column = left.partition(".")
    return dataset, column, op


def _windows_from_artifact(
    artifact: dict[str, Any],
) -> tuple[tuple[dt.date, dt.date], tuple[dt.date, dt.date]]:
    dw = artifact["discovery_window"]
    ow = artifact["oos_window"]
    disc = (dt.date.fromisoformat(dw[0]), dt.date.fromisoformat(dw[1]))
    oos = (dt.date.fromisoformat(ow[0]), dt.date.fromisoformat(ow[1]))
    return disc, oos


def hypothesis_from_artifact(
    artifact: dict[str, Any], prereg: PreregParse | None = None
) -> Hypothesis:
    """Reconstruct the runner :class:`Hypothesis` from a completed artifact.

    The artifact self-describes everything the runner needs to reproduce the
    campaign (``trigger``/``structure``/``structure_params``/grid/windows), so a
    re-run is reconstructable from it alone. When a matching ``prereg`` is
    supplied its ``## Params`` seed the ``universe`` / ``family`` / ``readiness``
    fields the artifact does not carry (and its mechanism satisfies the
    non-empty ``Hypothesis`` invariant).
    """
    p = dict(prereg.params) if prereg and prereg.params else {}
    trigger = str(artifact.get("trigger", ""))
    dataset, column, op = _parse_trigger(trigger)

    grid = artifact.get("grid")
    thresholds = None
    scalar_threshold = None
    if isinstance(grid, dict) and grid.get("thresholds"):
        thresholds = [float(t) for t in grid["thresholds"]]
    else:
        # single-threshold artifact: pull the scalar from the trigger rhs
        m = re.search(r"([<>]=?)\s*([-+]?\d+(?:\.\d+)?)\s*$", trigger)
        if m:
            scalar_threshold = float(m.group(2))

    sp = artifact.get("structure_params") or {}
    universe = p.get("universe")
    if not universe:
        cov = artifact.get("coverage") or {}
        universe = tuple(cov.get("universe") or ("SPY",))

    params: dict[str, Any] = {
        "correlation_id": artifact["correlation_id"],
        "family": p.get("family", "vol_pricing"),
        "readiness": p.get("readiness", "runnable"),
        "dataset": dataset,
        "trigger_column": column,
        "trigger_op": op,
        "structure": str(artifact.get("structure", "")),
        "universe": tuple(universe),
        "generated": bool(p.get("generated", False)),
    }
    # R1 review-round fix: a MANAGED artifact's rerun must re-price the
    # MANAGED expression — dropping the flag re-ran hold-to-settlement and
    # would falsely report NOT_REPRODUCED against an honest record. The
    # recorded policy rides too, so the B2 divergence check reconciles the
    # rerun against the SAME policy the original priced.
    managed_record = artifact.get("managed")
    if managed_record is not None:
        params["managed"] = True
        if managed_record.get("policy") is not None:
            params["exit_policy"] = managed_record["policy"]
    # B2 review fix: a LEGACY artifact without structure_params must OMIT the
    # pricing keys — None-setting them read as an explicit None DECLARATION,
    # which the seed reconciliation honestly rejects against a seed spec
    # carrying real values (absent passes; the h_max precedent). Artifacts
    # WITH the block declare exactly what they priced, Nones included.
    if artifact.get("structure_params") is not None:
        params.update(
            {
                "long_delta": sp.get("long_delta"),
                "short_delta": sp.get("short_delta"),
                "target_dte": sp.get("target_dte"),
                "target_dte_low": sp.get("target_dte_low"),
                "target_dte_high": sp.get("target_dte_high"),
            }
        )
    if thresholds is not None:
        params["trigger_threshold"] = None
        params["trigger_threshold_grid"] = thresholds
    else:
        params["trigger_threshold"] = scalar_threshold if scalar_threshold is not None else 0.0

    mechanism = (prereg.mechanism if prereg else "") or "(mechanism reconstructed for replication)"
    as_of = dt.datetime(2000, 1, 1, tzinfo=dt.UTC)
    return Hypothesis(
        hypothesis_id=str(artifact.get("hypothesis_id", "H-REPLICATION")),
        sleeve_id=str(artifact.get("sleeve_id", "")),
        edge_id=str(artifact.get("edge_id", "")),
        mechanism=mechanism,
        as_of=as_of,
        params=params,
    )


# -- provenance ---------------------------------------------------------------
def _sha256_of(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _current_head(repo_root: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    return out.stdout.strip() or None


def check_provenance(
    artifact: dict[str, Any], repo_root: Path, prereg: PreregParse | None = None
) -> ProvenanceCheck:
    """Compare the campaign's recorded provenance pins to the current tree.

    The pins are the ``config/costs.yaml`` sha256 + git HEAD commit at campaign
    start. They are read from the artifact's ``provenance`` block when present::

        "provenance": {"costs_yaml_sha256": "<hex>", "head_commit": "<sha>"}

    but P-3 records them in the durable **prereg**, not the artifact -- no
    completed artifact carries the block -- so when the artifact lacks them and a
    parsed ``prereg`` is supplied, the prereg's ``head_commit`` /
    ``costs_yaml_sha256`` are used instead. When NEITHER source records a pin the
    status is ``UNKNOWN``: the reproducibility check cannot *assert* code/data
    parity, so the honest overall verdict is ``CANNOT_VERIFY`` rather than a false
    PASS. A recorded pin that differs from the current tree -> ``MISMATCH`` (the
    code or cost model moved since the campaign ran).
    """
    prov = artifact.get("provenance") or {}
    rec_sha = prov.get("costs_yaml_sha256")
    rec_head = prov.get("head_commit")
    pin_source = "artifact"
    if not rec_sha and not rec_head and prereg is not None:
        # Fall back to the durable prereg pins: P-3 writes them there, and the
        # completed artifact carries no provenance block.
        rec_sha = prereg.costs_yaml_sha256
        rec_head = prereg.head_commit
        if rec_sha or rec_head:
            pin_source = "prereg"
    cur_sha = _sha256_of(repo_root / "config" / "costs.yaml")
    cur_head = _current_head(repo_root)

    if not rec_sha and not rec_head:
        return ProvenanceCheck(
            status="UNKNOWN",
            recorded_costs_sha256=None,
            current_costs_sha256=cur_sha,
            recorded_head_commit=None,
            current_head_commit=cur_head,
            detail=(
                "neither the artifact nor its prereg records provenance pins "
                "(predates the P-3 costs.yaml sha256 + HEAD-commit pin) -- "
                "bit-for-bit reproduction cannot be asserted; structural checks "
                "below still run."
            ),
        )

    mismatches: list[str] = []
    if rec_sha and cur_sha and rec_sha != cur_sha:
        mismatches.append(f"costs.yaml sha256 {rec_sha[:12]} != current {cur_sha[:12]}")
    if rec_head and cur_head and rec_head != cur_head:
        mismatches.append(f"HEAD {rec_head[:12]} != current {cur_head[:12]}")
    if mismatches:
        return ProvenanceCheck(
            status="MISMATCH",
            recorded_costs_sha256=rec_sha,
            current_costs_sha256=cur_sha,
            recorded_head_commit=rec_head,
            current_head_commit=cur_head,
            detail=(
                f"[pins from {pin_source}] "
                + "; ".join(mismatches)
                + " -- code/data moved since the campaign ran."
            ),
        )
    return ProvenanceCheck(
        status="MATCH",
        recorded_costs_sha256=rec_sha,
        current_costs_sha256=cur_sha,
        recorded_head_commit=rec_head,
        current_head_commit=cur_head,
        detail=(
            f"[pins from {pin_source}] recorded costs.yaml sha256 + HEAD commit "
            "match the current tree."
        ),
    )


# -- grid selection recompute (no lake) ---------------------------------------
def _gate_cell_index(cells: list[dict[str, Any]], survivors: list[int]) -> tuple[int, str]:
    """Reproduce the runner's gate-cell choice (campaign_runner._run_grid)."""
    if survivors:
        # BH-selected: the surviving cell with the LARGEST threshold.
        idx = max(survivors, key=lambda i: cells[i]["threshold"])
        return idx, "bh_selected"
    # best-sampled: max discovery n_events, larger threshold on ties (power, not
    # performance).
    idx = max(
        range(len(cells)),
        key=lambda i: (cells[i]["n_events_discovery"], cells[i]["threshold"]),
    )
    return idx, "best_sampled"


def recompute_selection(artifact: dict[str, Any]) -> SelectionRecompute:
    """Re-derive the grid campaign's BH survivors + gate cell from the artifact.

    Uses the recorded per-cell DISCOVERY binomial p-values and the canonical
    ``benjamini_hochberg`` at ``BH_FDR_Q`` (imported from ``lib.afml.gates`` --
    the LOCK-027 constant home, never copied). Reproduces the ``bh_fdr_pass``
    mask, the ``selected_threshold`` (largest surviving), the ``gate_threshold``
    + ``gate_basis`` (bh_selected vs best_sampled), and the forwarded gate
    ``binom_p`` (the selected cell's OOS p, or 1.0 with no survivor). Any recorded
    flag that disagrees flags a tampered / stale artifact.
    """
    grid = artifact.get("grid")
    if not isinstance(grid, dict) or not grid.get("cells"):
        return SelectionRecompute(status="SKIPPED", detail="not a grid campaign (no grid.cells)")

    from optionsr.lib.afml.gates import BH_FDR_Q, benjamini_hochberg

    raw_cells = grid["cells"]
    cells = [
        {
            "threshold": float(c["threshold"]),
            "n_events_discovery": int(c.get("n_events_discovery", 0)),
            "binom_p_discovery": float(c["binom_p_discovery"]),
            "binom_p_oos": float(c["binom_p_oos"]),
            "bh_fdr_pass": bool(c.get("bh_fdr_pass", False)),
        }
        for c in raw_cells
    ]
    disc_p = [c["binom_p_discovery"] for c in cells]
    mask = [bool(b) for b in benjamini_hochberg(disc_p, q=BH_FDR_Q)]
    survivors = [i for i, ok in enumerate(mask) if ok]
    selected_idx = max(survivors, key=lambda i: cells[i]["threshold"]) if survivors else None
    gate_idx, gate_basis = _gate_cell_index(cells, survivors)

    recomputed_selected = cells[selected_idx]["threshold"] if selected_idx is not None else None
    recomputed_gate_threshold = cells[gate_idx]["threshold"]
    recomputed_forwarded = cells[selected_idx]["binom_p_oos"] if selected_idx is not None else 1.0

    recorded_mask = [bool(c["bh_fdr_pass"]) for c in cells]
    recorded_selected = grid.get("selected_threshold")
    recorded_selected = None if recorded_selected is None else float(recorded_selected)
    recorded_gate_threshold = grid.get("gate_threshold")
    recorded_gate_threshold = (
        None if recorded_gate_threshold is None else float(recorded_gate_threshold)
    )
    recorded_gate_basis = grid.get("gate_basis")

    problems: list[str] = []
    if recorded_mask != mask:
        problems.append(f"bh_fdr_pass recorded {recorded_mask} != recomputed {mask}")
    if recorded_selected is not None and recorded_selected != recomputed_selected:
        problems.append(
            f"selected_threshold recorded {recorded_selected} != recomputed {recomputed_selected}"
        )
    if recorded_gate_threshold is not None and recorded_gate_threshold != recomputed_gate_threshold:
        problems.append(
            f"gate_threshold recorded {recorded_gate_threshold} != "
            f"recomputed {recomputed_gate_threshold}"
        )
    if recorded_gate_basis is not None and recorded_gate_basis != gate_basis:
        problems.append(f"gate_basis recorded {recorded_gate_basis!r} != recomputed {gate_basis!r}")

    status = "FAIL" if problems else "PASS"
    detail = (
        "; ".join(problems)
        if problems
        else (
            f"BH(q={BH_FDR_Q}) survivors={[cells[i]['threshold'] for i in survivors]}, "
            f"gate={recomputed_gate_threshold} ({gate_basis}) reproduce the recorded grid."
        )
    )
    return SelectionRecompute(
        status=status,
        recorded_bh_pass=recorded_mask,
        recomputed_bh_pass=mask,
        recorded_selected_threshold=recorded_selected,
        recomputed_selected_threshold=recomputed_selected,
        recorded_gate_threshold=recorded_gate_threshold,
        recomputed_gate_threshold=recomputed_gate_threshold,
        recorded_gate_basis=recorded_gate_basis,
        recomputed_gate_basis=gate_basis,
        recorded_forwarded_binom_p=None,
        recomputed_forwarded_binom_p=recomputed_forwarded,
        detail=detail,
    )


# -- per-trial nonstandard-error cross-check ----------------------------------
def _recompute_sharpe(net_pnls: list[float]) -> float | None:
    """The exact ``campaign_runner._per_event_sharpe`` formula, recomputed."""
    import numpy as np

    arr = np.asarray(net_pnls, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if arr.size < 2:
        return None
    std = float(arr.std(ddof=1))
    if std == 0.0 or float(arr.min()) == float(arr.max()):
        return None
    return float(arr.mean()) / std


def _rel_close(a: float, b: float, tol: float) -> bool:
    denom = max(abs(a), abs(b), 1.0)
    return abs(a - b) <= tol * denom


def crosscheck_per_trial(
    artifact: dict[str, Any], n_study: int | None = None
) -> PerTrialCrossCheck:
    """Recompute Sharpe (and DSR when n>=30) from the persisted per_trial arrays.

    The nonstandard-error check: a *second* computation of the recorded
    ``sharpe_per_event`` from the same ``net_pnls`` must agree to ~machine
    epsilon. A leg whose ``net_pnls`` were perturbed but whose stored
    ``sharpe_per_event`` was left stale FAILS -- the exact tamper this catches.
    Skipped honestly for artifacts that predate ``per_trial`` persistence.

    A grid artifact persists ``per_trial`` per cell (``grid.cells[*].per_trial``);
    a single-threshold artifact persists it top-level (``per_trial``). Both are
    handled; the gate cell's per_trial is used for a grid.
    """
    per_trial = _select_per_trial(artifact)
    if per_trial is None:
        return PerTrialCrossCheck(
            status="SKIPPED",
            detail="artifact carries no per_trial block (predates P-1 persistence).",
        )

    legs: dict[str, dict[str, Any]] = {}
    ok = True
    n_cells = _grid_cell_count(artifact)
    trial_count = int(n_study) if n_study else max(1, n_cells)
    for leg_name in ("discovery", "oos"):
        leg = per_trial.get(leg_name)
        if not isinstance(leg, dict):
            continue
        net = [float(x) for x in leg.get("net_pnls", [])]
        recorded = leg.get("sharpe_per_event")
        recomputed = _recompute_sharpe(net)
        agree = (recorded is None and recomputed is None) or (
            recorded is not None
            and recomputed is not None
            and _rel_close(float(recorded), recomputed, _TOL_RECOMPUTE)
        )
        ok = ok and agree
        entry: dict[str, Any] = {
            "n_events": len(net),
            "recorded_sharpe_per_event": recorded,
            "recomputed_sharpe_per_event": recomputed,
            "sharpe_agrees": agree,
            "dsr": None,
            "dsr_reason": "needs >= 30 events" if len(net) < 30 else None,
        }
        if len(net) >= 30:
            entry["dsr"] = _recompute_dsr(net, trial_count)
        legs[leg_name] = entry

    if not legs:
        return PerTrialCrossCheck(
            status="SKIPPED", detail="per_trial block present but carries no legs."
        )
    return PerTrialCrossCheck(
        status="PASS" if ok else "FAIL",
        legs=legs,
        detail=(
            "recomputed per-event Sharpe agrees with the persisted sharpe_per_event "
            "on every leg (independent second computation)."
            if ok
            else "a leg's recomputed Sharpe disagrees with its persisted "
            "sharpe_per_event -- tampered or stale per_trial."
        ),
    )


def _recompute_dsr(net_pnls: list[float], trial_count: int) -> float | None:
    import numpy as np
    import pandas as pd

    from optionsr.lib.afml.dsr import deflated_sharpe

    try:
        val = deflated_sharpe(pd.Series(net_pnls, dtype=float), trial_count=max(1, trial_count))
    except ValueError:
        return None
    return None if not np.isfinite(val) else float(val)


def _grid_cell_count(artifact: dict[str, Any]) -> int:
    grid = artifact.get("grid")
    if isinstance(grid, dict) and grid.get("cells"):
        return len(grid["cells"])
    return 1


def _select_per_trial(artifact: dict[str, Any]) -> dict[str, Any] | None:
    """The gate cell's per_trial for a grid, else the top-level per_trial."""
    grid = artifact.get("grid")
    if isinstance(grid, dict) and grid.get("cells"):
        cells = grid["cells"]
        gate_threshold = grid.get("gate_threshold")
        chosen = None
        if gate_threshold is not None:
            for c in cells:
                if float(c.get("threshold", -1)) == float(gate_threshold) and c.get("per_trial"):
                    chosen = c["per_trial"]
                    break
        if chosen is None:
            for c in cells:
                if c.get("per_trial"):
                    chosen = c["per_trial"]
                    break
        return chosen
    pt = artifact.get("per_trial")
    return pt if isinstance(pt, dict) else None


# -- full re-run comparison ---------------------------------------------------
def _compare(name: str, recorded: Any, fresh: Any, tol: float) -> MetricComparison:
    if recorded is None or fresh is None:
        return MetricComparison(
            name=name,
            recorded=recorded,
            fresh=fresh,
            tol=tol,
            within_tol=(recorded is None and fresh is None),
            note="one side missing" if recorded != fresh else "",
        )
    r = float(recorded)
    f = float(fresh)
    abs_diff = abs(r - f)
    denom = max(abs(r), abs(f), 1.0)
    rel_diff = abs_diff / denom
    within = abs_diff <= tol * denom if tol > 0 else r == f
    return MetricComparison(
        name=name,
        recorded=r,
        fresh=f,
        tol=tol,
        within_tol=within,
        abs_diff=abs_diff,
        rel_diff=rel_diff,
    )


def _compare_grid_cells(recorded: dict[str, Any], fresh: dict[str, Any]) -> list[MetricComparison]:
    out: list[MetricComparison] = []
    rec_cells = {float(c["threshold"]): c for c in recorded.get("grid", {}).get("cells", [])}
    fresh_cells = {float(c["threshold"]): c for c in fresh.get("grid", {}).get("cells", [])}
    for thr in sorted(rec_cells):
        rc = rec_cells[thr]
        fc = fresh_cells.get(thr)
        if fc is None:
            out.append(
                MetricComparison(
                    name=f"cell[{thr:g}].present",
                    recorded=1.0,
                    fresh=0.0,
                    tol=_TOL_EXACT,
                    within_tol=False,
                    note="threshold cell missing in re-run",
                )
            )
            continue
        for key, tol in (
            ("n_triggers_discovery", _TOL_EXACT),
            ("n_triggers_oos", _TOL_EXACT),
            ("n_events_discovery", _TOL_EXACT),
            ("n_events_oos", _TOL_EXACT),
            ("binom_p_discovery", _TOL_RERUN),
            ("binom_p_oos", _TOL_RERUN),
        ):
            if key in rc:
                out.append(_compare(f"cell[{thr:g}].{key}", rc.get(key), fc.get(key), tol))
        out.append(
            _compare(
                f"cell[{thr:g}].bh_fdr_pass",
                1.0 if rc.get("bh_fdr_pass") else 0.0,
                1.0 if fc.get("bh_fdr_pass") else 0.0,
                _TOL_EXACT,
            )
        )
    return out


def _compare_rerun(recorded: dict[str, Any], fresh: dict[str, Any]) -> list[MetricComparison]:
    # B5 Stage 1: the recorded null fields are compared BY NAME first — a
    # future null drift becomes a named finding, never a mystery 1e-6
    # binom_p mismatch (absent blocks compare as v0 defaults).
    rec_null = _recorded_binom_null(recorded)
    fresh_null = _recorded_binom_null(fresh)
    out: list[MetricComparison] = [
        MetricComparison(
            name="binom_null.null_version_match",
            recorded=1.0,
            fresh=1.0 if rec_null["null_version"] == fresh_null["null_version"] else 0.0,
            tol=_TOL_EXACT,
            within_tol=rec_null["null_version"] == fresh_null["null_version"],
        ),
        _compare(
            "binom_null.p0_discovery",
            rec_null["p0_discovery"],
            fresh_null["p0_discovery"],
            _TOL_EXACT,
        ),
        _compare("binom_null.p0_oos", rec_null["p0_oos"], fresh_null["p0_oos"], _TOL_EXACT),
        _compare(
            "n_events_discovery",
            recorded.get("n_events_discovery"),
            fresh.get("n_events_discovery"),
            _TOL_EXACT,
        ),
        _compare(
            "n_events_oos",
            recorded.get("n_events_oos"),
            fresh.get("n_events_oos"),
            _TOL_EXACT,
        ),
    ]
    if isinstance(recorded.get("grid"), dict):
        rg, fg = recorded["grid"], fresh.get("grid", {})
        if rg.get("selected_threshold") is not None or fg.get("selected_threshold") is not None:
            out.append(
                _compare(
                    "grid.selected_threshold",
                    rg.get("selected_threshold"),
                    fg.get("selected_threshold"),
                    _TOL_EXACT,
                )
            )
        if rg.get("gate_threshold") is not None:
            out.append(
                _compare(
                    "grid.gate_threshold",
                    rg.get("gate_threshold"),
                    fg.get("gate_threshold"),
                    _TOL_EXACT,
                )
            )
        out.extend(_compare_grid_cells(recorded, fresh))
    return out


# -- orchestration ------------------------------------------------------------
def replicate(
    *,
    artifact: dict[str, Any],
    prereg: PreregParse | None = None,
    repo_root: Path,
    runner_factory: Callable[[tuple[dt.date, dt.date], tuple[dt.date, dt.date], Path], Any]
    | None = None,
    do_rerun: bool = True,
    scratch_dir: Path | None = None,
) -> ReplicationReport:
    """Validate that ``artifact`` reproduces; return the PASS/FAIL report.

    ``runner_factory(discovery, oos, artifact_dir) -> EdgeCampaignRunner`` is the
    injectable seam: tests pass a factory wiring deterministic loaders/sims;
    production passes ``None`` -> the default reads the read-only lake and writes
    the fresh artifact to ``scratch_dir`` (NEVER the production artifact dir).
    ``scratch_dir`` is REQUIRED when ``do_rerun`` so every write lands outside the
    repo tree (the driver always supplies ``--out-dir``).
    """
    if do_rerun and scratch_dir is None:
        raise ValueError(
            "scratch_dir is required when do_rerun=True (writes must stay out of the repo tree)"
        )
    now = dt.datetime.now(tz=dt.UTC).isoformat()
    notes: list[str] = []

    provenance = check_provenance(artifact, repo_root, prereg=prereg)
    selection = recompute_selection(artifact)
    per_trial = crosscheck_per_trial(artifact, n_study=_grid_cell_count(artifact))

    metric_comparisons: list[MetricComparison] = []
    rerun_status = "not_run"
    rerun_performed = False
    null_fail_closed = False
    # B5 Stage 1 (fix round 2): the recorded-null trust gate runs on EVERY
    # replication — artifact-only mode included. The artifact-only checks
    # (provenance, BH over RECORDED p-values, Sharpe/DSR recompute) verify
    # no null-dependent statistic, so an unverifiable recorded null caps
    # the verdict at CANNOT_VERIFY even when no rerun was requested —
    # composing those checks to REPRODUCED would be fail-OPEN at the exact
    # layer the loop's A2 hard gate routes on, and the production A2
    # consumer calls replicate(do_rerun=False).
    _rec_null = _recorded_binom_null(artifact)
    _fwd_p0 = _forwardable_null(_rec_null)
    if _fwd_p0 is None:
        null_fail_closed = True
        if do_rerun:
            do_rerun = False
            rerun_status = "withheld"
            notes.append(
                f"re-run withheld: recorded null_version {_rec_null['null_version']!r} "
                f"(p0_discovery={_rec_null['p0_discovery']}, p0_oos={_rec_null['p0_oos']}) "
                "is not forwardable by this replayer's ctor drift_null seam — "
                "fail-closed (B5 Stage 1 null-versioning)."
            )
        else:
            notes.append(
                f"recorded null_version {_rec_null['null_version']!r} "
                f"(p0_discovery={_rec_null['p0_discovery']}, p0_oos={_rec_null['p0_oos']}) "
                "is not verifiable by this replayer, and the artifact-only checks "
                "verify no null-dependent statistic — verdict capped at "
                "CANNOT_VERIFY (fail-closed, B5 Stage 1 null-versioning)."
            )
    elif (
        do_rerun
        and _fwd_p0 != 0.5
        and runner_factory is not None
        and not _factory_accepts_drift_null(runner_factory)
    ):
        null_fail_closed = True
        do_rerun = False
        rerun_status = "withheld"
        notes.append(
            f"re-run withheld: recorded p0 {_fwd_p0} cannot reach the supplied "
            "runner_factory (no drift_null parameter and no **kwargs) — a rerun "
            "would silently replay at the 0.5 ctor default, the anti-conservative "
            "direction. Fail-closed (B5 Stage 1 null-versioning)."
        )
    if do_rerun:
        try:
            fresh_artifact = _do_rerun(
                artifact=artifact,
                prereg=prereg,
                runner_factory=runner_factory,
                scratch_dir=scratch_dir,
            )
        except Exception as exc:  # a re-run fault is honest data, never a crash
            rerun_status = "error"
            notes.append(f"re-run raised: {type(exc).__name__}: {exc}")
            fresh_artifact = None
        else:
            if fresh_artifact is None:
                rerun_status = "inconclusive"
                notes.append(
                    "re-run came back blocked/empty (trigger data not mounted in this "
                    "environment) -- reproducibility judged on the artifact-only checks."
                )
            else:
                rerun_status = "ok"
                rerun_performed = True
                metric_comparisons = _compare_rerun(artifact, fresh_artifact)

    verdict = _overall_verdict(
        provenance,
        selection,
        per_trial,
        rerun_performed,
        metric_comparisons,
        null_fail_closed=null_fail_closed,
    )

    return ReplicationReport(
        correlation_id=str(artifact.get("correlation_id", "")),
        edge_id=str(artifact.get("edge_id", "")),
        hypothesis_id=str(artifact.get("hypothesis_id", "")),
        sleeve_id=str(artifact.get("sleeve_id", "")),
        verdict=verdict,
        generated_at=now,
        provenance=provenance,
        selection_recompute=selection,
        per_trial_crosscheck=per_trial,
        rerun_performed=rerun_performed,
        rerun_status=rerun_status,
        metric_comparisons=metric_comparisons,
        tolerance_policy={"tolerances": default_tolerances(), "rationale": _TOL_RATIONALE},
        notes=notes,
    )


def _recorded_binom_null(artifact: dict[str, Any]) -> dict[str, Any]:
    """The artifact's recorded null block, with absent ≡ v0-half (0.5/0.5) —
    every pre-Stage-1 artifact replays unchanged (B5 Stage 1)."""
    block = artifact.get("binom_null")
    if not isinstance(block, dict):
        return {"null_version": NULL_VERSION_V0, "p0_discovery": 0.5, "p0_oos": 0.5}
    return {
        "null_version": str(block.get("null_version", NULL_VERSION_V0)),
        "p0_discovery": float(block.get("p0_discovery", 0.5)),
        "p0_oos": float(block.get("p0_oos", 0.5)),
    }


def _forwardable_null(recorded: dict[str, Any]) -> float | None:
    """The scalar this replayer can forward through the ctor ``drift_null``
    seam, or None when it CANNOT — the caller must then FAIL CLOSED (no
    rerun + a named note), never silently replay at 0.5, which is the
    anti-conservative direction (packet ND-9's fail-open lesson).

    "v0-half" certifies p0 == 0.5 EXACTLY (the value invariant — a v0-half
    record at any other value is internally inconsistent); "v0-fixed"
    forwards its recorded symmetric scalar; unknown versions and per-leg
    splits are never forwardable."""
    if recorded["p0_discovery"] != recorded["p0_oos"]:
        return None
    if recorded["null_version"] == NULL_VERSION_V0:
        return 0.5 if recorded["p0_discovery"] == 0.5 else None
    if recorded["null_version"] == NULL_VERSION_V0_FIXED:
        # The tag/value invariant cuts both ways: v0-fixed is DEFINED as a
        # value that is NOT 0.5, so a v0-fixed record at exactly 0.5 (or a
        # bare block whose absent p0 fields defaulted to 0.5) is as
        # self-contradictory as a v0-half record away from it.
        return None if recorded["p0_discovery"] == 0.5 else recorded["p0_discovery"]
    return None


def _factory_accepts_drift_null(factory: Callable[..., Any]) -> bool:
    """Whether the injected factory can receive the forwarded null — an
    explicit ``drift_null`` parameter or a ``**kwargs`` catch-all both
    count (a kwargs-style null-aware factory must never silently miss the
    forward)."""
    import inspect

    params = inspect.signature(factory).parameters
    if "drift_null" in params:
        return True
    return any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


def _do_rerun(
    *,
    artifact: dict[str, Any],
    prereg: PreregParse | None,
    runner_factory: Callable[..., Any] | None,
    scratch_dir: Path | None,
) -> dict[str, Any] | None:
    """Re-instantiate the runner + re-run; return the fresh artifact dict or None.

    Returns None when the re-run is blocked / empty (a grid that produced no
    cells, or a non-ok status) -- the data is not available to reproduce, which
    is INCONCLUSIVE, not a reproduction failure.
    """
    from optionsr.agents.research.campaign_runner import EdgeCampaignRunner

    disc, oos = _windows_from_artifact(artifact)
    hypo = hypothesis_from_artifact(artifact, prereg)
    if scratch_dir is None:  # guarded in replicate(); belt-and-suspenders
        raise ValueError("scratch_dir is required for a re-run")
    out_dir = scratch_dir / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)

    # B5 Stage 1: forward the RECORDED null through the ctor drift_null seam
    # (forwardability + the factory's ability to receive a non-0.5 value are
    # both gated in replicate(); today's production records are always 0.5
    # -> byte-identical replays). A factory that accepts drift_null —
    # explicitly or via **kwargs — receives it; legacy 3-arg factories are
    # called untouched only when the forward is the 0.5 ctor default anyway.
    recorded_p0 = _forwardable_null(_recorded_binom_null(artifact))
    if recorded_p0 is None:  # guarded in replicate(); belt-and-suspenders
        raise ValueError("non-forwardable recorded null reached _do_rerun")
    if runner_factory is not None:
        if _factory_accepts_drift_null(runner_factory):
            runner = runner_factory(disc, oos, out_dir, drift_null=recorded_p0)
        elif recorded_p0 != 0.5:  # guarded in replicate(); belt-and-suspenders
            raise ValueError(
                f"recorded p0 {recorded_p0} cannot reach a factory without a drift_null seam"
            )
        else:
            runner = runner_factory(disc, oos, out_dir)
    else:  # pragma: no cover - production lake path (no data in CI)
        runner = EdgeCampaignRunner(
            discovery_window=disc,
            oos_window=oos,
            artifact_dir=out_dir,
            drift_null=recorded_p0,
        )

    result = runner.run(hypo, regime_conditioning=bool(artifact.get("regime_conditioning", False)))
    if result.status != "ok":
        return None
    is_grid = isinstance(artifact.get("grid"), dict)
    if is_grid and not result.cells:
        return None
    if not is_grid and not result.net_pnls and not result.oos_net_stopfill:
        return None
    fresh_path = Path(result.artifact_uri.removeprefix("file://"))
    return json.loads(fresh_path.read_text(encoding="utf-8"))


def _overall_verdict(
    provenance: ProvenanceCheck,
    selection: SelectionRecompute,
    per_trial: PerTrialCrossCheck,
    rerun_performed: bool,
    metric_comparisons: list[MetricComparison],
    *,
    null_fail_closed: bool = False,
) -> str:
    """Fold the layered checks into REPRODUCED / NOT_REPRODUCED / CANNOT_VERIFY.

    Any performed check that FAILED -> NOT_REPRODUCED (a positive disagreement
    beats the cap: a tampered artifact caught red-handed must never be demoted
    to CANNOT_VERIFY, which the replicate CLI exits 0 on). A fail-closed null
    gate (an unverifiable recorded null — rerun withheld, or artifact-only
    mode) caps the verdict at CANNOT_VERIFY: the artifact-only checks verify
    no null-dependent statistic (selection re-runs BH over RECORDED p-values;
    per-trial recomputes Sharpe/DSR), so a REPRODUCED here would be fail-open
    at the exact layer the loop's A2 hard gate routes on. Otherwise, a MATCHed
    provenance with at least one performed check that PASSED -> REPRODUCED. A
    provenance that is UNKNOWN/MISMATCH (or nothing substantive ran) with no
    failures -> CANNOT_VERIFY: honest, never a false PASS.
    """
    failed = (
        selection.status == "FAIL"
        or per_trial.status == "FAIL"
        or (rerun_performed and any(not c.within_tol for c in metric_comparisons))
    )
    if failed:
        return "NOT_REPRODUCED"
    if null_fail_closed:
        return "CANNOT_VERIFY"

    passed_something = (
        selection.status == "PASS"
        or per_trial.status == "PASS"
        or (rerun_performed and bool(metric_comparisons))
    )
    if provenance.status == "MATCH" and passed_something:
        return "REPRODUCED"
    return "CANNOT_VERIFY"


# -- rendering ----------------------------------------------------------------
def report_to_markdown(report: ReplicationReport) -> str:
    """Render a human-readable reproducibility report (the ``.md`` sibling)."""
    lines: list[str] = []
    lines.append(f"# Replication report — {report.correlation_id}")
    lines.append("")
    lines.append(f"**Verdict:** {report.verdict}")
    lines.append(f"**Edge:** {report.edge_id}  |  **Sleeve:** {report.sleeve_id}")
    lines.append(f"**Hypothesis:** {report.hypothesis_id}")
    lines.append(f"**Generated:** {report.generated_at}")
    lines.append("")
    lines.append("## Provenance")
    lines.append(f"- status: **{report.provenance.status}**")
    lines.append(f"- {report.provenance.detail}")
    lines.append(
        f"- recorded costs.yaml sha256: {report.provenance.recorded_costs_sha256} | "
        f"current: {report.provenance.current_costs_sha256}"
    )
    lines.append(
        f"- recorded HEAD: {report.provenance.recorded_head_commit} | "
        f"current: {report.provenance.current_head_commit}"
    )
    lines.append("")
    lines.append("## Grid-selection recompute (no lake)")
    lines.append(f"- status: **{report.selection_recompute.status}**")
    lines.append(f"- {report.selection_recompute.detail}")
    if report.selection_recompute.status != "SKIPPED":
        lines.append(f"- recorded bh_fdr_pass: {report.selection_recompute.recorded_bh_pass}")
        lines.append(f"- recomputed bh_fdr_pass: {report.selection_recompute.recomputed_bh_pass}")
        lines.append(
            f"- gate threshold recorded/recomputed: "
            f"{report.selection_recompute.recorded_gate_threshold} / "
            f"{report.selection_recompute.recomputed_gate_threshold} "
            f"({report.selection_recompute.recomputed_gate_basis})"
        )
    lines.append("")
    lines.append("## Per-trial cross-check (nonstandard error)")
    lines.append(f"- status: **{report.per_trial_crosscheck.status}**")
    lines.append(f"- {report.per_trial_crosscheck.detail}")
    for leg, data in report.per_trial_crosscheck.legs.items():
        lines.append(
            f"  - {leg}: n={data['n_events']}, recorded_sharpe="
            f"{data['recorded_sharpe_per_event']}, recomputed="
            f"{data['recomputed_sharpe_per_event']}, dsr={data['dsr']}"
        )
    lines.append("")
    lines.append(f"_{SIGMA_SR_BASIS_NOTE}_")
    lines.append("")
    lines.append(f"## Full re-run ({report.rerun_status})")
    if report.rerun_performed:
        lines.append("")
        lines.append("| metric | recorded | fresh | tol | within |")
        lines.append("|---|---|---|---|---|")
        for c in report.metric_comparisons:
            lines.append(
                f"| {c.name} | {c.recorded} | {c.fresh} | {c.tol} | "
                f"{'yes' if c.within_tol else 'NO'} |"
            )
    else:
        lines.append("- not performed in this run (see notes).")
    lines.append("")
    lines.append("## Tolerance policy")
    lines.append(f"- {report.tolerance_policy.get('rationale', '')}")
    lines.append(f"- values: {report.tolerance_policy.get('tolerances', {})}")
    if report.notes:
        lines.append("")
        lines.append("## Notes")
        for n in report.notes:
            lines.append(f"- {n}")
    lines.append("")
    return "\n".join(lines)
