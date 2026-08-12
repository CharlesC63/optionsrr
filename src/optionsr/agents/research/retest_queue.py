"""The retest queue — FAIL-PROVISIONAL (data coverage) parking (PR-DATA-TRUST-048).

When the deterministic gate FAILs a campaign whose windows overlap KNOWN data
gaps (``data_coverage.windows_fully_covered``), the loop parks the edge here
instead of burying it: the verdict was measured on partially-covered data, so it
is an artifact pending retest, not a falsification. The queue is append-only
markdown (``optionsr_logs/research/retest_queue.md``) with one fenced YAML block
per entry so it is both human-readable and machine-parseable.

Provisional is NOT free-to-re-propose: :func:`pending_retest_edge_ids` returns
every entry whose retest condition is NOT yet met against the CURRENT coverage
registry, and the loop folds those into the Hypothesis agent's skip set (the
same mechanism as the cemetery skip). When a harvest PR closes the recorded
gaps in ``config/data_coverage.yaml``, the condition evaluates met and the edge
re-arms automatically on the next cycle — no operator action beyond merging the
harvest. An unparseable entry stays PENDING (fail-safe: never re-run an edge on
unknown coverage state) — its id is recovered from the ``## <edge_id>`` heading
line. Re-arm is fail-CLOSED via ``data_coverage.window_covered``: a condition
dataset the registry has never described (runtime-tripwire-only parks, a
missing registry) is NOT covered, so nothing re-arms by silence.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

from optionsr.agents.research.data_coverage import window_covered

__all__ = [
    "DEFAULT_CAPABILITIES_REGISTRY",
    "append_retest_entry",
    "capability_landed",
    "load_retest_entries",
    "pending_retest_edge_ids",
]

# P0-1(b) pre-commitment (SESSION-27 addendum 6, operator-ruled 2026-08-12):
# capability-conditioned entries re-arm against this operator-merged registry.
# Same CWD-relative default convention as data_coverage.DEFAULT_COVERAGE_REGISTRY.
DEFAULT_CAPABILITIES_REGISTRY = Path("config") / "capabilities.yaml"


def capability_landed(slug: str, *, capabilities_path: Path | None = None) -> bool:
    """True ONLY when the capabilities registry positively records
    ``landed: true`` for ``slug``.

    Every other state — missing file, malformed yaml, non-mapping shapes,
    absent slug, ``landed`` anything but boolean ``True`` — reads NOT landed.
    (PyYAML is YAML 1.1: ``landed: yes``/``on`` ALSO load as boolean True and
    therefore count; ``landed: "true"`` (string) and ``landed: 1`` do not.
    The registry's canonical spelling is ``landed: true``.) Fail-closed by
    construction: a capability lands by explicit operator merge, never by
    silence (the retest-queue re-arm doctrine).
    """
    import yaml

    path = capabilities_path or DEFAULT_CAPABILITIES_REGISTRY
    if not Path(path).is_file():
        return False
    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return False
    if not isinstance(raw, dict):
        return False
    caps = raw.get("capabilities")
    if not isinstance(caps, dict):
        return False
    entry = caps.get(slug)
    return isinstance(entry, dict) and entry.get("landed") is True


_HEADER = """# Retest queue — provisional/deferred FAIL parking

Two entry classes, distinguished by each entry's `stamped` label:

- **FAIL/BLOCKED-PROVISIONAL (data coverage)** — a gate FAIL measured on
  windows overlapping KNOWN data gaps (PR-DATA-TRUST-048;
  `DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md`). Re-arms automatically when
  harvest PRs close the recorded gaps in `config/data_coverage.yaml`.
- **FAIL-DEFERRED (unmanaged variant; P0-1 pre-commitment)** — a
  SYSTEM-campaign gate FAIL (SESSION-27 addendum 6, operator-ruled
  2026-08-12): the verdict falsifies the unmanaged variant only. Re-arms
  ONLY when the operator merges the entry's `capability` slug as
  `landed: true` in `config/capabilities.yaml` (plus any recorded dataset
  conditions) — never automatically.

Entries are NOT cemeteried and NOT re-proposable while their condition is
unmet. The gate verdicts recorded here STAND as measured — this queue
changes their DISPOSITION only. Append-only; entries are retired by the
re-run campaign's own report.
"""

_YAML_BLOCK = re.compile(r"```yaml\n(.*?)```", re.DOTALL)


def append_retest_entry(
    queue_path: Path,
    *,
    edge_id: str,
    sleeve_id: str,
    correlation_id: str,
    verdict: str,
    gaps: list[dict[str, object]],
    condition_datasets: list[str],
    universe: list[str],
    window: tuple[str, str],
    human_condition: str,
    queued_by: str,
    now: datetime,
    stamped: str = "FAIL-PROVISIONAL (data coverage)",
    condition_capability: str | None = None,
) -> Path:
    """Append one provisional entry (creates the queue with its header).

    ``stamped`` is the human-facing disposition label. It defaults to the
    original ``"FAIL-PROVISIONAL (data coverage)"`` (a gate FAIL measured on a
    known gap) so every pre-P3.4 caller is byte-identical; the P3.4 blocked-on-
    data re-entry path passes ``"BLOCKED-PROVISIONAL (data coverage)"`` (an edge
    whose trigger column was absent from the lake — no gate verdict was ever
    measured). The re-arm predicate keys ONLY on ``retest_condition`` (datasets
    x universe x window), never on this label, so both dispositions re-arm by the
    same fail-closed :func:`data_coverage.window_covered` rule.
    """
    import yaml

    queue_path.parent.mkdir(parents=True, exist_ok=True)
    if not queue_path.exists():
        queue_path.write_text(_HEADER, encoding="utf-8")
    payload = {
        "edge_id": edge_id,
        "sleeve_id": sleeve_id,
        "correlation_id": correlation_id,
        "verdict": verdict,
        "stamped": stamped,
        "queued_at": now.date().isoformat(),
        "queued_by": queued_by,
        "gaps": gaps,
        "retest_condition": {
            "datasets": list(condition_datasets),
            "universe": list(universe),
            "window": [window[0], window[1]],
            "human": human_condition,
        },
    }
    if condition_capability is not None:
        # P0-1(b): the entry re-arms only when this capability is positively
        # recorded landed (capability_landed) — AND any datasets above are
        # covered. Absent for every pre-P0-1b caller: payload byte-identical.
        payload["retest_condition"]["capability"] = condition_capability
    block = yaml.safe_dump(payload, sort_keys=False, default_flow_style=False)
    entry = (
        f"\n## {edge_id} — {correlation_id} — queued {now.date().isoformat()}\n\n"
        f"```yaml\n{block}```\n"
    )
    with queue_path.open("a", encoding="utf-8") as fh:
        fh.write(entry)
    return queue_path


def load_retest_entries(queue_path: Path) -> list[dict[str, object]]:
    """Every entry, in file order. An unparseable block becomes a
    ``{"edge_id": <heading id or None>, "parse_error": ...}`` marker — the id
    is recovered from the entry's ``## <edge_id> — ...`` heading line so the
    fail-safe skip (:func:`pending_retest_edge_ids`) survives a corrupted
    block; a block with no heading has no id to skip."""
    if not Path(queue_path).is_file():
        return []
    import yaml

    text = Path(queue_path).read_text(encoding="utf-8")
    entries: list[dict[str, object]] = []
    for match in _YAML_BLOCK.finditer(text):
        heading_id = _preceding_heading_id(text, match.start())
        try:
            payload = yaml.safe_load(match.group(1))
        except yaml.YAMLError as exc:
            entries.append({"edge_id": heading_id, "parse_error": str(exc)})
            continue
        if isinstance(payload, dict):
            entries.append(payload)
        else:
            entries.append({"edge_id": heading_id, "parse_error": "non-mapping yaml block"})
    return entries


def _preceding_heading_id(text: str, block_start: int) -> str | None:
    """The edge id from the closest ``## <edge_id> — ...`` heading above."""
    for line in reversed(text[:block_start].splitlines()):
        if line.startswith("## "):
            head = line[3:].split("—", 1)[0].split("--", 1)[0].strip()
            return head or None
    return None


def pending_retest_edge_ids(
    queue_path: Path,
    *,
    registry_path: Path | None = None,
    capabilities_path: Path | None = None,
    as_of: date | None = None,
) -> list[str]:
    """Edge ids whose retest condition is NOT yet met (the loop SKIPS these).

    Condition-met is exactly :func:`data_coverage.window_covered` over the
    entry's recorded ``retest_condition`` (datasets x universe x window) against
    the CURRENT registry — the same predicate that parked the edge. An entry
    with a missing/unparseable condition stays pending forever (fail-safe:
    a human resolves it; the loop never guesses).
    """
    del as_of  # reserved for future date-conditioned entries; determinism today
    pending: set[str] = set()
    for entry in load_retest_entries(queue_path):
        edge_id = entry.get("edge_id")
        cond = entry.get("retest_condition")
        if not isinstance(edge_id, str) or not edge_id:
            continue  # headingless unparseable block: no id to skip at all
        if "parse_error" in entry or not isinstance(cond, dict):
            pending.add(edge_id)  # unknown coverage state -> stays parked
            continue
        if "capability" in cond:
            # P0-1(b) (SESSION-27 addendum 6): a capability-conditioned entry
            # re-arms ONLY when the registry positively records the capability
            # landed AND any recorded dataset conditions are ALSO met.
            # Fail-closed in every direction: a malformed capability value —
            # including an explicit ``capability: null`` (review adoption: the
            # key's PRESENCE binds; a hand-edited null must not degrade the
            # entry to a plain data condition) — stays parked; an
            # empty-datasets entry with the capability landed is armed (the
            # capability WAS the whole condition).
            capability = cond.get("capability")
            if not isinstance(capability, str) or not capability_landed(
                capability, capabilities_path=capabilities_path
            ):
                pending.add(edge_id)
                continue
            if isinstance(cond.get("datasets"), list) and not cond.get("datasets"):
                continue  # capability landed, no data condition -> armed
            # non-empty (or malformed) datasets fall through to the
            # pre-P0-1b dataset predicate below, unchanged.
        datasets = cond.get("datasets")
        universe = cond.get("universe")
        window = cond.get("window")
        try:
            assert isinstance(datasets, list) and datasets
            assert isinstance(universe, list) and universe
            assert isinstance(window, list) and len(window) == 2
            w = (date.fromisoformat(str(window[0])), date.fromisoformat(str(window[1])))
        except (AssertionError, ValueError):
            pending.add(edge_id)
            continue
        if not window_covered(
            [str(d) for d in datasets],
            [str(t) for t in universe],
            w,
            registry_path=registry_path,
        ):
            pending.add(edge_id)
    return sorted(pending)
