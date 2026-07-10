"""Board-audit -> Lead-prompt autorouter (PR-AUTOROUTE-032).

Closes the last manual link in the research-loop autonomy chain. When the
three-reviewer Board returns a non-unanimous-PASS verdict on a campaign, a human
currently reads the audit markdown and hand-writes a Lead prompt to fix what was
flagged. This module parses the structured prescriptions Opus already emits in
``optionsr_logs/audits/BOARD-{auditor,tester,risk}-*.md`` and renders a *draft*
Lead prompt to ``optionsr_logs/handoffs/PR-AUTO-<id>_Lead_prompt.md``.

The operator reviews the draft and fires it with the standard "Read and
execute ..." line -- there is NO auto-dispatch by default, preserving the
per-PR approval discipline (LOCK-030: the deterministic gate and the human gate
the actual execution; LLM agents only ever advise).

Parsing is regex + markdown sectioning (Opus emits structured text, so no LLM
parse is needed). The module is self-contained: it imports only the standard
library plus ``optionsr.lib.activity_log`` (the durable-logging substrate,
OBSERVABILITY_POLICY / LOCK-028). It deliberately does NOT reuse
``board.parse_board_verdict`` -- that helper resolves a live reviewer's free
text with ``VERDICT: FAIL`` outranking ``VERDICT: PASS``, whereas a persisted
audit's canonical verdict is its top-line ``**Verdict:**`` header (a reviewer
whose prose escalates to BLOCK in the body still files CONCERNS at the top).

Note ``autoroute.BoardVerdict`` is the *parse result* of a persisted audit file
and is intentionally distinct from ``types.BoardVerdict`` (a live-board verdict).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from optionsr.lib.activity_log import log_activity

__all__ = [
    "BOARD_ROLES",
    "BoardVerdict",
    "RoutedResult",
    "WorkOrder",
    "aggregate_campaign",
    "build_parser",
    "group_campaigns",
    "main",
    "parse_board_audit",
    "render_lead_prompt",
    "render_lead_prompt_text",
    "route_campaign",
    "run_watch",
    "scan_once",
    "synthesize_workorder",
]

# Repo root: this file is src/optionsr/agents/research/autoroute.py
#   parents[0]=research [1]=agents [2]=optionsr [3]=src [4]=repo root
_REPO_ROOT = Path(__file__).resolve().parents[4]

BOARD_ROLES: tuple[str, ...] = ("auditor", "tester", "risk")
ACTIVITY_DOMAIN = "autoroute"
ACTIVITY_ENV = "research"
ACTIVITY_ACTOR = "autoroute"
DEFAULT_POLL_SECONDS = 30

# Em dash for rendered (markdown) output. Built with chr() so the source stays
# pure ASCII (ruff RUF001/RUF002/RUF003); the character only ever lands in
# generated *.md files, which ruff does not lint.
_EM = chr(0x2014)

_VERDICT_RANK = {"FAIL": 0, "CONCERNS": 1, "PASS": 2}
_REVIEWER_RANK = {role: i for i, role in enumerate(BOARD_ROLES)}

# Fixed out-of-scope set every rendered prompt inherits (mirrors the human
# exemplar PR-GATE-FIX-031): the canonical gate, the registry, the swarm/infra
# surfaces, and the ORATS base URL are never in a Board-fix's blast radius.
_OUT_OF_SCOPE: tuple[str, ...] = (
    "`lib/afml/gates.py` advancement-gate thresholds (LOCK-027 section 7: no hand-rolled gate literals)",
    "`models/registry.yaml` (no advancement-tier changes; the registry writer is the only path)",
    "`agents/swarm/**`",
    "`infra/**`",
    "`ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`",
)

_VERDICT_RE = re.compile(r"\*\*Verdict:\*\*\s*\**\s*(FAIL|CONCERNS|PASS)\b", re.IGNORECASE)
_VERDICT_BODY_RE = re.compile(r"VERDICT:\s*\**\s*(FAIL|PASS|CONCERNS)\b", re.IGNORECASE)
_CORRELATION_LABEL_RE = re.compile(r"\*\*Correlation id:\*\*\s*(CAMP-[0-9A-Za-z]+)", re.IGNORECASE)
_CAMP_RE = re.compile(r"\bCAMP-[0-9a-fA-F]{6,}\b")
_EDGE_SLUG_RE = re.compile(r"\bEDGE-\d+-[a-z][a-z0-9-]*")
_EDGE_BARE_RE = re.compile(r"\bEDGE-\d+\b")
_REVIEWER_FILE_RE = re.compile(r"^BOARD-(auditor|tester|risk)-", re.IGNORECASE)
_REVIEWER_H1_RE = re.compile(r"(?i)board review[^\n]*?\b(auditor|tester|risk)\b")
_LOCK_RE = re.compile(r"\bLOCK-\d+\b")
_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
_NUM_ITEM_RE = re.compile(r"^[ \t]*(\d{1,2})\.[ \t]+(.*)$")
_LOCK_FILE_RE = re.compile(r"^LOCK-(\d+)", re.IGNORECASE)

# Headers that introduce a reviewer's numbered prescription list. The Board is
# not perfectly uniform: tester writes "What I need before I will run a
# reproduction:", auditor "Required fixes for PASS:", risk "Required fixes
# before re-review"; older audits used "Recommendations". Match all of them,
# whether rendered as a markdown header (##) or a bold pseudo-header (**...**).
_PRESCRIPTION_HEADER_RE = re.compile(
    r"(?im)^[ \t]*(?:#{1,6}[ \t]*)?\*{0,2}[ \t]*"
    r"(?:what i need before|required fixes|required changes|"
    r"fixes required|recommendations|action items)[^\n]*$"
)

_PATH_EXTENSIONS = (".py", ".yaml", ".yml", ".json", ".md", ".parquet", ".toml", ".cfg", ".sh")


@dataclass(frozen=True)
class BoardVerdict:
    """One parsed ``BOARD-<reviewer>-*.md`` audit file.

    ``verdict`` is the audit's canonical top-line ``**Verdict:**`` value (see the
    module docstring on why the body ``VERDICT:`` line does not override it).
    ``correlation_id`` may be empty: not every reviewer stamps the campaign id
    (the risk reviewer routinely omits it), so grouping falls back to ``edge_id``.
    """

    audit_path: Path
    reviewer: str  # "auditor" | "tester" | "risk" | "unknown"
    verdict: str  # "FAIL" | "CONCERNS" | "PASS"
    correlation_id: str
    edge_id: str
    prescriptions: tuple[str, ...]
    cited_files: tuple[str, ...]
    cited_locks: tuple[str, ...]
    severity: str  # "BLOCKING" if verdict == FAIL else "ADVISORY"


@dataclass(frozen=True)
class WorkOrder:
    """The synthesized, cross-reviewer fix order for one campaign."""

    correlation_id: str
    edge_id: str
    severity: str  # BLOCKING (FAIL, no PASS) | CONCERNS (split FAIL+PASS) | ADVISORY (no FAIL)
    consensus: str  # human-readable tally, e.g. "1 FAIL / 2 CONCERNS / 0 PASS (3 reviewers)"
    headline: str
    verdicts: tuple[tuple[str, str], ...]  # (reviewer, verdict) in canonical order
    prescriptions: tuple[tuple[str, str], ...]  # (reviewer, text), FAIL-reviewer first
    cited_files: tuple[str, ...]
    cited_locks: tuple[str, ...]
    audit_names: tuple[tuple[str, str], ...]  # (reviewer, audit basename)


@dataclass(frozen=True)
class RoutedResult:
    """The outcome of routing one campaign to a draft Lead prompt."""

    correlation_id: str
    prompt_path: Path
    severity: str
    workorder: WorkOrder
    sentinel_path: Path | None = None


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def _repo_relative(raw: str) -> str:
    """Strip a ``file://`` scheme and any absolute repo prefix to a repo path."""
    token = raw.strip()
    if token.startswith("file://"):
        token = token[len("file://") :]
    marker = "/optionsrr/"
    if marker in token:
        token = token.split(marker, 1)[1]
    return token.lstrip("/")


