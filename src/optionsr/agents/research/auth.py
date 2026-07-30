"""Anthropic credential + model resolution for the loop's LLM agents (LOCK-030).

The Hypothesis agent and the three Board reviewers call Claude headless on the
scheduler, where Max OAuth does not apply, so they authenticate via
``ANTHROPIC_API_KEY`` resolved from ``~/.optionsrr/.env`` ONLY -- same hygiene as
``MASSIVE_API_KEY`` / ``UW_API_KEY`` (env/dotfile, never hardcoded, fail-loud if
absent, never logged). The deterministic pipeline makes no LLM calls and needs no
key.

PR-FABLE5-FULLAUDIT-037 additions
---------------------------------
``resolve_model(role)`` reads the ``claude_models`` block of
``models/registry.yaml`` (written only by ``scripts/promote.py``, LOCK-002) and
returns ``(primary, fallback)`` for a role. ``active_model(role)`` applies the
role's feature flag (env override > registry default): flag off -> the fallback
model is the active model, so the loop's behaviour is unchanged until the
operator flips the flag.

``messages_create_with_fallback`` wraps an Anthropic ``messages.create`` call
with the Fable 5 safeguard-classifier fallback contract: on a 4xx
safeguard-class response it logs ``research.fable5_safeguard_hit`` to the
activity ledger (role + redacted prompt sha256, never the prompt), retries
EXACTLY ONCE against the configured fallback model, then surfaces any further
error. Every call logs ``research.llm_call`` with a ``cost_usd_estimate``
computed from token counts x the registry-declared per-Mtok rates (cached input
billed at ``1 - CACHED_INPUT_DISCOUNT`` of the input rate).
P3.3 additionally appends the same usage/cost row to the durable monthly spend
ledger before returning to the caller; if that append fails, the cycle fails
closed so a paid LLM turn is never lost after a crash.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import yaml

from optionsr.lib.activity_log import log_activity

__all__ = [
    "ANTHROPIC_DOTFILE",
    "ANTHROPIC_ENV_VAR",
    "CACHED_INPUT_DISCOUNT",
    "LITERATURE_ROLE",
    "REGISTRY_PATH",
    "AnthropicAuthError",
    "AnthropicCreditExhaustedError",
    "ModelConfigError",
    "active_model",
    "estimate_cost_usd",
    "feature_flag_enabled",
    "messages_create_with_fallback",
    "resolve_anthropic_key",
    "resolve_model",
    "try_estimate_cost_usd",
]

ANTHROPIC_ENV_VAR = "ANTHROPIC_API_KEY"
ANTHROPIC_DOTFILE = Path.home() / ".optionsrr" / ".env"

# Repo root: this file is src/optionsr/agents/research/auth.py
#   parents[0]=research parents[1]=agents parents[2]=optionsr parents[3]=src parents[4]=root
REGISTRY_PATH = Path(__file__).resolve().parents[4] / "models" / "registry.yaml"
PRICING_CONFIG_PATH = Path(__file__).resolve().parents[4] / "config" / "claude_models.yaml"

# Anthropic prompt-cache reads are billed at a 90% discount to the input rate.
CACHED_INPUT_DISCOUNT = 0.9
LITERATURE_ROLE = "literature_agent"

_TRUTHY = frozenset({"1", "true", "yes", "on"})
_FALSY = frozenset({"0", "false", "no", "off"})


class AnthropicAuthError(RuntimeError):
    """Raised when ANTHROPIC_API_KEY cannot be resolved."""


def _load_dotfile_value(path: Path, key: str) -> str | None:
    if not path.is_file():
        return None
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == key:
                return v.split("#", 1)[0].strip().strip('"').strip("'") or None
    except OSError:
        return None
    return None


def resolve_anthropic_key(
    *,
    env_var: str = ANTHROPIC_ENV_VAR,
    dotfile: Path = ANTHROPIC_DOTFILE,
    environ: dict[str, str] | None = None,
) -> str:
    """Resolve the Anthropic key from the process env, then ``~/.optionsrr/.env``.

    Fails loud (never returns an empty/partial key, never logs the value).
    """
    src = os.environ if environ is None else environ
    val = src.get(env_var)
    if val and val.strip():
        return val.strip()
    dot = _load_dotfile_value(dotfile, env_var)
    if dot:
        return dot
    raise AnthropicAuthError(
        f"No Anthropic key found (tried env {env_var!r}, dotfile {dotfile}). "
        f"Set {env_var} in ~/.optionsrr/.env. Never hardcode or commit it."
    )


# ---------------------------------------------------------------------------
# Model resolution (PR-FABLE5-FULLAUDIT-037)
# ---------------------------------------------------------------------------


class ModelConfigError(RuntimeError):
    """Raised when the ``claude_models`` registry block is missing or malformed."""


def _load_claude_models(registry_path: Path | None = None) -> dict[str, Any]:
    path = registry_path or REGISTRY_PATH
    if not path.is_file():
        raise ModelConfigError(f"models registry not found at {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    block = data.get("claude_models")
    if not isinstance(block, dict):
        raise ModelConfigError(
            f"no 'claude_models' block in {path}; write it via scripts/promote.py "
            "--set-claude-models (LOCK-002: promote.py is the sole registry writer)."
        )
    return block


def resolve_model(role: str, *, registry_path: Path | None = None) -> tuple[str, str]:
    """Return ``(primary, fallback)`` model ids for *role* from the registry.

    Roles: ``hypothesis_agent`` | ``board_reviewer`` | ``audit_agent``.
    Raises :class:`ModelConfigError` if the role or required keys are absent --
    fail-loud, never a silent default.
    """
    block = _load_claude_models(registry_path)
    entry = block.get(role)
    if not isinstance(entry, dict):
        raise ModelConfigError(f"role {role!r} not in claude_models (have {sorted(block)})")
    primary = entry.get("primary")
    fallback = entry.get("fallback")
    if not isinstance(primary, str) or not isinstance(fallback, str):
        raise ModelConfigError(f"role {role!r} must declare string 'primary' and 'fallback'")
    return primary, fallback


def feature_flag_enabled(
    role: str,
    *,
    registry_path: Path | None = None,
    environ: dict[str, str] | None = None,
) -> bool:
    """Whether *role*'s feature flag is on (env var override > registry default)."""
    entry = _load_claude_models(registry_path).get(role)
    if not isinstance(entry, dict):
        raise ModelConfigError(f"role {role!r} not in claude_models")
    flag_name = entry.get("feature_flag")
    default = bool(entry.get("feature_flag_default", False))
    if not isinstance(flag_name, str) or not flag_name:
        return default
    src = os.environ if environ is None else environ
    raw = src.get(flag_name)
    if raw is None:
        return default
    val = raw.strip().lower()
    if val in _TRUTHY:
        return True
    if val in _FALSY:
        return False
    return default


