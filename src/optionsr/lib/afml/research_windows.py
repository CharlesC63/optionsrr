"""Fail-loud loader for ``config/research_windows.yaml`` (the confirmatory window).

**Why this file exists.** ``windows.DEFAULT_OOS_SPAN_DAYS = 365`` was a code
literal, and ``power.LIVE_OOS_SPAN_YEARS`` was a SECOND literal manually
mirrored from it (``power.py`` may not import ``optionsr.agents.research`` —
LOCK-007's one-way layer chain puts ``optionsr.agents`` above ``optionsr.lib``,
so the coupling was maintained by hand and pinned only by a test). Per
LOCK-052 D4.2 (empirical parameters live in versioned config, changed by
ordinary PR with a measured before/after) and LOCK-027 §7 (a gate-reaching
constant is never a code literal), the value now lives ONCE in
``config/research_windows.yaml`` and both consumers derive it from here:

* ``optionsr.agents.research.windows`` (``derive_windows`` /
  ``resolve_windows``) — the standing loop's discovery/OOS layout. ``agents``
  importing ``lib`` is the legal direction, so the loader lives HERE, at the
  bottom of the layer chain, rather than next to its primary consumer.
* ``optionsr.lib.afml.power`` (``LIVE_OOS_SPAN_DAYS`` /
  ``LIVE_OOS_SPAN_YEARS``) — the Type-II harness's "live OOS window" block.

**Fail-loud, no fallback.** A missing, unreadable, malformed or wrongly-typed
config RAISES :class:`ResearchWindowsConfigError`. There is deliberately no
default-value fallback: the defect this re-siting repairs is a silently
hardcoded window (LOCK-052 D4.5 names the 1-year confirmatory window UNDER
REVIEW), and a fallback would reinstate exactly that the moment the config went
missing. Contrast ``generated_manifest.load_aggregation_rule``, whose fail-SAFE
default is legitimate because its failure direction is conservative; here no
direction is conservative — a too-short window passes noise (LOCK-027 am-001
§6 N2), a silently-lengthened one would move every campaign's window without a
ratified before/after.

This module changes no window value: the shipped config carries the same 365
the retired literal carried, byte-identical behaviour. Moving the number is the
operator's act in the config file, by ordinary ratified PR (LOCK-040 §D6.1).
"""

from __future__ import annotations

from pathlib import Path

__all__ = [
    "RESEARCH_WINDOWS_CONFIG_PATH",
    "RESEARCH_WINDOWS_SCHEMA_VERSION",
    "ResearchWindowsConfigError",
    "load_oos_span_days",
]

#: The schema this loader understands. A config stamped with any other version
#: fails LOUD — schema evolution requires touching loader and file together.
RESEARCH_WINDOWS_SCHEMA_VERSION = 1

#: src/optionsr/lib/afml/research_windows.py ->
#: parents[0]=afml [1]=lib [2]=optionsr [3]=src [4]=repo root.
RESEARCH_WINDOWS_CONFIG_PATH: Path = (
    Path(__file__).resolve().parents[4] / "config" / "research_windows.yaml"
)


class ResearchWindowsConfigError(RuntimeError):
    """``config/research_windows.yaml`` is missing/unreadable/invalid.

    The confirmatory-window span cannot be honestly resolved, so the caller
    must not run — there is no code-literal fallback by design (LOCK-052 D4.2;
    see the module docstring for why no failure direction is conservative).
    """


def load_oos_span_days(config_path: Path | str | None = None) -> int:
    """The confirmatory (delta-1 OOS) window span, in CALENDAR days (fail-loud).

    Reads ``oos_span_days`` from ``config/research_windows.yaml`` (or the
    supplied ``config_path``). The value is a positive integer count of
    calendar days — calendar because ``windows.derive_windows`` lays the OOS
    window out in calendar dates and the R10 embargo inequalities are
    calendar-day bounds.

    Raises:
        ResearchWindowsConfigError: file missing or unreadable, YAML malformed,
            top level not a mapping, ``schema_version`` missing or not
            :data:`RESEARCH_WINDOWS_SCHEMA_VERSION`, ``oos_span_days`` missing,
            not an integer (bools rejected; a float like ``365.0`` rejected —
            a day count is a count), or not positive.
    """
    path = Path(config_path) if config_path is not None else RESEARCH_WINDOWS_CONFIG_PATH
    if not path.is_file():
        raise ResearchWindowsConfigError(
            f"research-windows config {path} is missing — cannot resolve oos_span_days "
            f"(LOCK-052 D4.2: no code-literal fallback)"
        )
    import yaml

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ResearchWindowsConfigError(
            f"research-windows config {path} is unreadable/malformed: {exc}"
        ) from exc
    if not isinstance(raw, dict):
        raise ResearchWindowsConfigError(f"research-windows config {path} is not a mapping")
    schema = raw.get("schema_version")
    if schema != RESEARCH_WINDOWS_SCHEMA_VERSION:
        raise ResearchWindowsConfigError(
            f"research-windows config {path}: schema_version must be "
            f"{RESEARCH_WINDOWS_SCHEMA_VERSION}, got {schema!r}"
        )
    if "oos_span_days" not in raw:
        raise ResearchWindowsConfigError(
            f"research-windows config {path}: required key 'oos_span_days' is missing"
        )
    value = raw["oos_span_days"]
    if isinstance(value, bool) or not isinstance(value, int):
        raise ResearchWindowsConfigError(
            f"research-windows config {path}: oos_span_days must be an integer "
            f"count of calendar days, got {value!r} ({type(value).__name__})"
        )
    if value <= 0:
        raise ResearchWindowsConfigError(
            f"research-windows config {path}: oos_span_days must be > 0, got {value}"
        )
    return int(value)
