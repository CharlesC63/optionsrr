"""Generator diversification + ensemble-dedup for the discovery arm (R4).

Three deterministic, no-IO/no-network deciders that layer over the existing
generative hypothesis path WITHOUT touching the deterministic gate:

1. :func:`resolve_active_generators` — from a configured slot list, return only
   the models that are ``active`` AND reachable. An Anthropic slot is reachable
   by construction (the agent already holds the key); any NON-Anthropic slot is
   DEFINED-BUT-INACTIVE — it is filtered out unless the operator BOTH flips
   ``active: true`` AND provisions its ``key_env``. So no new vendor endpoint is
   ever constructed or reachable by default (R8-safe): this module only decides
   WHICH already-wired models to call, it never builds a client or names a host.

2. :func:`dedup_across_generators` — fold cross-model twins (two models that
   independently propose the same alias-canonical ``(dataset, column, op)``
   trigger) to one, reusing the EXISTING ``canonical_column_key`` collision
   machinery so the ensemble cannot double-count a trigger. First-admitted wins.

3. The three R4 policy flags — ``fincad_contract_enabled``, ``ensemble_diversify``,
   ``require_pre2007_citation`` — resolved via the repo's env-override > config
   -default pattern (env wins; else config; else the conservative False default),
   so every flag defaults OFF and current behaviour is byte-identical.

Config DATA lives in ``config/generator_diversification.yaml``; a missing/partial
file falls back to the conservative defaults here (two Anthropic slots, every
flag False), mirroring the other research fail-safe loaders.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from optionsr.agents.research.generated_hypothesis import canonical_column_key

__all__ = [
    "DEFAULT_SLOTS",
    "GeneratorDiversificationConfig",
    "GeneratorSlot",
    "dedup_across_generators",
    "ensemble_diversify_enabled",
    "fincad_contract_enabled",
    "load_generator_diversification_config",
    "require_pre2007_citation_enabled",
    "resolve_active_generators",
]


@dataclass(frozen=True)
class GeneratorSlot:
    """One candidate generation model. ``provider`` != 'anthropic' is a
    defined-but-inactive slot: it is only ever called when ``active`` is True AND
    ``key_env`` resolves to a non-empty value at run time."""

    id: str
    provider: str
    model: str
    active: bool = True
    key_env: str = ""


# The conservative fallback roster when the config file is absent/corrupt: the
# two Anthropic models the agent already fails over between (Fable-5 primary,
# Opus fallback). Both active; no non-Anthropic slot is fabricated by default.
DEFAULT_SLOTS: tuple[GeneratorSlot, ...] = (
    GeneratorSlot(id="fable-5", provider="anthropic", model="claude-fable-5", active=True),
    GeneratorSlot(id="opus", provider="anthropic", model="claude-opus-4-8", active=True),
)


@dataclass(frozen=True)
class GeneratorDiversificationConfig:
    """R4 policy DATA (config, not code literals). Every flag defaults OFF."""

    slots: tuple[GeneratorSlot, ...] = field(default_factory=lambda: DEFAULT_SLOTS)
    fincad_contract_enabled: bool = False
    ensemble_diversify: bool = False
    require_pre2007_citation: bool = False


def _slot_from_mapping(raw: Mapping[str, object]) -> GeneratorSlot | None:
    """Parse one config slot; ``None`` on any malformed row (fail-safe skip)."""
    try:
        sid = str(raw["id"]).strip()
        provider = str(raw["provider"]).strip()
        model = str(raw["model"]).strip()
    except (KeyError, TypeError):
        return None
    if not sid or not provider or not model:
        return None
    return GeneratorSlot(
        id=sid,
        provider=provider,
        model=model,
        active=bool(raw.get("active", True)),
        key_env=str(raw.get("key_env", "") or "").strip(),
    )


def load_generator_diversification_config(
    path: Path | None,
) -> GeneratorDiversificationConfig:
    """Load the R4 config; missing/partial/corrupt -> conservative defaults."""
    if path is None or not Path(path).is_file():
        return GeneratorDiversificationConfig()
    import yaml

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return GeneratorDiversificationConfig()
    if not isinstance(raw, dict):
        return GeneratorDiversificationConfig()

    slots_raw = raw.get("generators")
    slots: tuple[GeneratorSlot, ...] = DEFAULT_SLOTS
    if isinstance(slots_raw, list):
        parsed = [
            s for s in (_slot_from_mapping(r) for r in slots_raw if isinstance(r, Mapping)) if s
        ]
        if parsed:
            slots = tuple(parsed)

    return GeneratorDiversificationConfig(
        slots=slots,
        fincad_contract_enabled=bool(raw.get("fincad_contract_enabled", False)),
        ensemble_diversify=bool(raw.get("ensemble_diversify", False)),
        require_pre2007_citation=bool(raw.get("require_pre2007_citation", False)),
    )


def resolve_active_generators(
    slots: Iterable[GeneratorSlot],
    environ: Mapping[str, str],
    key_resolver: object | None = None,
) -> list[GeneratorSlot]:
    """Return only slots that are ``active`` AND reachable, in declared order.

    Reachable == provider is 'anthropic' (the agent already holds that key) OR
    the slot's ``key_env`` resolves to a non-empty value. ``key_resolver`` lets
    a test inject a lookup; default reads ``environ``. The non-Anthropic slot is
    excluded unless BOTH ``active`` is True AND its key is present, so it stays
    defined-but-inactive by default and constructs no vendor endpoint.
    """

    def _resolve(name: str) -> str:
        if key_resolver is not None:
            return str(key_resolver(name) or "").strip()  # type: ignore[operator]
        return str(environ.get(name, "") or "").strip()

    out: list[GeneratorSlot] = []
    for slot in slots:
        if not slot.active:
            continue
        if slot.provider == "anthropic":
            out.append(slot)
            continue
        if slot.key_env and _resolve(slot.key_env):
            out.append(slot)
    return out


def dedup_across_generators(proposals: Iterable[object]) -> list[object]:
    """Drop cross-model twins by alias-canonical trigger key; first-admitted wins.

    Reuses :func:`canonical_column_key` (the same P1.4 alias-folding the
    moratorium/dedup already uses), so ``cores.atm_iv_30d`` and its
    ``iv_surface.atm_iv_30d`` twin collapse to ONE. Order-preserving; a proposal
    missing the trigger attributes is passed through untouched (defensive).
    """
    seen: set[tuple[str, str, str]] = set()
    out: list[object] = []
    for p in proposals:
        dataset = getattr(p, "dataset", None)
        column = getattr(p, "trigger_column", None)
        op = getattr(p, "trigger_op", None)
        if not (isinstance(dataset, str) and isinstance(column, str) and isinstance(op, str)):
            out.append(p)
            continue
        key = canonical_column_key(dataset, column, op)
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


# --- flag resolution (env-override > config-default > conservative False) -----


def _env_truthy(environ: Mapping[str, str], name: str) -> bool | None:
    """Tri-state env read: True/False for a set value, None when unset/blank."""
    raw = environ.get(name, "").strip().lower()
    if not raw:
        return None
    return raw in ("1", "true", "yes")


def fincad_contract_enabled(
    config: GeneratorDiversificationConfig, environ: Mapping[str, str]
) -> bool:
    """R4_FINCAD_CONTRACT env override, else config, else False."""
    ov = _env_truthy(environ, "R4_FINCAD_CONTRACT")
    return ov if ov is not None else config.fincad_contract_enabled


def ensemble_diversify_enabled(
    config: GeneratorDiversificationConfig, environ: Mapping[str, str]
) -> bool:
    """R4_ENSEMBLE_DIVERSIFY env override, else config, else False."""
    ov = _env_truthy(environ, "R4_ENSEMBLE_DIVERSIFY")
    return ov if ov is not None else config.ensemble_diversify


def require_pre2007_citation_enabled(
    config: GeneratorDiversificationConfig, environ: Mapping[str, str]
) -> bool:
    """R4_REQUIRE_PRE2007_CITATION env override, else config, else False."""
    ov = _env_truthy(environ, "R4_REQUIRE_PRE2007_CITATION")
    return ov if ov is not None else config.require_pre2007_citation