def active_model(
    role: str,
    *,
    registry_path: Path | None = None,
    environ: dict[str, str] | None = None,
) -> str:
    """The model the role should call NOW: primary if its flag is on, else fallback.

    Flags default off (except ``audit_agent``), so the loop's behaviour is
    unchanged until the operator flips a flag -- no silent model swap.
    """
    primary, fallback = resolve_model(role, registry_path=registry_path)
    if feature_flag_enabled(role, registry_path=registry_path, environ=environ):
        return primary
    return fallback


# ---------------------------------------------------------------------------
# Cost estimation (handoff §4.3: ledger must carry cost_usd_estimate)
# ---------------------------------------------------------------------------


def estimate_cost_usd(
    model: str,
    *,
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int = 0,
    registry_path: Path | None = None,
) -> float:
    """Estimated USD cost of one call from registry-declared per-Mtok rates.

    ``cached_input_tokens`` (a subset of ``input_tokens``) are billed at
    ``1 - CACHED_INPUT_DISCOUNT`` (i.e. 10%) of the input rate; the remainder at
    the full input rate. Output is never discounted.
    """
    pricing = _load_claude_models(registry_path).get("pricing")
    if (not isinstance(pricing, dict) or model not in pricing) and registry_path is None:
        try:
            config_block = yaml.safe_load(PRICING_CONFIG_PATH.read_text(encoding="utf-8")) or {}
            config_pricing = config_block.get("pricing")
            if isinstance(config_pricing, dict) and model in config_pricing:
                pricing = config_pricing
        except OSError:
            pass
    if not isinstance(pricing, dict) or model not in pricing:
        raise ModelConfigError(f"no pricing entry for model {model!r} in claude_models.pricing")
    rates = pricing[model]
    in_rate = float(rates["input_usd_per_mtok"])
    out_rate = float(rates["output_usd_per_mtok"])
    cached = max(0, min(int(cached_input_tokens), int(input_tokens)))
    uncached = int(input_tokens) - cached
    cost = (
        uncached * in_rate + cached * in_rate * (1.0 - CACHED_INPUT_DISCOUNT)
    ) / 1_000_000.0 + int(output_tokens) * out_rate / 1_000_000.0
    return round(cost, 6)