def _looks_like_path(token: str) -> bool:
    if not token or " " in token or token.startswith(("http://", "https://", "@")):
        return False
    if "/" in token:
        return True
    return token.lower().endswith(_PATH_EXTENSIONS)


def _dedup(items: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        if it and it not in seen:
            seen.add(it)
            out.append(it)
    return tuple(out)


def _parse_verdict(text: str) -> str | None:
    m = _VERDICT_RE.search(text)
    if m:
        return m.group(1).upper()
    m = _VERDICT_BODY_RE.search(text)
    if m:
        return m.group(1).upper()
    return None


def _parse_reviewer(path: Path, text: str) -> str:
    m = _REVIEWER_FILE_RE.match(path.name)
    if m:
        return m.group(1).lower()
    m = _REVIEWER_H1_RE.search(text)
    if m:
        return m.group(1).lower()
    return "unknown"


def _parse_correlation_id(text: str) -> str:
    m = _CORRELATION_LABEL_RE.search(text)
    if m:
        return m.group(1)
    m = _CAMP_RE.search(text)
    return m.group(0) if m else ""


def _parse_edge_id(text: str) -> str:
    m = _EDGE_SLUG_RE.search(text)
    if m:
        return m.group(0)
    m = _EDGE_BARE_RE.search(text)
    return m.group(0) if m else ""


def _parse_cited_files(text: str) -> tuple[str, ...]:
    out: list[str] = []
    for raw in _BACKTICK_RE.findall(text):
        token = _repo_relative(raw)
        if _looks_like_path(token):
            out.append(token)
    return _dedup(tuple(out))


def _is_section_boundary(line: str) -> bool:
    s = line.strip()
    if s.startswith("#") or s == "---":
        return True
    return s.startswith("**") and s.endswith("**")


def _clean_prescription(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# Roots the rendered allow-list must never include: the out-of-scope surfaces and
# the read-only evidence trail (audits / reports / artifacts under optionsr_logs).
_ALLOW_LIST_DENY_PREFIXES = (
    "models/registry",
    "agents/",
    "infra/",
    "lib/afml/",
    "optionsr_logs/",
)


def _render_allow_list(cited_files: tuple[str, ...]) -> list[str]:
    """Filter ``cited_files`` to the actionable edit targets for the prompt.

    Drops glob patterns and the out-of-scope / evidence roots a fix must not edit,
    so the rendered Three-group allow-list never contradicts the Out-of-scope list.
    """
    keep: list[str] = []
    for f in cited_files:
        if "*" in f or "registry.yaml" in f or f.startswith(_ALLOW_LIST_DENY_PREFIXES):
            continue
        keep.append(f)
    return keep


def _parse_prescriptions(text: str) -> tuple[str, ...]:
    """Extract the numbered list under the first prescription header."""
    m = _PRESCRIPTION_HEADER_RE.search(text)
    if not m:
        return ()
    newline = text.find("\n", m.end())
    block = text[newline + 1 :] if newline != -1 else ""

    items: list[str] = []
    current: list[str] = []
    for raw in block.splitlines():
        line = raw.rstrip()
        num = _NUM_ITEM_RE.match(line)
        if num:
            if current:
                items.append(_clean_prescription(" ".join(current)))
                current = []
            current.append(num.group(2).strip())
            continue
        if line.strip() == "":
            if current:
                items.append(_clean_prescription(" ".join(current)))
                current = []
            continue
        if _is_section_boundary(line):
            break
        if current:
            current.append(line.strip())  # continuation of the current item
        elif items:
            break  # a fresh paragraph after the list -> the list is done
        # else: preamble before the first numbered item -> ignore
    if current:
        items.append(_clean_prescription(" ".join(current)))
    return tuple(it for it in items if it)


def parse_board_audit(path: Path) -> BoardVerdict | None:
    """Parse a single ``BOARD-*.md`` file. Return ``None`` on unparseable input.

    A file with no recognizable verdict (top-line ``**Verdict:**`` or a body
    ``VERDICT:`` line) is treated as garbled so a malformed audit never crashes
    the daemon -- it is skipped, not routed.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    verdict = _parse_verdict(text)
    if verdict is None:
        return None
    return BoardVerdict(
        audit_path=path,
        reviewer=_parse_reviewer(path, text),
        verdict=verdict,
        correlation_id=_parse_correlation_id(text),
        edge_id=_parse_edge_id(text),
        prescriptions=_parse_prescriptions(text),
        cited_files=_parse_cited_files(text),
        cited_locks=_dedup(tuple(_LOCK_RE.findall(text))),
        severity="BLOCKING" if verdict == "FAIL" else "ADVISORY",
    )


def _parse_dir(audit_dir: Path) -> list[BoardVerdict]:
    if not audit_dir.is_dir():
        return []
    verdicts: list[BoardVerdict] = []
    # Sort by mtime so that, within a reviewer, the newest audit wins on collision.
    for path in sorted(audit_dir.glob("BOARD-*.md"), key=lambda p: p.stat().st_mtime):
        parsed = parse_board_audit(path)
        if parsed is not None:
            verdicts.append(parsed)
    return verdicts


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def group_campaigns(verdicts: list[BoardVerdict]) -> dict[str, dict[str, BoardVerdict]]:
    """Group parsed audits into ``{campaign_key: {reviewer: verdict}}``.

    Audits carrying a ``correlation_id`` seed the groups; audits that omit it
    (e.g. the risk reviewer) attach to the group that shares their ``edge_id``,
    falling back to a stand-alone group keyed by ``edge_id`` (or the file path)
    when no campaign-id-bearing sibling exists.
    """
    groups: dict[str, dict[str, BoardVerdict]] = {}
    edge_to_key: dict[str, str] = {}

    for v in verdicts:
        if not v.correlation_id:
            continue
        groups.setdefault(v.correlation_id, {})[v.reviewer] = v
        if v.edge_id:
            edge_to_key.setdefault(v.edge_id, v.correlation_id)

    for v in verdicts:
        if v.correlation_id:
            continue
        key = edge_to_key.get(v.edge_id) if v.edge_id else None
        if key is None:
            key = v.edge_id or str(v.audit_path)
            if v.edge_id:
                edge_to_key.setdefault(v.edge_id, key)
        groups.setdefault(key, {})[v.reviewer] = v

    return groups


def aggregate_campaign(audit_dir: Path, correlation_id: str) -> dict[str, BoardVerdict]:
    """All reviewer verdicts for one campaign, keyed by reviewer.

    ``correlation_id`` may be a ``CAMP-*`` id or an ``EDGE-*`` id (the campaign's
    reviewers are matched on either).
    """
    groups = group_campaigns(_parse_dir(audit_dir))
    if correlation_id in groups:
        return groups[correlation_id]
    for members in groups.values():
        if any(v.edge_id == correlation_id for v in members.values()):
            return members
    return {}


def _campaign_key(verdicts: dict[str, BoardVerdict]) -> str:
    for v in verdicts.values():
        if v.correlation_id:
            return v.correlation_id
    for v in verdicts.values():
        if v.edge_id:
            return v.edge_id
    return ""


# --------------------------------------------------------------------------- #
# Synthesis
# --------------------------------------------------------------------------- #
def synthesize_workorder(verdicts: dict[str, BoardVerdict]) -> WorkOrder | None:
    """Fold the reviewer verdicts into a single fix order.

    - Any ``FAIL`` -> ``BLOCKING`` work order.
    - No ``FAIL`` (all CONCERNS, or a CONCERNS/PASS mix) -> ``ADVISORY``.
    - Unanimous ``PASS`` -> ``None`` (nothing to route).

    Prescriptions are ordered FAIL-reviewer-first so prescription #1 (the root
    cause) is the blocking reviewer's lead ask.
    """
    if not verdicts:
        return None
    members = list(verdicts.values())
    labels = [v.verdict for v in members]
    if all(x == "PASS" for x in labels):
        return None

    n_fail = labels.count("FAIL")
    n_pass = labels.count("PASS")
    n_concerns = labels.count("CONCERNS")
    # Three-tier consensus (handoff section 1): all-FAIL (or FAIL with no PASS) is a
    # clean BLOCKING reject; a board SPLIT between a hard FAIL and a full PASS is not
    # a clean block, so it routes as CONCERNS with an explicit split note; no FAIL at
    # all (all CONCERNS, or a CONCERNS/PASS mix) is ADVISORY.
    if n_fail and n_pass:
        severity = "CONCERNS"
    elif n_fail:
        severity = "BLOCKING"
    else:
        severity = "ADVISORY"
    ordered = sorted(
        members,
        key=lambda v: (_VERDICT_RANK.get(v.verdict, 9), _REVIEWER_RANK.get(v.reviewer, 9)),
    )
    by_role = sorted(members, key=lambda v: _REVIEWER_RANK.get(v.reviewer, 9))

    prescriptions = tuple((v.reviewer, p) for v in ordered for p in v.prescriptions)
    cited_files = _dedup(tuple(f for v in ordered for f in v.cited_files))
    cited_locks = _dedup(tuple(lk for v in ordered for lk in v.cited_locks))
    correlation_id = next((v.correlation_id for v in ordered if v.correlation_id), "")
    edge_id = next((v.edge_id for v in ordered if v.edge_id), "")

    consensus = (
        f"{n_fail} FAIL / {n_concerns} CONCERNS / {n_pass} PASS "
        f"({len(members)} reviewer{'s' if len(members) != 1 else ''})"
    )
    headline = f"[{severity}] {edge_id or 'edge'} board review {_EM} {consensus}"

    return WorkOrder(
        correlation_id=correlation_id,
        edge_id=edge_id,
        severity=severity,
        consensus=consensus,
        headline=headline,
        verdicts=tuple((v.reviewer, v.verdict) for v in by_role),
        prescriptions=prescriptions,
        cited_files=cited_files,
        cited_locks=cited_locks,
        audit_names=tuple((v.reviewer, v.audit_path.name) for v in by_role),
    )


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #
def _pr_id(workorder: WorkOrder) -> str:
    return workorder.correlation_id or workorder.edge_id or "campaign"


def _next_free_lock(decisions_dir: Path) -> int:
    """The next free LOCK number = max existing + 1 (1 if none / dir missing)."""
    if not decisions_dir.is_dir():
        return 1
    nums: list[int] = []
    for path in decisions_dir.glob("LOCK-*.md"):
        m = _LOCK_FILE_RE.match(path.name)
        if m:
            nums.append(int(m.group(1)))
    return max(nums) + 1 if nums else 1


def _lock_line(next_lock: int | None) -> str:
    if next_lock is None:
        return (
            "**LOCK:** none expected (additive fix). If a deliverable amends a public "
            "contract, claim the next free `optionsr_logs/decisions/LOCK-NNN_*.md`."
        )
    return (
        f"**LOCK:** LOCK-{next_lock:03d} (auto-claimed next free; only if a deliverable "
        "amends a public contract -- verify against `optionsr_logs/decisions/` before writing)."
    )


def render_lead_prompt_text(
    workorder: WorkOrder,
    *,
    next_lock: int | None = None,
    generated_at: str | None = None,
) -> str:
    """Render the draft Lead prompt to a string (the pure renderer)."""
    pr_id = _pr_id(workorder)
    lines: list[str] = []

    # 1. Title
    lines.append(f"# PR-AUTO-{pr_id} {_EM} {workorder.headline}")
    lines.append("")

    # 2. Role / LOCK / Depends-on
    lines.append("**Role:** Lead-Strategy (autonomous, headless).")
    lines.append(_lock_line(next_lock))
    lines.append(
        "**Depends on:** the campaign artifact + the three Board audits cited below "
        "(read all three in full before writing code)."
    )
    lines.append("")
    lines.append(
        "> Auto-generated by `optionsr.agents.research.autoroute` from the Board "
        "verdicts. This is a DRAFT for operator review -- nothing dispatches until a "
        'human fires the standard "Read and execute ..." line.'
    )
    lines.append("")

    # 3. Trigger
    lines.append("## Trigger")
    lines.append("")
    lines.append(
        f"Three-reviewer Board returned **{workorder.consensus}** on campaign "
        f"`{workorder.correlation_id or workorder.edge_id}` "
        f"(edge `{workorder.edge_id or 'unknown'}`)."
    )
    lines.append("")
    if workorder.severity == "CONCERNS":
        # The spec's "explicit consensus block" for a split (FAIL + PASS) board.
        lines.append(
            "> Board consensus is SPLIT: at least one reviewer returned FAIL and at least "
            "one returned PASS. Reconcile the disagreement before acting -- treat neither "
            "extreme as the consensus."
        )
        lines.append("")
    lines.append("| Reviewer | Verdict |")
    lines.append("|---|---|")
    for reviewer, verdict in workorder.verdicts:
        lines.append(f"| {reviewer} | {verdict} |")
    lines.append("")
    lines.append("Cited audits:")
    lines.append("")
    for reviewer, name in workorder.audit_names:
        lines.append(f"- {reviewer}: `optionsr_logs/audits/{name}`")
    lines.append("")

    # 4. Root cause (provisional)
    lines.append("## Root cause (provisional)")
    lines.append("")
    if workorder.prescriptions:
        first_reviewer, first_text = workorder.prescriptions[0]
        lines.append(f"> {first_text}")
        lines.append("")
        lines.append(
            f"(Board prescription #1, cited verbatim from the {first_reviewer} reviewer. "
            "Verify against the linked audits before treating as the confirmed cause.)"
        )
    else:
        lines.append(
            "_The Board did not emit a structured prescription list; read the cited "
            "audits and state the root cause before writing code._"
        )
    lines.append("")

    # 5. Required deliverables
    lines.append("## Required deliverables")
    lines.append("")
    if workorder.prescriptions:
        for i, (reviewer, text) in enumerate(workorder.prescriptions, start=1):
            lines.append(f"{i}. [{reviewer}] {text}")
    else:
        lines.append("1. Address the concerns raised in the cited Board audits.")
    lines.append("")

    # 6. Out of scope
    lines.append("## Out of scope")
    lines.append("")
    for item in _OUT_OF_SCOPE:
        lines.append(f"- {item}")
    lines.append("")

    # 7. Three-group invariants
    lines.append("## Three-group invariants")
    lines.append("")
    allow_list = _render_allow_list(workorder.cited_files)
    if allow_list:
        files = ", ".join(f"`{f}`" for f in allow_list)
        lines.append(f"- Allow-list edits (derived from the files the Board cited): {files}.")
    else:
        lines.append(
            "- Allow-list edits: confine changes to the sleeve/signal/indicator files "
            "named in the cited audits; do not widen scope."
        )
    lines.append(
        "- No edits to `lib/afml/**`, `models/registry.yaml`, `agents/swarm/**`, or `infra/**`."
    )
    lines.append(
        "- Any change to a public function signature in `lib/afml/` requires a "
        "`@stable_contract` reference in `contracts.py`."
    )
    if workorder.cited_locks:
        locks = ", ".join(f"`{lk}`" for lk in workorder.cited_locks)
        lines.append(f"- LOCK references named by the Board: {locks}.")
    lines.append("")

    # 8. Ship-rule reminders
    lines.append("## Ship-rule reminders")
    lines.append("")
    lines.append("- NO `Co-Authored-By: Claude` in commits or PR body.")
    lines.append("- NO Claude-generated footer in commits or PR.")
    lines.append('- Use "advancement gate" / "LOCK-N gate" only -- never the 8-letter p-word.')
    lines.append("- Squash-merge after operator approval (do not self-merge).")
    lines.append("")

    # Required PR body sections (mirrors the human exemplar; aids the Lead).
    lines.append("## Required PR body sections")
    lines.append("")
    lines.append("1. **Cause** (cite the three Board audits above).")
    lines.append("2. **Fix** (one paragraph per deliverable).")
    lines.append("3. **Evidence** (before/after metrics or test output proving the fix).")
    lines.append("4. **Test output** (pytest + import-linter).")
    lines.append("")

    # 9. Acceptance gate
    lines.append("## Acceptance gate")
    lines.append("")
    if workorder.prescriptions:
        for i, (reviewer, text) in enumerate(workorder.prescriptions, start=1):
            short = text if len(text) <= 90 else text[:87] + "..."
            lines.append(f"- [ ] Deliverable {i} addressed [{reviewer}]: {short}")
    lines.append("- [ ] All tests pass.")
    lines.append("- [ ] Ship-rule hook green (no promotion language; no Claude trailer/footer).")
    lines.append("- [ ] No edits outside the allow-list.")
    lines.append("- [ ] PR opened against main, not self-merged.")
    lines.append("")

    # 10. Reference campaign / edge report
    lines.append("## Reference campaign / edge report")
    lines.append("")
    lines.append(f"- Campaign correlation id: `{workorder.correlation_id or workorder.edge_id}`")
    lines.append(f"- Edge: `{workorder.edge_id or 'unknown'}`")
    artifact = next(
        (f for f in workorder.cited_files if "artifacts/" in f and f.endswith(".json")), ""
    )
    if artifact:
        lines.append(f"- Campaign artifact: `{artifact}`")
    if workorder.edge_id:
        lines.append(f"- Edge report: `optionsr_logs/reports/{workorder.edge_id}_*.md` (latest)")
    lines.append("- Board audits: " + ", ".join(f"`{n}`" for _, n in workorder.audit_names) + ".")
    if generated_at:
        lines.append("")
        lines.append(f"*Auto-generated: {generated_at}*")

    return "\n".join(lines) + "\n"


def render_lead_prompt(
    workorder: WorkOrder,
    *,
    output_dir: Path,
    next_lock: int | None = None,
    generated_at: str | None = None,
) -> Path:
    """Render the draft Lead prompt and write it to ``output_dir``.

    Returns the path ``<output_dir>/PR-AUTO-<id>_Lead_prompt.md``.
    """
    text = render_lead_prompt_text(workorder, next_lock=next_lock, generated_at=generated_at)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"PR-AUTO-{_pr_id(workorder)}_Lead_prompt.md"
    path.write_text(text, encoding="utf-8")
    return path


# --------------------------------------------------------------------------- #
# State + routing
# --------------------------------------------------------------------------- #
def _load_state(state_path: Path) -> dict[str, dict[str, object]]:
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"routed": {}}
    if not isinstance(data, dict):
        return {"routed": {}}
    routed = data.get("routed")
    if not isinstance(routed, dict):
        data["routed"] = {}
    return data


def _save_state(state_path: Path, state: dict[str, dict[str, object]]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def _log(activity_root: Path | None, event: str, correlation_id: str, **fields: object) -> None:
    try:
        log_activity(
            event,
            domain=ACTIVITY_DOMAIN,
            env=ACTIVITY_ENV,
            actor=ACTIVITY_ACTOR,
            correlation_id=correlation_id or "unknown",
            activity_root=activity_root,
            **fields,
        )
    except Exception:  # observability must never crash routing
        pass


def route_campaign(
    verdicts: dict[str, BoardVerdict],
    *,
    output_dir: Path,
    state_path: Path,
    activity_root: Path | None = None,
    next_lock: int | None = None,
    generated_at: str | None = None,
    auto_dispatch: bool = False,
) -> RoutedResult | None:
    """Route one campaign's verdicts to a draft Lead prompt (idempotent).

    Returns ``None`` when the campaign is unanimous PASS or has already been
    routed (a prompt is emitted at most once per campaign key).
    """
    key = _campaign_key(verdicts)
    state = _load_state(state_path)
    routed = state["routed"]
    if key in routed:
        return None

    workorder = synthesize_workorder(verdicts)
    if workorder is None:
        routed[key] = {"status": "skipped_unanimous_pass"}
        _save_state(state_path, state)
        _log(activity_root, "autoroute.skipped_unanimous_pass", key)
        return None

    prompt_path = render_lead_prompt(
        workorder, output_dir=output_dir, next_lock=next_lock, generated_at=generated_at
    )

    sentinel_path: Path | None = None
    if auto_dispatch:
        sentinel_path = output_dir / f"PR-AUTO-{_pr_id(workorder)}.READY_TO_DISPATCH"
        sentinel_path.write_text(
            f"{workorder.correlation_id or workorder.edge_id}\n{prompt_path}\n",
            encoding="utf-8",
        )

    reviewers = [r for r, _ in workorder.verdicts]
    routed[key] = {
        "status": "routed",
        "severity": workorder.severity,
        "prompt_path": str(prompt_path),
        "reviewers": reviewers,
    }
    _save_state(state_path, state)
    _log(
        activity_root,
        "autoroute.prompt_written",
        key,
        severity=workorder.severity,
        edge=workorder.edge_id,
        prompt_path=str(prompt_path),
        reviewers=reviewers,
        auto_dispatch=auto_dispatch,
    )
    return RoutedResult(
        correlation_id=key,
        prompt_path=prompt_path,
        severity=workorder.severity,
        workorder=workorder,
        sentinel_path=sentinel_path,
    )


def scan_once(
    audit_dir: Path,
    *,
    output_dir: Path,
    state_path: Path,
    activity_root: Path | None = None,
    decisions_dir: Path | None = None,
    auto_dispatch: bool = False,
    generated_at: str | None = None,
) -> list[RoutedResult]:
    """One pass over ``audit_dir``: route every not-yet-routed campaign.

    Returns only the NEW routes from this pass (already-routed and unanimous-PASS
    campaigns yield nothing), so re-running on an unchanged dir produces no files.
    """
    next_lock = _next_free_lock(decisions_dir) if decisions_dir is not None else None
    groups = group_campaigns(_parse_dir(audit_dir))
    results: list[RoutedResult] = []
    for members in groups.values():
        result = route_campaign(
            members,
            output_dir=output_dir,
            state_path=state_path,
            activity_root=activity_root,
            next_lock=next_lock,
            generated_at=generated_at,
            auto_dispatch=auto_dispatch,
        )
        if result is not None:
            results.append(result)
    return results


def run_watch(
    audit_dir: Path,
    *,
    output_dir: Path,
    state_path: Path,
    activity_root: Path | None = None,
    decisions_dir: Path | None = None,
    poll_seconds: int = DEFAULT_POLL_SECONDS,
    auto_dispatch: bool = False,
    max_iterations: int | None = None,
) -> int:
    """Poll ``audit_dir`` every ``poll_seconds`` and route new Board triplets.

    ``max_iterations`` bounds the loop for tests; ``None`` runs until interrupted.
    The watcher never execs a process -- ``auto_dispatch`` only drops a sentinel
    file an operator-side scheduler may pick up.
    """
    routed_total = 0
    iteration = 0
    while max_iterations is None or iteration < max_iterations:
        try:
            results = scan_once(
                audit_dir,
                output_dir=output_dir,
                state_path=state_path,
                activity_root=activity_root,
                decisions_dir=decisions_dir,
                auto_dispatch=auto_dispatch,
            )
        except Exception as exc:  # a bad poll must not kill the daemon
            _log(activity_root, "autoroute.scan_failed", "unknown", error=str(exc))
            results = []
        for result in results:
            routed_total += 1
            print(
                f"autoroute: routed {result.correlation_id} "
                f"[{result.severity}] -> {result.prompt_path}"
            )
        iteration += 1
        if max_iterations is not None and iteration >= max_iterations:
            break
        try:
            time.sleep(poll_seconds)
        except KeyboardInterrupt:
            print("autoroute: stopped")
            break
    return routed_total


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m optionsr.agents.research.autoroute",
        description="Render a draft Lead prompt from Board audit verdicts (PR-AUTOROUTE-032).",
    )
    parser.add_argument(
        "--campaign",
        help="campaign correlation id (CAMP-...) or edge id (EDGE-...) to route",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the prompt to the handoffs dir (default: print to stdout)",
    )
    parser.add_argument(
        "--daemon",
        action="store_true",
        help="run the polling watcher over the audits dir",
    )
    parser.add_argument("--audit-dir", default=None, help="override the audits dir")
    parser.add_argument("--output-dir", default=None, help="override the handoffs output dir")
    parser.add_argument(
        "--lock-number",
        type=int,
        default=None,
        help="LOCK number to render (default: next free in optionsr_logs/decisions/)",
    )
    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=DEFAULT_POLL_SECONDS,
        help="daemon poll interval in seconds",
    )
    parser.add_argument(
        "--auto-dispatch",
        action="store_true",
        help="also write a .READY_TO_DISPATCH sentinel (default off; env AUTOROUTE_AUTO_DISPATCH)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    audit_dir = Path(args.audit_dir) if args.audit_dir else _REPO_ROOT / "optionsr_logs" / "audits"
    output_dir = (
        Path(args.output_dir) if args.output_dir else _REPO_ROOT / "optionsr_logs" / "handoffs"
    )
    decisions_dir = _REPO_ROOT / "optionsr_logs" / "decisions"
    state_path = _REPO_ROOT / "optionsr_logs" / "autoroute_state.json"
    activity_root = _REPO_ROOT / "optionsr_logs" / "activity"
    auto_dispatch = args.auto_dispatch or os.environ.get(
        "AUTOROUTE_AUTO_DISPATCH", "0"
    ).strip().lower() in ("1", "true", "yes")

    if args.daemon:
        print(
            f"autoroute: watching {audit_dir} every {args.poll_seconds}s "
            f"(auto_dispatch={auto_dispatch})"
        )
        run_watch(
            audit_dir,
            output_dir=output_dir,
            state_path=state_path,
            activity_root=activity_root,
            decisions_dir=decisions_dir,
            poll_seconds=args.poll_seconds,
            auto_dispatch=auto_dispatch,
        )
        return 0

    if not args.campaign:
        print("autoroute: --campaign CAMP-<id> is required (or --daemon)", file=sys.stderr)
        return 2

    verdicts = aggregate_campaign(audit_dir, args.campaign)
    if not verdicts:
        print(
            f"autoroute: no board audits found for {args.campaign} in {audit_dir}",
            file=sys.stderr,
        )
        return 1

    workorder = synthesize_workorder(verdicts)
    if workorder is None:
        print(f"autoroute: {args.campaign} is unanimous PASS -- no work order needed")
        return 0

    next_lock = args.lock_number if args.lock_number is not None else _next_free_lock(decisions_dir)
    if args.write:
        path = render_lead_prompt(workorder, output_dir=output_dir, next_lock=next_lock)
        _log(
            activity_root,
            "autoroute.prompt_written",
            workorder.correlation_id or workorder.edge_id,
            severity=workorder.severity,
            prompt_path=str(path),
            via="cli",
        )
        print(f"autoroute: wrote {path}")
    else:
        sys.stdout.write(render_lead_prompt_text(workorder, next_lock=next_lock))
    return 0


if __name__ == "__main__":
    sys.exit(main())
