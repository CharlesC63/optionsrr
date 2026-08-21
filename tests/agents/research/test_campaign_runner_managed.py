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


# --- review round: entry-cost basis, grid coverage, units teeth, fill anchor --


class TestReviewRoundFixes:
    def test_managed_series_nets_the_sims_entry_cost_basis(self, tmp_path: Path) -> None:
        """The review's BLOCKING entry-cost finding, pinned: the managed
        gate series must net the SIM'S entry leg costs (the engine nets exit
        costs only), and the artifact's unmanaged reference must be the
        actual unmanaged series — ONE cost basis across the whole record.
        (weekly_wires always exits via T/backstop, so the identity is pinned
        through the artifact's own recorded decomposition.)"""
        managed = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        art = _artifact(managed.artifact_uri)
        event = art["managed"]["discovery"]["events"][0]
        taught_total = sum(t["pnl_per_spread"] * t["lots"] for t in event["tranches"])
        taught_total += event["settlement_pnl_per_spread"] * event["remainder_lots"]
        assert event["entry_cost_per_spread"] > 0  # the sim really charged entry legs
        assert managed.net_pnls[0] == pytest.approx(
            taught_total / 1 - event["entry_cost_per_spread"]
        )
        # Basis consistency: the recorded unmanaged reference IS the actual
        # unmanaged run's series (net of the same entry costs).
        unmanaged = _make_runner(tmp_path).run(_hyp(managed=False), regime_conditioning=False)
        assert art["managed"]["unmanaged"]["discovery"]["net_pnls"] == pytest.approx(
            unmanaged.net_pnls
        )
        assert event["unmanaged_net_pnl"] == pytest.approx(unmanaged.net_pnls[0])

    def test_per_spread_units_have_numeric_teeth(self, tmp_path: Path) -> None:
        """Kills the review's escaped M2 mutation: per_spread must equal
        (tranche P&L + settlement x remainder) / reference_lots minus the
        entry cost — asserted from the block's own recorded decomposition."""
        result = _make_runner(tmp_path).run(
            _hyp(dataset="system:squeeze_ultra"), regime_conditioning=False
        )
        assert result.status == "ok"
        managed = _artifact(result.artifact_uri)["managed"]
        assert managed["reference_lots"] == 3
        event = managed["discovery"]["events"][0]
        taught_total = sum(t["pnl_per_spread"] * t["lots"] for t in event["tranches"])
        taught_total += event["settlement_pnl_per_spread"] * event["remainder_lots"]
        expected_per_spread = taught_total / 3 - event["entry_cost_per_spread"]
        assert event["net_managed_per_spread"] == pytest.approx(expected_per_spread)
        assert result.net_pnls[0] == pytest.approx(expected_per_spread)

    def test_exits_anchor_on_the_fill_day_not_the_signal_day(self, tmp_path: Path) -> None:
        """Review fix: the engine walks from the FILL day (t+1), so marks
        that would fire ON the fill day cannot exit before the day after."""

        def _fire_from_fill(ticker: str, day: dt.date) -> pd.DataFrame | None:
            if day in (_ENTRY, _FILL_DAY):
                return _entry_chain()
            return _exit_chain(0.04, 0.01)  # target-eligible from the first mark day

        result = _make_runner(tmp_path, chain_loader=_fire_from_fill).run(
            _hyp(), regime_conditioning=False
        )
        block = _artifact(result.artifact_uri)["per_trial"]["discovery"]
        exit_day = dt.date.fromisoformat(block["exit_times"][0][:10])
        assert exit_day > _FILL_DAY  # never on/before the fill itself

    def test_atr_anchor_uses_the_fill_day_close(self, tmp_path: Path) -> None:
        """Verifier-round teeth (the exit-day pin alone couldn't catch a
        signal-day revert): a differential fixture where the SIGNAL-day
        anchor (close 100) would fire both ATR rungs on the rise to 105.2
        while the FILL-day anchor (close 104, move 1.2 < 1.5 x ATR(2)) fires
        none — the fill-day anchor must govern."""

        def _step_bars(ticker: str, start: dt.date, end: dt.date) -> pd.DataFrame:
            dates = [d for d in pd.bdate_range(dt.date(2023, 10, 2), dt.date(2024, 6, 28)).date]
            closes = []
            for d in dates:
                if d < _FILL_DAY:
                    closes.append(100.0)
                elif d == _FILL_DAY:
                    closes.append(104.0)
                else:
                    closes.append(105.2)
            keep = [(d, c) for d, c in zip(dates, closes, strict=True) if start <= d <= end]
            return pd.DataFrame(
                {
                    "trade_date": [d for d, _ in keep],
                    "open": [c for _, c in keep],
                    "high": [c + 1.0 for _, c in keep],
                    "low": [c - 1.0 for _, c in keep],
                    "close": [c for _, c in keep],
                    "volume": [1e6] * len(keep),
                }
            )

        result = _make_runner(tmp_path, bars_loader=_step_bars).run(
            _hyp(dataset="system:squeeze_ultra"), regime_conditioning=False
        )
        assert result.status == "ok"
        event = _artifact(result.artifact_uri)["managed"]["discovery"]["events"][0]
        # Fill-day anchor: no ATR rung fires; the remainder settles.
        assert [t for t in event["tranches"] if t["reason"] == "atr_target"] == []
        assert event["remainder_lots"] == 3

    def test_managed_grid_path_covers_the_re_run_form(self, tmp_path: Path) -> None:
        """The re-runs are GRID campaigns — pin the managed grid path:
        per-cell B3 (per_trial == the managed series) and the
        threshold-keyed managed cells beside grid.cells."""
        result = _make_runner(tmp_path, binom_test=lambda _k, _n, _p: 0.9).run(
            _hyp(extra={"trigger_threshold": None, "trigger_threshold_grid": [70.0, 75.0]}),
            regime_conditioning=False,
        )
        assert result.status == "ok"
        art = _artifact(result.artifact_uri)
        assert len(art["grid"]["cells"]) == 2
        managed = art["managed"]
        assert [c["threshold"] for c in managed["cells"]] == [70.0, 75.0]
        # The gate cell's per_trial records the managed series (B3 invariant
        # per cell); the 75 cell has no trigger (score 80 > 70 only).
        gate_cell = art["grid"]["cells"][0]
        assert gate_cell["per_trial"]["discovery"]["exit_reasons"] == ["profit_target"]
        assert "unpriced_management" not in art

    def test_unpriced_block_suppressed_on_managed_artifacts_only(self, tmp_path: Path) -> None:
        stops = {"stops": "deck: GTC buyback at 80% max profit"}
        managed = _make_runner(tmp_path).run(_hyp(extra=stops), regime_conditioning=False)
        assert "unpriced_management" not in _artifact(managed.artifact_uri)
        unmanaged = _make_runner(tmp_path).run(
            _hyp(managed=False, extra=stops), regime_conditioning=False
        )
        assert "unpriced_management" in _artifact(unmanaged.artifact_uri)

    def test_replication_rebuild_keeps_the_managed_flag_and_policy(self, tmp_path: Path) -> None:
        from optionsr.agents.research.replication import hypothesis_from_artifact

        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        art = _artifact(result.artifact_uri)
        hyp = hypothesis_from_artifact(art)
        assert hyp.params.get("managed") is True
        assert hyp.params.get("exit_policy") == art["managed"]["policy"]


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