def try_estimate_cost_usd(
    model: str,
    *,
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int = 0,
    registry_path: Path | None = None,
) -> tuple[float, bool, str | None]:
    """Best-effort cost estimate for the safety ledger.

    Known models use the registry pricing block.  Unknown/unpriced models return
    ``(0.0, False, <reason>)`` so the monthly preflight can fail closed on an
    unreconciled spend row without dropping the turn.
    """
    try:
        return (
            estimate_cost_usd(
                model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                registry_path=registry_path,
            ),
            True,
            None,
        )
    except ModelConfigError as exc:
        return 0.0, False, str(exc)


# ---------------------------------------------------------------------------
# Safeguard-classifier fallback (handoff §4.2)
# ---------------------------------------------------------------------------


def _is_safeguard_error(exc: BaseException) -> bool:
    """A 4xx response whose body indicates a Fable 5 safeguard-classifier hit.

    Detection is duck-typed (no hard ``anthropic`` import): a ``status_code``
    attribute in the 4xx range AND a message mentioning the safeguard /
    classifier / policy family. Anything else is NOT swallowed.
    """
    status = getattr(exc, "status_code", None)
    if not isinstance(status, int) or not (400 <= status < 500):
        return False
    text = str(exc).lower()
    return any(tok in text for tok in ("safeguard", "classifier", "policy", "refusal"))


class AnthropicCreditExhaustedError(RuntimeError):
    """Anthropic rejected the call: the ACCOUNT's credit balance is exhausted.

    Vendor-side billing death (HTTP 400 "credit balance is too low"), distinct
    from the internal P3.3 spend rail — the cost estimator can run UNDER actual
    billing, so this fires with the rail unbreached (2026-07: 415 CRASHED ticks
    with known_usd 51.66 < ceiling 55.00). Retrying is pointless until the
    operator restores credits, so callers halt instead of crash-looping.
    """


# The API's literal phrasing is "Your credit balance is too low to access the
# Anthropic API." — matched on the minimal stable substring only, so message
# rewording around it does not break detection.
_CREDIT_EXHAUSTED_TOKENS = ("credit balance",)


def _is_credit_exhausted_error(exc: BaseException) -> bool:
    """A 4xx response whose body says the Anthropic account is out of credit.

    Same duck-typed shape as :func:`_is_safeguard_error` (no hard ``anthropic``
    import): a ``status_code`` attribute in the 4xx range AND the
    credit-balance phrasing. Anything else keeps its existing handling.
    """
    status = getattr(exc, "status_code", None)
    if not isinstance(status, int) or not (400 <= status < 500):
        return False
    text = str(exc).lower()
    return any(tok in text for tok in _CREDIT_EXHAUSTED_TOKENS)


