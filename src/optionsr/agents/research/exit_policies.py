"""Loader for the operator-ratified managed exit policies (R1).

``config/exit_policies.yaml`` is the single source of every managed-exit
parameter (the LOCK-052 D4.2 config tier); its values transcribe the
SESSION-27 addendum 18 §2 rulings with per-value citations — the session
transcribed, the operator set every number (LOCK-040 §D6.1). This module
reads that config FAIL-LOUD (a malformed file or unknown rule kind raises;
there is no fallback policy) and builds the engine's rule objects.

The raw policy dict + its sha256 are the un-HARKable registration surface:
the dispatcher writes them into ``hypothesis.params`` so the prereg commits
the policy BEFORE the campaign runs (B2), and the runner reconciles a
params-declared policy against this config (the B2 divergence family) —
identity passes, divergence fails loud, absent falls back to the config the
prereg was written from.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from optionsr.sleeves._common.managed_exit import (
    AtrTargetRule,
    EmaCloseStopRule,
    EmaCrossStopRule,
    ExitAtDteRule,
    ExitPolicy,
    ProfitTargetRule,
    Rule,
)

__all__ = [
    "ExitPolicyConfigError",
    "build_policy",
    "load_exit_policy_dict",
    "policy_sha256",
]


class ExitPolicyConfigError(ValueError):
    """Malformed / missing exit-policy config — always a loud failure."""


def _repo_config_path() -> Path:
    # src/optionsr/agents/research/exit_policies.py -> repo root is parents[4]
    return Path(__file__).resolve().parents[4] / "config" / "exit_policies.yaml"


def _load_raw(config_path: Path | None) -> dict[str, Any]:
    import yaml

    path = config_path or _repo_config_path()
    if not path.is_file():
        raise ExitPolicyConfigError(f"exit-policy config missing: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ExitPolicyConfigError(f"exit-policy config malformed (not a mapping): {path}")
    return raw


def load_exit_policy_dict(
    system: str,
    *,
    sensitivity: bool = False,
    config_path: Path | None = None,
) -> tuple[dict[str, Any], str]:
    """The system's raw policy dict (verbatim config) + its sha256.

    Raises :class:`KeyError` when the system has no ruled policy of the
    requested kind — the runner turns that into an honest
    ``blocked_on_engine``, never a silent unmanaged fallback.
    """
    raw = _load_raw(config_path)
    section = "sensitivity_policies" if sensitivity else "policies"
    policies = raw.get(section) or {}
    if system not in policies:
        raise KeyError(
            f"no ruled {'sensitivity ' if sensitivity else ''}exit policy for system "
            f"{system!r} in {section} (config/exit_policies.yaml; add.18 transcriptions)"
        )
    policy = policies[system]
    if not isinstance(policy, dict):
        raise ExitPolicyConfigError(f"policy for {system!r} malformed (not a mapping)")
    return policy, policy_sha256(policy)


def policy_sha256(policy: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(policy, sort_keys=True).encode("utf-8")).hexdigest()


_RULE_BUILDERS = {
    "profit_target": lambda r: ProfitTargetRule(fraction=float(r["fraction"]), lots=r.get("lots")),
    "exit_at_dte": lambda r: ExitAtDteRule(dte_days=int(r["dte_days"]), lots=r.get("lots")),
    "atr_target": lambda r: AtrTargetRule(
        atr_period=int(r["atr_period"]),
        atr_multiple=float(r["atr_multiple"]),
        lots=int(r["lots"]),
    ),
    "ema_cross_stop": lambda r: EmaCrossStopRule(
        fast_ema=int(r["fast_ema"]), slow_ema=int(r["slow_ema"])
    ),
    "ema_close_stop": lambda r: EmaCloseStopRule(
        ema=int(r["ema"]), consecutive_closes=int(r["consecutive_closes"])
    ),
}


def build_policy(policy: dict[str, Any]) -> ExitPolicy:
    """Engine rule objects from a raw policy dict. Unknown kinds fail LOUD."""
    rules: list[Rule] = []
    for raw_rule in policy.get("rules") or []:
        kind = raw_rule.get("kind")
        builder = _RULE_BUILDERS.get(kind)
        if builder is None:
            raise ExitPolicyConfigError(
                f"unknown exit-rule kind {kind!r} (known: {sorted(_RULE_BUILDERS)})"
            )
        rules.append(builder(raw_rule))
    if not rules:
        raise ExitPolicyConfigError("exit policy declares no rules")
    return ExitPolicy(
        rules=tuple(rules),
        reference_lots=int(policy.get("reference_lots", 1)),
        favorable_direction=int(policy.get("favorable_direction", 1)),
    )
