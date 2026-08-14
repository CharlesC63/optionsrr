"""B2 (R1 stage 3, SESSION-27 add.18 B-queue): curated-seed prereg completeness.

The EDGE-15 test audit found the committed pre-registration records LESS than
the campaign prices: the live EDGE-13/15 preregs carry trigger/structure/stops
but OMIT the deltas and the DTE band the sims actually priced, and the
discovery/OOS windows (and their env-vs-derived source) appear NOWHERE in the
anti-HARKing document. B2 closes it:

* ``spec_to_params`` round-trips the FULL priced object (deltas + DTE band),
  conditional so delta-less specs stay byte-identical (the file's own
  convention).
* ``_write_prereg`` renders a "Pre-registered windows" block (dates + the
  ``Windows.source`` provenance: derived vs env-override) when the LoopConfig
  carries the resolved windows, and a "Pre-registered priced object" block —
  structure, deltas, DTE band (named sim-default when absent), universe, and
  the EXIT POLICY VERBATIM + its sha256 (the anchor half of the future
  managed-campaign reconciliation: un-HARKable exit parameters).
* the curated-seed reconciliation family (the ``h_max`` / ``entry_timing``
  B2-shape) extends to the pricing params and the stops prose: a params
  declaration that diverges from the seed spec fails LOUD before any prereg
  side effect.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from optionsr.agents.research import loop
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.hypothesis import spec_to_params
from optionsr.agents.research.types import Hypothesis
from optionsr.agents.research.windows import Windows

_NOW = datetime(2026, 8, 13, 12, 0, tzinfo=UTC)


def _windows(source: str = "env-override") -> Windows:
    return Windows(
        discovery=(dt.date(2022, 1, 1), dt.date(2024, 4, 27)),
        oos=(dt.date(2024, 7, 1), dt.date(2025, 12, 31)),
        coverage_start=dt.date(2016, 7, 5),
        coverage_end=dt.date(2026, 6, 24),
        horizon_days=65,
        binding_datasets=("strikes", "bars"),
        source=source,
    )


def _cfg(tmp_path: Path, *, windows: Windows | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        prereg_dir=tmp_path / "prereg",
        now_fn=lambda: _NOW,
        coverage_registry_path=None,
        windows=windows,
    )


def _hyp(params: dict) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-B2",
        sleeve_id="SIM-b2",
        edge_id=str(params.get("edge_id", "edge-1")),
        mechanism="mechanism text for the B2 prereg fixture",
        as_of=_NOW,
        params=params,
    )


# --- spec_to_params round-trips the priced object -----------------------------


def test_spec_to_params_round_trips_deltas_and_dte() -> None:
    spec = spec_for("EDGE-13-squeeze-ultra-system")
    params = spec_to_params(spec)
    assert params["long_delta"] == spec.long_delta == 0.4
    assert params["short_delta"] == spec.short_delta == 0.2
    assert params["target_dte"] == 30
    assert params["target_dte_low"] == 25
    assert params["target_dte_high"] == 35


def test_spec_to_params_stays_byte_identical_for_delta_less_specs() -> None:
    spec = spec_for("EDGE-02-ivpctile-extreme-short")
    assert spec.long_delta is None and spec.target_dte is None
    params = spec_to_params(spec)
    for key in ("long_delta", "short_delta", "target_dte", "target_dte_low", "target_dte_high"):
        assert key not in params  # conditional emission (the file's convention)


# --- the prereg windows block -------------------------------------------------


def test_prereg_renders_windows_with_env_override_source(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, windows=_windows("env-override"))
    path = loop._write_prereg(cfg, _hyp({}), "CID-W1")  # type: ignore[arg-type]
    text = path.read_text(encoding="utf-8")
    assert "Pre-registered windows" in text
    # Full-line assertions (review vacuity finding): a wholesale
    # discovery<->OOS swap must fail, not just a missing date.
    assert "**Discovery:** 2022-01-01 .. 2024-04-27" in text
    assert "**OOS:** 2024-07-01 .. 2025-12-31" in text
    assert "**Source:** env-override" in text


def test_prereg_renders_windows_derived_source(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, windows=_windows("derived"))
    text = loop._write_prereg(cfg, _hyp({}), "CID-W2").read_text(encoding="utf-8")  # type: ignore[arg-type]
    # The Source line states the provenance precisely (the block's legend
    # explains both values in prose, so assert the line itself).
    assert "**Source:** derived" in text
    assert "**Source:** env-override" not in text


def test_prereg_omits_windows_block_when_cfg_carries_none(tmp_path: Path) -> None:
    """Byte-compat: a cfg without resolved windows (hermetic fixtures, older
    callers) omits the block rather than fabricating window provenance."""
    cfg = _cfg(tmp_path, windows=None)
    text = loop._write_prereg(cfg, _hyp({}), "CID-W3").read_text(encoding="utf-8")  # type: ignore[arg-type]
    assert "Pre-registered windows" not in text


# --- the priced-object + exit-policy block ------------------------------------


def test_prereg_renders_priced_object_with_exit_policy_hash(tmp_path: Path) -> None:
    spec = spec_for("EDGE-15-weekly-wires-system")
    params = spec_to_params(spec)
    cfg = _cfg(tmp_path)
    text = loop._write_prereg(cfg, _hyp(params), "CID-P1").read_text(encoding="utf-8")  # type: ignore[arg-type]
    assert "Pre-registered priced object" in text
    # FULL-LINE assertions (review vacuity finding, mutation-proven: bare
    # substrings were satisfied by the ## Params dict repr and the edge id —
    # a swapped long/short rendering passed). These bind the block's
    # field-value pairs (EDGE-15: 0.3/0.5, 21 in [15, 30]).
    assert "**long_delta:** 0.3" in text
    assert "**short_delta:** 0.5" in text
    assert "**target_dte:** 21" in text
    assert "**target_dte_low:** 15" in text
    assert "**target_dte_high:** 30" in text
    # The exit policy rides verbatim IN THE BLOCK + hashed — the un-HARKable
    # anchor (block-scoped: the ## Params repr also carries the text, so the
    # assertion pins the rendered block itself).
    assert f"**Exit policy (verbatim):**\n{spec.stops}\n" in text
    assert hashlib.sha256(spec.stops.encode("utf-8")).hexdigest() in text


def test_prereg_priced_object_names_sim_defaults_when_spec_is_silent(tmp_path: Path) -> None:
    params = spec_to_params(spec_for("EDGE-02-ivpctile-extreme-short"))
    cfg = _cfg(tmp_path)
    text = loop._write_prereg(cfg, _hyp(params), "CID-P2").read_text(encoding="utf-8")  # type: ignore[arg-type]
    assert "Pre-registered priced object" in text
    # No fabricated numbers: absent deltas/DTE are NAMED as the sim's own
    # frozen defaults, not invented values — exact-line assertion (review
    # vacuity finding: a fabricated number suffixed '(sim default)' passed
    # the loose check).
    assert "**long_delta:** sim's own frozen default (none declared)" in text
    assert "**target_dte:** sim's own frozen default (none declared)" in text


# --- the extended seed reconciliations (fail LOUD on divergence) --------------


def _runner(tmp_path: Path):
    """Hermetic runner; the reconciliation seam (_resolve_spec) runs BEFORE
    any pricing/loader work, so these tests exercise it directly — a full
    run() on a real system spec would walk unstubbed production paths."""
    from optionsr.agents.research.campaign_runner import EdgeCampaignRunner

    def _loader(_t: str, _d: str, **_k: object) -> pd.DataFrame:
        return pd.DataFrame(columns=["trade_date", "sig"])

    return EdgeCampaignRunner(
        discovery_window=(dt.date(2023, 1, 1), dt.date(2023, 6, 30)),
        oos_window=(dt.date(2023, 7, 1), dt.date(2023, 12, 31)),
        iv_loader=_loader,
        system_loader=_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "art",
    )


def test_declared_delta_divergence_fails_loud(tmp_path: Path) -> None:
    from optionsr.agents.research.campaign_runner import PricingParamsPreregDivergenceError

    spec = spec_for("EDGE-13-squeeze-ultra-system")
    params = spec_to_params(spec)
    params["long_delta"] = 0.5  # spec carries 0.4 — the prereg would lie
    with pytest.raises(PricingParamsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(params))


def test_declared_dte_divergence_fails_loud(tmp_path: Path) -> None:
    from optionsr.agents.research.campaign_runner import PricingParamsPreregDivergenceError

    spec = spec_for("EDGE-15-weekly-wires-system")
    params = spec_to_params(spec)
    params["target_dte_high"] = 45  # spec carries 30
    with pytest.raises(PricingParamsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(params))


def test_declared_stops_divergence_fails_loud(tmp_path: Path) -> None:
    from optionsr.agents.research.campaign_runner import StopsPreregDivergenceError

    spec = spec_for("EDGE-13-squeeze-ultra-system")
    params = spec_to_params(spec)
    params["stops"] = "post-hoc edited exit policy"
    with pytest.raises(StopsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(params))


def test_identity_and_absence_both_pass_reconciliation(tmp_path: Path) -> None:
    """spec_to_params identity passes by construction; a hand-built hypothesis
    declaring NONE of the pricing keys also passes (the h_max precedent:
    reconciliation binds declarations, completeness binds the dispatcher)."""
    spec = spec_for("EDGE-13-squeeze-ultra-system")
    runner = _runner(tmp_path)
    assert runner._resolve_spec(_hyp(spec_to_params(spec))).edge_id == spec.edge_id
    assert (
        runner._resolve_spec(_hyp({"edge_id": "EDGE-13-squeeze-ultra-system"})).edge_id
        == spec.edge_id
    )


# --- review round: reconciliation extensions + rendering completeness ---------


def test_declared_structure_divergence_fails_loud(tmp_path: Path) -> None:
    from optionsr.agents.research.campaign_runner import PricingParamsPreregDivergenceError

    params = spec_to_params(spec_for("EDGE-13-squeeze-ultra-system"))
    params["structure"] = "calendar"  # spec prices debit_vertical
    with pytest.raises(PricingParamsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(params))


def test_declared_universe_divergence_fails_loud(tmp_path: Path) -> None:
    """On an EXPLICIT-universe seed the ticker list reconciles (a policy seed
    binds the POLICY instead — see the policy-replay test below)."""
    from optionsr.agents.research.campaign_runner import PricingParamsPreregDivergenceError

    spec = spec_for("EDGE-02-ivpctile-extreme-short")
    assert spec.universe_policy is None and spec.universe  # explicit-universe seed
    params = spec_to_params(spec)
    params["universe"] = ["TSLA"]
    with pytest.raises(PricingParamsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(params))


def test_non_numeric_declared_value_raises_the_named_error(tmp_path: Path) -> None:
    from optionsr.agents.research.campaign_runner import PricingParamsPreregDivergenceError

    params = spec_to_params(spec_for("EDGE-13-squeeze-ultra-system"))
    params["long_delta"] = "abc"  # unparseable — must still be the NAMED error
    with pytest.raises(PricingParamsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(params))


def test_prereg_registers_entry_timing_with_named_default(tmp_path: Path) -> None:
    params = spec_to_params(spec_for("EDGE-02-ivpctile-extreme-short"))
    cfg = _cfg(tmp_path)
    text = loop._write_prereg(cfg, _hyp(params), "CID-ET").read_text(encoding="utf-8")  # type: ignore[arg-type]
    # The fill-timing convention is registered even at its default (the h_max
    # named-default pattern; review completeness finding).
    assert "**entry_timing:** t+1" in text


def test_legacy_artifact_without_structure_params_replays_reconciliation_free() -> None:
    """Review finding: hypothesis_from_artifact None-set the five pricing keys
    for a legacy artifact lacking structure_params, which the reconciliation
    reads as an explicit None declaration vs the seed's real values -> a
    spurious divergence. Absent structure_params must OMIT the keys (absent
    passes; the h_max precedent)."""
    from optionsr.agents.research.replication import hypothesis_from_artifact

    legacy = {
        "correlation_id": "CAMP-LEGACY01",
        "edge_id": "EDGE-13-squeeze-ultra-system",
        "hypothesis_id": "H-LEGACY",
        "sleeve_id": "EDGE-13-squeeze-ultra-system",
        "structure": "debit_vertical",
        "trigger": "system:squeeze_ultra.system_score > 70.0",
        "discovery_window": ["2023-01-01", "2023-06-30"],
        "oos_window": ["2023-07-01", "2023-12-31"],
        "n_events_discovery": 0,
        "n_events_oos": 0,
        "regime_conditioning": False,
        "coverage": None,
        # NO structure_params key — the legacy shape.
    }
    hyp = hypothesis_from_artifact(legacy)
    for key in ("long_delta", "short_delta", "target_dte", "target_dte_low", "target_dte_high"):
        assert key not in hyp.params


def test_prereg_windows_runner_divergence_fails_loud(tmp_path: Path) -> None:
    """The block claims the campaign runs EXACTLY these windows — a cfg whose
    runner was constructed with different windows must fail loud, not commit
    a false registration (review finding: the tie was trust-by-construction)."""
    cfg = _cfg(tmp_path, windows=_windows("derived"))
    cfg.campaign_runner = SimpleNamespace(
        _discovery=(dt.date(2016, 1, 1), dt.date(2020, 1, 1)),
        _oos=(dt.date(2024, 7, 1), dt.date(2025, 12, 31)),
    )
    with pytest.raises(ValueError, match="divergence"):
        loop._write_prereg(cfg, _hyp({}), "CID-WD")  # type: ignore[arg-type]


def test_policy_universe_replay_passes_reconciliation(tmp_path: Path) -> None:
    """B2 verifier regression (reproduced on the LIVE EDGE-15 artifact): a
    policy-universe seed registers universe=() + the named policy; a replay's
    params carry the policy's RESOLVED ticker set (or the coverage fallback),
    which is the policy's OUTPUT, not a divergent declaration. The universe
    reconciliation must bind the POLICY on policy seeds, never the resolved
    set (SYSTEM_UNIVERSE_POLICY_AMENDMENT doctrine: universe [] + named
    policy IS the registration)."""
    spec = spec_for("EDGE-15-weekly-wires-system")
    assert spec.universe == () and spec.universe_policy == "liquid_chain"
    params = spec_to_params(spec)
    params["universe"] = ["A", "AA", "AAL", "SPY"]  # a resolved as-of set
    resolved = _runner(tmp_path)._resolve_spec(_hyp(params))
    assert resolved.universe_policy == "liquid_chain"
    # The POLICY still reconciles on policy seeds: a divergent policy raises.
    from optionsr.agents.research.campaign_runner import PricingParamsPreregDivergenceError

    bad = spec_to_params(spec)
    bad["universe_policy"] = "not_a_policy"
    with pytest.raises(PricingParamsPreregDivergenceError):
        _runner(tmp_path)._resolve_spec(_hyp(bad))


# --- LoopConfig threading -----------------------------------------------------


def test_loop_config_has_a_windows_field() -> None:
    from optionsr.agents.research.loop import LoopConfig

    assert "windows" in {f.name for f in LoopConfig.__dataclass_fields__.values()}


# --- the managed-dispatch prereg registration (R1; task #10a) -----------------


def _managed_params(edge: str, system: str) -> dict:
    from optionsr.agents.research.exit_policies import load_exit_policy_dict

    params = spec_to_params(spec_for(edge))
    params["managed"] = True
    params["exit_policy"] = load_exit_policy_dict(system)[0]
    return params


def test_prereg_renders_managed_policy_verbatim_with_canonical_sha(tmp_path: Path) -> None:
    """The managed dispatch's prereg registers the exit policy VERBATIM in
    canonical JSON with the SAME sha256 canonicalization the artifact records
    (exit_policies.policy_sha256) — prereg-hash == artifact-hash is checkable
    end-to-end, the un-HARKable anchor the handoff names."""
    import json

    from optionsr.agents.research.exit_policies import load_exit_policy_dict, policy_sha256

    params = _managed_params("EDGE-15-weekly-wires-system", "weekly_wires")
    text = loop._write_prereg(_cfg(tmp_path), _hyp(params), "CID-M1").read_text(  # type: ignore[arg-type]
        encoding="utf-8"
    )
    policy, sha = load_exit_policy_dict("weekly_wires")
    assert "**Managed exit pricing (R1):** params managed: true" in text
    assert json.dumps(policy, sort_keys=True) in text
    assert f"**Managed exit-policy sha256:** {sha}" in text
    assert sha == policy_sha256(policy)


def test_prereg_managed_without_declared_policy_names_the_config_resolution(
    tmp_path: Path,
) -> None:
    """managed:true with no declared exit_policy renders an HONEST note (the
    runner resolves from config at run) — never a fabricated hash."""
    params = spec_to_params(spec_for("EDGE-15-weekly-wires-system"))
    params["managed"] = True
    text = loop._write_prereg(_cfg(tmp_path), _hyp(params), "CID-M2").read_text(  # type: ignore[arg-type]
        encoding="utf-8"
    )
    assert "**Managed exit pricing (R1):** params managed: true" in text
    assert "config/exit_policies.yaml" in text
    assert "**Managed exit-policy sha256:**" not in text


def test_prereg_unmanaged_priced_object_has_no_managed_block(tmp_path: Path) -> None:
    """Byte-compat: an unmanaged prereg carries NO managed rendering (the
    conditional-emission rule — unmanaged preregs stay byte-identical)."""
    params = spec_to_params(spec_for("EDGE-15-weekly-wires-system"))
    text = loop._write_prereg(_cfg(tmp_path), _hyp(params), "CID-M3").read_text(  # type: ignore[arg-type]
        encoding="utf-8"
    )
    assert "Managed exit" not in text