def _prompt_hash(messages: Any, system: Any = None) -> str:
    """A redacted sha256 over the prompt payload (the ledger NEVER gets the prompt)."""
    payload = json.dumps({"system": system, "messages": messages}, default=str, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def messages_create_with_fallback(
    client: Any,
    *,
    role: str,
    primary: str,
    fallback: str,
    correlation_id: str,
    activity_root: Path | None = None,
    spend_ledger_path: Path | None = None,
    registry_path: Path | None = None,
    **create_kwargs: Any,
) -> tuple[Any, str]:
    """``client.messages.create`` with the safeguard fallback contract.

    Returns ``(response, model_id_used)``. On a safeguard-class 4xx from the
    primary: logs ``research.fable5_safeguard_hit`` (role + prompt sha256, no
    prompt text), retries ONCE against *fallback*, then surfaces any error --
    never an unbounded retry. A credit-exhausted 4xx (vendor billing death)
    raises :class:`AnthropicCreditExhaustedError` with NO fallback retry — the
    fallback model bills the same dead account. Every other error keeps its
    prior behavior. Every successful call logs ``research.llm_call`` with
    ``cost_usd_estimate``.
    """
    phash = _prompt_hash(create_kwargs.get("messages"), create_kwargs.get("system"))
    used = primary
    try:
        resp = client.messages.create(model=primary, **create_kwargs)
    except Exception as exc:
        if _is_credit_exhausted_error(exc):
            raise AnthropicCreditExhaustedError(
                f"Anthropic credit balance exhausted "
                f"(status {getattr(exc, 'status_code', None)}): {exc}"
            ) from exc
        if not _is_safeguard_error(exc):
            raise
        log_activity(
            "research.fable5_safeguard_hit",
            domain="research",
            env="research",
            actor="research_loop",
            correlation_id=correlation_id,
            activity_root=activity_root,
            role=role,
            primary_model=primary,
            fallback_model=fallback,
            prompt_sha256=phash,
            status_code=getattr(exc, "status_code", None),
        )
        used = fallback
        try:
            resp = client.messages.create(model=fallback, **create_kwargs)
        except Exception as fexc:
            if _is_credit_exhausted_error(fexc):
                raise AnthropicCreditExhaustedError(
                    f"Anthropic credit balance exhausted on fallback "
                    f"(status {getattr(fexc, 'status_code', None)}): {fexc}"
                ) from fexc
            raise

    usage = getattr(resp, "usage", None)
    in_tok = int(getattr(usage, "input_tokens", 0) or 0)
    out_tok = int(getattr(usage, "output_tokens", 0) or 0)
    cached_tok = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
    cost, pricing_known, pricing_error = try_estimate_cost_usd(
        used,
        input_tokens=in_tok,
        output_tokens=out_tok,
        cached_input_tokens=cached_tok,
        registry_path=registry_path,
    )
    from optionsr.agents.research.spend_ledger import LlmSpendLedger, resolve_spend_ledger_path

    LlmSpendLedger(spend_ledger_path or resolve_spend_ledger_path()).append_turn(
        role=role,
        model=used,
        correlation_id=correlation_id,
        usage_input=in_tok,
        usage_output=out_tok,
        usage_cached_input=cached_tok,
        cost_usd_estimate=cost,
        pricing_known=pricing_known,
        pricing_error=pricing_error,
        prompt_sha256=phash,
    )
    log_activity(
        "research.llm_call",
        domain="research",
        env="research",
        actor="research_loop",
        correlation_id=correlation_id,
        activity_root=activity_root,
        role=role,
        model=used,
        # NOTE: field names deliberately avoid the substring "token" -- the
        # activity-log redactor fully redacts any key containing it.
        usage_input=in_tok,
        usage_output=out_tok,
        usage_cached_input=cached_tok,
        cost_usd_estimate=cost,
        prompt_sha256=phash,
    )
    return resp, used
