"""Production Hypothesis agent (PR-Autonomous-Team-Wiring, Task 1).

The quant agent draws the next edge from the EDGE_BACKLOG (the options
EDGE-DESIGN framework), **skips any cemeteried edge**, fills the full
operationalised edge spec (mechanism + trigger + confirmation + structure +
stops + sample_target, plus the machine-readable fields the engine consumes),
and returns a :class:`Hypothesis`. A proposal with no mechanism statement is
dropped (returns ``None`` -> skip), per the edge-charter rule:
"No mechanism statement -> no campaign. Indicator nostalgia is not a mechanism."

The agent has **zero trading authority** (manual Invariant 3): it proposes, the
deterministic four-metric advancement gate disposes. It is Claude-backed only for
*sharpening the mechanism statement*; the structured trigger/structure fields
come from the backlog so the engine is deterministic.

Lazy-imports ``anthropic``; authenticates via ``ANTHROPIC_API_KEY`` from
``~/.optionsrr/.env`` (never logged). The Claude call is never exercised in
hermetic CI -- a deterministic stub implements ``HypothesisAgent`` there; the
candidate-selection + param-build helpers below ARE unit-tested.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.column_aliases import canonical_dataset_column
from optionsr.agents.research.edge_backlog import (
    ENTRY_TIMING_T_PLUS_1,
    RUNNABLE,
    EdgeSpec,
    spec_for,
)
from optionsr.agents.research.types import Hypothesis
from optionsr.lib.activity_log import log_activity

__all__ = [
    "HYPOTHESIS_MODEL",
    "HYPOTHESIS_ROLE",
    "ClaudeHypothesisAgent",
    "next_candidate_edge",
    "spec_to_params",
]

# Hermetic/no-registry fallback ONLY (used by ``_resolve_models`` when the
# registry ``claude_models`` block is absent). It matches the LOCK-040 am-002
# fallback role (claude-fable-5 primary, claude-opus-4-8 fallback); the live
# path resolves via ``auth.resolve_model("hypothesis_agent")``.
HYPOTHESIS_MODEL = "claude-opus-4-8"
HYPOTHESIS_ROLE = "hypothesis_agent"


def next_candidate_edge(backlog: Sequence[str], cemetery_signal_ids: Sequence[str]) -> str | None:
    """First RUNNABLE, non-cemeteried backlog edge id (deterministic order).

    Skips, in backlog order: any edge under a cemetery moratorium, any unknown
    id (``spec_for`` -> ``None``), and any edge whose ``readiness`` is not
    ``RUNNABLE`` (blocked-on-data / blocked-on-engine). Returns ``None`` when
    none qualify, so the loop takes its no-hypothesis skip instead of proposing
    an edge that can only block at runtime -- a wasted Claude call.
    """
    dead = set(cemetery_signal_ids)
    for edge_id in backlog:
        if edge_id in dead:
            continue
        spec = spec_for(edge_id)
        if spec is None or spec.readiness != RUNNABLE:
            continue
        return edge_id
    return None


def spec_to_params(spec: EdgeSpec) -> dict[str, object]:
    """Flatten an :class:`EdgeSpec` into the ``Hypothesis.params`` the engine reads."""
    params: dict[str, object] = {
        "edge_id": spec.edge_id,
        "family": spec.family,
        "readiness": spec.readiness,
        "dataset": spec.dataset,
        "trigger_column": spec.trigger_column,
        "trigger_op": spec.trigger_op,
        "trigger_threshold": spec.trigger_threshold,
        "trigger": f"{spec.dataset}.{spec.trigger_column} {spec.trigger_op} {spec.trigger_display}",
        "structure": spec.structure,
        "confirmation": spec.confirmation,
        "stops": spec.stops,
        "sample_target": spec.sample_target,
        "universe": list(spec.universe),
    }
    # PR-GATE-GRID-045: the prereg document is written from these params
    # verbatim (loop._write_prereg), so a grid spec MUST carry its grid here --
    # else the committed pre-registration omits the family it registered.
    # Conditional, so bare-threshold params stay byte-identical.
    if spec.trigger_threshold_grid is not None:
        params["trigger_threshold_grid"] = [float(t) for t in spec.trigger_threshold_grid]
    # B2 (SESSION-27 add.18 B-queue; EDGE-15 audit): same verbatim-prereg rule
    # for the PRICED OBJECT — the live EDGE-13/15 preregs omitted the deltas
    # and DTE band the sims actually priced. Conditional per key, so every
    # spec that leaves a field to the sim's own frozen default keeps
    # byte-identical params (the prereg's priced-object section names the
    # default in prose instead of fabricating a number).
    for key in ("long_delta", "short_delta", "target_dte", "target_dte_low", "target_dte_high"):
        value = getattr(spec, key)
        if value is not None:
            params[key] = value
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: same verbatim-prereg rule
    # for a policy-declared universe -- the committed pre-registration must
    # carry the POLICY (universe [] + the named policy is the registration;
    # the deterministic as-of-discovery-end resolution and the realized ticker
    # set are recorded in the campaign artifact). Conditional, so every
    # explicit-universe spec's params stay byte-identical.
    if spec.universe_policy is not None:
        params["universe_policy"] = spec.universe_policy
    # D1.3 (STAGED LOCK-027 amendment 001): same verbatim-prereg rule for the
    # pre-registered maximum holding horizon. The prereg is written from these
    # params before the campaign runs (``loop._write_prereg``), so declaring
    # ``h_max`` here is what makes the gate's Newey-West bandwidth a
    # PRE-registration rather than a post-hoc choice. Conditional, so every spec
    # that declares none keeps byte-identical params (and a byte-identical
    # prereg ``## Params`` block); the loop renders the resolved default in its
    # own pre-registered-gate-parameters section either way.
    if spec.h_max is not None:
        params["h_max"] = spec.h_max
    # P0 fix (d): same verbatim-prereg rule for a declared fill-timing
    # convention — the committed pre-registration must state a same-close fill
    # and its ruling citation (the "dispatcher verifies fill timing" check
    # reads the prereg). Conditional, so every default-timing spec's params
    # stay byte-identical.
    if spec.entry_timing != ENTRY_TIMING_T_PLUS_1:
        params["entry_timing"] = spec.entry_timing
        params["entry_timing_ruling"] = spec.entry_timing_ruling
    # PR-HYP-GEN-049: a GENERATED edge round-trips its FULL spec through params so
    # the campaign runner rebuilds it identically (spec_for("GEN-…") is None by
    # design — design-review finding #5). Guarded on spec.generated so EVERY
    # curated/seed edge's params (and its committed prereg) stay byte-identical.
    if spec.generated:
        params["generated"] = True
        params["title"] = spec.title
        for field_name in (
            "long_delta",
            "short_delta",
            "target_dte",
            "target_dte_low",
            "target_dte_high",
        ):
            value = getattr(spec, field_name)
            if value is not None:
                params[field_name] = value
    return params


class ClaudeHypothesisAgent:
    """Drafts a hypothesis (with a required, sharpened mechanism) from the backlog."""

    def __init__(
        self,
        *,
        backlog_path: Path | None = None,
        charter_path: Path | None = None,
        client: object | None = None,
        model: str | None = None,
        # PR-HYP-GEN-049 generative mode. Default OFF (generative=False) and all
        # seams None -> propose() is byte-identical to the curated-only agent
        # (regression-pinned). Production wires these in build_loop_config; the
        # operator arms generation with HYPOTHESIS_GENERATIVE=1 separately from
        # the FABLE5_HYPOTHESIS model flag.
        generative: bool = False,
        inventory_fn: Callable[[], object] | None = None,
        discovery_window: tuple[object, object] | None = None,
        oos_window: tuple[object, object] | None = None,
        coverage_registry_path: Path | None = None,
        generated_registry_path: Path | None = None,
        backlog_append_path: Path | None = None,
        rejection_log_path: Path | None = None,
        cadence_path: Path | None = None,
        generative_config_path: Path | None = None,
        # R4 (LLM look-ahead controls). Default None -> the config loader returns
        # the conservative defaults (two Anthropic slots, every flag OFF), so the
        # agent is byte-identical to the pre-R4 agent: no `system` kwarg, single
        # generation call, citation flag-only. Production wires the config path.
        generator_diversification_config_path: Path | None = None,
        trial_count_fn: Callable[[], int] | None = None,
        now_fn: Callable[[], datetime] | None = None,
        activity_root: Path | None = None,
    ) -> None:
        self._backlog_path = backlog_path
        self._charter_path = charter_path
        self._model = model
        self._client = client
        self._generative = generative
        self._inventory_fn = inventory_fn
        self._discovery_window = discovery_window
        self._oos_window = oos_window
        self._coverage_registry_path = coverage_registry_path
        self._generated_registry_path = generated_registry_path
        self._backlog_append_path = backlog_append_path
        self._rejection_log_path = rejection_log_path
        self._cadence_path = cadence_path
        self._generative_config_path = generative_config_path
        self._gendiv_config_path = generator_diversification_config_path
        self._trial_count_fn = trial_count_fn
        self._now_fn = now_fn or (lambda: datetime.now(UTC))
        self._activity_root = activity_root

    def _resolve_models(self) -> tuple[str, str]:  # pragma: no cover - config path
        """(active, fallback) per the registry claude_models block + feature flag.

        An explicit ``model=`` ctor arg pins both (operator override). If the
        registry block is absent (e.g. hermetic fixtures), fall back to the
        legacy constant -- behaviour identical to pre-FABLE5 wiring.
        """
        if self._model is not None:
            return self._model, self._model
        from optionsr.agents.research.auth import ModelConfigError, active_model, resolve_model

        try:
            _, fallback = resolve_model(HYPOTHESIS_ROLE)
            return active_model(HYPOTHESIS_ROLE), fallback
        except ModelConfigError:
            return HYPOTHESIS_MODEL, HYPOTHESIS_MODEL

    def _ensure_client(self) -> object:  # pragma: no cover - network path
        if self._client is None:
            import anthropic

            from optionsr.agents.research.auth import resolve_anthropic_key

            self._client = anthropic.Anthropic(api_key=resolve_anthropic_key())
        return self._client

    # -- R4: LLM look-ahead controls (config-gated, report-only default) ------
    def _r4_config(self) -> object:
        from optionsr.agents.research.generator_diversification import (
            load_generator_diversification_config,
        )

        return load_generator_diversification_config(self._gendiv_config_path)

    def _fincad_system(self) -> str | None:
        """The FinCAD system contract when enabled, else None (no `system` kwarg).

        None is load-bearing: callers build ``create_kwargs`` WITHOUT a ``system``
        key when this returns None, so both ``messages.create`` and the redacted
        ``_prompt_hash(messages, system)`` stay byte-identical to the pre-R4 call.
        """
        from optionsr.agents.research.fincad_contract import fincad_system
        from optionsr.agents.research.generator_diversification import fincad_contract_enabled

        return fincad_system(fincad_contract_enabled(self._r4_config(), os.environ))

    def _ensemble_enabled(self) -> bool:
        from optionsr.agents.research.generator_diversification import ensemble_diversify_enabled

        return ensemble_diversify_enabled(self._r4_config(), os.environ)

    def _require_citation(self) -> bool:
        from optionsr.agents.research.generator_diversification import (
            require_pre2007_citation_enabled,
        )

        return require_pre2007_citation_enabled(self._r4_config(), os.environ)

    def _sharpen_mechanism(self, spec: EdgeSpec, context: str) -> str | None:  # pragma: no cover
        """Ask Claude to sharpen the mechanism; ``None`` if it cannot state one."""
        from optionsr.agents.research.auth import messages_create_with_fallback

        client = self._ensure_client()
        prompt = (
            f"Edge: {spec.title} ({spec.edge_id}).\n"
            f"Seed mechanism: {spec.mechanism}\n"
            f"Trigger: {spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
            f"{spec.trigger_display}; structure: {spec.structure}.\n\n"
            "Per the charter, OPEN with a MECHANISM statement: (1) the economic "
            "mechanism, (2) WHO is on the losing side and why they transact anyway, "
            "(3) why it persists rather than being arbitraged away, (4) the "
            "falsifiable prediction. If you cannot state a real mechanism, reply "
            f"exactly 'NO MECHANISM'.\n\nContext:\n{context[:8000]}"
        )
        active, fallback = self._resolve_models()
        call_kwargs: dict[str, object] = {
            "role": HYPOTHESIS_ROLE,
            "primary": active,
            "fallback": fallback,
            "correlation_id": f"HYP-{uuid.uuid4().hex[:12]}",
            "max_tokens": 1200,
            "messages": [{"role": "user", "content": prompt}],
        }
        # R4: add the FinCAD `system` contract ONLY when enabled. When disabled
        # (_fincad_system() -> None) NO `system` key is added, so the call and its
        # redacted prompt hash are byte-identical to today.
        system = self._fincad_system()
        if system is not None:
            call_kwargs["system"] = system
        resp, _used = messages_create_with_fallback(client, **call_kwargs)
        text = "".join(getattr(b, "text", "") for b in resp.content)  # type: ignore[attr-defined]
        if "NO MECHANISM" in text.upper() or not text.strip():
            return None
        return text.strip()

    def _context(self) -> str:  # pragma: no cover - io path
        parts: list[str] = []
        for p in (self._backlog_path, self._charter_path):
            if p is not None and Path(p).is_file():
                parts.append(Path(p).read_text(encoding="utf-8"))
        return "\n\n---\n\n".join(parts)

    def propose(
        self,
        *,
        backlog: Sequence[str],
        cemetery_signal_ids: Sequence[str],
    ) -> Hypothesis | None:
        """Draw the next curated edge; else (or on the generation cadence) ORIGINATE one.

        Generative mode (PR-HYP-GEN-049) fires when the curated backlog yields no
        runnable candidate -- retest-queued edges parked on data legitimately
        count as "not runnable", so generation activating once curated runnable
        edges are exhausted is INTENDED -- or every ``generate_every`` cycles.
        With ``generative=False`` (the default) the cadence counter is never
        touched and this is byte-identical to the curated-only agent.
        """
        force_generate = False
        if self._generative:
            calls = self._bump_cadence()
            every = self._gen_config().generate_every
            force_generate = every > 0 and calls % every == 0

        edge_id = next_candidate_edge(backlog, cemetery_signal_ids)
        if edge_id is not None and not force_generate:
            return self._propose_curated(edge_id)

        if self._generative:
            generated = self._try_generate(backlog, cemetery_signal_ids)
            if generated is not None:
                return generated

        # Generation not triggered / not admitted this cycle: fall back to any
        # available curated candidate (a forced-cadence cycle still proposes the
        # runnable curated edge if generation produced nothing admissible).
        if edge_id is not None:
            return self._propose_curated(edge_id)
        return None

    def _propose_curated(self, edge_id: str) -> Hypothesis | None:  # pragma: no cover - network
        """The curated path: draw the seed spec, sharpen its mechanism, build a Hypothesis."""
        spec = spec_for(edge_id)
        if spec is None:
            return None  # unknown edge id -> skip rather than guess a structure
        mechanism = self._sharpen_mechanism(spec, self._context())
        if not mechanism:
            return None  # no mechanism -> no campaign (charter rule)
        try:
            return Hypothesis(
                hypothesis_id=f"H-{uuid.uuid4().hex[:8]}",
                sleeve_id=edge_id,
                edge_id=edge_id,
                mechanism=mechanism,
                as_of=self._now_fn(),
                params=spec_to_params(spec),
            )
        except ValueError:
            return None

    # -- generative mode (PR-HYP-GEN-049) -------------------------------------
    def _gen_config(self) -> object:
        from dataclasses import replace

        from optionsr.agents.research.generated_hypothesis import GeneratedHypothesisConfig

        cfg = GeneratedHypothesisConfig.from_yaml(self._generative_config_path)
        # R4: fold the resolved require_pre2007_citation flag into the config the
        # validator sees. Default OFF -> require == cfg.require_pre2007_citation
        # (both False) -> no replace, byte-identical config object + admission.
        require = self._require_citation()
        if require != cfg.require_pre2007_citation:
            cfg = replace(cfg, require_pre2007_citation=require)
        return cfg

    def _try_generate(
        self, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        """One generative attempt: rate-limit -> prompt -> parse -> validate -> admit.

        At most ONE model call plus ONE (syntactic-only) repair pass. Substantive
        rejections (moratorium / coverage / reachability / over-firing / mechanism
        echo / id collision) are TERMINAL -- never fed back to the model (that
        teaches evasion). Returns the admitted ``Hypothesis`` (generated=True) or
        ``None`` (rate-limited / un-admittable / seams not wired).
        """
        from optionsr.agents.research import generated_hypothesis as gh
        from optionsr.agents.research.campaign_runner import _STRUCTURES_WITH_ENGINE

        if self._inventory_fn is None or self._discovery_window is None or self._oos_window is None:
            return None  # generation seams not wired -> cannot generate safely

        cfg = self._gen_config()
        now = self._now_fn()
        cid = f"GEN-{uuid.uuid4().hex[:12]}"
        registry = gh.read_generated_registry(self._generated_registry_path)

        # Rolling rate limit, checked BEFORE the model call (cost discipline).
        recent = gh.recent_admission_count(registry, now=now, window_days=cfg.rolling_window_days)
        if recent >= cfg.max_admits_per_rolling_7d:
            self._log(
                "research.edge_generation_rejected",
                correlation_id=cid,
                reasons=["rate_limited"],
                recent_admissions=recent,
                repaired=False,
            )
            return None

        inventory = self._inventory_fn()
        occupied = gh.occupied_column_keys(
            set(backlog) | set(cemetery_signal_ids), generated_registry=registry
        )
        existing_ids = {e.get("edge_id") for e in registry if isinstance(e.get("edge_id"), str)}
        existing_ids |= set(backlog)

        prompt = gh.build_generation_prompt(
            charter=self._charter_text(),
            inventory=inventory,
            structures_with_engine=_STRUCTURES_WITH_ENGINE,
            # The model's do-not-re-propose list must match the validator's
            # `occupied` set (active backlog + cemetery + retest) so it never
            # wastes a generation on a guaranteed moratorium reject.
            cemetery_context=self._cemetery_context(
                set(backlog) | set(cemetery_signal_ids), registry
            ),
            retest_context=[],
            trial_manifest_count=self._trial_count(),
            config=cfg,
            # R4: request a pre-2007 citation only when the FinCAD contract is
            # active. Default OFF -> byte-identical prompt.
            fincad_active=self._fincad_system() is not None,
        )

        repaired = False
        raw = ""
        # R4 ensemble-dedup (default OFF): call each active generator, dedup
        # cross-model twins via the existing canonical_column_key machinery, take
        # the first survivor. Default OFF -> the single Fable-5->Opus fallback
        # call below is unchanged (byte-identical).
        if self._ensemble_enabled():
            proposal = self._ensemble_first_proposal(prompt, correlation_id=cid)
            err = "" if proposal is not None else "ensemble produced no parseable proposal"
        else:
            raw = self._call_model(prompt, correlation_id=cid)
            proposal, err = self._parse(raw)
        if proposal is None:  # SYNTACTIC parse failure -> the one repair pass
            raw = self._call_model(self._repair_prompt(prompt, err), correlation_id=cid)
            repaired = True
            proposal, err = self._parse(raw)
            if proposal is None:
                self._log(
                    "research.edge_generation_rejected",
                    correlation_id=cid,
                    reasons=["malformed_json"],
                    detail=err[:300],
                    repaired=repaired,
                )
                self._persist_rejection(
                    correlation_id=cid,
                    reasons=["malformed_json"],
                    repaired=repaired,
                    raw=raw,
                    detail=err,
                )
                return None

        outcome = self._validate(proposal, inventory, occupied, existing_ids, cfg)
        if not outcome.ok and outcome.repairable and not repaired:
            # SYNTACTIC-only validation failure -> the one repair pass.
            errs = "; ".join(r.message for r in outcome.rejections)
            raw = self._call_model(self._repair_prompt(prompt, errs), correlation_id=cid)
            repaired = True
            proposal, err = self._parse(raw)
            if proposal is None:
                self._log(
                    "research.edge_generation_rejected",
                    correlation_id=cid,
                    reasons=["malformed_json"],
                    detail=err[:300],
                    repaired=repaired,
                )
                self._persist_rejection(
                    correlation_id=cid,
                    reasons=["malformed_json"],
                    repaired=repaired,
                    raw=raw,
                    detail=err,
                )
                return None
            outcome = self._validate(proposal, inventory, occupied, existing_ids, cfg)

        if not outcome.ok:
            reasons = [r.code for r in outcome.rejections]
            kinds = [r.kind for r in outcome.rejections]
            self._log(
                "research.edge_generation_rejected",
                correlation_id=cid,
                reasons=reasons,
                kinds=kinds,
                repaired=repaired,
            )
            # Durable, committed audit of the full rejected proposal (the activity
            # event above carries only the reasons/kinds, in the gitignored ledger).
            self._persist_rejection(
                correlation_id=cid,
                reasons=reasons,
                kinds=kinds,
                repaired=repaired,
                proposal=proposal,
            )
            return None

        spec = outcome.edge_spec
        assert spec is not None  # ok -> spec is set (validate contract)
        if self._generated_registry_path is not None:
            try:
                gh.append_generated_registry(
                    self._generated_registry_path,
                    edge_id=spec.edge_id,
                    dataset=spec.dataset,
                    trigger_column=spec.trigger_column,
                    trigger_op=spec.trigger_op,
                    trigger_threshold_grid=spec.trigger_threshold_grid or (),
                    structure=spec.structure,
                    universe=spec.universe,
                    correlation_id=cid,
                    now=now,
                )
            except gh.GeneratedRegistryCollisionError as exc:
                # The append is the serialization point: a concurrent admit
                # (or a validate against a stale occupied snapshot) landed the
                # same canonical trigger first. Substantive rejection, no
                # backlog append, no Hypothesis.
                self._log(
                    "research.edge_generation_rejected",
                    correlation_id=cid,
                    reasons=["registry_collision"],
                    kinds=["substantive"],
                    repaired=repaired,
                )
                self._persist_rejection(
                    correlation_id=cid,
                    reasons=["registry_collision"],
                    kinds=["substantive"],
                    repaired=repaired,
                    proposal=proposal,
                    detail=str(exc),
                )
                return None
        if self._backlog_append_path is not None:
            # Canonicalise so the human-readable backlog shows the bare column
            # (matching the admitted EdgeSpec), never a "<dataset>.<dataset>.<col>" echo
            # when the model emitted a dataset-qualified trigger_column.
            gh.append_edge_backlog(
                self._backlog_append_path,
                gh.canonicalize_trigger_column(proposal),
                correlation_id=cid,
                now=now,
            )
        self._log(
            "research.edge_generated",
            correlation_id=cid,
            edge_id=spec.edge_id,
            dataset=spec.dataset,
            trigger_column=spec.trigger_column,
            structure=spec.structure,
            repaired=repaired,
        )
        try:
            # R4 params-only citation carry: spec_to_params(spec) is byte-identical
            # to today; the optional pre-2007 citation rides params from the
            # IN-SCOPE parsed `proposal` (EdgeSpec has no such field and
            # proposal_to_edge_spec drops it), and loop._write_prereg reads the
            # SAME `mechanism_citation` key. Guarded on truthiness so a proposal
            # without a citation keeps byte-identical params.
            params = spec_to_params(spec)
            citation = getattr(proposal, "mechanism_citation", "")
            if citation:
                params["mechanism_citation"] = citation
            return Hypothesis(
                hypothesis_id=f"H-{uuid.uuid4().hex[:8]}",
                sleeve_id=spec.edge_id,
                edge_id=spec.edge_id,
                mechanism=spec.mechanism,
                as_of=now,
                params=params,
            )
        except ValueError:
            return None

    def _validate(
        self,
        proposal: object,
        inventory: object,
        occupied: set[tuple[str, str, str]],
        existing_ids: set[str],
        cfg: object,
    ) -> object:
        from optionsr.agents.research.campaign_runner import _STRUCTURES_WITH_ENGINE
        from optionsr.agents.research.generated_hypothesis import validate_generated_proposal

        return validate_generated_proposal(
            proposal,  # type: ignore[arg-type]
            inventory=inventory,  # type: ignore[arg-type]
            discovery_window=self._discovery_window,  # type: ignore[arg-type]
            oos_window=self._oos_window,  # type: ignore[arg-type]
            occupied=occupied,
            structures_with_engine=_STRUCTURES_WITH_ENGINE,
            config=cfg,  # type: ignore[arg-type]
            coverage_registry_path=self._coverage_registry_path,
            existing_ids=existing_ids,
        )

    def _parse(self, raw: str) -> tuple[object | None, str]:
        from optionsr.agents.research.generated_hypothesis import (
            GeneratedProposalError,
            parse_generated_proposal,
        )

        try:
            return parse_generated_proposal(raw), ""
        except GeneratedProposalError as exc:
            return None, str(exc)

    def _call_model(
        self, prompt: str, *, correlation_id: str, model_override: str | None = None
    ) -> str:
        """One generative model call through the cost-ledgered fallback wrapper.

        ``model_override`` (R4 ensemble only) pins BOTH primary and fallback to a
        single resolved generator model; default None keeps the Fable-5->Opus
        fallback pair, byte-identical to the pre-R4 call.
        """
        from optionsr.agents.research.auth import messages_create_with_fallback

        client = self._ensure_client()
        active, fallback = self._resolve_models()
        if model_override is not None:
            active = fallback = model_override
        call_kwargs: dict[str, object] = {
            "role": HYPOTHESIS_ROLE,
            "primary": active,
            "fallback": fallback,
            "correlation_id": correlation_id,
            "activity_root": self._activity_root,
            "max_tokens": 2000,
            "messages": [{"role": "user", "content": prompt}],
        }
        # R4: thread the FinCAD `system` contract ONLY when enabled; omit the key
        # entirely when disabled so the call + redacted hash stay byte-identical.
        system = self._fincad_system()
        if system is not None:
            call_kwargs["system"] = system
        resp, _used = messages_create_with_fallback(client, **call_kwargs)
        return "".join(getattr(b, "text", "") for b in resp.content)  # type: ignore[attr-defined]

    def _ensemble_first_proposal(self, prompt: str, *, correlation_id: str) -> object | None:
        """R4 ensemble: call each active generator, dedup twins, return the first.

        Resolves the active generator slots (Anthropic slots always; a
        non-Anthropic slot only when active AND keyed), calls each pinned model,
        parses each reply, folds cross-model twins via ``dedup_across_generators``
        (the existing ``canonical_column_key`` machinery), and returns the first
        survivor (``max_admits_per_cycle`` is 1, so at most one is admitted; the
        dedup guarantees a twin is never double-counted). ``None`` if none parse.
        """
        from optionsr.agents.research.generator_diversification import (
            dedup_across_generators,
            resolve_active_generators,
        )

        cfg = self._r4_config()
        slots = resolve_active_generators(cfg.slots, os.environ)  # type: ignore[attr-defined]
        proposals: list[object] = []
        for slot in slots:
            raw = self._call_model(prompt, correlation_id=correlation_id, model_override=slot.model)
            parsed, _err = self._parse(raw)
            if parsed is not None:
                proposals.append(parsed)
        deduped = dedup_across_generators(proposals)
        return deduped[0] if deduped else None

    def _repair_prompt(self, original: str, errors: str) -> str:
        return (
            original
            + "\n\n=== REPAIR (one attempt) ===\nYour previous reply was rejected for SYNTACTIC "
            "reasons ONLY. Fix exactly these and resend the FULL strict JSON object (no prose, no "
            "code fence):\n" + errors[:1500] + "\nReturn ONLY the corrected strict JSON object."
        )

    def _charter_text(self) -> str:
        if self._charter_path is not None and Path(self._charter_path).is_file():
            return Path(self._charter_path).read_text(encoding="utf-8")
        return "(edge-design charter unavailable)"

    def _trial_count(self) -> int:
        if self._trial_count_fn is None:
            return 0
        try:
            return int(self._trial_count_fn())
        except Exception:
            return 0

    def _cemetery_context(
        self, ids: Sequence[str], registry: Sequence[dict[str, object]]
    ) -> list[dict[str, object]]:
        """Resolve skip ids to their triggers for the prompt's do-not-re-propose list.

        Alias-folded pairs (P1.4: ``cores.atm_iv_*`` ≡ ``iv_surface.atm_iv_*``)
        are listed under BOTH vocabularies — both are proposable datasets, and
        the validator's ``occupied`` key-space folds either to one canonical
        key, so a quant must see the occupied trigger under whichever
        vocabulary it would propose in (the no-wasted-generation invariant).
        """
        reg = {e.get("edge_id"): e for e in registry if isinstance(e.get("edge_id"), str)}
        ctx: list[dict[str, object]] = []

        def _emit(sid: str, dataset: str, column: str, op: object, reason: str) -> None:
            ctx.append(
                {
                    "edge_id": sid,
                    "dataset": dataset,
                    "trigger_column": column,
                    "trigger_op": op,
                    "reason": reason,
                }
            )
            folded = canonical_dataset_column(dataset, column)
            if folded != (dataset, column):
                _emit(sid, folded[0], folded[1], op, f"{reason} (alias of {dataset}.{column})")

        for sid in sorted(set(ids)):
            spec = spec_for(sid)
            if spec is not None:
                _emit(sid, spec.dataset, spec.trigger_column, spec.trigger_op, "curated/retired")
            elif sid in reg:
                entry = reg[sid]
                _emit(
                    sid,
                    str(entry.get("dataset", "")),
                    str(entry.get("trigger_column", "")),
                    entry.get("trigger_op", ">"),
                    "generated/retired",
                )
        return ctx

    def _bump_cadence(self) -> int:
        """Increment + return the persistent propose-call counter (generative only).

        ``cadence_path=None`` -> returns 1 every call, so the cadence trigger only
        fires when ``generate_every == 1`` (effectively: no periodic cadence, only
        the backlog-exhausted trigger). Production wires the path.
        """
        import json

        if self._cadence_path is None:
            return 1
        p = Path(self._cadence_path)
        n = 0
        if p.is_file():
            try:
                n = int(json.loads(p.read_text(encoding="utf-8")).get("propose_calls", 0))
            except (OSError, ValueError, TypeError):
                n = 0
        n += 1
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"propose_calls": n}), encoding="utf-8")
        return n

    def _log(self, event: str, *, correlation_id: str, **fields: object) -> None:
        log_activity(
            event,
            domain="research",
            env="research",
            actor="research_loop",
            correlation_id=correlation_id,
            activity_root=self._activity_root,
            **fields,
        )

    def _persist_rejection(
        self,
        *,
        correlation_id: str,
        reasons: Sequence[str],
        repaired: bool,
        kinds: Sequence[str] = (),
        proposal: object | None = None,
        raw: str | None = None,
        detail: str | None = None,
    ) -> None:
        """Durably append a rejected generative proposal to the audit log.

        Companion to the ``research.edge_generation_rejected`` activity event: the
        activity ledger (gitignored) records the reasons/kinds; this writes the FULL
        proposal -- or the raw model text when it never parsed -- to a committed,
        append-only log under ``optionsr_logs/research/`` so the audit trail never
        depends on terminal scrollback. Inert when no ``rejection_log_path`` is wired,
        and the whole generative path only runs when ``generative=True``, so the
        switch-off byte-identical regression is preserved. Never raises --
        observability must not take down the research cycle.
        """
        if self._rejection_log_path is None:
            return
        from optionsr.agents.research.generated_hypothesis import append_rejected_proposal

        try:
            append_rejected_proposal(
                self._rejection_log_path,
                correlation_id=correlation_id,
                reasons=reasons,
                kinds=kinds,
                repaired=repaired,
                now=self._now_fn(),
                proposal=proposal,  # type: ignore[arg-type]
                raw=raw,
                detail=detail,
            )
        except Exception:  # never crash the cycle on an audit-log write failure
            pass
