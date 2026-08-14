"""R1 CORE stage 2: the campaign runner's MANAGED pricing path.

A managed campaign (params ``managed: true`` — the EDGE-13/15 re-run form)
prices each entered event through the ruled exit policy
(config/exit_policies.yaml, the operator's add.18 transcription) instead of
hold-to-settlement:

* the GATE-CONSUMED series (CampaignResult.net_pnls / oos_net_stopfill and
  the artifact's per_trial arrays — the B3 self-sufficiency invariant: the
  artifact records what the gate consumed) become the MANAGED series;
* the artifact gains a ``managed`` block: the policy echo + sha256, the
  per-event tranche detail (reason/date/lots), the unmanaged reference
  series, deferral/censoring population counts, and the
  PRICED-AT-EOD-MARKS disclosure;
* squeeze_ultra-family campaigns also price the ruled SENSITIVITY policy
  report-only (``managed_sensitivity`` block; no gate read, no extra trial);
* an unruled system or structure fails LOUD (blocked_on_engine) — never a
  silent unmanaged fallback;
* a params-declared exit_policy reconciles against the config (the B2
  divergence family);
* the DEFAULT (non-managed) path stays byte-identical — the golden artifact
  pin in test_campaign_runner_grid.py is the proof.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import Hypothesis

_NOW = datetime(2024, 1, 1, tzinfo=UTC)
_DISC = (dt.date(2023, 12, 1), dt.date(2024, 1, 31))
_OOS = (dt.date(2024, 2, 1), dt.date(2024, 6, 30))
_ENTRY = dt.date(2024, 1, 2)
_EXPIRY = dt.date(2024, 2, 12)  # dte 41 from _ENTRY, in the frozen [25, 45] band


def _hyp(
    *,
    dataset: str = "system:weekly_wires",
    structure: str = "put_credit_vertical",
    managed: bool = True,
    extra: dict | None = None,
) -> Hypothesis:
    params: dict[str, object] = {
        "correlation_id": "CAMP-MANAGED000001",
        "family": "system_primary",
        "readiness": "runnable",
        "dataset": dataset,
        "trigger_column": "system_score",
        "trigger_op": ">",
        "trigger_threshold": 70.0,
        "structure": structure,
        "universe": ("SPY",),
    }
    if managed:
        params["managed"] = True
    if extra:
        params.update(extra)
    return Hypothesis(
        hypothesis_id="H-R1",
        sleeve_id="SIM-r1",
        edge_id="EDGE-R1-TEST",
        mechanism="managed-exit pricing fixture",
        as_of=_NOW,
        params=params,
    )


def _score_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    # One discovery trigger (2024-01-02); nothing in OOS.
    return pd.DataFrame({"trade_date": [_ENTRY.isoformat()], "system_score": [80.0]})


def _entry_chain() -> pd.DataFrame:
    """The smoke five-strike WIDE chain (the injected runner-seam contract —
    the LONG->wide pivot lives only in the production default loader) at dte
    ~40 (expiry 2024-02-12): PCV picks short |0.30| -> K95 (putMid 0.32),
    long |0.15| -> K90 (putMid 0.11); B4 entry credit 0.21."""
    return pd.DataFrame(
        {
            "strike": [90, 95, 100, 105, 110],
            "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
            "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
            "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
            "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
            "putAskPrice": [0.12, 0.34, 1.00, 2.20, 4.40],
            "expirDate": [_EXPIRY.isoformat()] * 5,
            "dte": [40] * 5,
            "callOpenInterest": [500.0] * 5,
            "callVolume": [40.0] * 5,
            "putOpenInterest": [600.0] * 5,
            "putVolume": [50.0] * 5,
        }
    )


def _exit_chain(short_mid: float, long_mid: float) -> pd.DataFrame:
    """Exit-day marks for the two put legs (engine reads expirDate + strike
    + put quotes; dte irrelevant to marking)."""
    return pd.DataFrame(
        {
            "strike": [95.0, 90.0],
            "expirDate": [_EXPIRY.isoformat()] * 2,
            "dte": [30, 30],
            "putBidPrice": [short_mid - 0.01, long_mid - 0.005],
            "putAskPrice": [short_mid + 0.01, long_mid + 0.005],
            "callBidPrice": [5.0, 9.0],
            "callAskPrice": [5.2, 9.2],
        }
    )


_TARGET_DAY = dt.date(2024, 1, 10)
# R9 entry timing: the 2024-01-02 signal FILLS t+1 -> the entry date the
# managed engine walks from is 2024-01-03.
_FILL_DAY = dt.date(2024, 1, 3)


def _chain_loader(ticker: str, day: dt.date) -> pd.DataFrame | None:
    if day in (_ENTRY, _FILL_DAY):
        return _entry_chain()
    if day >= _TARGET_DAY:
        # Decayed marks: close cost 0.03 -> profit (0.21-0.03)/0.21 = 85.7%
        # of max -> the ruled 0.80 target fires on the FIRST such day. (Long
        # mid 0.01 keeps its bid POSITIVE — a zero bid is honestly unmarkable
        # under the B4 both-sides validation, which an earlier fixture
        # tripped: 0.005 mid - 0.005 half-spread = bid 0.0 -> no mark.)
        return _exit_chain(0.04, 0.01)  # short mid 0.04, long mid 0.01
    # Pre-target days: rich marks, no fire (close cost 0.15 -> 29%).
    return _exit_chain(0.20, 0.05)


def _bars_loader(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
    dates = pd.bdate_range(dt.date(2023, 10, 2), dt.date(2024, 6, 28)).date
    keep = [d for d in dates if start <= d <= end]
    return pd.DataFrame(
        {
            "trade_date": keep,
            "open": [100.0] * len(keep),
            "high": [101.0] * len(keep),
            "low": [99.0] * len(keep),
            "close": [100.0] * len(keep),
            "volume": [1e6] * len(keep),
        }
    )


def _make_runner(tmp_path: Path, **overrides: object) -> EdgeCampaignRunner:
    defaults: dict[str, object] = {
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "iv_loader": lambda *a, **k: pd.DataFrame(),
        "system_loader": _score_loader,
        "chain_loader": _chain_loader,
        "underlying_loader": lambda _t, _d: 100.0,
        "binom_test": lambda _k, _n, _p: 0.04,
        "artifact_dir": tmp_path / "art",
        "bars_loader": _bars_loader,
    }
    defaults.update(overrides)
    return EdgeCampaignRunner(**defaults)  # type: ignore[arg-type]


def _artifact(uri: str) -> dict:
    return json.loads(Path(uri.removeprefix("file://")).read_text(encoding="utf-8"))


# --- the managed path ---------------------------------------------------------


class TestManagedPath:
    def test_gate_series_is_the_managed_series(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        assert result.status == "ok"
        assert len(result.net_pnls) == 1
        # UNMANAGED would be full credit at settlement (+21 gross - entry
        # costs charged by the sim). MANAGED exits at the 80% target: profit
        # ~0.175/spread gross of exit costs — strictly LESS than the
        # unmanaged hold-to-worthless P&L for this fixture.
        art = _artifact(result.artifact_uri)
        managed = art["managed"]
        unmanaged_net = managed["unmanaged"]["discovery"]["net_pnls"]
        assert result.net_pnls[0] < unmanaged_net[0]
        # B3 invariant: per_trial records the GATE-CONSUMED (managed) series.
        assert art["per_trial"]["discovery"]["net_pnls"] == result.net_pnls

    def test_managed_block_records_policy_tranches_and_disclosure(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        managed = _artifact(result.artifact_uri)["managed"]
        assert managed["system"] == "weekly_wires"
        assert managed["policy"]["rules"][0]["kind"] == "profit_target"
        raw = json.dumps(managed["policy"], sort_keys=True).encode("utf-8")
        assert managed["policy_sha256"] == hashlib.sha256(raw).hexdigest()
        events = managed["discovery"]["events"]
        assert len(events) == 1
        tranche = events[0]["tranches"][0]
        assert tranche["reason"] == "profit_target"
        assert tranche["exit_date"] == _TARGET_DAY.isoformat()
        assert "PRICED-AT-EOD-MARKS" in managed["eod_marks_disclosure"]
        assert managed["discovery"]["censored_count"] == 0

    def test_exit_reasons_ride_the_b3_per_trial_arrays(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        block = _artifact(result.artifact_uri)["per_trial"]["discovery"]
        assert block["exit_reasons"] == ["profit_target"]
        assert block["exit_times"] == [f"{_TARGET_DAY.isoformat()}T00:00:00+00:00"]

    def test_unmanaged_run_has_no_managed_block(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(managed=False), regime_conditioning=False)
        art = _artifact(result.artifact_uri)
        assert "managed" not in art
        assert "managed_sensitivity" not in art


# --- fail-loud boundaries -----------------------------------------------------


class TestManagedFailLoud:
    def test_unruled_system_blocks_on_engine(self, tmp_path: Path) -> None:
        # true_momentum is a registered system with NO ruled exit policy.
        result = _make_runner(
            tmp_path,
            system_loader=_score_loader,
        ).run(_hyp(dataset="system:true_momentum"), regime_conditioning=False)
        assert result.status == "blocked_on_engine"
        assert "exit policy" in result.blocked_reason

    def test_unruled_structure_blocks_on_engine(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(
            _hyp(structure="iron_condor"), regime_conditioning=False
        )
        assert result.status == "blocked_on_engine"
        assert "structure" in result.blocked_reason

    def test_declared_policy_divergence_fails_loud(self, tmp_path: Path) -> None:
        from optionsr.agents.research.campaign_runner import (
            ExitPolicyPreregDivergenceError,
        )

        bad_policy = {"reference_lots": 1, "rules": [{"kind": "profit_target", "fraction": 0.5}]}
        with pytest.raises(ExitPolicyPreregDivergenceError):
            _make_runner(tmp_path).run(
                _hyp(extra={"exit_policy": bad_policy}), regime_conditioning=False
            )

    def test_declared_policy_identity_passes(self, tmp_path: Path) -> None:
        from optionsr.agents.research.exit_policies import load_exit_policy_dict

        declared, _sha = load_exit_policy_dict("weekly_wires")
        result = _make_runner(tmp_path).run(
            _hyp(extra={"exit_policy": declared}), regime_conditioning=False
        )
        assert result.status == "ok"


# --- the sensitivity leg (report-only) ----------------------------------------


class TestSensitivityLeg:
    def test_squeeze_family_prices_sensitivity_report_only(self, tmp_path: Path) -> None:
        # squeeze_ultra has a ruled sensitivity policy; the fixture reuses the
        # PCV structure for hermeticity (the policy engine is
        # structure-agnostic across the two ruled structures).
        result = _make_runner(tmp_path).run(
            _hyp(dataset="system:squeeze_ultra", extra=None), regime_conditioning=False
        )
        assert result.status == "ok"
        art = _artifact(result.artifact_uri)
        assert "managed_sensitivity" in art
        # Report-only: the gate series equals the PRIMARY policy's series.
        assert art["per_trial"]["discovery"]["net_pnls"] == result.net_pnls
        assert art["managed_sensitivity"]["policy"]["rules"][-1]["kind"] == "ema_close_stop"

    def test_weekly_wires_has_no_sensitivity_block(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        assert "managed_sensitivity" not in _artifact(result.artifact_uri)


# --- populations --------------------------------------------------------------


class TestManagedPopulations:
    def test_censored_events_excluded_from_gate_series_and_counted(self, tmp_path: Path) -> None:
        # The DDS-class path (design §2.3(c)): the chain exists at ENTRY and
        # then never again. The weekly_wires T rule (Exit-at-2-DTE) FIRES by
        # calendar, but no marked day ever exists to price it -> the exit
        # defers past expiry and the event CENSORS into its own population
        # bucket — excluded from the gate series, counted in the block.
        def _entry_only_chain(ticker: str, day: dt.date) -> pd.DataFrame | None:
            return _entry_chain() if day in (_ENTRY, _FILL_DAY) else None

        result = _make_runner(tmp_path, chain_loader=_entry_only_chain).run(
            _hyp(), regime_conditioning=False
        )
        assert result.status == "ok"
        assert result.net_pnls == []  # the censored event never enters the gate series
        managed = _artifact(result.artifact_uri)["managed"]
        assert managed["discovery"]["censored_count"] == 1
        assert "unmarked" in managed["discovery"]["censored_reasons"][0]