# --- B1: population + managed-memo records ride the RESULT (memo substrate) ---


class TestB1ResultRecords:
    def test_population_rides_the_single_result(self, tmp_path: Path) -> None:
        """B1 substrate: the runner attaches per-cell/per-phase population
        accounting to the RESULT (triggered/priced/sim-skipped/censored/
        deferred) so the memo renders it without re-parsing the artifact."""
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        pop = result.population
        assert pop is not None
        (cell,) = pop["cells"]
        assert cell["cell"] == "primary"
        assert cell["gate"] is True
        assert cell["discovery"] == {
            "triggered": 1,
            "priced": 1,
            "sim_skipped": {},
            "managed_censored": 0,
            "managed_deferred_tranches": 0,
        }
        assert cell["oos"] == {
            "triggered": 0,
            "priced": 0,
            "sim_skipped": {},
            "managed_censored": 0,
            "managed_deferred_tranches": 0,
        }

    def test_population_counts_the_censored_event(self, tmp_path: Path) -> None:
        def _entry_only_chain(ticker: str, day: dt.date) -> pd.DataFrame | None:
            return _entry_chain() if day in (_ENTRY, _FILL_DAY) else None

        result = _make_runner(tmp_path, chain_loader=_entry_only_chain).run(
            _hyp(), regime_conditioning=False
        )
        (cell,) = result.population["cells"]
        # The censored event left the gate series (priced 0) and is COUNTED —
        # the population line is where the shrinkage becomes visible.
        assert cell["discovery"]["triggered"] == 1
        assert cell["discovery"]["priced"] == 0
        assert cell["discovery"]["managed_censored"] == 1

    def test_unmanaged_population_carries_no_managed_counts(self, tmp_path: Path) -> None:
        """Unmanaged campaigns get population lines too — with the managed
        buckets HONESTLY absent (None), never fabricated zeros."""
        result = _make_runner(tmp_path).run(_hyp(managed=False), regime_conditioning=False)
        assert result.managed_memo is None
        (cell,) = result.population["cells"]
        assert cell["discovery"]["triggered"] == 1
        assert cell["discovery"]["priced"] == 1
        assert cell["discovery"]["managed_censored"] is None
        assert cell["discovery"]["managed_deferred_tranches"] is None

    def test_managed_memo_rides_the_result(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        art = _artifact(result.artifact_uri)
        memo = result.managed_memo
        assert memo is not None
        assert memo["system"] == "weekly_wires"
        assert memo["policy_sha256"] == art["managed"]["policy_sha256"]
        assert memo["reference_lots"] == 1
        assert memo["censored"] == {"discovery": 0, "oos": 0}
        assert memo["deferred_tranches"] == {"discovery": 0, "oos": 0}
        assert "PRICED-AT-EOD-MARKS" in memo["eod_marks_disclosure"]
        assert "PER SPREAD" in memo["units"]
        assert memo["sensitivity_policy_sha256"] is None  # weekly_wires: none ruled

    def test_managed_memo_records_the_sensitivity_sha(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(
            _hyp(dataset="system:squeeze_ultra", extra=None), regime_conditioning=False
        )
        art = _artifact(result.artifact_uri)
        assert (
            result.managed_memo["sensitivity_policy_sha256"]
            == (art["managed_sensitivity"]["policy_sha256"])
        )

    def test_grid_population_is_per_cell(self, tmp_path: Path) -> None:
        # Grid [70, 85] with score 80: cell 70 triggers, cell 85 does NOT —
        # 'gate' = the gate-consumed representative (NOT a BH 'selected' claim;
        # the review's semantics-collision fix — all BH fail here).
        # so the best-sampled gate representative is thr=70 (all BH fail at
        # binom 0.9) and the two cells carry DIFFERENT population lines.
        result = _make_runner(tmp_path, binom_test=lambda _k, _n, _p: 0.9).run(
            _hyp(extra={"trigger_threshold": None, "trigger_threshold_grid": [70.0, 85.0]}),
            regime_conditioning=False,
        )
        cells = result.population["cells"]
        assert [c["cell"] for c in cells] == ["thr=70", "thr=85"]
        assert [c["gate"] for c in cells] == [True, False]
        assert cells[0]["discovery"]["triggered"] == 1
        assert cells[0]["discovery"]["priced"] == 1
        assert cells[1]["discovery"]["triggered"] == 0
        assert cells[1]["discovery"]["priced"] == 0
        # The managed memo's counts are the GATE (selected) cell's.
        assert result.managed_memo is not None
        assert result.managed_memo["censored"] == {"discovery": 0, "oos": 0}

    def test_deferred_tranche_count_helper(self) -> None:
        from optionsr.agents.research.campaign_runner import _deferred_tranche_count

        block = {
            "events": [
                {"tranches": [{"deferral_days": 0}, {"deferral_days": 3}]},
                {"tranches": [{"deferral_days": 1}]},
                {"tranches": []},
            ]
        }
        assert _deferred_tranche_count(block) == 2
        assert _deferred_tranche_count(None) == 0
        assert _deferred_tranche_count({"events": []}) == 0


# --- verifier round: mutation survivors M5a/M5b closed ------------------------


class TestVerifierRoundTeeth:
    def test_managed_memo_attributes_censoring_to_the_true_phase(self, tmp_path: Path) -> None:
        """Verifier M5b: every prior runner-level assertion used SYMMETRIC
        {0, 0} counts, so a discovery<->oos swap in _managed_memo_record
        survived. This fixture censors ONLY the OOS event (discovery prices
        normally) — the counts are asymmetric and the phase attribution is
        pinned end-to-end (population AND managed_memo)."""
        oos_entry = dt.date(2024, 3, 4)
        oos_fill = dt.date(2024, 3, 5)
        oos_expiry = dt.date(2024, 4, 12)  # dte 39 from oos_entry, in [25, 45]

        def _scores(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
            return pd.DataFrame(
                {
                    "trade_date": [_ENTRY.isoformat(), oos_entry.isoformat()],
                    "system_score": [80.0, 80.0],
                }
            )

        def _oos_entry_chain() -> pd.DataFrame:
            chain = _entry_chain().copy()
            chain["expirDate"] = oos_expiry.isoformat()
            chain["dte"] = 39
            return chain

        def _loader(ticker: str, day: dt.date) -> pd.DataFrame | None:
            if day in (_ENTRY, _FILL_DAY):
                return _entry_chain()
            if day in (oos_entry, oos_fill):
                return _oos_entry_chain()  # entry chain on the FILL day (t+1 seam)
            if day > oos_fill:
                return None  # the OOS event is never marked again -> DDS censor
            if day >= _TARGET_DAY:
                return _exit_chain(0.04, 0.01)  # discovery: profit target fires
            return _exit_chain(0.20, 0.05)

        result = _make_runner(tmp_path, system_loader=_scores, chain_loader=_loader).run(
            _hyp(), regime_conditioning=False
        )
        assert result.status == "ok"
        assert len(result.net_pnls) == 1  # discovery priced
        assert result.oos_net_stopfill == []  # OOS event censored out of the gate series
        assert result.managed_memo["censored"] == {"discovery": 0, "oos": 1}
        (cell,) = result.population["cells"]
        assert cell["discovery"]["managed_censored"] == 0
        assert cell["oos"]["managed_censored"] == 1
        assert cell["oos"]["triggered"] == 1
        assert cell["oos"]["priced"] == 0

    def test_managed_memo_legs_are_the_primary_blocks(self, tmp_path: Path) -> None:
        """Verifier M5a: the squeeze fixture's primary and sensitivity counts
        coincide at 0/0, so rewiring the memo record to the SENSITIVITY legs
        survived every content assertion. Object identity closes it: the
        record's legs must BE the blocks priced with the PRIMARY policy."""
        from unittest import mock

        from optionsr.agents.research import campaign_runner as cr
        from optionsr.sleeves._common.managed_exit import EmaCloseStopRule

        real_price = cr.EdgeCampaignRunner._price_managed
        primary_blocks: list[dict] = []
        sensitivity_blocks: list[dict] = []

        def _spy(
            self: object, spec: object, pnl_df: object, policy: object, **kwargs: object
        ) -> tuple:
            frame, block = real_price(self, spec, pnl_df, policy, **kwargs)
            is_sens = any(isinstance(r, EmaCloseStopRule) for r in policy.rules)
            (sensitivity_blocks if is_sens else primary_blocks).append(block)
            return frame, block

        real_record = cr._managed_memo_record
        captured: dict = {}

        def _rec(**kwargs: object) -> dict:
            captured.update(kwargs)
            return real_record(**kwargs)

        with (
            mock.patch.object(cr.EdgeCampaignRunner, "_price_managed", _spy),
            mock.patch.object(cr, "_managed_memo_record", _rec),
        ):
            result = _make_runner(tmp_path).run(
                _hyp(dataset="system:squeeze_ultra", extra=None), regime_conditioning=False
            )
        assert result.status == "ok"
        assert len(primary_blocks) == 2 and len(sensitivity_blocks) == 2
        assert any(captured["discovery_leg"] is b for b in primary_blocks)
        assert any(captured["oos_leg"] is b for b in primary_blocks)
        assert all(captured["discovery_leg"] is not b for b in sensitivity_blocks)
        assert all(captured["oos_leg"] is not b for b in sensitivity_blocks)


# --- B5 Stage 1: the binom_null block rides every artifact --------------------


class TestB5Stage1NullBlock:
    def test_managed_artifact_records_core_and_drift(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        block = _artifact(result.artifact_uri)["binom_null"]
        assert block["null_version"] == "v0-half"
        assert block["p0_discovery"] == 0.5
        assert block["p0_oos"] == 0.5
        drift = block["reported_drift"]
        # The fixture bars have CONSTANT closes -> ties -> strict convention
        # scores zero wins at every hold (population-honest determinism).
        assert drift["tape_p0"]["discovery"]["5"] == 0.0
        assert drift["holds_trading_days"] == [5, 10, 21]
        assert drift["return_convention"] == "close_to_close_strict"
        assert drift["n_tickers_requested"] == 1
        # Per-LEG loaded counts + per-HOLD pair counts (self-describing record).
        assert drift["n_tickers_loaded"] == {"discovery": 1, "oos": 1}
        assert set(drift["n_population"]["discovery"]) == {"5", "10", "21"}
        # The result carries the block for the memo renderers (B1 pattern).
        assert result.binom_null == block

    def test_unmanaged_artifact_records_core_only(self, tmp_path: Path) -> None:
        """Unmanaged campaigns get the core versioning block (universal) but
        NO drift table (no bars pass runs — honest absence, and the
        hermetic/golden paths never touch a bars loader)."""
        result = _make_runner(tmp_path).run(_hyp(managed=False), regime_conditioning=False)
        block = _artifact(result.artifact_uri)["binom_null"]
        assert block["null_version"] == "v0-half"
        assert "reported_drift" not in block
        assert result.binom_null == block

    def test_grid_artifact_records_the_block_once(self, tmp_path: Path) -> None:
        result = _make_runner(tmp_path, binom_test=lambda _k, _n, _p: 0.9).run(
            _hyp(extra={"trigger_threshold": None, "trigger_threshold_grid": [70.0, 85.0]}),
            regime_conditioning=False,
        )
        block = _artifact(result.artifact_uri)["binom_null"]
        assert block["null_version"] == "v0-half"
        assert block["reported_drift"]["universe_sha256"]  # managed grid: drift present

    def test_p0_records_the_injected_ctor_value(self, tmp_path: Path) -> None:
        """The block records the null the runner ACTUALLY used (the ctor
        seam), not a constant — the replication forward depends on it. The
        injected value is deliberately NOT the 0.5 ctor default: at 0.5 a
        hardcoded constant is indistinguishable from the seam (fix-round:
        mutation survivor Mh)."""
        result = _make_runner(tmp_path, drift_null=0.61).run(
            _hyp(managed=False), regime_conditioning=False
        )
        block = _artifact(result.artifact_uri)["binom_null"]
        assert block["p0_discovery"] == 0.61
        assert block["p0_oos"] == 0.61
        # The version tag never contradicts the value fields: "v0-half"
        # certifies p0 == 0.5 exactly; any other injected scalar is tagged
        # "v0-fixed" with the value carried by the p0 fields.
        assert block["null_version"] == "v0-fixed"


# --- audit wf_5fba81c9 follow-up: the managed walk logs its progress ----------


class TestManagedPricingProgressLogging:
    def test_managed_legs_log_start_heartbeat_and_done(
        self, tmp_path: Path, monkeypatch, caplog
    ) -> None:
        """The managed exit-walk was a logging black hole (~75% of a real
        dispatch's wall-clock elapsed with zero lines). Every managed leg
        now logs a labeled start line, a periodic heartbeat, and a done
        summary — REPORT-ONLY: the artifact and gate series are untouched
        (the suite's other pins prove that)."""
        import logging as _logging

        from optionsr.agents.research import campaign_runner as cr

        monkeypatch.setattr(cr, "_MANAGED_LOG_EVERY", 1)
        with caplog.at_level(_logging.INFO, logger="optionsr.agents.research.campaign_runner"):
            result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        assert result.status == "ok"
        text = caplog.text
        assert "managed pricing [primary discovery]" in text
        assert "managed pricing [primary oos]" in text
        # start line names the entry count; done line names priced/censored.
        assert "walking exits" in text
        assert "done:" in text
        # heartbeat fires at the patched interval.
        assert "walked" in text

    def test_unmanaged_run_logs_no_managed_lines(self, tmp_path: Path, caplog) -> None:
        import logging as _logging

        with caplog.at_level(_logging.INFO, logger="optionsr.agents.research.campaign_runner"):
            result = _make_runner(tmp_path).run(_hyp(managed=False), regime_conditioning=False)
        assert result.status == "ok"
        assert "managed pricing" not in caplog.text

    def test_grid_cells_log_their_own_labels(self, tmp_path: Path, caplog) -> None:
        """Review wf_94d97615 confirmed minor: the per-grid-cell labels were
        unpinned (deleting log_label from the grid call site survived all 80
        tests) — the exact 6h-silent-grid scenario the logging exists for.
        Each cell's walk must be attributable to its cell."""
        import logging as _logging

        with caplog.at_level(_logging.INFO, logger="optionsr.agents.research.campaign_runner"):
            result = _make_runner(tmp_path, binom_test=lambda _k, _n, _p: 0.9).run(
                _hyp(extra={"trigger_threshold": None, "trigger_threshold_grid": [70.0, 85.0]}),
                regime_conditioning=False,
            )
        assert result.status == "ok"
        text = caplog.text
        assert "managed pricing [cell 1/2 primary discovery]" in text
        assert "managed pricing [cell 1/2 primary oos]" in text
        assert "managed pricing [cell 2/2 primary discovery]" in text

    def test_heartbeat_is_one_based_on_the_true_cadence(
        self, tmp_path: Path, monkeypatch, caplog
    ) -> None:
        """Review wf_94d97615 confirmed minor: the heartbeat pin was
        substring-weak — a 0-based enumerate (firing on the first row as
        '0/N' and missing the true every-N cadence) survived. Pin the
        1-based counter exactly."""
        import logging as _logging

        from optionsr.agents.research import campaign_runner as cr

        monkeypatch.setattr(cr, "_MANAGED_LOG_EVERY", 1)
        with caplog.at_level(_logging.INFO, logger="optionsr.agents.research.campaign_runner"):
            result = _make_runner(tmp_path).run(_hyp(), regime_conditioning=False)
        assert result.status == "ok"
        text = caplog.text
        assert ": 1/" in text  # the first walked entry heartbeats as 1-based
        assert ": 0/" not in text  # never a zeroth-row phantom heartbeat
