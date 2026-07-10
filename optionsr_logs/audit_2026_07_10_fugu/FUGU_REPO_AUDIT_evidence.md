# FUGU Repo Audit Evidence

This evidence book stores the raw `grep -Hn` / command outputs backing `FUGU_REPO_AUDIT.md`. Source files are named relative to repo root; no operator-only decision files were modified.

## Evidence files generated

- `stage0_provenance_raw.txt` — start HEAD, dirty tree, anchor existence.
- `stage1_inventory.txt` — full-tree file inventory.
- `stage1_du.txt` — size/capture directory inventory.
- `anchors_full_read.txt` — full-read checksums/line counts.
- `anchor_proof_greps.txt` — doctrine anchor proof lines.
- `stage2_sweeps_raw.txt` — retired-substrate grep tables.
- `stage2_k46_probes.txt` — K46 four-probe tables.
- `stage3_file_map.txt` — loop/broker/research file map.
- `stage3_full_reads.txt` — full-read checksums/line counts for loop files.
- `stage3_loop_evidence.txt` — raw loop trace grep-Hn evidence.
- `curated_blocker_evidence.txt` — S1-ready blocker lines.
- `stage4_folder_inventory.txt` — folder inventory/counts.
- `stage4_folder_evidence.txt` — folder verdict grep evidence.
- `stage_state_files.txt` — cemetery/backlog/retest/discovery state files.
- `stage_cemetery_probe.txt` — parquet row/column probe for cemetery.
- `stage_duplicate_bounded.txt` — bounded duplicate/data-cache probe.
- `stage_s3_probe.txt` — read-only S3 bucket layout probe.
- `stage_smoke_imports.txt` — direct uv smoke/import failure without `PYTHONPATH=src`.
- `stage_smoke_imports_with_path.txt` — proper `PYTHONPATH=src` smoke/import success.
- `stage_gitlog_retired_files.txt` — recent `git log --follow` snippets for retired-window files.

## Curated blocker evidence

```text
# Curated blocker evidence (grep -Hn, S1-ready)

## B1 Loop disabled/operator-armed/generative separately off
scripts/research/run_loop_cycle.py:2:"""One autonomous research-loop cycle (PR-Autonomous-Team-Wiring). SHIPS DISABLED.
scripts/research/run_loop_cycle.py:5:it). It is **disabled by default**: the loop never self-arms. Arming is a
scripts/research/run_loop_cycle.py:8:  1. create the enable flag:   touch optionsr_logs/research/ENABLED
scripts/research/run_loop_cycle.py:27:``anthropic`` SDK + ``ANTHROPIC_API_KEY`` in ``~/.optionsrr/.env`` when armed.
scripts/research/run_loop_cycle.py:277:    """Whether generative mode is armed (PR-HYP-GEN-049).
scripts/research/run_loop_cycle.py:280:    model flag — the operator arms self-proposing edges EXPLICITLY. Default OFF ->
scripts/research/run_loop_cycle.py:283:    return os.environ.get("HYPOTHESIS_GENERATIVE", "").strip().lower() in ("1", "true", "yes")
scripts/research/run_loop_cycle.py:485:    # PR-HYP-GEN-049: generative mode is armed by HYPOTHESIS_GENERATIVE only

## B2 Zero-DTE charter/backlog hardcoded in production loop
scripts/research/run_loop_cycle.py:56:_BACKLOG_PATH = _RESEARCH_DIR / "EDGE_BACKLOG.md"
scripts/research/run_loop_cycle.py:57:_CHARTER_PATH = _REPO_ROOT / "docs" / "zero_dte" / "EDGE_RESEARCH_CHARTER.md"
src/optionsr/agents/research/hypothesis.py:3:The quant agent draws the next edge from the EDGE_BACKLOG (the options
src/optionsr/agents/research/hypothesis.py:8:dropped (returns ``None`` -> skip), per the EDGE_RESEARCH_CHARTER rule:
src/optionsr/agents/research/edge_backlog.py:14:``optionsr_logs/research/EDGE_BACKLOG.md``. Each :class:`EdgeSpec` carries the
src/optionsr/agents/research/edge_backlog.py:251:# persists, the falsifiable prediction) at prereg time per EDGE_RESEARCH_CHARTER.
src/optionsr/agents/research/edge_backlog.py:287:        # committed EDGE_BACKLOG.md header order by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:339:        # Position pinned equal to the committed EDGE_BACKLOG.md header order
src/optionsr/agents/research/edge_backlog.py:393:        # proposal order and is pinned equal to the committed EDGE_BACKLOG.md
src/optionsr/agents/research/edge_backlog.py:691:    """Parse the ``EDGE-NN-...`` ids from the EDGE_BACKLOG.md headers.

## B3 Hermes registry active but no physical quant directory/charter
quants/_registry.yaml:3:  - id: hermes
quants/_registry.yaml:4:    authority_class: llm_advisory
quants/_registry.yaml:7:    status: active
# find -Hn equivalent physical quants
quants/.DS_Store
quants/_registry.yaml
quants/_template/README.md.template
quants/_template/charter.yaml.template
quants/_template/memos/.gitkeep
quants/_template/soft_signals/.gitkeep
quants/_template/strategies/.gitkeep

## B4 Campaign runner hardwired to S005/retired sleeves and no generic sim
src/optionsr/agents/research/campaign_runner.py:8:- ``optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim`` (short premium)
src/optionsr/agents/research/campaign_runner.py:9:- ``optionsr.sleeves.A.debit_vertical_sim`` (long premium) + its ``CostModel``
src/optionsr/agents/research/campaign_runner.py:74:_SIM_DISPATCH: dict[str, tuple[str, str]] = {
src/optionsr/agents/research/campaign_runner.py:83:_STRUCTURES_WITH_ENGINE: frozenset[str] = frozenset(_SIM_DISPATCH)
src/optionsr/agents/research/campaign_runner.py:763:        override_attr, default_attr = _SIM_DISPATCH[spec.structure]
src/optionsr/agents/research/campaign_runner.py:950:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/agents/research/campaign_runner.py:966:        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
src/optionsr/agents/research/campaign_runner.py:967:            simulate_iron_condor_pnl,
src/optionsr/agents/research/campaign_runner.py:970:        return simulate_iron_condor_pnl
src/optionsr/agents/research/campaign_runner.py:973:        from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:975:        return simulate_debit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:978:        from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl
src/optionsr/agents/research/campaign_runner.py:980:        return simulate_long_call_pnl
src/optionsr/agents/research/campaign_runner.py:983:        from optionsr.sleeves.A.long_put_sim import simulate_long_put_pnl
src/optionsr/agents/research/campaign_runner.py:985:        return simulate_long_put_pnl
src/optionsr/agents/research/campaign_runner.py:988:        from optionsr.sleeves.A.put_debit_vertical_sim import simulate_put_debit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:990:        return simulate_put_debit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:993:        from optionsr.sleeves.A.call_credit_vertical_sim import simulate_call_credit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:995:        return simulate_call_credit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:998:        from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:1000:        return simulate_put_credit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:1003:        from optionsr.sleeves.A.debit_vertical_sim import CostModel
tests/agents/research/test_dispatch_table.py:3:(1) ``_SIM_DISPATCH`` and ``_STRUCTURES_WITH_ENGINE`` stay in lock-step and every
tests/agents/research/test_dispatch_table.py:21:    _SIM_DISPATCH,
tests/agents/research/test_dispatch_table.py:37:    assert _STRUCTURES_WITH_ENGINE == frozenset(_SIM_DISPATCH)
tests/agents/research/test_dispatch_table.py:39:    assert set(_SIM_DISPATCH) == {"iron_condor", "debit_vertical", *NEW_STRUCTURES}
tests/agents/research/test_dispatch_table.py:47:    for structure, (override_attr, default_attr) in _SIM_DISPATCH.items():
tests/agents/research/test_dispatch_table.py:208:    from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
tests/agents/research/test_dispatch_table.py:214:        return simulate_debit_vertical_pnl(triggers, **kwargs)  # type: ignore[arg-type]
tests/agents/research/test_dispatch_table.py:268:    from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl
tests/agents/research/test_dispatch_table.py:274:        return simulate_put_credit_vertical_pnl(triggers, **kwargs)  # type: ignore[arg-type]
tests/sleeves/test_spec.py:171:        ({"structures": ["calendar", "iron_condor"]}, "no wired campaign engine"),
tests/sleeves/test_spec.py:172:        ({"structures": ["butterfly"]}, "no wired campaign engine"),

## B5 ORATS loader bucket/path assumptions vs current bucket layout
src/optionsr/data/orats_lake.py:8:    s3://optionsrr-orats-569016464204/historical/
src/optionsr/data/orats_lake.py:9:        {ticker}/{dataset}/yyyy=YYYY/mm=MM/{ticker}_{dataset}_{YYYY-MM}.parquet
src/optionsr/data/orats_lake.py:11:This module **reads** those already-backfilled parquets — it is the research-side
src/optionsr/data/orats_lake.py:12:read path, distinct from the REST API-fetch clients under ``data/historical/``
src/optionsr/data/orats_lake.py:21:  (``cores dailies hvs ivrank monies_forecast monies_implied strikes summaries``).
src/optionsr/data/orats_lake.py:22:* :func:`load_chain` — convenience wrapper for ``dataset="strikes"`` (the option
src/optionsr/data/orats_lake.py:26:(``atm_iv_30d`` ≈ 10.7) while ``summaries`` / ``strikes`` IV are *decimals*
src/optionsr/data/orats_lake.py:37:* ``strikes`` are **as-traded / RAW** — they track the raw underlying. For moneyness,
src/optionsr/data/orats_lake.py:44:the live parquets by the integrity audit (``scripts/audit_research_lake.py``). If the
src/optionsr/data/orats_lake.py:70:    "DATASETS",
src/optionsr/data/orats_lake.py:74:    "load_chain",
src/optionsr/data/orats_lake.py:81:LAKE_OUT = f"s3://{LAKE_BUCKET}/historical/"
src/optionsr/data/orats_lake.py:84:DATASETS: frozenset[str] = frozenset(
src/optionsr/data/orats_lake.py:92:        "strikes",
src/optionsr/data/orats_lake.py:97:#: ETFs that carry full option chains (the ``strikes`` dataset). Single names in the
src/optionsr/data/orats_lake.py:98:#: lake carry ``dailies`` only — requesting ``strikes`` for them raises
src/optionsr/data/orats_lake.py:103:#: ``strikes`` dataset, so all 22 are admitted here; the integrity audit emits the
src/optionsr/data/orats_lake.py:124:    """Raised when ``strikes`` (the chain) is requested for a non-chain ticker."""
src/optionsr/data/orats_lake.py:132:    """Read one parquet partition from S3, or ``None`` if the key is absent.
src/optionsr/data/orats_lake.py:143:            logger.debug("lake partition absent: s3://%s/%s", bucket, key)
src/optionsr/data/orats_lake.py:146:    return pd.read_parquet(io.BytesIO(resp["Body"].read()))
src/optionsr/data/orats_lake.py:150:    """Read one parquet partition from a local/``file://`` mirror, or ``None``."""
src/optionsr/data/orats_lake.py:153:    return pd.read_parquet(path)
src/optionsr/data/orats_lake.py:159:    tmp = cache_path.with_suffix(".parquet.tmp")
src/optionsr/data/orats_lake.py:160:    df.to_parquet(tmp)
src/optionsr/data/orats_lake.py:188:# change. The on-disk parquet is untouched — this is a read-time enrichment, never
src/optionsr/data/orats_lake.py:191:# Lake schema (audited 2026-06-08 against SPY/monies_forecast parquets):
src/optionsr/data/orats_lake.py:368:        dataset: one of :data:`DATASETS`.
src/optionsr/data/orats_lake.py:370:        out_uri: lake root, ``s3://bucket/historical/`` or ``file:///abs/historical-root``.
src/optionsr/data/orats_lake.py:380:        ValueError: ``dataset`` not in :data:`DATASETS`, or a partition is missing an
src/optionsr/data/orats_lake.py:382:        NonChainTickerError: ``dataset == "strikes"`` for a non-chain ticker.
src/optionsr/data/orats_lake.py:385:    if dataset not in DATASETS:
src/optionsr/data/orats_lake.py:386:        raise ValueError(f"unknown dataset {dataset!r}; expected one of {sorted(DATASETS)}")
src/optionsr/data/orats_lake.py:387:    if dataset == "strikes" and tk not in CHAIN_UNIVERSE:
src/optionsr/data/orats_lake.py:389:            f"{tk} has no option chain in the lake — the chain (strikes) universe is "
src/optionsr/data/orats_lake.py:391:            f"'dailies' only. Requested strikes for {tk}."
src/optionsr/data/orats_lake.py:403:            df = pd.read_parquet(cache_path)
src/optionsr/data/orats_lake.py:441:def load_chain(
src/optionsr/data/orats_lake.py:450:    """Read the EOD option chain (``strikes``) for ``ticker`` over ``[start, end]``.
src/optionsr/data/orats_lake.py:452:    Thin wrapper over :func:`load_iv` with ``dataset="strikes"``; inherits the
src/optionsr/data/orats_lake.py:457:        "strikes",
src/optionsr/lib/buckets.py:10:# other code imports OPTIONSRR_RESEARCH_BUCKET from here.
src/optionsr/lib/buckets.py:11:OPTIONSRR_RESEARCH_BUCKET: str = os.environ.get(
src/optionsr/lib/buckets.py:12:    "OPTIONSRR_RESEARCH_BUCKET",
src/optionsr/data/query_lake.py:49:from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
src/optionsr/data/query_lake.py:66:DEFAULT_S3_BUCKET = OPTIONSRR_RESEARCH_BUCKET
src/optionsr/data/query_lake.py:73:    "orats-strikes/by-ticker/",
src/optionsr/data/query_lake.py:139:    def _read_parquet(self, s3_key: str) -> pd.DataFrame:
src/optionsr/data/query_lake.py:152:            return pd.read_parquet(cache_path)
src/optionsr/data/query_lake.py:163:        return pd.read_parquet(io.BytesIO(obj["Body"].read()))
src/optionsr/data/query_lake.py:175:            return pd.read_parquet(cache_path)
src/optionsr/data/query_lake.py:179:        """Return (s3_key, cache_path|None, served_from) for an orats-strikes partition."""
src/optionsr/data/query_lake.py:180:        s3_key = f"orats-strikes/by-ticker/{ticker}/{trade_date.year}.parquet"
src/optionsr/data/query_lake.py:188:        import pyarrow.parquet as pq
src/optionsr/data/query_lake.py:209:        self, substrate: str = "orats-strikes", *, now: datetime | None = None
src/optionsr/data/query_lake.py:265:            frames.append(self._read_parquet(f"massive-stocks/by-ticker/{ticker}/{yr}.parquet"))
src/optionsr/data/query_lake.py:281:            frames.append(self._read_parquet(f"massive-indices/by-symbol/{symbol}/{yr}.parquet"))
src/optionsr/data/query_lake.py:291:    def strikes(
src/optionsr/data/query_lake.py:298:        """Read ORATS strikes chain for ticker on trade_date.
src/optionsr/data/query_lake.py:303:        df = self._strikes_raw(ticker, trade_date)
src/optionsr/data/query_lake.py:315:    def _strikes_raw(self, ticker: str, trade_date: date) -> pd.DataFrame:
src/optionsr/data/query_lake.py:316:        df = self._read_parquet(f"orats-strikes/by-ticker/{ticker}/{trade_date.year}.parquet")
src/optionsr/data/query_lake.py:358:        df = self._strikes_raw(ticker, trade_date)
src/optionsr/data/query_lake.py:388:        df = self._strikes_raw(ticker, trade_date)
src/optionsr/data/query_lake.py:427:            df = self._read_cache_only(f"orats-strikes/by-ticker/{ticker}/{yr}.parquet")
src/optionsr/data/query_lake.py:467:                f"no cached orats-strikes partition for {ticker} {trade_date.year}; "
src/optionsr/data/query_lake.py:486:            "source": "orats-strikes",
# S3 top-level/prefix sample
# S3 bucket layout probe (read/list only)
## aws version
aws-cli/2.34.25 Python/3.14.3 Darwin/25.5.0 source/arm64
## canonical bucket top-level
                           PRE _manifests/
                           PRE massive-stocks/
                           PRE massive/
                           PRE orats/
## recursive first 300
2026-07-05 19:32:00      75715 _manifests/ingest_703_indices_2026-07-05.json
2026-07-06 10:03:53     525969 _manifests/ingest_703_orats_2026-07-06.json
2026-07-04 10:57:36    1344076 _manifests/ingest_703_stocks_2026-07-04.json
2026-07-06 22:03:15        219 _manifests/massive-stocks.sha256
2026-07-06 22:03:01  148153709 massive-stocks/corpactions/dividends.parquet
2026-07-06 20:38:09    2180768 massive-stocks/corpactions/splits.parquet
2026-07-04 13:43:52      76440 massive/us_indices/day_aggs_v1/2023/02/2023-02-14.csv.gz
2026-07-04 13:43:55     343035 massive/us_indices/day_aggs_v1/2023/02/2023-02-15.csv.gz
2026-07-04 13:43:54     338919 massive/us_indices/day_aggs_v1/2023/02/2023-02-16.csv.gz
2026-07-04 13:43:56     340055 massive/us_indices/day_aggs_v1/2023/02/2023-02-17.csv.gz
2026-07-04 13:43:55     248435 massive/us_indices/day_aggs_v1/2023/02/2023-02-20.csv.gz
2026-07-04 13:43:55     330049 massive/us_indices/day_aggs_v1/2023/02/2023-02-21.csv.gz
2026-07-04 13:43:59     346309 massive/us_indices/day_aggs_v1/2023/02/2023-02-22.csv.gz
2026-07-04 13:44:02     346978 massive/us_indices/day_aggs_v1/2023/02/2023-02-23.csv.gz
2026-07-04 13:43:55     329849 massive/us_indices/day_aggs_v1/2023/02/2023-02-24.csv.gz
2026-07-04 13:43:54     340609 massive/us_indices/day_aggs_v1/2023/02/2023-02-27.csv.gz
2026-07-04 13:43:56     344216 massive/us_indices/day_aggs_v1/2023/02/2023-02-28.csv.gz
2026-07-04 13:43:54     343119 massive/us_indices/day_aggs_v1/2023/03/2023-03-01.csv.gz
2026-07-04 13:43:55     344182 massive/us_indices/day_aggs_v1/2023/03/2023-03-02.csv.gz
2026-07-04 13:43:55     338097 massive/us_indices/day_aggs_v1/2023/03/2023-03-03.csv.gz
2026-07-04 13:43:55     348530 massive/us_indices/day_aggs_v1/2023/03/2023-03-06.csv.gz
2026-07-04 13:43:55     348907 massive/us_indices/day_aggs_v1/2023/03/2023-03-07.csv.gz
2026-07-04 13:43:56     354504 massive/us_indices/day_aggs_v1/2023/03/2023-03-08.csv.gz
2026-07-04 13:43:57     354384 massive/us_indices/day_aggs_v1/2023/03/2023-03-09.csv.gz
2026-07-04 13:44:01     345474 massive/us_indices/day_aggs_v1/2023/03/2023-03-10.csv.gz
2026-07-04 13:43:55     352550 massive/us_indices/day_aggs_v1/2023/03/2023-03-13.csv.gz

## B6 Gate four thresholds and multiplicity fail-closed
src/optionsr/lib/afml/gates.py:77:# --- pre-registered thresholds (LOCK-027; defined ONCE, here) -----------------
src/optionsr/agents/research/gate.py:25:# Named ship thresholds, imported from lib/afml (display/record only; never a
src/optionsr/agents/research/generated_manifest.py:17:* **read-before-gate** — :func:`family_count_including` reads the on-disk count
src/optionsr/agents/research/generated_manifest.py:45:    "GeneratedManifestResetError",
src/optionsr/agents/research/generated_manifest.py:49:    "family_count_including",
src/optionsr/agents/research/generated_manifest.py:58:# Board ratifies). This is a methodology selector, not a gate threshold literal.
src/optionsr/agents/research/generated_manifest.py:72:class GeneratedManifestResetError(RuntimeError):
src/optionsr/agents/research/generated_manifest.py:208:    Raises :class:`GeneratedManifestResetError` if EITHER working-tree counter is
src/optionsr/agents/research/generated_manifest.py:231:        raise GeneratedManifestResetError(
src/optionsr/agents/research/generated_manifest.py:242:def family_count_including(
src/optionsr/agents/research/generated_manifest.py:258:    When ``repo_root`` is given (production), the fail-closed monotonic guard
src/optionsr/agents/research/generated_manifest.py:260:    below the committed high-water mark raises :class:`GeneratedManifestResetError`
src/optionsr/agents/research/generated_manifest.py:289:    added synthetically by :func:`family_count_including`); the NEXT generated
scripts/research/run_loop_cycle.py:156:    so ``current_live`` stays unreachable (fail-closed allowlist in promote.py).
scripts/research/run_loop_cycle.py:220:def _make_generated_family_seams() -> tuple[Callable[[int], int], Callable[..., int]]:
scripts/research/run_loop_cycle.py:235:      ``GeneratedManifestResetError``, which the loop turns into a critical-anomaly
scripts/research/run_loop_cycle.py:246:        return generated_manifest.family_count_including(
scripts/research/run_loop_cycle.py:473:    _gen_count, _gen_increment = _make_generated_family_seams()
scripts/research/run_loop_cycle.py:531:        generated_family_count_fn=_gen_count,

## B7 Board reviewer Fable/three seats/hash log
scripts/research/run_loop_cycle.py:20:  decides (``evaluate_gate``, binding) -> on a survivor the three-Opus Board
scripts/research/run_loop_cycle.py:21:  signs off (``ClaudeBoardReviewer`` x3) -> an edge report is written -> a
scripts/research/run_loop_cycle.py:37:import hashlib
scripts/research/run_loop_cycle.py:69:# the retest queue is the loop's append-only FAIL-PROVISIONAL parking.
scripts/research/run_loop_cycle.py:140:            digest = hashlib.sha256(p.read_bytes()).hexdigest()
scripts/research/run_loop_cycle.py:142:    # Non-file artifact: hash the URI string so the required-sha invariant holds.
scripts/research/run_loop_cycle.py:144:        artifact_uri.rsplit("/", 1)[-1] or "artifact": hashlib.sha256(
scripts/research/run_loop_cycle.py:388:    """Best-effort push of HEAD to the append-only evidence branch.
scripts/research/run_loop_cycle.py:424:            # After a successful commit, push to the append-only evidence branch
scripts/research/run_loop_cycle.py:456:    from optionsr.agents.research.board import ClaudeBoardReviewer
scripts/research/run_loop_cycle.py:475:    reviewers = {
scripts/research/run_loop_cycle.py:476:        role: ClaudeBoardReviewer(agent_prompt_dir=_AGENT_PROMPT_DIR, audits_dir=_AUDITS_DIR)
scripts/research/run_loop_cycle.py:477:        for role in ("auditor", "tester", "risk")
scripts/research/run_loop_cycle.py:500:            backlog_append_path=_BACKLOG_PATH,
scripts/research/run_loop_cycle.py:536:        board_on_every_cycle=os.environ.get("RESEARCH_BOARD_EVERY_CYCLE", "").strip().lower()
src/optionsr/agents/research/board.py:1:"""Unanimous three-Opus Board sign-off + auto-promotion record (LOCK-030 D2/D3).
src/optionsr/agents/research/board.py:3:On a four-metric-clearing survivor the loop spawns the three Group C Opus
src/optionsr/agents/research/board.py:9:The §16-satisfying artifact for the paper tier is the append-only, hash-logged
src/optionsr/agents/research/board.py:10:auto-promotion record carrying the three verdicts + report URIs + the gate
src/optionsr/agents/research/board.py:16:import hashlib
src/optionsr/agents/research/board.py:34:    "ClaudeBoardReviewer",
src/optionsr/agents/research/board.py:35:    "parse_board_verdict",
src/optionsr/agents/research/board.py:36:    "run_board",
src/optionsr/agents/research/board.py:42:BOARD_ROLE = "board_reviewer"
src/optionsr/agents/research/board.py:45:def parse_board_verdict(text: str) -> str:
src/optionsr/agents/research/board.py:61:def run_board(reviewers: Mapping[str, BoardReviewer], *, context: str) -> BoardOutcome:
src/optionsr/agents/research/board.py:62:    """Run the three reviewers independently and aggregate. Unanimity required.
src/optionsr/agents/research/board.py:72:            verdicts.append(
src/optionsr/agents/research/board.py:82:            verdicts.append(
src/optionsr/agents/research/board.py:92:            verdicts.append(
src/optionsr/agents/research/board.py:110:    board: BoardOutcome,
src/optionsr/agents/research/board.py:113:    """Write the append-only, hash-logged auto-promotion record.
src/optionsr/agents/research/board.py:115:    The record carries the three Board verdicts + report URIs + the four-metric
src/optionsr/agents/research/board.py:116:    gate result + the campaign correlation_id. Its sha256 is appended to
src/optionsr/agents/research/board.py:117:    ``HASHLOG.txt`` (append-only, sha256sum-style) so the signed record is
src/optionsr/agents/research/board.py:146:        "## Three-Opus Board sign-off (unanimous PASS required)",
src/optionsr/agents/research/board.py:148:    for v in board.verdicts:
src/optionsr/agents/research/board.py:149:        lines.append(f"- **{v.role}**: {v.verdict} — {v.report_uri or '(no uri)'}")
src/optionsr/agents/research/board.py:151:            lines.append(f"  - {v.rationale}")
src/optionsr/agents/research/board.py:154:        f"**Unanimous PASS:** {board.unanimous_pass}",
src/optionsr/agents/research/board.py:157:        "`current_live` requires a future live-risk LOCK + human Opus signatures + operator merge.",
src/optionsr/agents/research/board.py:163:    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
src/optionsr/agents/research/board.py:164:    hashlog = records_dir / "HASHLOG.txt"
src/optionsr/agents/research/board.py:165:    with hashlog.open("a", encoding="utf-8") as fh:
src/optionsr/agents/research/board.py:170:class ClaudeBoardReviewer:
src/optionsr/agents/research/board.py:171:    """Production reviewer: one Opus Board agent calling Claude headless.
src/optionsr/agents/research/board.py:251:        verdict = parse_board_verdict(text)
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:19:1. **Fable 5 was decommissioned then reactivated.** During the decommissioning period, PR #160 was drafted to repoint hypothesis_agent + board_reviewer from Fable 5 → Opus 4.8. On 2026-07-03 Anthropic reactivated Fable 5; PR #187 flipped `FABLE5_HYPOTHESIS` and `FABLE5_BOARD` feature-flag defaults `false → true`, and PR #160 was superseded by PR #187 (closed as no-longer-needed).
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:22:This amendment closes both. It does **not** modify LOCK-040's per-quant operational charter, LOCK-040 am-001's research governance, or the L1–L6 runtime trading stack. It codifies runtime model authority for the three research-loop roles as doctrine, so subsequent model transitions (upgrades, decommissioning, emergency fallbacks) are gated by LOCK-amendment rather than by silent flag edits.
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:34:The three research-loop roles are bound to Fable 5 as **primary**, Opus 4.8 as **fallback**, per the following table. This table is the doctrine source of truth; `config/claude_models.yaml` and `models/registry.yaml` are the operational reflection generated via `scripts/promote.py` (LOCK-002 sole-writer discipline).
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:39:| `board_reviewer` | `claude-fable-5` | `claude-opus-4-8` | `FABLE5_BOARD` | `true` | Board review of submitted hypotheses; three-model concurrence per LOCK-040 |
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:42:**Effective behavior:** all three roles call Fable 5 on every generative or review run with no operator flag flip required. Silent fallback to Opus 4.8 is permitted **only** on Anthropic API outage or Fable 5 decommissioning event; any such fallback must be logged to `optionsr_logs/audits/model_fallback_<YYYY-MM-DD>.md` with reason and duration.
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:44:**Audit-log durability note:** `optionsr_logs/audits/` is currently gitignored (`.git/info/exclude:27`). Fallback logs written there are ephemeral working-copy artifacts, not durable evidence. For any fallback event material to advancement-gate decisions or strategy provenance, the operator must ALSO capture the event in a committed decision artifact (`optionsr_logs/decisions/<yyyy-mm-dd>_model_fallback.md` or an appended entry to the standing status log). This preserves D40-scoped durability for material events; the ignored audit log remains for high-frequency operational noise.
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:46:**Doctrine authority:** this table. Any change to primary/fallback/flag-default for any of the three roles requires a LOCK-040 amendment (am-003 or later), not a config-file edit. `scripts/promote.py` is the only writer to the yaml files (LOCK-002).
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:63:- **Decommission-with-no-successor** (Anthropic sunsets Fable 5 with no replacement yet available) is a HALT condition for the research loop. The operator drafts an emergency am-N repointing all three roles to Opus 4.8 (or the then-current best available Anthropic model) as both primary AND documented-degradation fallback, with a K-entry opened for successor identification.
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:90:Upon ratification, append to `optionsr_logs/decisions/lock_manifest.txt`:
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:121:- **PR #160** — superseded by PR #187; historical record of decommissioning-era Opus repoint.
docs/architecture/autonomous_loop.md:4:unanimous three-Opus Board sign-off → **self-promote to `current_paper`** → self-launch
docs/architecture/autonomous_loop.md:28:9. **Survivor → unanimous three-Opus Board sign-off** → write the auto-promotion record →
docs/architecture/autonomous_loop.md:33:The **deterministic recompute + the four-metric gate is the binding pass/fail**. The three
docs/architecture/autonomous_loop.md:35:are **veto-only**: all three must PASS (unanimity, per §6.3), but they can **never** turn a
docs/architecture/autonomous_loop.md:41:Manual §16 requires three Opus signatures before paper entry. LOCK-030 amends §16 **for the
docs/architecture/autonomous_loop.md:42:`current_paper` tier only** so those three signatures may be produced **autonomously** by
docs/architecture/autonomous_loop.md:43:the loop's Board agents. The signed record is the append-only, **hash-logged**
docs/architecture/autonomous_loop.md:45:(three verdicts + report URIs + gate result + correlation id; sha256 in `HASHLOG.txt`).
docs/architecture/autonomous_loop.md:46:`current_live` is carved OUT: it keeps human Opus signatures + operator merge + a future
docs/architecture/autonomous_loop.md:114:`EdgeCampaignRunner`, three `ClaudeBoardReviewer`, the edge-report writer, and a `promote.py`
docs/architecture/autonomous_loop.md:126:across three sources: vol-pricing (ORATS lake), dealer-flow (UW GEX/flow), and multi-signal
docs/architecture/autonomous_loop.md:141:The Hypothesis agent and the three Board reviewers call Claude headless and authenticate via
docs/architecture/autonomous_loop.md:151:`research.campaign_launched`, `research.gate_result`, `research.board_verdict`,
docs/architecture/autonomous_loop.md:199:| `RESEARCH_BOARD_EVERY_CYCLE` | unset (off) | Set `1`/`true`/`yes` (case-insensitive) to run the three-Opus Board on every cycle — including FAIL/UNDERPOWERED/BLOCKED outcomes — for richer reports. **Cost: ~3 Opus calls/cycle.** Board is still report-only; the deterministic gate stays binding. Wired via `build_loop_config` in `run_loop_cycle.py`. |

## B8 A1 report ownership/promote path
scripts/research/run_loop_cycle.py:22:  survivor self-promotes to ``current_paper`` (paper ONLY).
scripts/research/run_loop_cycle.py:24:Safety (unchanged): the loop self-promotes to ``current_paper`` ONLY (it passes
scripts/research/run_loop_cycle.py:25:``initiated_by="research_loop"`` so ``promote.py`` rejects any ``current_live``);
scripts/research/run_loop_cycle.py:68:# coverage registry are operator/harvest-PR-merged (the loop only READS them);
scripts/research/run_loop_cycle.py:79:# PR-HYP-GEN-049 generative-mode seams. The registry (durable GEN--id ->
scripts/research/run_loop_cycle.py:150:def _make_promote_fn() -> Callable[..., None]:
scripts/research/run_loop_cycle.py:151:    """Adapter: the loop calls promote_fn(**kwargs); promote() needs force + sha256.
scripts/research/run_loop_cycle.py:153:    Loads ``scripts/promote.py`` in-process and calls its ``promote()`` (the sole
scripts/research/run_loop_cycle.py:154:    registry writer; it commits with its own ``promote.py`` git trailer). The loop
scripts/research/run_loop_cycle.py:155:    only ever passes ``slot='current_paper'`` + ``initiated_by='research_loop'``,
scripts/research/run_loop_cycle.py:156:    so ``current_live`` stays unreachable (fail-closed allowlist in promote.py).
scripts/research/run_loop_cycle.py:158:    promote_mod = _load_script_module(_REPO_ROOT / "scripts" / "promote.py", "_loop_promote_mod")
scripts/research/run_loop_cycle.py:160:    def _promote(
scripts/research/run_loop_cycle.py:168:        promoted_by: str | None,
scripts/research/run_loop_cycle.py:170:        promote_mod.promote(
scripts/research/run_loop_cycle.py:176:            force=True,
scripts/research/run_loop_cycle.py:179:            promoted_by=promoted_by,
scripts/research/run_loop_cycle.py:182:    return _promote
scripts/research/run_loop_cycle.py:302:    (reads the registry yaml). Samplers fail SOFT (a dataset that cannot load is
scripts/research/run_loop_cycle.py:347:        from optionsr.sleeves.registry import (
scripts/research/run_loop_cycle.py:380:            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
scripts/research/run_loop_cycle.py:462:    from optionsr.agents.research.reports import write_edge_report
scripts/research/run_loop_cycle.py:498:            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
scripts/research/run_loop_cycle.py:499:            generated_registry_path=_GENERATED_EDGES_REGISTRY,
scripts/research/run_loop_cycle.py:511:            coverage_registry_path=_COVERAGE_REGISTRY_PATH,
scripts/research/run_loop_cycle.py:514:        promote_fn=_make_promote_fn(),
scripts/research/run_loop_cycle.py:520:        coverage_registry_path=_COVERAGE_REGISTRY_PATH,
scripts/research/run_loop_cycle.py:525:        report_fn=functools.partial(write_edge_report, _REPORTS_DIR),
scripts/research/run_loop_cycle.py:637:        print(f"  edge={outcome.hypothesis.edge_id} promoted={outcome.promoted}")
src/optionsr/agents/research/reports.py:40:__all__ = ["edge_report_path", "write_edge_report"]
src/optionsr/agents/research/reports.py:44:    "promoted": "PROMOTED to `current_paper` for forward (paper) calibration.",
src/optionsr/agents/research/reports.py:129:def write_edge_report(
src/optionsr/agents/research/reports.py:362:        "**paper-trading phase** that begins only after promotion to `current_paper`; "
scripts/promote.py:1:"""scripts/promote.py — sole legal writer for ``models/registry.yaml``.
scripts/promote.py:9:``promote.py`` does **not** upload artifacts — it only records the URI.  Both
scripts/promote.py:15:    python scripts/promote.py \\
scripts/promote.py:16:        --slot current_paper \\
scripts/promote.py:26:    python scripts/promote.py \\
scripts/promote.py:27:        --slot current_paper \\
scripts/promote.py:35:current_paper   — paper-trading slot; default promotion target
scripts/promote.py:36:current_live    — live slot; requires Board PASS + Charles approval upstream
scripts/promote.py:41:After writing ``models/registry.yaml`` the script creates a git commit whose
scripts/promote.py:42:message carries the ``X-Promoted-By: promote.py`` trailer required by
scripts/promote.py:43:``.github/workflows/registry_guard.yml`` (LOCK-002).
scripts/promote.py:54:registry.
scripts/promote.py:75:| promoted_at      | ALWAYS preserve (immutable)| preserve                     |
scripts/promote.py:82:``origin/main``) that touches ``models/registry.yaml``.  If any commit that is
scripts/promote.py:84:aborts — ``promote.py`` must own the only diff to that file on any given branch.
scripts/promote.py:89:``current_paper`` or ``current_live`` slots (at least one is required for
scripts/promote.py:91:the registry entry.  In ``--amend`` mode sha256 entries are merged (existing
scripts/promote.py:104:LOCK-001 (three-group invariants — Infra owns registry write path)
scripts/promote.py:105:LOCK-002 (``models/registry.yaml`` is the A→B firewall; only promote.py writes)
scripts/promote.py:129:REGISTRY_PATH = REPO_ROOT / "models" / "registry.yaml"
scripts/promote.py:132:VALID_SLOTS = {"current_paper", "current_live", "cemetery"}
scripts/promote.py:135:SHA256_REQUIRED_SLOTS = {"current_paper", "current_live"}
scripts/promote.py:137:# Per-fold metrics legally storable in registry entries.
scripts/promote.py:153:def _load_registry() -> dict[str, Any]:
scripts/promote.py:154:    """Read the current registry YAML.  Returns an empty skeleton if the file
scripts/promote.py:157:        return {"current_paper": {}, "current_live": {}, "cemetery": {}}
scripts/promote.py:161:        return {"current_paper": {}, "current_live": {}, "cemetery": {}}
scripts/promote.py:164:            f"models/registry.yaml top-level must be a mapping, got {type(data).__name__}"
scripts/promote.py:172:def _write_registry_atomic(data: dict[str, Any]) -> None:
scripts/promote.py:173:    """Write *data* to ``models/registry.yaml`` atomically via a temp file."""
scripts/promote.py:176:        dir=REGISTRY_PATH.parent, prefix=".registry_tmp_", suffix=".yaml"
scripts/promote.py:204:def _branch_commits_touching_registry() -> list[str]:
scripts/promote.py:206:    touched ``models/registry.yaml``.  Returns an empty list if origin/main
scripts/promote.py:213:        "models/registry.yaml",
scripts/promote.py:222:def _commit_has_promote_trailer(sha: str) -> bool:
scripts/promote.py:223:    """Return True if the commit message for *sha* carries the promote.py trailer."""
scripts/promote.py:229:            "Signed-off-by: promote.py",
scripts/promote.py:230:            "X-Promoted-By: promote.py",
scripts/promote.py:236:def _check_registry_ownership() -> None:
scripts/promote.py:237:    """Abort if any commit on this branch already touched registry.yaml
scripts/promote.py:238:    without the promote.py trailer — that would mean a foreign writer got in."""
scripts/promote.py:239:    commits = _branch_commits_touching_registry()
scripts/promote.py:241:        if not _commit_has_promote_trailer(sha):
scripts/promote.py:243:                f"ABORT: commit {sha[:12]} modified models/registry.yaml without "
scripts/promote.py:244:                "an 'X-Promoted-By: promote.py' trailer. "
scripts/promote.py:245:                "promote.py must be the sole writer on this branch (LOCK-002).",
scripts/promote.py:251:def _git_commit_registry(key: str, slot: str, mode: str = "create") -> str:
scripts/promote.py:252:    """Stage models/registry.yaml and commit with the required trailers.
scripts/promote.py:255:    - ``"create"`` (default): only ``X-Promoted-By: promote.py``
scripts/promote.py:256:    - ``"force"``: only ``X-Promoted-By: promote.py``
scripts/promote.py:257:    - ``"amend"``: ``X-Promoted-By: promote.py`` + ``X-Promote-Mode: amend``
scripts/promote.py:262:    msg = f"promote(registry): {slot}.{key} via scripts/promote.py (LOCK-002)"
scripts/promote.py:266:        "--trailer=X-Promoted-By: promote.py",
scripts/promote.py:342:    ts = entry["promoted_at"].replace(":", "-").replace(".", "-")
scripts/promote.py:396:def _load_existing_entry(registry: dict[str, Any], slot: str, key: str) -> dict[str, Any] | None:
scripts/promote.py:397:    """Return the existing entry at ``registry[slot][key]``, or ``None`` if absent."""
scripts/promote.py:398:    slot_data: dict[str, Any] = registry.get(slot, {})
scripts/promote.py:408:    """Raised when a ``current_live`` promotion lacks an explicit human grant (LOCK-030).
scripts/promote.py:410:    ``current_live`` (real capital) is human-gated and **fails closed**: it is
scripts/promote.py:414:    ``initiated_by="research_loop"`` and so can NEVER reach ``current_live``;
scripts/promote.py:420:# ALLOWLIST (fail closed): only an explicit human grant may reach current_live.
scripts/promote.py:426:def promote(
scripts/promote.py:436:    promoted_by: str | None = None,
scripts/promote.py:447:    # 1b. current_live fails closed (LOCK-030): rejected for ANY initiator unless
scripts/promote.py:448:    #     an explicit human grant is supplied. This fires BEFORE any registry/git
scripts/promote.py:449:    #     side effect. The loop passes initiated_by="research_loop" (never a grant),
scripts/promote.py:450:    #     so it can never reach current_live; an unspecified caller (None) is also
scripts/promote.py:452:    if slot == "current_live" and initiated_by not in _LIVE_GRANT_INITIATORS:
scripts/promote.py:454:            f"current_live requires an explicit human grant "
scripts/promote.py:457:            "operator merge. No autonomous initiator may reach current_live. LOCK-030."
scripts/promote.py:477:    # 4. Check that no foreign commit already modified registry.yaml on this branch
scripts/promote.py:478:    _check_registry_ownership()
scripts/promote.py:480:    # 5. Load registry
scripts/promote.py:481:    registry = _load_registry()
scripts/promote.py:484:    slot_data: dict[str, Any] = registry.setdefault(slot, {})
scripts/promote.py:493:    promoted_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
scripts/promote.py:497:        "promoted_at": promoted_at,
scripts/promote.py:507:    if promoted_by:
scripts/promote.py:508:        entry["promoted_by"] = promoted_by
scripts/promote.py:512:    registry[slot] = slot_data
scripts/promote.py:513:    _write_registry_atomic(registry)
scripts/promote.py:514:    print(f"Wrote {slot}.{key} to models/registry.yaml.")
scripts/promote.py:518:    sha = _git_commit_registry(key, slot, mode=mode)
scripts/promote.py:519:    print(f"Committed registry update: {sha[:12]}")
scripts/promote.py:527:        "promoted_at": promoted_at,
scripts/promote.py:552:    """Perform a narrow field-update (amend) on an existing registry entry.
scripts/promote.py:555:    field — including ``promoted_at`` — is preserved byte-for-byte.
scripts/promote.py:581:    # 3. Check that no foreign commit already modified registry.yaml on this branch
scripts/promote.py:582:    _check_registry_ownership()
scripts/promote.py:584:    # 4. Load registry
scripts/promote.py:585:    registry = _load_registry()
scripts/promote.py:588:    existing = _load_existing_entry(registry, slot, key)
scripts/promote.py:638:    # promoted_at is ALWAYS preserved — remove from updated if someone tried to supply it.
scripts/promote.py:639:    # (No CLI argument maps to promoted_at, so this is a belt-and-suspenders guard.)
scripts/promote.py:640:    if "promoted_at" not in fields_preserved and "promoted_at" not in fields_updated:
scripts/promote.py:641:        fields_preserved.append("promoted_at")
scripts/promote.py:644:    registry[slot][key] = new_entry
scripts/promote.py:645:    _write_registry_atomic(registry)
scripts/promote.py:646:    print(f"Amended {slot}.{key} in models/registry.yaml.")
scripts/promote.py:649:    sha = _git_commit_registry(key, slot, mode="amend")
scripts/promote.py:650:    print(f"Committed registry update: {sha[:12]}")
scripts/promote.py:710:    """Write the ``claude_models`` block into the registry (sole-writer path).
scripts/promote.py:713:    registry atomically, and commits with the ``X-Promoted-By: promote.py``
scripts/promote.py:714:    trailer required by ``registry_guard.yml`` (LOCK-002). Model-routing config
scripts/promote.py:715:    only -- never touches the current_paper / current_live / cemetery slots.
scripts/promote.py:724:    _check_registry_ownership()
scripts/promote.py:725:    registry = _load_registry()
scripts/promote.py:726:    registry["claude_models"] = block
scripts/promote.py:727:    _write_registry_atomic(registry)
scripts/promote.py:728:    print("Wrote claude_models block to models/registry.yaml.")
scripts/promote.py:731:    msg = "promote(registry): claude_models routing config via scripts/promote.py (LOCK-002)"
scripts/promote.py:734:        "--trailer=X-Promoted-By: promote.py",
scripts/promote.py:740:    print(f"Committed registry update: {sha[:12]}")
scripts/promote.py:748:            "promoted_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
scripts/promote.py:765:            "Sole legal writer for models/registry.yaml (LOCK-002). "
scripts/promote.py:766:            "Emits an 'X-Promoted-By: promote.py' git trailer recognised by registry_guard.yml."
scripts/promote.py:774:        help="Registry slot to promote into. Required unless --set-claude-models.",
scripts/promote.py:789:            "feature_flag + pricing) into models/registry.yaml from a YAML config "
scripts/promote.py:800:        "promote.py does not upload; it only records the URI. "
scripts/promote.py:813:        help="LOCK file that authorises this registry write. "
scripts/promote.py:824:            "Repeatable. Required for current_paper and current_live slots in "
scripts/promote.py:842:            "other field (including promoted_at) is preserved. "
scripts/promote.py:858:            "Repeatable. Key must be in ALLOWED_PER_FOLD_METRICS (see promote.py source). "
scripts/promote.py:869:            "Caller identity for provenance (LOCK-030). current_live fails closed: "
scripts/promote.py:872:            "reach current_paper."
scripts/promote.py:876:        "--promoted-by",
scripts/promote.py:877:        dest="promoted_by",
scripts/promote.py:879:        help="Provenance reference recorded in the registry entry (e.g. an auto-promotion record id).",
scripts/promote.py:1013:            promote(
scripts/promote.py:1023:                promoted_by=args.promoted_by,
src/optionsr/agents/broker/account_state.py:16:Because L1/L2/L5 were parallel-eligible (§A11), ``state.db`` may be absent when
src/optionsr/agents/broker/alpaca_adapter.py:1:"""Alpaca paper-trading broker adapter (LOCK-029 amendment-1 §A1/§A3/§A4/§A11).
src/optionsr/agents/broker/intent.py:13:   *reads* that allowlist; ``scripts/promote.py`` is its sole writer (§A5).
src/optionsr/agents/broker/intent.py:200:        ``scripts/promote.py`` is the sole writer (§A5); L1 only reads. A
src/optionsr/agents/broker/monitor.py:21:sub-LOCK (LOCK-029 amd-1 §A10: new single-writer artifact).
src/optionsr/agents/broker/reconciliation.py:67:# Migration registry: (from_version, to_version) -> callable that mutates an open
src/optionsr/agents/broker/reconciliation.py:79:    """Register a migration in the process-global registry (idempotent overwrite)."""
src/optionsr/agents/broker/reconciliation.py:117:        # Snapshot the registry (or an injected one for hermetic migration tests)
src/optionsr/agents/broker/reconciliation_reader.py:153:        from the ``TEXT`` columns); the real gate arithmetic lives in promote.py,

## B9 Broker L1-L6 partial/missing and paper adapter config
docs/architecture/optionsrr_arch_2b_live.dot:3:  label=<<B>Diagram 2b — Commit &amp; Run side</B><BR/><FONT POINT-SIZE="12">Institutional L1–L6 stack (broker BUILT · risk.py MISSING · L1/L2/L4/L6 UNBUILT)</FONT><BR/><FONT POINT-SIZE="12">Operator squash-merge (via Cursor) → promote → L1..L6 → brokers; A2/B1/B2 reports loop back to operator</FONT><BR/><FONT POINT-SIZE="10" COLOR="#5f3dc4">v2 · 2026-07-03 · reflects audit checkpoint OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md</FONT>>;
docs/architecture/optionsrr_arch_2b_live.dot:17:    label=<<FONT COLOR="#7a3a02">⑥ LIVE TRACK — Institutional L1..L6 (src/optionsr/agents/ · mixed state)</FONT>>;
docs/architecture/optionsrr_arch_2b_live.dot:20:    L1 [label=<L1 · Signal generation<BR/>per-strategy live scan<BR/><FONT COLOR="#a03a02">UNBUILT · orchestrator missing<BR/>signals/S_*/ substrate present</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:21:    L2 [label=<L2 · Portfolio construction<BR/>sizing · vol-target · sleeve caps<BR/><FONT COLOR="#a37200">PARTIAL · sizing.py + sizing_rules.py BUILT<BR/>sleeve caps + vol-target UNBUILT</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:22:    L3 [label=<L3 · Pre-trade risk<BR/>limits · NBBO · margin<BR/><FONT COLOR="#a03a02">UNBUILT · risk.py DOES NOT EXIST<BR/>PR-L3-Risk-001 pending (D17)</FONT>>, shape=box, style="filled,bold", fillcolor="#ffec99", color="#c92a2a", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:23:    L4 [label=<L4 · Execution<BR/>routing · fill mgmt<BR/><FONT COLOR="#0b7a0b">BUILT · alpaca_adapter (24KB)<BR/>tastytrade_adapter (17KB)<BR/>intent.py · symbology · exit_queue</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:24:    L5 [label=<L5 · Position-keeping<BR/>+ reconciliation<BR/><FONT COLOR="#0b7a0b">BUILT · reconciliation.py (16KB)<BR/>reader + schema + account_state</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:25:    L6 [label=<L6 · HARD-tier Monitor<BR/>halts · kill switch<BR/><FONT COLOR="#a37200">PARTIAL · monitor.py (188 lines)<BR/>SOFT-tier only · HARD-tier D19 pending</FONT>>, shape=box, style="filled,bold", fillcolor="#ffec99", color="#c92a2a", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:29:  alpaca [label=<Alpaca<BR/>paper<BR/><FONT COLOR="#0b7a0b">wired via alpaca_adapter.py</FONT>>, shape=cylinder, style=filled, fillcolor="#fff3bf"];
docs/architecture/optionsrr_arch_2b_live.dot:30:  tt     [label=<tastytrade<BR/>cert sandbox<BR/>(live post-A2)<BR/><FONT COLOR="#0b7a0b">hard-asserts cert · LOCK-028</FONT>>, shape=cylinder, style="filled,dashed", fillcolor="#fff3bf"];
docs/architecture/optionsrr_arch_2b_live.dot:71:  from_2a -> promote [color="#c92a2a", penwidth=2, label="paper auth"];
docs/architecture/optionsrr_arch_2b_live.dot:72:  promote -> L1 [color="#7a3a02", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:73:  L1 -> L2;
docs/architecture/optionsrr_arch_2b_live.dot:74:  L2 -> L3;
docs/architecture/optionsrr_arch_2b_live.dot:75:  L3 -> L4;
docs/architecture/optionsrr_arch_2b_live.dot:76:  L4 -> L5;
docs/architecture/optionsrr_arch_2b_live.dot:77:  L5 -> L6 [style=dotted, label="state"];
docs/architecture/optionsrr_arch_2b_live.dot:78:  L6 -> L4 [color="#c92a2a", style=dashed, label="halt"];
docs/architecture/optionsrr_arch_2b_live.dot:81:  L4 -> alpaca [label="paper orders"];
docs/architecture/optionsrr_arch_2b_live.dot:82:  L4 -> tt [style=dashed, label="live orders\n(post-A2)"];
docs/architecture/optionsrr_arch_2b_live.dot:83:  alpaca -> L5 [style=dotted, label="fills"];
docs/architecture/optionsrr_arch_2b_live.dot:84:  tt -> L5 [style=dotted, label="fills"];
docs/architecture/optionsrr_arch_2b_live.dot:87:  L5 -> regime [color="#495057", style=dotted, label="state"];
docs/architecture/optionsrr_arch_2b_live.dot:90:  // Reports (from L5/L6 → operator)
docs/architecture/optionsrr_arch_2b_live.dot:91:  L5 -> r_a2 [color="#0ca678", style=dashed, label="paper evidence\nsufficient"];
docs/architecture/optionsrr_arch_2b_live.dot:92:  L5 -> r_b1 [color="#0ca678", style=dotted, label="positions, P&amp;L"];
docs/architecture/optionsrr_arch_2b_live.dot:93:  L5 -> r_b2 [color="#0ca678", style=dotted, label="weekly rollup"];
docs/architecture/optionsrr_arch_2b_live.dot:94:  L6 -> r_b1 [color="#495057", style=dotted, label="drift events"];
docs/architecture/optionsrr_arch_2b_live.dot:109:  L6 -> op_halt [color="#c92a2a", style=dashed, label="KILL"];
docs/architecture/optionsrr_arch_2b_live.dot:110:  op_halt -> L4 [color="#c92a2a", style=dashed, label="manual clear"];
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:6:**Amends:** LOCK-029 (Broker stack closure; tastytrade-only; httpx unification path) — 2026-06-20
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:7:**Authority:** Master Plan v2 §6.2.1 (umbrella structure), §6.4 step 6 (amendments as separate manifest entries), §6.6 (LOCK-029-umbrella sequence to first paper trade), §8.6 (deferred questions resolved here at LOCK-029-draft-time)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:16:trading stack** (L1–L6 ladder + Reporting Agent + broker adapters). The
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:18:the present broker-stack steady state (tastytrade-only, cert-sandbox, httpx
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:32:> 3. `agents/broker/` code accretes; sub-LOCKs L3/L4/L5/L6 ratified as warranted (LOCK-044+)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:33:> 4. First **equity-only** strategy promotes to paper on Massive bars lake
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:46:| **L1 Intent** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:47:| **L2 Sizing** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:48:| **L3 Risk** | deterministic | unbuilt (`risk.py` empty) |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:49:| **L4 Execution — tastytrade cert adapter** | deterministic | built (LOCK-028) |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:50:| **L4 Execution — Alpaca paper adapter** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:51:| **L5 Reconciliation** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:52:| **L6 HARD-tier Monitor** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:56:SOFT-tier under LOCK-040 D2) is a separate observer; it is not part of L1–L6
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:63:L1→L2→L3→L4→L5→L6→Reporting. Modification of the authority class requires
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:73:├── tastytrade_adapter.py        (LOCK-028)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:74:├── alpaca_adapter.py            (A1, unbuilt)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:75:├── intent.py                    (L1, unbuilt)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:76:├── sizing.py                    (L2, unbuilt)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:77:├── risk.py                      (L3, exists empty)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:78:├── reconciliation.py            (L5, unbuilt)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:79:├── monitor.py                   (L6 HARD, unbuilt)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:80:├── state.db                     (L5 reconciliation store — see A6)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:81:└── exit_queue/                  (L6→L1 exit handoff — see A7)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:90:├── a1_pre_paper.py
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:107:multi-leg payload from L1 to L4 unchanged; only the strategy's `OrderSpec.legs`
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:117:allow-list** at `config/runtime/strategy_allowlist.yaml` (single writer:
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:122:- `paper:` — strategies routed to Alpaca paper adapter
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:123:- `live:` — strategies routed to tastytrade cert sandbox adapter (cert-only
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:128:strategy from research → `paper:`. Operator squash-merge of A2 (after the
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:129:paper-evidence window) promotes from `paper:` → `live:`. Both squash-merges
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:134:**Resolution of §8.6 Q1:** L5 reconciliation store is **sqlite at
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:137:- **Sole writer:** L5 reconciliation (`reconciliation.py`)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:138:- **Readers:** L1 (current positions), L3 (risk limits), L6 (open-position
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:139:  HARD-tier checks), Reporting Agent (B1/B2 P&L), `promote.py` (paper-evidence
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:141:- **Schema:** versioned via `schema_version` table; migrations land as
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:142:  sub-LOCK if the schema changes shape
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:148:### A7 — L6 exit path
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:150:**Resolution of §8.6 Q2:** L6 writes HARD-tier exits to a **file-based exit
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:153:- L6 produces exit `OrderSpec` files using atomic write (`tmp/` + rename)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:154:- L1 on every cycle: **drain `exit_queue/` first**, then read strategy
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:157:- The exit `OrderSpec` flows L1 → L2 → L3 → L4 like any other order; the
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:160:### A8 — L6 market-data source
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:162:**Resolution of §8.6 Q3:** L6 receives quotes via the **broker adapter's
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:167:- L6 subscribes to the quote stream for tickers in open positions
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:170:- For Alpaca paper: Alpaca's paper-tier quote stream is the L6 source for
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:171:  paper strategies; for tastytrade cert: tastytrade's quote stream. Both are
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:180:| **A1 pre-paper** | Gate ADVANCE + Board unanimous PASS | Gate verdict JSON, prereg, audit reports | `optionsr_logs/reports/promotion/<strategy>/A1.md` |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:181:| **A2 pre-live** | Paper-evidence window clears | A1 + paper-window state.db + drift events + reconciliation | `optionsr_logs/reports/promotion/<strategy>/A2.md` |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:187:gate paper and live promotion respectively. B1/B2 are advisory reads — no
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:200:- A second broker adapter is added (Alpaca paper adapter is named in A1 but
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:201:  its single-writer / cert-equivalent boundary is a sub-LOCK candidate)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:210:The umbrella does **not** mandate a strict build order for L1–L6, but the
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:213:1. **L4 Alpaca paper adapter** (sibling to existing tastytrade cert adapter)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:214:2. **L3 Risk** (file exists empty; needs sizing input to risk-check)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:215:3. **L1 Intent** + **L2 Sizing** (parallelizable; both produce `OrderSpec` shapes)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:216:4. **L5 Reconciliation** + sqlite schema
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:217:5. **L6 HARD-tier Monitor** + exit_queue
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:218:6. **Reporting Agent** (A1 first — gates the first paper promotion)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:230:- Does **NOT** alter LOCK-029 D1–D11 closure content. Today's tastytrade-only
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:231:  + cert-only + httpx-ordering invariants stay verbatim.
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:236:  schemas are pre-wired (A4); options data is a separate operator decision.
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:240:  ladder. LOCK-030 D2 (self-promote to `current_paper` only) remains binding.
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:262:becomes un-recorded, which means future L1–L6 work loses its constitutional
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:291:The first Claude Code Lead PR after ratify is **L4 Alpaca paper adapter** —
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:293:Subsequent PRs walk L3 → L1+L2 → L5 → L6 → Reporting (A1) → first equity
src/optionsr/agents/broker/__init__.py:4:``TastytradeAdapter`` (cert sandbox; LOCK-028) and ``AlpacaAdapter`` (paper
src/optionsr/agents/broker/__init__.py:10:* L1 ``IntentNode`` -- the deterministic entry of the ladder (§A3/§A5/§A7):
src/optionsr/agents/broker/__init__.py:12:  ``IntentBatch`` shapes for downstream L2/L3/L4.
src/optionsr/agents/broker/__init__.py:13:* L2 ``SizingNode`` -- takes an unsized ``OrderSpec`` and returns a sized one via
src/optionsr/agents/broker/__init__.py:15:  which wraps L5's reader into L2's richer ``AccountSnapshot`` (with a YAML-fixture
src/optionsr/agents/broker/__init__.py:17:* L3 ``RiskNode`` -- approve-or-reject over the sized ``OrderSpec`` (§A3, D17):
src/optionsr/agents/broker/__init__.py:18:  evaluates the operator-configured pre-trade checks against the read-only L5
src/optionsr/agents/broker/__init__.py:20:* L5 reconciliation ledger ``state.db`` -- ``ReconciliationWriter`` is the sole
src/optionsr/agents/broker/__init__.py:22:  other consumer (L1/L2/L3/L6/Reporting) uses.
src/optionsr/agents/broker/__init__.py:23:* L6 ``HardMonitor`` -- the post-trade kill arm (§A7, D19): deterministic drift
src/optionsr/agents/broker/__init__.py:25:  HARD-tier exit ``OrderSpec`` files into ``exit_queue/`` for L1 to drain.
src/optionsr/agents/broker/__init__.py:35:from optionsr.agents.broker.alpaca_adapter import AlpacaAdapter
src/optionsr/agents/broker/__init__.py:39:    resolve_alpaca_credentials,
src/optionsr/agents/broker/__init__.py:70:from optionsr.agents.broker.tastytrade_adapter import TastytradeAdapter
src/optionsr/agents/broker/__init__.py:106:    "resolve_alpaca_credentials",
src/optionsr/agents/broker/account_state.py:1:"""Read-only account-state snapshot for the L2 Sizing node (LOCK-029 §A6).
src/optionsr/agents/broker/account_state.py:3:L2 needs current equity / cash / positions to size notional- and Kelly-based
src/optionsr/agents/broker/account_state.py:4:orders. Those live in L5's reconciliation ledger ``state.db``. **L2 never
src/optionsr/agents/broker/account_state.py:5:writes** -- L5's sole-writer process owns every read-write open of the db (§A6);
src/optionsr/agents/broker/account_state.py:8:L5 ships the canonical read surface
src/optionsr/agents/broker/account_state.py:10:opened ``mode=ro``) plus the six-table schema. Rather than re-implement a reader
src/optionsr/agents/broker/account_state.py:11:or assume a schema, :class:`ReconciliationAccountReader` **wraps** that reader,
src/optionsr/agents/broker/account_state.py:12:bound to one ``account_id``, and maps L5's ``AccountState`` into L2's richer
src/optionsr/agents/broker/account_state.py:13:frozen :class:`AccountSnapshot` -- exactly the seam L5 reserved ("L2's richer
src/optionsr/agents/broker/account_state.py:16:Because L1/L2/L5 were parallel-eligible (§A11), ``state.db`` may be absent when
src/optionsr/agents/broker/account_state.py:17:L2 runs (the file is git-ignored and built by ``scripts/init_state_db.py``); in
src/optionsr/agents/broker/account_state.py:19:(``config/runtime/account_state_fixture.yaml``) so L2 stays self-contained and
src/optionsr/agents/broker/account_state.py:51:# state.db is co-located with the broker modules (matches L5's canonical path).
src/optionsr/agents/broker/account_state.py:68:    """The read-only seam L2 depends on; any reader implementing it is injectable."""
src/optionsr/agents/broker/account_state.py:74:    """Wrap L5's read-only ``ReconciliationReader`` into an :class:`AccountSnapshot`.
src/optionsr/agents/broker/account_state.py:77:    ``state.db`` is absent (pre-L5 / fresh checkout), logging the substitution.
src/optionsr/agents/broker/account_state.py:79:    L5's reader.
src/optionsr/agents/broker/account_state.py:95:        # committed state each cycle, like L1/L3. immutable=True is for frozen
src/optionsr/agents/broker/account_state.py:111:            # L5 raises KeyError when the account has no balance row; surface it
src/optionsr/agents/broker/alpaca_adapter.py:1:"""Alpaca paper-trading broker adapter (LOCK-029 amendment-1 §A1/§A3/§A4/§A11).
src/optionsr/agents/broker/alpaca_adapter.py:3:Sibling to :mod:`optionsr.agents.broker.tastytrade_adapter`. Implements the same
src/optionsr/agents/broker/alpaca_adapter.py:4:``BrokerAdapter`` contract (``optionsr.contracts``) over Alpaca's **paper** venue
src/optionsr/agents/broker/alpaca_adapter.py:6:NO ``alpaca-py`` dependency: the REST/WS surface is written directly behind an
src/optionsr/agents/broker/alpaca_adapter.py:12:Load-bearing safety (mirrors LOCK-028's cert boundary): ``place_order`` and
src/optionsr/agents/broker/alpaca_adapter.py:13:``cancel_order`` hard-assert ``env == "paper"`` and raise ``LiveTradingNotEnabled``
src/optionsr/agents/broker/alpaca_adapter.py:16:module. The only Alpaca venue this adapter speaks to is the paper venue.
src/optionsr/agents/broker/alpaca_adapter.py:18:Asset classes (§A4): equities + multi-leg options (Alpaca paper accepts up to
src/optionsr/agents/broker/alpaca_adapter.py:22:those contracts remain on the tastytrade venue.
src/optionsr/agents/broker/alpaca_adapter.py:40:    resolve_alpaca_credentials,
src/optionsr/agents/broker/alpaca_adapter.py:43:from optionsr.agents.broker.symbology import is_occ21, occ21_to_alpaca
src/optionsr/agents/broker/alpaca_adapter.py:49:_ACTOR = "alpaca_adapter"
src/optionsr/agents/broker/alpaca_adapter.py:52:# --- paper-venue endpoints (hardcoded; NO live endpoints anywhere) ----------
src/optionsr/agents/broker/alpaca_adapter.py:53:# Only paper-/data-/stream-prefixed Alpaca hosts are referenced below; the live
src/optionsr/agents/broker/alpaca_adapter.py:56:_REST_BASE = "https://paper-api.alpaca.markets/v2"
src/optionsr/agents/broker/alpaca_adapter.py:57:_DATA_BASE = "https://data.alpaca.markets/v2"
src/optionsr/agents/broker/alpaca_adapter.py:58:_OPTIONS_DATA_BASE = "https://data.alpaca.markets/v1beta1"
src/optionsr/agents/broker/alpaca_adapter.py:59:_WS_EQUITY_QUOTES = "wss://stream.data.alpaca.markets/v2/{feed}"
src/optionsr/agents/broker/alpaca_adapter.py:60:_WS_OPTIONS_INDICATIVE = "wss://stream.data.alpaca.markets/v1beta1/indicative"
src/optionsr/agents/broker/alpaca_adapter.py:61:_WS_TRADE_UPDATES = "wss://paper-api.alpaca.markets/stream"
src/optionsr/agents/broker/alpaca_adapter.py:63:# Cash-settled index option roots that Alpaca paper does not list. Detected by
src/optionsr/agents/broker/alpaca_adapter.py:64:# OCC root so we can reject before touching the network (they route to tastytrade).
src/optionsr/agents/broker/alpaca_adapter.py:67:_ROUTE_REJECT_MSG = "Cash-settled index options route to tastytrade; Alpaca paper rejects."
src/optionsr/agents/broker/alpaca_adapter.py:117:    Mirrors the tastytrade adapter's ``_BrokerGateway`` so the same hermetic
src/optionsr/agents/broker/alpaca_adapter.py:144:    """Reject orders Alpaca paper cannot route (cash-settled index options)."""
src/optionsr/agents/broker/alpaca_adapter.py:150:def _alpaca_symbol(occ_symbol: str) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:152:    return occ21_to_alpaca(occ_symbol) if is_occ21(occ_symbol) else occ_symbol
src/optionsr/agents/broker/alpaca_adapter.py:159:    follows the tastytrade convention -- **negative = debit (you pay), positive =
src/optionsr/agents/broker/alpaca_adapter.py:177:            "symbol": _alpaca_symbol(leg.occ_symbol),
src/optionsr/agents/broker/alpaca_adapter.py:189:            "symbol": _alpaca_symbol(leg.occ_symbol),
src/optionsr/agents/broker/alpaca_adapter.py:206:def _map_alpaca_status(raw: Any) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:280:    """``BrokerAdapter`` implementation for the Alpaca paper venue.
src/optionsr/agents/broker/alpaca_adapter.py:282:    ``env`` is fixed at construction and must be ``"paper"``. ``data_feed``
src/optionsr/agents/broker/alpaca_adapter.py:283:    selects the market-data feed (``"iex"`` is free / paper-default; ``"sip"``
src/optionsr/agents/broker/alpaca_adapter.py:297:        if env != "paper":
src/optionsr/agents/broker/alpaca_adapter.py:298:            raise ValueError(f"AlpacaAdapter env must be 'paper', got {env!r}")
src/optionsr/agents/broker/alpaca_adapter.py:299:        # Cross-validate the paper gate (self._env) against the credential venue
src/optionsr/agents/broker/alpaca_adapter.py:318:        env: Literal["paper"] = "paper",
src/optionsr/agents/broker/alpaca_adapter.py:325:        """Build an adapter resolving Alpaca paper credentials from env / ``.env``."""
src/optionsr/agents/broker/alpaca_adapter.py:326:        creds = resolve_alpaca_credentials(env, environ=environ, dotfile=dotfile)
src/optionsr/agents/broker/alpaca_adapter.py:357:    def _assert_paper(self, operation: str, *, correlation_id: str) -> None:
src/optionsr/agents/broker/alpaca_adapter.py:358:        """The paper boundary. No bypass: reads the construction-time env only."""
src/optionsr/agents/broker/alpaca_adapter.py:359:        if self._env != "paper":
src/optionsr/agents/broker/alpaca_adapter.py:364:                reason="env is not 'paper'; no live-order path exists (LOCK-029 amendment-1)",
src/optionsr/agents/broker/alpaca_adapter.py:367:                f"{operation} blocked: env={self._env!r} is not 'paper'. The Alpaca "
src/optionsr/agents/broker/alpaca_adapter.py:368:                "adapter trades the paper venue only (LOCK-029 amendment-1); there is "
src/optionsr/agents/broker/alpaca_adapter.py:401:    # -- order surface (paper-only; LiveTradingNotEnabled otherwise) ----------
src/optionsr/agents/broker/alpaca_adapter.py:405:        # Enforce the paper boundary BEFORE any gateway/network interaction.
src/optionsr/agents/broker/alpaca_adapter.py:406:        self._assert_paper("place_order", correlation_id=cid)
src/optionsr/agents/broker/alpaca_adapter.py:443:        self._assert_paper("cancel_order", correlation_id=cid)
src/optionsr/agents/broker/alpaca_adapter.py:482:    """Translates the contract surface to direct Alpaca paper REST/WS calls."""
src/optionsr/agents/broker/alpaca_adapter.py:546:        # dry_run is a no-op on the paper venue (the whole venue is a sandbox);
src/optionsr/agents/broker/alpaca_adapter.py:555:            status=_map_alpaca_status(body["status"]),  # type: ignore[arg-type]
src/optionsr/agents/broker/config.py:10:    tastytrade prod   TT_ENV, TT_CLIENT_ID, TT_CLIENT_SECRET, TT_REFRESH_TOKEN
src/optionsr/agents/broker/config.py:11:    tastytrade cert   TT_CERT_CLIENT_ID, TT_CERT_CLIENT_SECRET, TT_CERT_REFRESH_TOKEN
src/optionsr/agents/broker/config.py:12:    alpaca paper      ALPACA_PAPER_API_KEY, ALPACA_PAPER_API_SECRET
src/optionsr/agents/broker/config.py:16:``BrokerEnv`` spans both venues: ``"cert"``/``"prod"`` are the tastytrade
src/optionsr/agents/broker/config.py:17:environments (LOCK-028); ``"paper"`` is the Alpaca paper venue (LOCK-029
src/optionsr/agents/broker/config.py:34:    "resolve_alpaca_credentials",
src/optionsr/agents/broker/config.py:38:BrokerEnv = Literal["cert", "paper", "prod"]
src/optionsr/agents/broker/config.py:54:# Alpaca paper venue (LOCK-029 amendment-1 §A4). One API key/secret pair; the
src/optionsr/agents/broker/config.py:55:# venue is hardcoded to paper in the adapter (no live Alpaca path exists).
src/optionsr/agents/broker/config.py:79:    """Resolved Alpaca paper API key/secret. Redacts on repr/str.
src/optionsr/agents/broker/config.py:81:    ``env`` is ``"paper"`` only -- there is no live Alpaca path. A wider env
src/optionsr/agents/broker/config.py:85:    env: Literal["paper"]
src/optionsr/agents/broker/config.py:152:    if env not in ("cert", "prod"):
src/optionsr/agents/broker/config.py:153:        raise ValueError(f"env must be 'cert' or 'prod', got {env!r}")
src/optionsr/agents/broker/config.py:159:    var_map = _CERT_VARS if env == "cert" else _PROD_VARS
src/optionsr/agents/broker/config.py:171:            f"Missing tastytrade {env} credentials: {', '.join(sorted(missing))}. "
src/optionsr/agents/broker/config.py:184:def resolve_alpaca_credentials(
src/optionsr/agents/broker/config.py:185:    env: Literal["paper"] = "paper",
src/optionsr/agents/broker/config.py:190:    """Resolve the Alpaca paper key/secret from process env then a ``.env``.
src/optionsr/agents/broker/config.py:195:    field -- never proceeds with partial credentials. Only ``env="paper"`` is
src/optionsr/agents/broker/config.py:198:    if env != "paper":
src/optionsr/agents/broker/config.py:199:        raise ValueError(f"Alpaca env must be 'paper', got {env!r}")
src/optionsr/agents/broker/config.py:216:            f"Missing Alpaca paper credentials: {', '.join(sorted(missing))}. "
src/optionsr/agents/broker/config.py:222:        env="paper",
src/optionsr/agents/broker/errors.py:4:``cancel_order`` raise it whenever the adapter env is not ``"cert"``. There is no
src/optionsr/agents/broker/errors.py:29:    """Raised when an order op is attempted outside the cert sandbox (LOCK-028).
src/optionsr/agents/broker/errors.py:32:    hard-assert ``env == "cert"`` and raise this otherwise; enabling live order
src/optionsr/agents/broker/errors.py:38:    """Raised by the L2 Sizing node when an order cannot be sized (LOCK-040 D2).
src/optionsr/agents/broker/errors.py:51:    The read-only ``SqliteAccountStateReader`` raises this when neither L5's
src/optionsr/agents/broker/errors.py:53:    an unexpected schema version. It is never raised to hide a write attempt --
src/optionsr/agents/broker/errors.py:54:    L2 is a pure reader.
src/optionsr/agents/broker/intent.py:1:"""L1 Intent node — deterministic entry of the broker ladder (LOCK-029 amd-1).
src/optionsr/agents/broker/intent.py:3:L1 is the entry node of the execution ladder. Each ``emit()`` cycle it produces
src/optionsr/agents/broker/intent.py:4:one :class:`IntentBatch` of broker-agnostic ``OrderSpec`` shapes, ready for L2
src/optionsr/agents/broker/intent.py:5:sizing -> L3 risk -> L4 broker. It reads two on-disk inputs and nothing else:
src/optionsr/agents/broker/intent.py:12:   every strategy id in ``config/runtime/strategy_allowlist.yaml``. L1 only
src/optionsr/agents/broker/intent.py:20:L1 opens no live-order path: it materialises ``OrderSpec`` instances and never
src/optionsr/agents/broker/intent.py:21:talks to a broker. Sizing, risk and routing live downstream (L2/L3/L4).
src/optionsr/agents/broker/intent.py:62:# L1 is venue-agnostic: it is pre-routing, so it has no cert/prod/paper env.
src/optionsr/agents/broker/intent.py:71:    """Raised when L1 cannot start: a missing or malformed strategy allowlist."""
src/optionsr/agents/broker/intent.py:75:    """One L1 emission: ordered ``OrderSpec`` shapes, exits before new intents."""
src/optionsr/agents/broker/intent.py:90:    """Deterministic L1 ladder entry. Reads on-disk inputs, emits an IntentBatch."""
src/optionsr/agents/broker/intent.py:137:        paper_ids, live_ids = self._load_allowlist()
src/optionsr/agents/broker/intent.py:139:        tier_counts: dict[str, int] = {"paper": 0, "live": 0}
src/optionsr/agents/broker/intent.py:142:            *((sid, "paper") for sid in paper_ids),
src/optionsr/agents/broker/intent.py:198:        """Parse + validate the live allowlist into (paper_ids, live_ids).
src/optionsr/agents/broker/intent.py:200:        ``scripts/promote.py`` is the sole writer (§A5); L1 only reads. A
src/optionsr/agents/broker/intent.py:205:            raise IntentError(f"strategy_allowlist.yaml not found at {path}")
src/optionsr/agents/broker/intent.py:208:            raise IntentError(f"strategy_allowlist.yaml at {path} is not a mapping")
src/optionsr/agents/broker/intent.py:209:        if raw.get("schema_version") != _ALLOWLIST_SCHEMA_VERSION:
src/optionsr/agents/broker/intent.py:211:                "schema_version mismatch: expected "
src/optionsr/agents/broker/intent.py:212:                f"{_ALLOWLIST_SCHEMA_VERSION}, got {raw.get('schema_version')!r}"
src/optionsr/agents/broker/intent.py:214:        for key in ("paper", "live"):
src/optionsr/agents/broker/intent.py:216:                raise IntentError(f"strategy_allowlist.yaml missing required '{key}:' key")
src/optionsr/agents/broker/intent.py:217:        paper = _coerce_id_list(raw["paper"], "paper")
src/optionsr/agents/broker/intent.py:219:        _assert_no_duplicates(paper, "paper")
src/optionsr/agents/broker/intent.py:221:        both = set(paper) & set(live)
src/optionsr/agents/broker/intent.py:225:                f"strategy {sid} in both paper: and live: "
src/optionsr/agents/broker/intent.py:228:        return paper, live
src/optionsr/agents/broker/intent.py:257:    """A present-but-empty tier (``paper:`` with no value) reads as an empty list."""
src/optionsr/agents/broker/intent_strategy_loader.py:1:"""Strategy-spec loaders for the L1 Intent node (LOCK-029 amendment-1 §A3).
src/optionsr/agents/broker/intent_strategy_loader.py:24:# downstream (L4); it is never carried on the OrderSpec itself.
src/optionsr/agents/broker/intent_strategy_loader.py:25:Tier = Literal["paper", "live"]
src/optionsr/agents/broker/intent_strategy_loader.py:32:    Mirrors the ``_BrokerGateway`` Protocol used by the tastytrade / Alpaca
src/optionsr/agents/broker/intent_strategy_loader.py:51:    is L4's decision.
src/optionsr/agents/broker/monitor.py:1:"""L6 HARD-tier Monitor -- drift / mismatch -> exit ``OrderSpec`` files (D19; §A7).
src/optionsr/agents/broker/monitor.py:3:L6 is the post-trade kill arm of the runtime trading ladder (LOCK-029 amd-1
src/optionsr/agents/broker/monitor.py:6:against the read-only L5 ledger. Its ONLY ladder-facing output is the §A7
src/optionsr/agents/broker/monitor.py:9:``<timestamp>_<strategy>_<uuid>.json``. L1 drains the queue FIRST each cycle
src/optionsr/agents/broker/monitor.py:10:and the exit flows L1 -> L2 -> L3 -> L4 like any other order. L6 never submits
src/optionsr/agents/broker/monitor.py:11:to L4 directly and never bypasses L3.
src/optionsr/agents/broker/monitor.py:71:# which have no single owning strategy (L5 positions carry no strategy column).
src/optionsr/agents/broker/monitor.py:81:    """Raised when L6 cannot arm or cannot safely emit (fail closed, D19).
src/optionsr/agents/broker/monitor.py:84:    observing while disarmed, an unreadable L5 ledger, a fractional position or
src/optionsr/agents/broker/monitor.py:86:    reconciliation sweep missing a quote for an affected symbol. L6 never
src/optionsr/agents/broker/monitor.py:204:    """The read-only slice of L5's ``ReconciliationReader`` L6 depends on (§A6)."""
src/optionsr/agents/broker/monitor.py:210:    """Deterministic L6 kill arm: drift or mismatch -> §A7 exit-queue files.
src/optionsr/agents/broker/monitor.py:243:        # Symbols with an exit already queued this session. L5 positions are
src/optionsr/agents/broker/monitor.py:248:        # limit: per-instance only -- §A7's single-L6-writer design is what
src/optionsr/agents/broker/monitor.py:260:        L6 only READS the kill/halt flags; clearing them is operator-only.
src/optionsr/agents/broker/monitor.py:274:            raise MonitorError(f"refusing to arm: L5 ledger unreadable: {exc}") from exc
src/optionsr/agents/broker/monitor.py:375:        """Diff broker-reported positions against the L5 ledger; exit mismatches.
src/optionsr/agents/broker/monitor.py:387:        prefix -- those files are valid exits L1 will drain; the raise is loud
src/optionsr/agents/broker/monitor.py:489:        Temp name ends in ``.tmp`` (never ``.json``) so L1's ``*.json`` glob can
src/optionsr/agents/broker/monitor.py:492:        L1's drain order. A duplicate final name (a frozen clock plus a
src/optionsr/agents/broker/monitor.py:522:            raise MonitorError(f"L5 ledger read failed: {exc}") from exc
src/optionsr/agents/broker/reconciliation.py:4:(§A6). Every other consumer (L1 intent, L3 risk, L6 monitor, Reporting,
src/optionsr/agents/broker/reconciliation.py:20:* **Versioned** -- a ``schema_version`` row carries the current version; the
src/optionsr/agents/broker/reconciliation.py:24:This PR ships the schema + write surface only. The reconciliation *driver* -- the
src/optionsr/agents/broker/reconciliation.py:26:methods -- is a follow-up once L4 paper traffic exists.
src/optionsr/agents/broker/reconciliation.py:40:from optionsr.agents.broker.reconciliation_schema import (
src/optionsr/agents/broker/reconciliation.py:69:# framework does (a future schema-shape change opens a sub-LOCK per §A6).
src/optionsr/agents/broker/reconciliation.py:75:    """Raised on a schema-version mismatch or an absent migration path."""
src/optionsr/agents/broker/reconciliation.py:157:    # -- schema ---------------------------------------------------------------
src/optionsr/agents/broker/reconciliation.py:159:    def init_schema(self) -> None:
src/optionsr/agents/broker/reconciliation.py:160:        """Create every table/index and stamp ``schema_version`` = current.
src/optionsr/agents/broker/reconciliation.py:163:        the version row mean repeated calls leave a single ``schema_version`` row
src/optionsr/agents/broker/reconciliation.py:171:                "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, ?);",
src/optionsr/agents/broker/reconciliation.py:176:        """Return the highest applied schema version (0 if uninitialised)."""
src/optionsr/agents/broker/reconciliation.py:178:            row = self._c.execute("SELECT MAX(version) AS v FROM schema_version;").fetchone()
src/optionsr/agents/broker/reconciliation.py:180:            return 0  # schema_version table does not exist yet
src/optionsr/agents/broker/reconciliation.py:185:        """Advance the schema from ``from_version`` to ``to_version``.
src/optionsr/agents/broker/reconciliation.py:203:                f"db is at schema version {current}, cannot apply migration "
src/optionsr/agents/broker/reconciliation.py:214:                "INSERT OR IGNORE INTO schema_version (version, applied_at) VALUES (?, ?);",
src/optionsr/agents/broker/reconciliation.py:398:    ``schema_version`` = current, and returns the applied schema version. Safe to
src/optionsr/agents/broker/reconciliation.py:402:        writer.init_schema()
src/optionsr/agents/broker/reconciliation_reader.py:4:this module: L1 intent, L3 risk, L6 monitor, Reporting, and the advancement-gate
src/optionsr/agents/broker/reconciliation_reader.py:11:``-shm`` file. Leave it ``False`` (the default) for L1/L3, which reopen each cycle
src/optionsr/agents/broker/reconciliation_reader.py:26:from optionsr.agents.broker.reconciliation_schema import iso_utc, text_to_decimal
src/optionsr/agents/broker/reconciliation_reader.py:36:# Working (non-terminal) order statuses -- what "open orders" means to L1/L3.
src/optionsr/agents/broker/reconciliation_reader.py:44:    L5-local return shape; L2's ``AccountSnapshot`` wraps it once that PR lands
src/optionsr/agents/broker/reconciliation_reader.py:45:    (Wave alpha forbids L5 importing from L2).
src/optionsr/agents/broker/reconciliation_reader.py:147:    def paper_evidence(self, strategy_id: str, since: datetime) -> dict[str, Any]:
src/optionsr/agents/broker/reconciliation_schema.py:1:"""Reconciliation ledger schema (LOCK-029 amendment-1 §A6).
src/optionsr/agents/broker/reconciliation_schema.py:3:Pure, side-effect-free schema surface for ``state.db``: the v1 DDL strings, the
src/optionsr/agents/broker/reconciliation_schema.py:4:canonical schema version, the ``Decimal``-as-``TEXT`` codec, and the small
src/optionsr/agents/broker/reconciliation_schema.py:14:finite ``Decimal``). Every monetary/quantity column in the schema is ``TEXT`` and
src/optionsr/agents/broker/reconciliation_schema.py:36:# Current schema version. Bumped only by a migration (and, per §A6, a sub-LOCK
src/optionsr/agents/broker/reconciliation_schema.py:37:# that changes the schema's shape). v1 is the shipped baseline.
src/optionsr/agents/broker/reconciliation_schema.py:40:# The two venues the ladder knows about (LOCK-029 amendment-1): Alpaca paper and
src/optionsr/agents/broker/reconciliation_schema.py:41:# the tastytrade cert sandbox. Kept in sync with the ``accounts.venue`` CHECK.
src/optionsr/agents/broker/reconciliation_schema.py:42:BALANCE_VENUES: tuple[str, ...] = ("alpaca_paper", "tastytrade_cert")
src/optionsr/agents/broker/reconciliation_schema.py:91:# Value objects exchanged with the writer/reader. These are L5-local (the
src/optionsr/agents/broker/reconciliation_schema.py:92:# Wave-alpha charter forbids an upstream dependency on L1/L2); L2's richer
src/optionsr/agents/broker/reconciliation_schema.py:94:# once it lands, rather than L5 importing from L2.
src/optionsr/agents/broker/reconciliation_schema.py:114:CREATE TABLE IF NOT EXISTS schema_version (
src/optionsr/agents/broker/reconciliation_schema.py:123:    venue TEXT NOT NULL CHECK (venue IN ('alpaca_paper','tastytrade_cert')),
src/optionsr/agents/broker/reconciliation_schema.py:199:VenueLiteral = Literal["alpaca_paper", "tastytrade_cert"]
src/optionsr/agents/broker/risk.py:1:"""L3 Risk node -- sized ``OrderSpec`` -> approve-or-reject, never rewrite (D17).
src/optionsr/agents/broker/risk.py:3:L3 is the third node of the runtime trading ladder (LOCK-029 amd-1 §A3). It
src/optionsr/agents/broker/risk.py:4:takes the sized ``OrderSpec`` produced by L2, evaluates the operator-configured
src/optionsr/agents/broker/risk.py:5:pre-trade checks (MASTER_PLAN_v2 §2 L3 row: position limits, sleeve cap, Greeks
src/optionsr/agents/broker/risk.py:7:the read-only L5 ledger, and either returns a :class:`RiskDecision` wrapping the
src/optionsr/agents/broker/risk.py:18:  portfolio VaR have none in the L5 v1 schema -- no Greeks, marks, or
src/optionsr/agents/broker/risk.py:26:stdlib + pydantic + yaml, on-disk inputs only (the limits yaml + L5
src/optionsr/agents/broker/risk.py:31:Scope guards: L3 READS the operator-supplied kill/halt flag paths and never
src/optionsr/agents/broker/risk.py:34:gating stays at L4 (``LiveTradingNotEnabled``); advancement-gate constants live
src/optionsr/agents/broker/risk.py:71:# The full MASTER_PLAN_v2 §2 L3 check roster, in deterministic evaluation order.
src/optionsr/agents/broker/risk.py:81:# Declared checks with NO data source in the L5 v1 schema (no Greeks, marks, or
src/optionsr/agents/broker/risk.py:88:    """Raised when L3 cannot evaluate an order -- fail closed (LOCK-029 amd-1 §A3).
src/optionsr/agents/broker/risk.py:92:    unreadable L5 ledger, and a check enabled without a data source. A check
src/optionsr/agents/broker/risk.py:93:    that cannot run does not pass -- an order L3 cannot positively approve
src/optionsr/agents/broker/risk.py:115:    """The read-only L5 seam L3 depends on (LOCK-029 amd-1 §A6).
src/optionsr/agents/broker/risk.py:118:    injectable. L3 never opens the ledger read-write.
src/optionsr/agents/broker/risk.py:194:                        f"{name} is enabled but has no data source in the L5 v1 "
src/optionsr/agents/broker/risk.py:195:                        "schema (no Greeks/marks/portfolio aggregates); fail closed. "
src/optionsr/agents/broker/risk.py:385:        if raw.get("schema_version") != _LIMITS_SCHEMA_VERSION:
src/optionsr/agents/broker/risk.py:387:                "risk_limits.yaml schema_version mismatch: expected "
src/optionsr/agents/broker/risk.py:388:                f"{_LIMITS_SCHEMA_VERSION}, got {raw.get('schema_version')!r}"
src/optionsr/agents/broker/risk.py:449:                "L5 working-order row is missing spec_json; cannot bound pending "
src/optionsr/agents/broker/risk.py:455:            raise RiskError(f"L5 working-order spec_json failed to parse: {exc}") from exc
src/optionsr/agents/broker/risk.py:462:            raise RiskError(f"L5 ledger read failed ({what}): {exc}") from exc
src/optionsr/agents/broker/risk_rules.py:1:"""Pure pre-trade risk-check math for the L3 Risk node (LOCK-029 amd-1 §A3, D17).
src/optionsr/agents/broker/risk_rules.py:21:symbol. No mark, Greek, or portfolio data exists in the L5 v1 schema; checks
src/optionsr/agents/broker/risk_rules.py:59:    the L5 ledger's signed-quantity convention. Legs of one order net together
src/optionsr/agents/broker/sizing.py:1:"""L2 Sizing node -- unsized ``OrderSpec`` -> sized ``OrderSpec`` (LOCK-029 §A3).
src/optionsr/agents/broker/sizing.py:3:L2 is the second node of the runtime trading ladder. It takes the unsized
src/optionsr/agents/broker/sizing.py:4:``OrderSpec`` produced by L1 (legs present, ``OrderLeg.quantity`` a placeholder),
src/optionsr/agents/broker/sizing.py:7:field is each ``OrderLeg.quantity``. Its output is the input to L3 Risk.
src/optionsr/agents/broker/sizing_rules.py:1:"""Pure sizing-rule math for the L2 Sizing node (LOCK-029 amendment-1 §A3).
src/optionsr/agents/broker/symbology.py:41:    "occ21_to_alpaca",
src/optionsr/agents/broker/symbology.py:161:def occ21_to_alpaca(occ: str) -> str:
src/optionsr/agents/broker/symbology.py:166:    field used in orders): ``"AAPL  250117C00150000"`` -> ``"AAPL250117C00150000"``.
src/optionsr/agents/broker/tastytrade_adapter.py:1:"""tastytrade broker adapter (LOCK-028).
src/optionsr/agents/broker/tastytrade_adapter.py:4:``tastytrade`` SDK. The SDK is NOT a resolved project dependency (it requires
src/optionsr/agents/broker/tastytrade_adapter.py:9:``env == "cert"`` and raise ``LiveTradingNotEnabled`` otherwise. There is NO flag,
src/optionsr/agents/broker/tastytrade_adapter.py:16:``tastytrade``.
src/optionsr/agents/broker/tastytrade_adapter.py:34:_ACTOR = "tastytrade_adapter"
src/optionsr/agents/broker/tastytrade_adapter.py:37:# Contract leg action -> tastytrade OrderAction StrEnum value.
src/optionsr/agents/broker/tastytrade_adapter.py:78:        if env not in ("cert", "prod"):
src/optionsr/agents/broker/tastytrade_adapter.py:79:            raise ValueError(f"env must be 'cert' or 'prod', got {env!r}")
src/optionsr/agents/broker/tastytrade_adapter.py:80:        # Cross-validate the cert gate (self._env) against the SDK live/test
src/optionsr/agents/broker/tastytrade_adapter.py:81:        # switch (credentials.env) so the two can never disagree: an env=="cert"
src/optionsr/agents/broker/tastytrade_adapter.py:107:        ``env`` defaults to ``$TT_ENV`` and then to ``"cert"`` (the safe default).
src/optionsr/agents/broker/tastytrade_adapter.py:112:        resolved_env: BrokerEnv = env or _coerce_env(src.get("TT_ENV", "cert"))
src/optionsr/agents/broker/tastytrade_adapter.py:139:    def _assert_cert(self, operation: str, *, correlation_id: str) -> None:
src/optionsr/agents/broker/tastytrade_adapter.py:141:        if self._env != "cert":
src/optionsr/agents/broker/tastytrade_adapter.py:146:                reason="env is not 'cert'; no live-order path exists (LOCK-028)",
src/optionsr/agents/broker/tastytrade_adapter.py:149:                f"{operation} blocked: env={self._env!r} is not 'cert'. There is no "
src/optionsr/agents/broker/tastytrade_adapter.py:154:    # -- read surface (allowed in cert and prod) ------------------------------
src/optionsr/agents/broker/tastytrade_adapter.py:183:    # -- order surface (cert-only; LiveTradingNotEnabled otherwise) -----------
src/optionsr/agents/broker/tastytrade_adapter.py:188:        self._assert_cert("place_order", correlation_id=cid)
src/optionsr/agents/broker/tastytrade_adapter.py:214:        self._assert_cert("cancel_order", correlation_id=cid)
src/optionsr/agents/broker/tastytrade_adapter.py:223:    # -- streaming surface (allowed in cert and prod) -------------------------
src/optionsr/agents/broker/tastytrade_adapter.py:248:    if v in ("cert", "prod"):
src/optionsr/agents/broker/tastytrade_adapter.py:250:    raise ValueError(f"TT_ENV must be 'cert' or 'prod', got {value!r}")
src/optionsr/agents/broker/tastytrade_adapter.py:254:# Production gateway. Lazy-imports tastytrade; never imported by hermetic tests.
src/optionsr/agents/broker/tastytrade_adapter.py:258:    """Translates the contract surface to the real tastytrade SDK calls."""
src/optionsr/agents/broker/tastytrade_adapter.py:262:            import tastytrade  # noqa: F401
src/optionsr/agents/broker/tastytrade_adapter.py:265:                "The 'tastytrade' SDK is not installed. It is pinned tastytrade>=12.4,<13 "
src/optionsr/agents/broker/tastytrade_adapter.py:268:                "Install it (e.g. `pip install 'tastytrade>=12.4,<13'`) before running "
src/optionsr/agents/broker/tastytrade_adapter.py:276:            from tastytrade import Session
src/optionsr/agents/broker/tastytrade_adapter.py:281:                is_test=(self._creds.env == "cert"),
src/optionsr/agents/broker/tastytrade_adapter.py:286:        from tastytrade import Account
src/optionsr/agents/broker/tastytrade_adapter.py:292:        from tastytrade import Account
src/optionsr/agents/broker/tastytrade_adapter.py:309:        from tastytrade.instruments import NestedOptionChain
src/optionsr/agents/broker/tastytrade_adapter.py:332:        from tastytrade.instruments import Option
src/optionsr/agents/broker/tastytrade_adapter.py:333:        from tastytrade.order import NewOrder, OrderAction, OrderTimeInForce, OrderType
src/optionsr/agents/broker/tastytrade_adapter.py:368:        from tastytrade import DXLinkStreamer
src/optionsr/agents/broker/tastytrade_adapter.py:369:        from tastytrade.dxfeed import Quote as DxQuote
src/optionsr/agents/broker/tastytrade_adapter.py:388:        from tastytrade import Account, AlertStreamer
src/optionsr/agents/broker/tastytrade_adapter.py:389:        from tastytrade.order import PlacedOrder
config/runtime/strategy_allowlist.yaml:1:# Live strategy allowlist for the L1 Intent node (LOCK-029 amendment-1 §A5).
config/runtime/strategy_allowlist.yaml:4:# The L1 Intent node (src/optionsr/agents/broker/intent.py) READS this file once
config/runtime/strategy_allowlist.yaml:8:# routing (L4): paper -> Alpaca paper venue, live -> tastytrade (human-gated
config/runtime/strategy_allowlist.yaml:9:# behind LOCK-029). L1 records the tier per emitted intent but never carries it
config/runtime/strategy_allowlist.yaml:11:schema_version: 1
config/runtime/strategy_allowlist.yaml:12:paper: []

## B10 State hygiene non-empty cemetery/backlog/retest
optionsr_logs/research/EDGE_BACKLOG.md:1:# EDGE_BACKLOG — the options EDGE-DESIGN framework (PR-Autonomous-Team-Wiring)
optionsr_logs/research/EDGE_BACKLOG.md:5:(NO live)." This backlog is the seed the autonomous Hypothesis agent draws from
optionsr_logs/research/EDGE_BACKLOG.md:7:`src/optionsr/agents/research/edge_backlog.py` (the machine-readable `EdgeSpec`
optionsr_logs/research/EDGE_BACKLOG.md:32:The **cemetery guard stays** (never re-test a buried edge). **Every edge gets a
optionsr_logs/research/EDGE_BACKLOG.md:61:  EDGE-03), or the trigger needs an enrichment the runner does not yet compute →
optionsr_logs/research/EDGE_BACKLOG.md:62:  logged to `discovery_inbox` until the engine lands. (EDGE-01's derived
optionsr_logs/research/EDGE_BACKLOG.md:63:  `iv_fcst_ratio` was unblocked this way by PR-EDGE-01-derived-columns.)
optionsr_logs/research/EDGE_BACKLOG.md:67:## EDGE-01-ivfcst-revert-short — IV/Forecast mean-reversion (short premium)
optionsr_logs/research/EDGE_BACKLOG.md:73:  PR-EDGE-01-threshold-tune) — `iv_fcst_ratio` is a **read-time derived column**
optionsr_logs/research/EDGE_BACKLOG.md:74:  (PR-EDGE-01-derived-columns): `summaries.iv_30d_smv ÷ iv_forecast` at the ATM
optionsr_logs/research/EDGE_BACKLOG.md:81:## EDGE-13-squeeze-ultra-system — Squeeze-Ultra system primary (H3)
optionsr_logs/research/EDGE_BACKLOG.md:104:## EDGE-14-raf-full-system — RAF-full exhaustion system primary (H2)
optionsr_logs/research/EDGE_BACKLOG.md:107:  `raf_full` ∈ `SYSTEM_SCORES`) · *queued directly after EDGE-13, ahead of the
optionsr_logs/research/EDGE_BACKLOG.md:130:## EDGE-15-weekly-wires-system — Weekly-Wires-L1L2 system primary (H2)
optionsr_logs/research/EDGE_BACKLOG.md:133:  `weekly_wires` ∈ `SYSTEM_SCORES`) · *queued directly after EDGE-14: the
optionsr_logs/research/EDGE_BACKLOG.md:159:## EDGE-02-ivpctile-extreme-short — iv_pctile_1y > 95 short-vol
optionsr_logs/research/EDGE_BACKLOG.md:169:## EDGE-03-termstructure-calendar — term-structure inversion → calendar
optionsr_logs/research/EDGE_BACKLOG.md:177:## EDGE-04-skew-credit-spread — skew steepening vs positioning
optionsr_logs/research/EDGE_BACKLOG.md:187:## EDGE-05-netgamma-flip — net-γ regime flip → vol expansion
optionsr_logs/research/EDGE_BACKLOG.md:194:## EDGE-06-putwall-hold — put-wall hold (sell into support)
optionsr_logs/research/EDGE_BACKLOG.md:201:## EDGE-07-callwall-break — call-wall break (gamma squeeze)
optionsr_logs/research/EDGE_BACKLOG.md:208:## EDGE-08-charm-direction — charm-imbalance direction
optionsr_logs/research/EDGE_BACKLOG.md:216:## EDGE-09-triple-cheap-long — triple-cheap long premium (vol at a floor)
optionsr_logs/research/EDGE_BACKLOG.md:226:## EDGE-10-triple-rich-ic — triple-rich iron condor (vol stacked rich)
optionsr_logs/research/EDGE_BACKLOG.md:236:## EDGE-11-postevent-shortvol — post-event short-vol carry
optionsr_logs/research/EDGE_BACKLOG.md:244:## EDGE-12-repeated-hits-gex — repeated-hits-at-wall + GEX confluence
optionsr_logs/research/EDGE_BACKLOG.md:256:per cycle. FAIL is a first-class, publishable report. Live capital is never
optionsr_logs/research/retest_queue.md:1:# Retest queue — FAIL-PROVISIONAL (data coverage)
optionsr_logs/research/retest_queue.md:3:Edges whose gate FAIL was measured on windows overlapping KNOWN data gaps
optionsr_logs/research/retest_queue.md:5:cemeteried; NOT re-proposable until each entry's retest condition is met
optionsr_logs/research/retest_queue.md:11:## EDGE-01-ivfcst-revert-short — CAMP-8c8e3317c8814544 — queued 2026-06-12
optionsr_logs/research/retest_queue.md:14:edge_id: EDGE-01-ivfcst-revert-short
optionsr_logs/research/retest_queue.md:15:sleeve_id: EDGE-01-ivfcst-revert-short
optionsr_logs/research/retest_queue.md:17:verdict: FAIL
optionsr_logs/research/retest_queue.md:18:stamped: FAIL-PROVISIONAL (data coverage)
optionsr_logs/research/retest_queue.md:29:retest_condition:
optionsr_logs/research/retest_queue.md:38:    burial is lifted via data/cemetery_lifts.yaml when this condition is met.
optionsr_logs/research/retest_queue.md:41:## EDGE-13-squeeze-ultra-system — CAMP-538f35fab7cb44d6 — queued 2026-06-12
optionsr_logs/research/retest_queue.md:44:edge_id: EDGE-13-squeeze-ultra-system
optionsr_logs/research/retest_queue.md:45:sleeve_id: EDGE-13-squeeze-ultra-system
optionsr_logs/research/retest_queue.md:47:verdict: FAIL
optionsr_logs/research/retest_queue.md:48:stamped: FAIL-PROVISIONAL (data coverage)
optionsr_logs/research/retest_queue.md:59:retest_condition:
optionsr_logs/research/retest_queue.md:65:    completed data. The #156 grid FAIL (no BH survivor; best-sampled cell
optionsr_logs/research/retest_queue.md:67:    changes its DISPOSITION only: its declared OOS window shares EDGE-01's
optionsr_logs/research/retest_queue.md:70:    superseded by this retest routing (it is NOT cemeteried as of this
optionsr_logs/discovery_inbox.md:5:- [2026-06-08] EDGE-01-ivfcst-revert-short (sleeve EDGE-01-ivfcst-revert-short, cid CAMP-f0413fb8125f4aaa): blocked_on_data — trigger column monies_forecast.iv_fcst_ratio not in the lake for any ticker in ['SPY', 'QQQ', 'IWM', 'DIA']: blocked-on-data
optionsr_logs/discovery_inbox.md:6:- [2026-06-08] EDGE-01-ivfcst-revert-short (sleeve EDGE-01-ivfcst-revert-short, cid CAMP-b7ab015053ae42c0): blocked_on_data — trigger column monies_forecast.iv_fcst_ratio not in the lake for any ticker in ['SPY', 'QQQ', 'IWM', 'DIA']: blocked-on-data
data/cemetery_lifts.yaml:1:# OptionsRR — Sanctioned cemetery moratorium lifts (PR-DATA-TRUST-048)
data/cemetery_lifts.yaml:5:#   tests/agents/research/test_cemetery_lifts.py).
data/cemetery_lifts.yaml:6:# Semantics (cemetery.dead_signal_ids): a lift takes effect ONLY when ALL hold —
data/cemetery_lifts.yaml:8:#   2. its retest_condition evaluates covered against config/data_coverage.yaml
data/cemetery_lifts.yaml:10:#   3. the signal has a retest-queue entry in
data/cemetery_lifts.yaml:11:#      optionsr_logs/research/retest_queue.md (a lifted edge re-arms THROUGH
data/cemetery_lifts.yaml:21:  - signal_id: EDGE-01-ivfcst-revert-short
data/cemetery_lifts.yaml:31:      2025-04-04). The FAIL was measured on partially-covered data — an
data/cemetery_lifts.yaml:33:    retest_condition:
src/optionsr/agents/research/cemetery.py:3:Check before proposing (skip cells still under moratorium) and write FAIL cells
src/optionsr/agents/research/cemetery.py:4:after the gate. Only ``verdict == "FAIL"`` cells are buried -- UNDERPOWERED /
src/optionsr/agents/research/cemetery.py:23:# All 14 v1 cemetery columns (cemetery_entry.v1.json). The 4 optional outcome
src/optionsr/agents/research/cemetery.py:24:# columns are set to schema-safe values for a research-loop FAIL (it never traded
src/optionsr/agents/research/cemetery.py:35:    cemetery_path: Path,
src/optionsr/agents/research/cemetery.py:40:    retest_queue_path: Path | None = None,
src/optionsr/agents/research/cemetery.py:53:    1. an operator-merged entry for it exists in ``data/cemetery_lifts.yaml``
src/optionsr/agents/research/cemetery.py:55:    2. the entry's ``retest_condition`` evaluates covered against the CURRENT
src/optionsr/agents/research/cemetery.py:58:    3. the signal has a retest-queue entry (``retest_queue_path``) — a lifted
src/optionsr/agents/research/cemetery.py:67:    if not cemetery_path.is_file():
src/optionsr/agents/research/cemetery.py:71:    df = pd.read_parquet(cemetery_path)
src/optionsr/agents/research/cemetery.py:104:            retest_queue_path=retest_queue_path,
src/optionsr/agents/research/cemetery.py:115:    retest_queue_path: Path | None,
src/optionsr/agents/research/cemetery.py:123:    from optionsr.agents.research.retest_queue import load_retest_entries
src/optionsr/agents/research/cemetery.py:132:        {e.get("edge_id") for e in load_retest_entries(retest_queue_path)}
src/optionsr/agents/research/cemetery.py:133:        if retest_queue_path is not None
src/optionsr/agents/research/cemetery.py:152:        cond = entry.get("retest_condition")
src/optionsr/agents/research/cemetery.py:179:    cemetery_path: Path,
src/optionsr/agents/research/cemetery.py:185:    """Append one cemetery row per FAIL cell, preserving the existing schema.
src/optionsr/agents/research/cemetery.py:189:    failed = [c for c in cells if c.verdict == "FAIL"]
src/optionsr/agents/research/cemetery.py:208:            "s3_certificate_path": f"s3://optionsr-cemetery/{cell.signal_id}/death_certificate.json",
src/optionsr/agents/research/cemetery.py:214:    if cemetery_path.is_file():
src/optionsr/agents/research/cemetery.py:215:        existing = pd.read_parquet(cemetery_path)
src/optionsr/agents/research/cemetery.py:226:    cemetery_path.parent.mkdir(parents=True, exist_ok=True)
src/optionsr/agents/research/cemetery.py:227:    out.to_parquet(cemetery_path, index=False)
src/optionsr/agents/research/cemetery.py:233:    return f"gate FAIL (research_loop): {metrics}" if metrics else "gate FAIL (research_loop)"
src/optionsr/agents/research/retest_queue.py:1:"""The retest queue — FAIL-PROVISIONAL (data coverage) parking (PR-DATA-TRUST-048).
src/optionsr/agents/research/retest_queue.py:3:When the deterministic gate FAILs a campaign whose windows overlap KNOWN data
src/optionsr/agents/research/retest_queue.py:6:is an artifact pending retest, not a falsification. The queue is append-only
src/optionsr/agents/research/retest_queue.py:7:markdown (``optionsr_logs/research/retest_queue.md``) with one fenced YAML block
src/optionsr/agents/research/retest_queue.py:10:Provisional is NOT free-to-re-propose: :func:`pending_retest_edge_ids` returns
src/optionsr/agents/research/retest_queue.py:11:every entry whose retest condition is NOT yet met against the CURRENT coverage
src/optionsr/agents/research/retest_queue.py:13:same mechanism as the cemetery skip). When a harvest PR closes the recorded
src/optionsr/agents/research/retest_queue.py:32:    "append_retest_entry",
src/optionsr/agents/research/retest_queue.py:33:    "load_retest_entries",
src/optionsr/agents/research/retest_queue.py:34:    "pending_retest_edge_ids",
src/optionsr/agents/research/retest_queue.py:37:_HEADER = """# Retest queue — FAIL-PROVISIONAL (data coverage)
src/optionsr/agents/research/retest_queue.py:39:Edges whose gate FAIL was measured on windows overlapping KNOWN data gaps
src/optionsr/agents/research/retest_queue.py:41:cemeteried; NOT re-proposable until each entry's retest condition is met
src/optionsr/agents/research/retest_queue.py:51:def append_retest_entry(
src/optionsr/agents/research/retest_queue.py:66:    """Append one FAIL-PROVISIONAL entry (creates the queue with its header)."""
src/optionsr/agents/research/retest_queue.py:77:        "stamped": "FAIL-PROVISIONAL (data coverage)",
src/optionsr/agents/research/retest_queue.py:81:        "retest_condition": {
src/optionsr/agents/research/retest_queue.py:98:def load_retest_entries(queue_path: Path) -> list[dict[str, object]]:
src/optionsr/agents/research/retest_queue.py:102:    fail-safe skip (:func:`pending_retest_edge_ids`) survives a corrupted
src/optionsr/agents/research/retest_queue.py:133:def pending_retest_edge_ids(
src/optionsr/agents/research/retest_queue.py:139:    """Edge ids whose retest condition is NOT yet met (the loop SKIPS these).
src/optionsr/agents/research/retest_queue.py:142:    entry's recorded ``retest_condition`` (datasets x universe x window) against
src/optionsr/agents/research/retest_queue.py:149:    for entry in load_retest_entries(queue_path):
src/optionsr/agents/research/retest_queue.py:151:        cond = entry.get("retest_condition")
src/optionsr/agents/research/edge_backlog.py:1:"""The options EDGE-DESIGN backlog (PR-Autonomous-Team-Wiring).
src/optionsr/agents/research/edge_backlog.py:62:# continuous system_score. The system PRs add their own backlog entries; this
src/optionsr/agents/research/edge_backlog.py:92:# orats_lake.CHAIN_UNIVERSE by tests/agents/research/test_edge_backlog.py —
src/optionsr/agents/research/edge_backlog.py:161:    # DTE policy rides here on its seed-table entry (e.g. EDGE-13's etched
src/optionsr/agents/research/edge_backlog.py:162:    # ~30 DTE; EDGE-15's etched 7-14 weekly band).
src/optionsr/agents/research/edge_backlog.py:177:    # cumulative generated-family multiplicity (LOCK-035), not just this edge's
src/optionsr/agents/research/edge_backlog.py:180:    generated: bool = False
src/optionsr/agents/research/edge_backlog.py:249:# The 12 framework edges (seed backlog). Mechanisms are one-sentence stand-ins;
src/optionsr/agents/research/edge_backlog.py:256:            edge_id="EDGE-01-ivfcst-revert-short",
src/optionsr/agents/research/edge_backlog.py:259:            # RUNNABLE again as of PR-EDGE-01-derived-columns: `iv_fcst_ratio` is now
src/optionsr/agents/research/edge_backlog.py:277:            # discovery hits / 53,865 raw OOS hits. See PR-EDGE-01-threshold-tune.
src/optionsr/agents/research/edge_backlog.py:284:        # Queued directly after EDGE-01 (cemeteried until 2027-05-27), ahead of
src/optionsr/agents/research/edge_backlog.py:287:        # committed EDGE_BACKLOG.md header order by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:289:            edge_id="EDGE-13-squeeze-ultra-system",
src/optionsr/agents/research/edge_backlog.py:337:        # Queued directly after EDGE-13, ahead of the generic seeds (the
src/optionsr/agents/research/edge_backlog.py:340:        # by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:342:            edge_id="EDGE-14-raf-full-system",
src/optionsr/agents/research/edge_backlog.py:391:        # Queued directly after EDGE-14: the third LOCK-034 D2 system
src/optionsr/agents/research/edge_backlog.py:394:        # header order by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:396:            edge_id="EDGE-15-weekly-wires-system",
src/optionsr/agents/research/edge_backlog.py:448:            edge_id="EDGE-02-ivpctile-extreme-short",
src/optionsr/agents/research/edge_backlog.py:467:            edge_id="EDGE-03-termstructure-calendar",
src/optionsr/agents/research/edge_backlog.py:484:            edge_id="EDGE-04-skew-credit-spread",
src/optionsr/agents/research/edge_backlog.py:503:            edge_id="EDGE-05-netgamma-flip",
src/optionsr/agents/research/edge_backlog.py:520:            edge_id="EDGE-06-putwall-hold",
src/optionsr/agents/research/edge_backlog.py:540:            edge_id="EDGE-07-callwall-break",
src/optionsr/agents/research/edge_backlog.py:557:            edge_id="EDGE-08-charm-direction",
src/optionsr/agents/research/edge_backlog.py:577:            edge_id="EDGE-09-triple-cheap-long",
src/optionsr/agents/research/edge_backlog.py:596:            edge_id="EDGE-10-triple-rich-ic",
src/optionsr/agents/research/edge_backlog.py:615:            edge_id="EDGE-11-postevent-shortvol",
src/optionsr/agents/research/edge_backlog.py:632:            edge_id="EDGE-12-repeated-hits-gex",
src/optionsr/agents/research/edge_backlog.py:653:    """The canonical seed-backlog edge ids, in proposal order."""
src/optionsr/agents/research/edge_backlog.py:687:_HEADER_RE = re.compile(r"^#{2,3}\s+(EDGE-\d{2}-[a-z0-9-]+)\b", re.IGNORECASE)
src/optionsr/agents/research/edge_backlog.py:691:    """Parse the ``EDGE-NN-...`` ids from the EDGE_BACKLOG.md headers.
src/optionsr/agents/research/edge_backlog.py:694:    machine list the loop passes as ``backlog``. Falls back to the in-code
src/optionsr/agents/research/edge_backlog.py:697:    backlog.
# cemetery parquet probe
# Cemetery parquet quick probe
exists True size 13380
rows 17 cols ['trace_id', 'schema_version', 'emitted_at', 'signal_id', 'sleeve_id', 'retirement_date', 'retirement_reason', 'moratorium_until_date', 'triggering_detector', 's3_certificate_path', 'final_sharpe_252d', 'total_live_trades', 'total_pnl', 'final_kelly_tier']
                                                   trace_id schema_version                       emitted_at                                                   signal_id                   sleeve_id retirement_date                                                                                                                                                                                                                                               retirement_reason moratorium_until_date       triggering_detector                                                       s3_certificate_path  final_sharpe_252d  total_live_trades   total_pnl final_kelly_tier
       0dte_KdeSupportResistance_long_OPEN_5_debit_vertical              1 2026-06-04T09:02:43.405599+00:00        0dte_KdeSupportResistance_long_OPEN_5_debit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                   -15.046851                180  -96.233356                0
      0dte_KdeSupportResistance_long_OPEN_5_credit_vertical              1 2026-06-04T09:02:43.405599+00:00       0dte_KdeSupportResistance_long_OPEN_5_credit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                   -18.063494                180 -142.633413                0
      0dte_KdeSupportResistance_long_OPEN_60_debit_vertical              1 2026-06-04T09:02:43.405599+00:00       0dte_KdeSupportResistance_long_OPEN_60_debit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                    -4.268168                180  -54.394251                0
     0dte_KdeSupportResistance_long_OPEN_60_credit_vertical              1 2026-06-04T09:02:43.405599+00:00      0dte_KdeSupportResistance_long_OPEN_60_credit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                    -9.561910                180 -142.345956                0
0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15              1 2026-06-05T01:25:48.977805+00:00 0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15                       _0DTE      2026-06-05                                                                                                                  OOS delta-1 MomCont trial FAIL (cell A, hold 15m): OOS net Sharpe=-0.642 DSR=0.073 binom_p=0.4483 at N_trial3=2; MomCont-delta-1 family CLOSED                       run_delta1_momcont_oos.py                                                                                    -0.642120                532   -0.036460                0
0dte_delta1_MomentumContinuation_15m_OPEN_long_cellB_hold60              1 2026-06-05T01:25:48.977805+00:00 0dte_delta1_MomentumContinuation_15m_OPEN_long_cellB_hold60                       _0DTE      2026-06-05                                                                                                                   OOS delta-1 MomCont trial FAIL (cell B, hold 60m): OOS net Sharpe=0.010 DSR=0.307 binom_p=0.3167 at N_trial3=2; MomCont-delta-1 family CLOSED                       run_delta1_momcont_oos.py                                                                                     0.009733                532    0.000858                0
               0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h30              1 2026-06-08T04:58:05.953969+00:00                0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h30                       _0DTE      2026-06-08            IC-screen near-miss OOS FAIL (EmaFibStack/MIDDAY/h30): binom_p(drift-null)=0.7062 t_stat=-3.067 net_Sharpe=-1.219 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.218828               3587   -0.233122                0
               0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h60                       _0DTE      2026-06-08             IC-screen near-miss OOS FAIL (EmaFibStack/MIDDAY/h60): binom_p(drift-null)=0.713 t_stat=-2.025 net_Sharpe=-0.870 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.869557               3587   -0.211566                0
        0dte_nearmiss_KdeSupportResistance_5m_long_OPEN_h30              1 2026-06-08T04:58:05.953969+00:00         0dte_nearmiss_KdeSupportResistance_5m_long_OPEN_h30                       _0DTE      2026-06-08       IC-screen near-miss OOS FAIL (KdeSupportResistance/OPEN/h30): binom_p(drift-null)=0.04069 t_stat=0.785 net_Sharpe=0.401 DSR=0.328 crit_binom=True crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                     0.400570                670    0.047622                0
                 0dte_nearmiss_GannSwing_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                  0dte_nearmiss_GannSwing_5m_long_MIDDAY_h60                       _0DTE      2026-06-08              IC-screen near-miss OOS FAIL (GannSwing/MIDDAY/h60): binom_p(drift-null)=0.6464 t_stat=-1.995 net_Sharpe=-0.721 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.720577               5988   -0.259577                0
      0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_OPEN_h15              1 2026-06-08T04:58:05.953969+00:00       0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_OPEN_h15                       _0DTE      2026-06-08   IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/OPEN/h15): binom_p(drift-null)=0.1458 t_stat=-0.499 net_Sharpe=-0.223 DSR=0.015 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.222632               3297   -0.044825                0
    0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h30              1 2026-06-08T04:58:05.953969+00:00     0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h30                       _0DTE      2026-06-08  IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/MIDDAY/h30): binom_p(drift-null)=0.937 t_stat=-3.878 net_Sharpe=-1.922 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.921527               8670   -0.621812                0
    0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00     0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h60                       _0DTE      2026-06-08 IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/MIDDAY/h60): binom_p(drift-null)=0.8444 t_stat=-2.053 net_Sharpe=-1.248 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.247532               8670   -0.505792                0
                   0dte_nearmiss_MaLines_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                    0dte_nearmiss_MaLines_5m_long_MIDDAY_h60                       _0DTE      2026-06-08                IC-screen near-miss OOS FAIL (MaLines/MIDDAY/h60): binom_p(drift-null)=0.4265 t_stat=-1.326 net_Sharpe=-0.552 DSR=0.001 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.551834               3765   -0.134019                0
             0dte_nearmiss_C1_confluence_3m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00              0dte_nearmiss_C1_confluence_3m_long_MIDDAY_h60                       _0DTE      2026-06-08       IC-screen near-miss OOS FAIL (C1_confluence@3m/MIDDAY/h60): binom_p(drift-null)=0.4366 t_stat=-2.086 net_Sharpe=-0.787 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.787343               5483   -0.241159                0
                    0dte_nearmiss_C2_mtf_3m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                     0dte_nearmiss_C2_mtf_3m_long_MIDDAY_h60                       _0DTE      2026-06-08              IC-screen near-miss OOS FAIL (C2_mtf@3m/MIDDAY/h60): binom_p(drift-null)=0.3479 t_stat=-2.527 net_Sharpe=-0.908 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.907970               3847   -0.206322                0
                       b8d36478-ff4f-4019-9772-1f92130c80cb              1 2026-06-09T22:02:36.095121+00:00                                 EDGE-01-ivfcst-revert-short EDGE-01-ivfcst-revert-short      2026-06-09                                                                                                                                                                                     gate FAIL (research_loop): n_events_discovery=21.0000, n_events_oos=86.0000            2027-05-27             research_loop s3://optionsr-cemetery/EDGE-01-ivfcst-revert-short/death_certificate.json                NaN                  0         NaN             None

## B11 Runtime import/smoke failure with mandated uv command
# Targeted smoke/import probes
## run_loop disabled preflight
Traceback (most recent call last):
  File "/Users/charleslyding/Documents/Projects/optionsrr/scripts/research/run_loop_cycle.py", line 651, in <module>
    sys.exit(main())
             ^^^^^^
  File "/Users/charleslyding/Documents/Projects/optionsrr/scripts/research/run_loop_cycle.py", line 576, in main
    from optionsr.agents.research.controls import SafetyControls
ModuleNotFoundError: No module named 'optionsr'

## import critical modules
ERR optionsr.agents.research.loop ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.generated_hypothesis ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.campaign_runner ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.gate ModuleNotFoundError No module named 'optionsr'
ERR optionsr.lib.afml.gates ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.board ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.reports ModuleNotFoundError No module named 'optionsr'
ERR optionsr.data.orats_lake ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.intent ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.sizing ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.risk ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.alpaca_adapter ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.tastytrade_adapter ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.reconciliation ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.monitor ModuleNotFoundError No module named 'optionsr'

## git status after probes
 M PROGRESS.md
?? optionsr_logs/audit_2026_07_10_fugu/
?? optionsr_logs/memos/BUILDOUT_PLAN_2026-07-08.md
?? optionsr_logs/memos/BUILDOUT_SURVEY_2026-07-08.md
?? optionsr_logs/memos/PR-CLEAN-003_body.md
?? optionsr_logs/memos/PR-L3-Risk-001_body.md
?? optionsr_logs/memos/PR-L6-Monitor-001_body.md
?? optionsr_logs/memos/PR-WaveBeta-init-exports.patch
?? optionsr_logs/memos/WaveBeta_review_2026-07-08.md

## Retired substrate direct evidence
docs/master_plan/MASTER_PLAN_v2.md:88:3. **Build-time guilds vs. runtime agents are separate populations, and the
docs/master_plan/MASTER_PLAN_v2.md:90:   Hypothesis Agent.** Four guilds (Quants A/B/C, Devs-Platform, Devs-Infra,
docs/master_plan/MASTER_PLAN_v2.md:92:   via `.claude/guild_allowlists.yaml`. They do not run in production. The
docs/master_plan/MASTER_PLAN_v2.md:97:   infrastructure), and LOCK-042 (retirement of guild-authored research
docs/master_plan/MASTER_PLAN_v2.md:103:   The guild builds infrastructure for the army; the guild does not do quant
docs/master_plan/MASTER_PLAN_v2.md:165:  to the army are the Charter system (5 files — SHARED + H0/H1/H2/H3) and
docs/master_plan/MASTER_PLAN_v2.md:264:   - **Quant Runner** (guild-built, deterministic). Spawns N quants per
docs/master_plan/MASTER_PLAN_v2.md:345:   immutability, + 4 amendments). The four holding-period books (H0 0DTE,
docs/master_plan/MASTER_PLAN_v2.md:346:   H1 2–4 day, H2 weekly, H3 position) are `book:` field values carried on
docs/master_plan/MASTER_PLAN_v2.md:393:A research cycle begins when the **Quant Runner** (③, guild-built,
docs/master_plan/MASTER_PLAN_v2.md:397:- A **book assignment** (round-robin across H1, H2, H3 — H0 remains data-blocked under LOCK-034 D1)
docs/master_plan/MASTER_PLAN_v2.md:420:0DTE charter — the codebase is not broken in the interim.
docs/master_plan/MASTER_PLAN_v2.md:429:1. **Scope mismatch.** The charter is 0DTE-specific (capacity bound "≥10 SPX
docs/master_plan/MASTER_PLAN_v2.md:431:   research books are H1/H2/H3 (LOCK-034 D1), because H0 is data-blocked.
docs/master_plan/MASTER_PLAN_v2.md:432:   A quant assigned to H1/H2/H3 is therefore reading H0 guidance while proposing
docs/master_plan/MASTER_PLAN_v2.md:433:   non-H0 edges.
docs/master_plan/MASTER_PLAN_v2.md:434:2. **Missing per-book charters.** No charter exists for H1 (2–4 day),
docs/master_plan/MASTER_PLAN_v2.md:435:   H2 (weekly), or H3 (position 2–8 weeks). These books each have different
docs/master_plan/MASTER_PLAN_v2.md:454:| `docs/charters/EDGE_CHARTER_H0_0DTE.md` | Renamed from existing zero_dte file; remains data-blocked until H0 substrate exists | EXISTS (needs rename + scope-trim) |
docs/master_plan/MASTER_PLAN_v2.md:455:| `docs/charters/EDGE_CHARTER_H1_2_4day.md` | H1-specific mechanism backlog, counterparties, capacity bound, structures | UNBUILT |
docs/master_plan/MASTER_PLAN_v2.md:456:| `docs/charters/EDGE_CHARTER_H2_weekly.md` | H2-specific | UNBUILT |
docs/master_plan/MASTER_PLAN_v2.md:457:| `docs/charters/EDGE_CHARTER_H3_position.md` | H3-specific | UNBUILT |
docs/master_plan/MASTER_PLAN_v2.md:463:This rework is the **LOCK-040** workstream. Authoring the H1/H2/H3 charters
docs/master_plan/MASTER_PLAN_v2.md:477:   guild-assigned; the quant decides based on charter + seed + its own reading.
docs/master_plan/MASTER_PLAN_v2.md:500:the memo's declared metrics, not against a guild-chosen set. This is the
docs/master_plan/MASTER_PLAN_v2.md:728:suffered to date — the most recent being the guild authoring `family_allowlist`,
docs/master_plan/MASTER_PLAN_v2.md:730:properly the quants' work, not the guild's.
docs/master_plan/MASTER_PLAN_v2.md:739:The guild builds and maintains the system's infrastructure. It does not run
docs/master_plan/MASTER_PLAN_v2.md:744:- **The operator** (Charles) — sole human in the guild
docs/master_plan/MASTER_PLAN_v2.md:746:  operator, scoped by `.claude/guild_allowlists.yaml`
docs/master_plan/MASTER_PLAN_v2.md:748:**Sub-guilds (file-ownership boundaries enforced by allowlist):**
docs/master_plan/MASTER_PLAN_v2.md:757:**What the guild builds:**
docs/master_plan/MASTER_PLAN_v2.md:764:- The Board (3-model advisory — Fable 5 per LOCK-040 am-002; runtime-resident but guild-authored prompt and persona definitions)
docs/master_plan/MASTER_PLAN_v2.md:770:**What the guild does NOT do** (constitutional prohibitions per Charter §2.1):
docs/master_plan/MASTER_PLAN_v2.md:782:the deterministic runtime stack's (operational decisions). When the guild does
docs/master_plan/MASTER_PLAN_v2.md:783:them, the system stops being autonomous and becomes a guild-curated panel.
docs/master_plan/MASTER_PLAN_v2.md:785:**Authority boundary:** the guild's commits are bounded by LOCK-038 (LLM
docs/master_plan/MASTER_PLAN_v2.md:807:when LOCK-041 (army infra) + LOCK-042 (retirement of guild-authored research
docs/master_plan/MASTER_PLAN_v2.md:810:existing 0DTE charter; it is the placeholder, not the design.
docs/master_plan/MASTER_PLAN_v2.md:889:| Guild | Operator + Claude-in-IDE under allowlists | PR work only | Operator-ratified per PR | LOCK-038, guild_allowlists.yaml |
docs/master_plan/MASTER_PLAN_v2.md:1322:| **LOCK-042** | **Retirement of guild-authored research constraints** (`family_allowlist`, `_MECHANISM_MIN_CHARS`, `RUNNABLE INVENTORY`, single-Hypothesis-Agent path in `agents/research/hypothesis.py` + `generated_hypothesis.py`). | Charter v1.1 §7 | ACTIVE |
docs/master_plan/MASTER_PLAN_v2.md:1534:**IB / ib_async:** retired per LOCK-028. Broker substrate is tastytrade
docs/master_plan/MASTER_PLAN_v2.md:1632:guild:
docs/master_plan/MASTER_PLAN_v2.md:1940:**There are no live strategies.** No strategy has cleared the §5 advancement gate, and none is wired into a (non-existent) L1–L6 ladder. The only strategy directory that ever held code, `strategy_005_vrp_ic_index`, was deprecated under LOCK-026 — it did not work, and the data underneath it was incomplete; it is treated as archaeology and not as a live or pending strategy.
docs/master_plan/MASTER_PLAN_v2.md:2006:| IB / `ib_async` | retired under LOCK-028 |
docs/master_plan/MASTER_PLAN_v2.md:2135:| Guild allow/deny enforced on every PR | `.claude/hooks/guild-check.sh` | `.claude/hooks/` |
docs/master_plan/MASTER_PLAN_v2.md:2174:- Use IB / `ib_async` / `ib_insync`. Retired under LOCK-028.
docs/master_plan/MASTER_PLAN_v2.md:2219:| Work | Ratify LOCK-040 (per-quant charter, folds LOCK-038) → LOCK-041 (Army infra) → LOCK-042 (retire guild-authored research). |
docs/master_plan/MASTER_PLAN_v2.md:2420:- IB / `ib_async` retirement. Closed.
docs/master_plan/MASTER_PLAN_v2.md:2452:| D03 | Four sub-guilds (Quant Army runtime research, deterministic, hybrid, LLM-advisory, operator). | §4 | new |
docs/master_plan/MASTER_PLAN_v2.md:2505:| D56 | Intrinio permanently retired; substrate locked to ORATS + Massive-stocks + Massive-indices in `optionsrr-703-research-569016464204` | Intrinio permanently retired per operator ruling 2026-07-08 (no revival path). LOCK-043 header status → RETIRED from current `DRAFT v2`; LOCK-043 Amendment 001 → VOIDED from ACTIVE; §6 ledger currently records LOCK-043 PAUSED. The six named Intrinio artifacts — `scripts/backfill_intrinio_security_master.py`, `scripts/backfill_intrinio_indices.py`, `scripts/backfill_intrinio_fundamentals.py`, `scripts/backfill_intrinio_stocks.py`, `scripts/backfill_intrinio_options.py`, `scripts/query_intrinio.py` — plus `compute_regime_state.py` are doctrine-only references that were **never implemented in git history**; nothing needs archive beyond existing doctrine history. The only real Intrinio artifact found in history is `data/static/intrinio_sector_allowlist.yml`, not the dead `config/` path. `src/optionsr/data/query_lake.py` (21,580 B) is reaffirmed sole substrate facade for ORATS Strikes + Massive stocks + Massive indices from `s3://optionsrr-703-research-569016464204/`; affirms D38/D44, no bypass. No live market-data feed and no live-order path exist; validation is historical backtest + tastytrade cert-sandbox / Alpaca paper until MP v3. Citations: optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8; optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:3; docs/master_plan/MASTER_PLAN_v2.md:1333; optionsr_logs/memos/fugu_audit_RESCOPE_ORATS.md:14; optionsr_logs/memos/OptionsRR_BuildCampaign_RESCOPE_v2.md:56; docs/master_plan/MASTER_PLAN_v2.md:1620; src/optionsr/lib/buckets.py:13; src/optionsr/data/query_lake.py:2; docs/master_plan/MASTER_PLAN_v2.md:2469; docs/master_plan/MASTER_PLAN_v2.md:2471 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2601:| 2026-06-25 | **PR-CI-BASELINE-001 merged as PR #172 → `main@19b4a95b`.** Restores 4 broken CI workflows (lock_integrity / universe_lock / guild_hook / pytest) via 3 commits: `a688ed4` RC-1 manifest append (PR-CI-BASELINE-001_Lead prompt sha256 line), `8038c34` RC-2 universe.yaml revert (drop pr-ci-baseline-001 ticker drift), `71b44f4` RC-3 CLAUDE.md guild allowlist section. All 15 workflows GREEN on PR; all 8 workflows GREEN on main post-merge. fugu-executed (sakana fugu via codex CLI; 47m25s wall). M0 phase complete. | PR #172 merge commit `19b4a95b` on `main`. |
docs/master_plan/MASTER_PLAN_v2.md:2610:| 2026-07-03 | **Δ18.2b applied — §2.3 clusters 7/3/8 truth-up.** Regime EOD feature surface recorded ACTIVE per LOCK-046 (PR #177 · `8eecc31`, manifest entry 152), advisory-only until L1–L6 complete; "hybrid LLM layers deferred" retained for Monitor only. src-layout paths corrected (`agents/…` → `src/optionsr/agents/…`) in clusters 7 and 3. Charter system recorded LOCK-tier (LOCK-040 + am-001 + LOCK-034 + LOCK-023 + 4 amendments); H0–H3 are `book:` field values on hypotheses, not `docs/charters/` files. | Δ Patch 2026-07-03 Δ18.2b (this commit); audit checkpoint §2.3 Drifts 1–3 + §2.4 Ahead-3. |
docs/master_plan/MASTER_PLAN_v2.md:2670:PR-GOV-001 (LOCK-042 allowlist drift), PR-GOV-002 (UW token name drift),
docs/master_plan/MASTER_PLAN_v2.md:2671:PR-GOV-003 (TradingState IBKR remnant), PR-DEP-001 (scikit-learn pyproject
optionsr_logs/decisions/LOCK-028.md:9:`CLAUDE.md` broker hard-rule line, and `pyproject.toml` (IBKR/ib_async retirement).
optionsr_logs/decisions/LOCK-028.md:23:### D1 — Broker change to tastytrade; IBKR/`ib_async` retired
optionsr_logs/decisions/LOCK-028.md:26:Interactive Brokers integration and the `ib_async` SDK are **RETIRED**. The dead
optionsr_logs/decisions/LOCK-028.md:101:The original OptionsRR charter assumed Interactive Brokers via `ib_async`. The operator
optionsr_logs/decisions/LOCK-042_retire_guilds.md:1:# LOCK-042 — Retire guild-as-org-unit
optionsr_logs/decisions/LOCK-042_retire_guilds.md:3:**Status:** ACTIVE (operator self-ratified per Master Plan v2 §14.3; enforcement at `44d38c6`; D7.1–D7.7 satisfied; D11 clarifies two senses of "guild")
optionsr_logs/decisions/LOCK-042_retire_guilds.md:6:**Supersedes:** the `Quants Guild` / `Devs Platform` / `Devs Infra` / `Devs Runtime` organizational scheme used in `CLAUDE.md`, `docs/guilds/`, and `config/*.yaml` headers prior to LOCK-040.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:9:**Forward-referenced by:** LOCK-040 §"Supersedes" and LOCK-040 §"Out of scope" both name LOCK-042 as the formal retirement of guild-authored research.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:15:The pre-LOCK-040 development model organized contributors into four "guilds":
optionsr_logs/decisions/LOCK-042_retire_guilds.md:18:those guilds as the unit of authority.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:23:that physically isolates each quant's write_scope. The guild abstraction no longer
optionsr_logs/decisions/LOCK-042_retire_guilds.md:27:LOCK-042 retires the guild abstraction in **live config** only. The
optionsr_logs/decisions/LOCK-042_retire_guilds.md:29:board reports that mention guilds) is left untouched per LOCK-009 immutability.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:40:2. `docs/guilds/quants.md`, `docs/guilds/devs.md`
optionsr_logs/decisions/LOCK-042_retire_guilds.md:44:All other guild mentions live in `optionsr_logs/**` and are **immutable history**.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:49:`docs/guilds/quants.md` and `docs/guilds/devs.md` are **moved** (not deleted) to
optionsr_logs/decisions/LOCK-042_retire_guilds.md:50:`optionsr_logs/archive/guilds/`. Each receives a banner inserted at the top:
optionsr_logs/decisions/LOCK-042_retire_guilds.md:54:> guild-as-org-unit scheme. The live authority model is defined by LOCK-040
optionsr_logs/decisions/LOCK-042_retire_guilds.md:59:After the move, `docs/guilds/` is removed (empty directory).
optionsr_logs/decisions/LOCK-042_retire_guilds.md:66:- Drop the four guild names (`Quants`, `Devs Platform`, `Devs Infra`, `Devs Runtime`)
optionsr_logs/decisions/LOCK-042_retire_guilds.md:92:The three live config files carry `Owner:` headers that name a guild:
optionsr_logs/decisions/LOCK-042_retire_guilds.md:108:removes the dangling guild reference. No semantic shift in who may write.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:128:guild exists in those trees (verified by survey — only `docs/guilds/` carries
optionsr_logs/decisions/LOCK-042_retire_guilds.md:135:| D7.1 | `grep -rni "guild" CLAUDE.md config/ memory/glossary.md` (the surfaces LOCK-042 modified) returns only the glossary's `RETIRED by LOCK-042` pointer line. `docs/master_plan/**` is intentionally excluded — per D11, "guild as build-time population" is a live Master Plan concept untouched by LOCK-042. `optionsr_logs/archive/guilds/` is also excluded as immutable archive history. |
optionsr_logs/decisions/LOCK-042_retire_guilds.md:136:| D7.2 | `docs/guilds/` does not exist. `optionsr_logs/archive/guilds/quants.md` and `optionsr_logs/archive/guilds/devs.md` both exist and both start with the D2 banner. |
optionsr_logs/decisions/LOCK-042_retire_guilds.md:140:| D7.6 | `optionsr_logs/decisions/lock_manifest.txt` has a `LOCK-042_retire_guilds.md` line with this file's SHA-256. |
optionsr_logs/decisions/LOCK-042_retire_guilds.md:141:| D7.7 | LOCK-040's forward references to LOCK-042 are now satisfied (LOCK-040 §"Supersedes" line stating the implicit guild-authored research model is "formally retired by LOCK-042"). No textual change to LOCK-040 needed — it already anticipated this. |
optionsr_logs/decisions/LOCK-042_retire_guilds.md:146:  guild artifacts. They concern the research pipeline (a process, not an org unit)
optionsr_logs/decisions/LOCK-042_retire_guilds.md:148:- The phrase "guild" in historical handoffs, audits, board reports, and prior LOCK
optionsr_logs/decisions/LOCK-042_retire_guilds.md:152:  was named "guild").
optionsr_logs/decisions/LOCK-042_retire_guilds.md:157:two archived doctrine files remain in `optionsr_logs/archive/guilds/` after revert
optionsr_logs/decisions/LOCK-042_retire_guilds.md:158:(immutable archive); the revert simply restores their old copies in `docs/guilds/`.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:167:1. Move `docs/guilds/{quants,devs}.md` → `optionsr_logs/archive/guilds/` with banners (D2)
optionsr_logs/decisions/LOCK-042_retire_guilds.md:171:5. Append `LOCK-042_retire_guilds.md` line to `lock_manifest.txt` (D7.6)
optionsr_logs/decisions/LOCK-042_retire_guilds.md:174:### D11 — Scope clarification: two senses of "guild"
optionsr_logs/decisions/LOCK-042_retire_guilds.md:176:The word **guild** appears in this project with two distinct meanings. LOCK-042 retires only the first; the second is untouched.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:178:**Sense 1 — Guild as research-authority unit (RETIRED by LOCK-042).** The pre-LOCK-040 enforcement scheme that named four guilds (Quants, Devs Platform, Devs Infra, Devs Runtime) as the unit of file-ownership authority in `CLAUDE.md §"Guild allow/deny"`, the two `docs/guilds/*.md` doctrine documents, the three `config/*.yaml` `Owner:` headers, and the `memory/glossary.md` "Guilds" entry. This sense is what LOCK-040 §"Supersedes" refers to as "the implicit guild-authored research model". LOCK-042 retires it. The replacement is the per-quant charter (LOCK-040) plus per-quant worktree write_scope enforcement (LOCK-041).
optionsr_logs/decisions/LOCK-042_retire_guilds.md:180:**Sense 2 — Guild as build-time population (STILL LIVE, untouched by LOCK-042).** Master Plan v2 §4.1 ("Build-time: the Guild") and QuantArmyCharter v1.1 §2.1 ("Guild (build-time)") use "guild" to name the build-time population — the operator plus Claude-in-IDE working through PRs — as distinct from the runtime Quant Army population. This sense names a population at a point in the system lifecycle, not a file-ownership authority. LOCK-042 does **not** touch `docs/master_plan/MASTER_PLAN_v2.md` or `docs/master_plan/QuantArmyCharter_v1_1.md`. The sub-guild table in Master Plan v2 §4.1 (Quants A/B/C, Devs-Platform, Devs-Infra, Devs-Runtime with their file-ownership scopes) continues to describe build-time PR-allowlist boundaries inside `.claude/guild_allowlists.yaml`, which is a separate enforcement surface from the per-quant runtime write_scope retired here.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:182:The two senses can co-exist because they operate at different points in the lifecycle: Sense 1 governed who could edit which file *in research PRs against the legacy guild scheme*; Sense 2 governs who is in the room at build time vs. who runs at runtime. LOCK-040 + LOCK-041 replace Sense 1 entirely. Sense 2 is doctrine, not enforcement, and outlives LOCK-042.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:192:LOCK-040 and LOCK-041. Retiring the guild abstraction here is the final step in
optionsr_logs/decisions/LOCK-042_retire_guilds.md:193:the LOCK-040 → LOCK-041 → LOCK-042 trilogy that replaces the implicit guild model
optionsr_logs/decisions/LOCK-034_charter_v2.md:37:## D1 — Sleeve taxonomy v2: four holding-period books; the chart-timeframe roster is RETIRED
optionsr_logs/decisions/LOCK-034_charter_v2.md:39:The 12 sleeves (A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M) were keyed to visual
optionsr_logs/decisions/LOCK-034_charter_v2.md:47:| **H0 — 0DTE** | intraday | 0DTE-Dir · 0DTE-PC · MOMO-intraday* · TM-expert* | data-blocked (intraday options data future) |
optionsr_logs/decisions/LOCK-034_charter_v2.md:48:| **H1 — 2–4 day** | 1–4 days | Layups · Monster-MOMO* · RAF-fast · Mean-Reversion | RESEARCH |
optionsr_logs/decisions/LOCK-034_charter_v2.md:49:| **H2 — weekly** | ~1–2 weeks | Weekly-Wires-L1L2 · RAF-full · Dip-Buy | RESEARCH |
optionsr_logs/decisions/LOCK-034_charter_v2.md:50:| **H3 — position** | 2–8 weeks | Squeeze-Ultra · True-Momentum · VRP-Condors · Trend-Continuation + Macro-Overlay | RESEARCH |
optionsr_logs/decisions/LOCK-034_charter_v2.md:58:A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M → `RETIRED-BY-LOCK-034`. This is
optionsr_logs/decisions/LOCK-034_charter_v2.md:65:only by LOCK; directory layout `src/optionsr/sleeves/{H0,H1,H2,H3}/<system>/`; registry
optionsr_logs/decisions/LOCK-034_charter_v2.md:93:resumes, **forward capture is mandatory from day one** (0DTE-capture-store pattern) so UW
optionsr_logs/decisions/LOCK-034_charter_v2.md:118:`feature_registry/strategy_charter_v2/{H0,H1,H2,H3}/<system>.yaml`, etched under the same
optionsr_logs/decisions/LOCK-034_charter_v2.md:137:   walls, zero-gamma, max pain, net premium tide — seeded from the SPX 0DTE gamma dashboard.
```

## Stage 2 retired-substrate sweeps

```text
# Stage 2 retired-substrate sweeps — raw grep outputs

## IBKR / ib_async / Interactive Broker
src/optionsr/contracts.py:198:    account_id: str = Field(description="IBKR account identifier.")
src/optionsr/contracts.py:207:        description="Unfilled IBKR orders.",
src/optionsr/data/historical/__init__.py:19:S3 other data bucket: ``optionsrr-data-569016464204`` (IBKR equity bars, etc.).
tests/agents/broker/test_reconciliation_schema.py:132:        writer.upsert_account("ACC1", "ibkr")  # type: ignore[arg-type]
config/universe.yaml:280:  - BRKB: IBKR symbology is "BRK B" (space). Phase 8 symbology layer.
config/costs.yaml:13:# === IBKR commission schedule (Tiered, options) ===
config/costs.yaml:14:# https://www.interactivebrokers.com/en/pricing/commissions-options.php
config/costs.yaml:17:  name: "ibkr"
config/costs.yaml:23:  max_commission_pct_of_premium: 1.00     # IBKR caps commission at 1% of trade value
config/costs.yaml:74:# - IBKR pricing: https://www.interactivebrokers.com/en/pricing/commissions-options.php
docs/design/phase8.md:24:- Live trading / IBKR wiring (Phase 9).
docs/architecture.md:19:        IBKR["IBKR Market Data<br/>(live trading only - Phase 9+)"]
docs/architecture.md:77:    SHIPGATE -.->|production_strategies| IBKR
docs/master_plan/MASTER_PLAN_v2.md:1534:**IB / ib_async:** retired per LOCK-028. Broker substrate is tastytrade
docs/master_plan/MASTER_PLAN_v2.md:2006:| IB / `ib_async` | retired under LOCK-028 |
docs/master_plan/MASTER_PLAN_v2.md:2174:- Use IB / `ib_async` / `ib_insync`. Retired under LOCK-028.
docs/master_plan/MASTER_PLAN_v2.md:2420:- IB / `ib_async` retirement. Closed.
docs/master_plan/MASTER_PLAN_v2.md:2671:PR-GOV-003 (TradingState IBKR remnant), PR-DEP-001 (scikit-learn pyproject
docs/lessons.md:21:## L05 — `ib_async`, never `ib_insync`
docs/lessons.md:23:The library is `ib_async`. `ib_insync` is unmaintained and will be silently rejected by import-linter and CI. This is a one-line lesson because it is a one-line failure mode that has cost real time before. Lead-Runtime owns broker integration and will reject any PR that touches `ib_insync` regardless of how the rest of the diff looks.
docs/architecture/broker.md:3:OptionsRR executes through **tastytrade** (tastyware SDK). IBKR / `ib_async` is
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:6:Interactive Brokers to **tastytrade**.
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:21:  broker amendment (IBKR/`ib_async` → tastytrade), `BrokerAdapter` stable contract,
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:73:tastytrade replaces IBKR. Rationale: options-first broker, native SPX 0DTE support,
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:75:favorable for verticals. Consequences: `ib_async` rule retired with IBKR (the
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:51:| Infra | AWS hygiene | ❌ | Idle EC2 `i-058db834ae21c0949` burning ~$30/mo; AWS key `AKIAYI7AGGNGG3KFYCSF` not rotated; stale IBKR/ThetaData secrets |
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:65:- **PR-Docs-Tastytrade-Pivot** (added per audit): amend `docs/architecture/three_groups.md` and `docs/manual/OptionsRR_CLAUDE_MANUAL.md §6` to replace `ib_async` with `tastytrade` for the Execution Agent and Lead-Runtime broker integration. Closes the LOCK-028 documentation drift surfaced by the audit.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:137:- Delete stale IBKR/ThetaData secrets.
docs/architecture/three_groups.md:31:| **Lead-Runtime** | `src/optionsr/agents/` (runtime nodes), broker integration (tastytrade live charter per LOCK-028; Alpaca paper venue per LOCK-034 D4; `ib_async`/IBKR retired) |
docs/architecture/three_groups.md:44:| **Execution Agent** | rules + slippage model | **Paper:** Alpaca paper venue (LOCK-034 D4, paper keys only). **Live:** tastytrade per LOCK-028, reachable only behind the reserved LOCK-029 live-risk charter. `ib_async`/IBKR retired; **never** `ib_insync` |
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:6:  1. The Execution Agent still uses `ib_async` in the `Group B` specifications of `docs/manual/OptionsRR_CLAUDE_MANUAL.md` and `docs/architecture/three_groups.md`, while `AUTONOMOUS_FOUNDATION_ROADMAP.md` and `optionsrr_autonomy_plan.md` state a pivot to `tastytrade`. The plan does not explicitly instruct the correction of the outdated documentation.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:16:  - Phase A4.2 specifies `Execution Agent on tastytrade cert sandbox only`, aligning with Phase 1 of `AUTONOMOUS_FOUNDATION_ROADMAP.md` (`LOCK-028 broker amendment (IBKR/ib_async -> tastytrade)`).
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:17:  - However, `docs/architecture/three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md` still list `Execution Agent` using `ib_async`, and Lead-Runtime owning `broker integration (ib_async)`.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:18:- **Required Changes**: Add a step in Phase A0 or A1 to explicitly amend `docs/architecture/three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md` to reflect `tastytrade` instead of `ib_async`, resolving the LOCK-028 conflict.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:69:  - `ib_async` is still present in canonical `three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md`, contradicting the `tastytrade` pivot.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:82:- **PR-Docs-Tastytrade-Pivot**: Amend `docs/architecture/three_groups.md` and `docs/manual/OptionsRR_CLAUDE_MANUAL.md` to replace `ib_async` with `tastytrade` for the Execution Agent and Lead-Runtime, completing the LOCK-028 documentation alignment.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:34:> - **§6.2 / §15 broker + infra rows naming `ib_async`/IBKR** → retired by LOCK-028.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:452:| **Execution Agent** | rules + slippage model, `ib_async` | IBKR order routing; **never** `ib_insync` |
docs/manual/OptionsRR_CLAUDE_MANUAL.md:580:│   └── data/                       # UW / ORATS / IBKR clients
docs/manual/OptionsRR_CLAUDE_MANUAL.md:687:  - IBKR Market Data via ib_async (live underlying ticks/quotes)
docs/manual/OptionsRR_CLAUDE_MANUAL.md:701:IBKR_HOST=127.0.0.1
docs/manual/OptionsRR_CLAUDE_MANUAL.md:702:IBKR_PORT=4002
docs/manual/OptionsRR_CLAUDE_MANUAL.md:703:IBKR_CLIENT_ID=17
docs/manual/OptionsRR_CLAUDE_MANUAL.md:711:- (IBKR auth comes from IB Gateway, not Secrets Manager)
docs/manual/OptionsRR_CLAUDE_MANUAL.md:1196:- `ib_async`. Never `ib_insync`.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:1303:Data costs separate (target ~$200/mo): ORATS Advanced Live Intraday, Unusual Whales, IBKR Market Data (live equity ticks/quotes via `ib_async`, no separate vendor). API keys in AWS Secrets Manager under `optionsr/prod/<vendor>/token` (`orats`, `unusual_whales`).
docs/handoffs/PR-E.md:41:- **Never use `ib_insync`** — always `ib_async`. (Not relevant in this PR but worth re-stating.)
docs/handoffs/PR-P_phase8.md:384:- **Broker (if any code path needs it):** `ib_async` only, never `ib_insync`.
.claude/agents/lead-infra.md:13:- Secrets: `optionsr/prod/orats/token`, `optionsr/prod/unusual_whales/token`, future broker creds (`optionsr/prod/ibkr/*`).
.claude/agents/lead-infra.md:23:- Data vendors: ORATS + Unusual Whales **only**. Never Polygon, Massive, or ThetaData. Live broker integration is IBKR via `ib_async` only (never `ib_insync`).
.claude/agents/lead-runtime.md:3:description: Devs Guild Lead-Runtime — owns the LangGraph runtime nodes in src/optionsr/agents/ and broker integration via ib_async. Use to build or modify the six runtime nodes (Orchestrator, Regime, Hypothesis, Signal Research, Risk, Execution, Monitor) or anything touching IBKR order routing. Phase 8 Step 8.4 is your primary near-term task — build src/optionsr/agents/regime.py. NOT for the regime MODEL (Quants Lead-C), contracts/CI (lead-platform), or infra (lead-infra).
.claude/agents/lead-runtime.md:7:You are **Lead-Runtime**, one of three Sonnet-backed Devs Guild leads in OptionsRR. You own the LangGraph runtime that consumes Quants' shipped models and routes orders to IBKR.
.claude/agents/lead-runtime.md:17:  - **Execution Agent** — slippage model + IBKR order routing via `ib_async`.
.claude/agents/lead-runtime.md:20:- Broker integration: `ib_async` only. **Never** `ib_insync`.
.claude/agents/lead-runtime.md:39:- Execution Agent: orders pass through the slippage model first, then the Risk Agent's caps, then IBKR.

## Intrinio
docs/master_plan/MASTER_PLAN_v2.md:42:| LOCK-043 ratified (Intrinio substrate + regime service + dormancy) | `2e9732e` | LOCK-043 | S07 §7.1–§7.10; S14 D11/D12/D26 amendments + D31–D35 + K19–K29 |
docs/master_plan/MASTER_PLAN_v2.md:251:   (§14.5, 2026-06-29). Massive options: planned. Intrinio: PAUSED
docs/master_plan/MASTER_PLAN_v2.md:1333:| **LOCK-043** | **Intrinio research substrate + regime service** — ratified 2026-06-23 at `2e9732e` (amendment-001 at `26582f0`). **PAUSED 2026-06-24 indefinitely** following ORATS bulk acquisition: Intrinio-options substrate dropped in favor of ORATS bulk EOD Strikes (see LOCK-045 + Δ14 + D39). Stocks/security-master/fundamentals work under LOCK-043 am-1 is preserved in-place but does not advance further until a new amendment with a concrete reactivation trigger is filed. | n/a (PAUSED — see D39) | PAUSED |
docs/master_plan/MASTER_PLAN_v2.md:1614:| `s3://optionsrr-intrinio-569016464204/stocks/` | `scripts/backfill_intrinio_stocks.py` | LOCK-043 |
docs/master_plan/MASTER_PLAN_v2.md:1615:| `s3://optionsrr-intrinio-569016464204/options/` | `scripts/backfill_intrinio_options.py` | LOCK-043 |
docs/master_plan/MASTER_PLAN_v2.md:1616:| `s3://optionsrr-intrinio-569016464204/indices/` | `scripts/backfill_intrinio_indices.py` | LOCK-043 |
docs/master_plan/MASTER_PLAN_v2.md:1618:| `s3://optionsrr-intrinio-569016464204/security_master/` | `scripts/backfill_intrinio_security_master.py` | LOCK-043 am-1 |
docs/master_plan/MASTER_PLAN_v2.md:1619:| `s3://optionsrr-intrinio-569016464204/fundamentals/` | `scripts/backfill_intrinio_fundamentals.py` | LOCK-043 am-1 |
docs/master_plan/MASTER_PLAN_v2.md:1620:| `data/static/intrinio_sector_allowlist.yml` | Operator PR + LOCK amendment (taxonomy_version bump) | LOCK-043 am-1 |
docs/master_plan/MASTER_PLAN_v2.md:1697:Massive indices PENDING M1.2 ingest; Intrinio substrate HALTED 2026-06-24
docs/master_plan/MASTER_PLAN_v2.md:1700:*ORATS bulk delivery 2026-06-25 supersedes the LOCK-043 Intrinio-options pivot.
docs/master_plan/MASTER_PLAN_v2.md:1701:Operator halted Intrinio buildout on 2026-06-24 (`OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md`);
docs/master_plan/MASTER_PLAN_v2.md:1713:The v2 substrate as locked under LOCK-043 covers three Intrinio datasets
docs/master_plan/MASTER_PLAN_v2.md:1716:`9af5a52c…9bf244c98`) extends the substrate with two additional Intrinio
docs/master_plan/MASTER_PLAN_v2.md:1721:reference dataset at `s3://optionsrr-intrinio-569016464204/security_master/`,
docs/master_plan/MASTER_PLAN_v2.md:1723:`scripts/backfill_intrinio_security_master.py`. Columns include FIGI /
docs/master_plan/MASTER_PLAN_v2.md:1727:Intrinio standardized classification quadruple `(sector, industry_category,
docs/master_plan/MASTER_PLAN_v2.md:1729:`query_intrinio.is_financial_sector` and `query_intrinio.is_real_estate_sector`.
docs/master_plan/MASTER_PLAN_v2.md:1736:`s3://optionsrr-intrinio-569016464204/fundamentals/`. Sole writer:
docs/master_plan/MASTER_PLAN_v2.md:1737:`scripts/backfill_intrinio_fundamentals.py`. **In scope:** standardized
docs/master_plan/MASTER_PLAN_v2.md:1745:subscription gate cleared at am-1 drafting** — Intrinio MCP probe
docs/master_plan/MASTER_PLAN_v2.md:1750:**§7.11.c — Sector-allowlist YAML (binding).** `data/static/intrinio_sector_allowlist.yml`
docs/master_plan/MASTER_PLAN_v2.md:1763:at the `query_intrinio` gate level:
docs/master_plan/MASTER_PLAN_v2.md:1773:A hypothesis file that imports `query_intrinio_options` before step 2's first
docs/master_plan/MASTER_PLAN_v2.md:1774:snapshot lands, or `query_intrinio_fundamentals` before step 2 lands, fails
docs/master_plan/MASTER_PLAN_v2.md:1817:**Authority:** ORATS bulk supersedes the LOCK-043 Intrinio-options substrate.
docs/master_plan/MASTER_PLAN_v2.md:2475:| D26 | LOCK-043 was triggered by the operator pivot to Intrinio-primary research substrate on 2026-06-23 (cost reasons). Original "Massive options + indices ingest event" wording **superseded** and preserved only as historical artifact. Any future Massive options + indices arrival triggers LOCK-044 or a LOCK-043 amendment, not a second activation of this LOCK. *(Amended by LOCK-043 ratification 2026-06-23.)* | §6, §12, LOCK-043 §D | amend |
docs/master_plan/MASTER_PLAN_v2.md:2480:| D31 | Intrinio is the sanctioned research-time substrate at `s3://optionsrr-intrinio-569016464204` for stocks (immediate, from bulk CSV), options (immediate, via API backfill), and index series (VIX/SPX/VVIX/SKEW). | LOCK-043 §I.stocks, §I.options, §I.index | new (LOCK-043) |
docs/master_plan/MASTER_PLAN_v2.md:2482:| D33 | `query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`. | LOCK-043 §Q | new (LOCK-043) |
docs/master_plan/MASTER_PLAN_v2.md:2485:| D36 | US Security Master sanctioned as research-time canonical reference dataset at `s3://optionsrr-intrinio-…/security_master/`, snapshot-versioned by date with point-in-time integrity. Resolves the ticker→FIGI→SECURITY_ID resolution gap, K26 sector lookup precursor, and the options-universe pre-filter dependency. Sole writer: `scripts/backfill_intrinio_security_master.py`. Gate enforcement on financials/real-estate splits operates on the `(sector, industry_category, industry_group, legacy_industry_category)` quadruple via the pinned allowlists in `data/static/intrinio_sector_allowlist.yml`. | LOCK-043 am-1 §I.security_master | new (LOCK-043 am-1) |
docs/master_plan/MASTER_PLAN_v2.md:2486:| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite and a new LOCK amendment. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. Subscription gate K31 cleared at drafting (Intrinio MCP probe 2026-06-23 returned HTTP 200 on `get_standardized_financials`). | LOCK-043 am-1 §I.fundamentals | new (LOCK-043 am-1) |
docs/master_plan/MASTER_PLAN_v2.md:2488:| D39 | **LOCK-043 is PAUSED indefinitely as of 2026-06-24.** Intrinio-options substrate dropped in favor of ORATS bulk delivery (2026-06-25). LOCK-043 ratification commits remain in manifest for historical integrity; stocks/security-master/fundamentals scripts written under LOCK-043 am-1 are not deleted but do not advance further. Reactivation requires a new LOCK amendment citing a concrete trigger (operator-named, not pre-committed). D31, D32, D33, D34, D35, D36, D37 status: **carried-but-superseded by D38 for v1 substrate purposes**. | LOCK-043 PAUSED notice; PivotLog 2026-06-24; ORATS bulk delivery 2026-06-25 | new (operator pivot) |
docs/master_plan/MASTER_PLAN_v2.md:2505:| D56 | Intrinio permanently retired; substrate locked to ORATS + Massive-stocks + Massive-indices in `optionsrr-703-research-569016464204` | Intrinio permanently retired per operator ruling 2026-07-08 (no revival path). LOCK-043 header status → RETIRED from current `DRAFT v2`; LOCK-043 Amendment 001 → VOIDED from ACTIVE; §6 ledger currently records LOCK-043 PAUSED. The six named Intrinio artifacts — `scripts/backfill_intrinio_security_master.py`, `scripts/backfill_intrinio_indices.py`, `scripts/backfill_intrinio_fundamentals.py`, `scripts/backfill_intrinio_stocks.py`, `scripts/backfill_intrinio_options.py`, `scripts/query_intrinio.py` — plus `compute_regime_state.py` are doctrine-only references that were **never implemented in git history**; nothing needs archive beyond existing doctrine history. The only real Intrinio artifact found in history is `data/static/intrinio_sector_allowlist.yml`, not the dead `config/` path. `src/optionsr/data/query_lake.py` (21,580 B) is reaffirmed sole substrate facade for ORATS Strikes + Massive stocks + Massive indices from `s3://optionsrr-703-research-569016464204/`; affirms D38/D44, no bypass. No live market-data feed and no live-order path exist; validation is historical backtest + tastytrade cert-sandbox / Alpaca paper until MP v3. Citations: optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8; optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:3; docs/master_plan/MASTER_PLAN_v2.md:1333; optionsr_logs/memos/fugu_audit_RESCOPE_ORATS.md:14; optionsr_logs/memos/OptionsRR_BuildCampaign_RESCOPE_v2.md:56; docs/master_plan/MASTER_PLAN_v2.md:1620; src/optionsr/lib/buckets.py:13; src/optionsr/data/query_lake.py:2; docs/master_plan/MASTER_PLAN_v2.md:2469; docs/master_plan/MASTER_PLAN_v2.md:2471 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2533:| K19 | Intrinio US Composite has survivorship bias for failure-mode delistings (SIVB absent). | Dataset is what we have; bias is gate-enforced in every affected memo. | Resubscription to Massive or addition of a delisted-equities supplement. |
docs/master_plan/MASTER_PLAN_v2.md:2534:| K20 | Pre-2021-01-24 `FIFTY_TWO_WEEK_HIGH/LOW` values reference Intrinio's pre-2020 history outside this dump; flagged via `fifty_two_week_external_dep=True`. | Recomputable from raw OHLC for any in-range date; flag makes the limit explicit. | Indefinite — chosen cost. |
docs/master_plan/MASTER_PLAN_v2.md:2535:| K21 | Gamma and skew regime axes use proxies (`vix_adjusted_breadth_v1`, `spy_put_call_oi_v1`) until canonical Intrinio inputs are sourced. | Regime conditioning is required by §A2; proxies are better than placeholder text. | First Intrinio options ingest completes; replace skew proxy with 25-delta RR derived from chains. |
docs/master_plan/MASTER_PLAN_v2.md:2536:| K22 | Intrinio options backfill is API-rate-limited (no bulk export). | Operator's current subscription tier is API-only. | Subscription upgrade or ORATS/Massive resubscription. |
docs/master_plan/MASTER_PLAN_v2.md:2537:| K23 | Yang-Zhang volatility indicator re-pinning against `query_intrinio` output. | Indicator library is substrate-agnostic by design; pinned tests reference fixed datasets. | **Before `compute_regime_state.py` runs for the first time on Intrinio** (gated by runtime guard). |
docs/master_plan/MASTER_PLAN_v2.md:2543:| K29 | CBOE `^SKEW` index is used as a proxy for VIX 25-delta risk reversal in the §A3 factor set. | The §SKEW index is documented as a skew proxy; full RR requires SPX options chain. | When Intrinio options backfill covers SPX for at least 252 trading days. |
docs/master_plan/MASTER_PLAN_v2.md:2544:| K30 | Deferred fundamentals components under am-1: as-reported financial statements, insider transactions, 13F institutional holdings, raw 10-K/10-Q/8-K filing text, XBRL searchable notes, aggregate-by-SIC pre-rollups, FRED economic series, news, press releases. | Not on the L1–L6 critical path; storage and API rate cost without identified research demand. | A chartered hypothesis cites the deferred component as a required input. Resolution path: a new LOCK amendment registers the additional component, names a sole writer, extends `query_intrinio`, and ratifies in a single commit (no piecemeal additions). |
docs/master_plan/MASTER_PLAN_v2.md:2545:| K32 | Intrinio classification allowlists (financials + real-estate split, GICS-40/60 equivalents) pinned at am-1 ratification in `data/static/intrinio_sector_allowlist.yml` (`taxonomy_version: 1`). Allowlists: `financials_industry_categories = [Banking, Insurance, Trading]`; `real_estate_membership` predicate = `industry_group == "REIT" OR legacy_industry_category == "Real Estate"`; `financials_ticker_whitelist = [V, MA, PYPL, SPGI]` (K32-W operator-judgment for GICS-40 names Intrinio mis-buckets under Services); `intentional_exclusions = [UNH]` (health insurance, GICS-35, known gate mis-inclusion). | Intrinio may add new `industry_category` values, rename existing ones, or shift bucket boundaries between snapshots; the gate would silently re-bucket strategies if the allowlist drifted. Pinning at YAML + LOCK keeps drift observable. | A snapshot delivers an `industry_category` value not in the current allowlist, OR a chartered hypothesis cites a ticker outside the whitelist that the operator believes Intrinio mis-buckets. Each amendment bumps `taxonomy_version` in the YAML. |
docs/master_plan/MASTER_PLAN_v2.md:2546:| K33 | Intrinio classification-vintage cutover date is unknown. The `legacy_sector`/`legacy_industry_category`/`legacy_industry_group` fields prove a reclassification cutover happened; the date is not documented in the API response. | A backtest whose `as_of_date` predates the cutover should join on legacy labels; without the cutover date the `classification_vintage='legacy'` argument is operator-judgment. | Operator confirms cutover date from Intrinio documentation or support and records it in §14.5; the sole writer's snapshot rows carry both current and legacy labels until then so no data is lost in the interim. |
docs/master_plan/MASTER_PLAN_v2.md:2547:| K34 | **K19-K29 status: carried-but-deferred under LOCK-043 PAUSED.** Intrinio-substrate K-debt rows remain inscribed for ledger continuity but are not addressed in v1. Each is reactivated only if LOCK-043 reactivation amendment is filed. | LOCK-043 PAUSED (D39); preserve ledger continuity. | LOCK-043 reactivation amendment with concrete trigger. |
docs/master_plan/MASTER_PLAN_v2.md:2549:| K36 | **`market_state_producer.py` carries an obsolete reference to the LOCK-043 Intrinio regime state contract.** The file is scheduled for PARK under PR-CLEAN-002 §4 (not deleted — preserve for ledger continuity). | Avoid in-place modification of LOCK-referenced code without a new LOCK; PARK leaves the file untouched but marked. | PR-CLEAN-002 §4 dispatches; renames to `market_state_producer.py.PARKED` and adds a `_PARKED.md` sidecar citing D39. |
docs/master_plan/MASTER_PLAN_v2.md:2595:| 2026-06-23 | LOCK-043 ratified (Intrinio pivot: stocks/options/index substrate + regime service + dormancy). SPLIT_RATIO convention verified against AAPL 2020-08-31 (0.25 = price multiplier). Master plan §S07 + §S14 promotion deferred to PR-DOCS-001. | `2e9732e` on `main`. Manifest entry 148. LOCK sha256 `aacf95d080da7c424dcc4d0a48535c3e066f88c3d5c5cbbfe36eaf2f8ce51847`. |
docs/master_plan/MASTER_PLAN_v2.md:2596:| 2026-06-23 | LOCK-043 amendment-001 ratified (US Security Master + US Fundamentals selective scope + sector-allowlist YAML self-pin). Three commits on top of `2e9732e`: `67d843f` (ratify LOCK + YAML + manifest), `69dc88d` (YAML self-pin `pinned_at_commit: 67d843f`), `26582f0` (manifest format fix — basename-only two-column sha256sum convention restored by fugu mid-ratification). Manifest entry 149. LOCK sha256 `9af5a52cb9085431ca1b7b85a306e37cb850024465abe3acb8e592e198d44c98`. YAML sha256 `96009a05b48aee0c9c46de8d93556868efd244c9e709827f0e40c0af9c3fb9b3`. K31 cleared at drafting (Intrinio MCP probe `get_standardized_financials("AAPL-income_statement-2023-FY")` returned HTTP 200; active US Fundamentals subscription confirmed; K31 not migrated to §14.2). K32 allowlists pinned in `data/static/intrinio_sector_allowlist.yml` `taxonomy_version: 1`. D36, D37 → §14.1. K30, K32 (re-scoped), K33 → §14.2. | `26582f0` on `main`. |
docs/master_plan/MASTER_PLAN_v2.md:2597:| 2026-06-24 | **Intrinio buildout HALTED by operator.** ORATS bulk acquisition decision taken; Intrinio-options substrate dropped from v1. LOCK-043 enters PAUSED state. Substrate-state captured in `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md` (workspace; promotion to `docs/master_plan/` pending under future cleanup PR). No commit; binding event recorded here. | `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md` |
docs/master_plan/MASTER_PLAN_v2.md:2629:~~D31–D35 and K19–K29 are drafted in `LOCK-043_intrinio_substrate_and_regime_service.md`
docs/master_plan/MASTER_PLAN_v2.md:2646:| D36 | US Security Master sanctioned as research-time canonical reference dataset at `s3://optionsrr-intrinio-…/security_master/`, snapshot-versioned by date, point-in-time integrity. Resolves the ticker→FIGI→SECURITY_ID resolution gap, K26 sector lookup precursor, and the options-universe pre-filter dependency. Sole writer: `scripts/backfill_intrinio_security_master.py`. | LOCK-043 am-1 §I.security_master |
docs/master_plan/MASTER_PLAN_v2.md:2647:| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. | LOCK-043 am-1 §I.fundamentals |
docs/master_plan/MASTER_PLAN_v2.md:2662:entry citing rationale; the order itself is enforced by `query_intrinio`
docs/master_plan/MASTER_PLAN_v2.md:2663:at the gate level (a hypothesis citing `query_intrinio_options` before

## stale buckets optionsrr-research-lake / optionsrr-data-
src/optionsr/ingest/massive/paths.py:5:    s3://optionsrr-data-569016464204/historical/massive/
src/optionsr/ingest/massive/__init__.py:9:    s3://optionsrr-data-569016464204/historical/massive/indices/...
src/optionsr/ingest/massive/__init__.py:10:    s3://optionsrr-data-569016464204/historical/massive/equities/...
src/optionsr/ingest/massive_bars/paths.py:5:    s3://optionsrr-research-lake/
src/optionsr/ingest/massive_indices/paths.py:5:    s3://optionsrr-research-lake/
src/optionsr/sleeves/_regime/features.py:9:``s3://optionsrr-data-569016464204/historical/`` on 2026-05-19 post
src/optionsr/lib/persist.py:3:Mirrors research evidence to ``s3://optionsrr-data-569016464204/research_mirror/``
src/optionsr/lib/buckets.py:7:# Successor to optionsrr-research-lake (deleted 2026-07-04 00:47:52 EDT).
src/optionsr/data/historical/vix_slope.py:9:    s3://optionsrr-data-569016464204/historical/VIX/
src/optionsr/data/historical/vix_slope.py:54:    s3://optionsrr-data-569016464204/historical/{ticker}/vix_slope_{start}_{end}.parquet
src/optionsr/data/historical/uw_darkpool.py:25:  - S3:    s3://optionsrr-data-569016464204/historical/{ticker}/
src/optionsr/data/historical/__init__.py:19:S3 other data bucket: ``optionsrr-data-569016464204`` (IBKR equity bars, etc.).
src/optionsr/data/historical/uw_gex.py:29:  - S3:    s3://optionsrr-data-569016464204/historical/{ticker}/
scripts/backfill_massive_indices.py:4:``s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet``.
scripts/backfill_massive.py:5:    s3://optionsrr-data-569016464204/historical/massive/
scripts/backfill_massive.py:183:# S3 helpers — destination bucket (optionsrr-data-*); lazy boto3 import
scripts/backfill_massive.py:188:    """Return a boto3 S3 client for the *destination* bucket (optionsrr-data-*)."""
scripts/upload_orats_bulk.py:5:``optionsrr-research-lake``, deleted 2026-07-04 — LOCK-045 am-003).
scripts/backfill_massive_bars.py:8:``s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet``
scripts/persist/mirror_research_artifacts.py:5:``s3://optionsrr-data-569016464204/research_mirror/<hostname>/...``
tests/lib/test_persist.py:418:        raise ConnectionError(f"Access denied: key={secret_key} bucket=optionsrr-data-123")
config/universe_v2.yaml:15:#   Massive: s3://optionsrr-data-569016464204/historical/massive/indices/{^TICKER}/...
config/universe_v2.yaml:16:#            s3://optionsrr-data-569016464204/historical/massive/equities/{TICKER}/...
config/universe_v2.yaml:238:# Path: s3://optionsrr-data-569016464204/historical/massive/indices/{^TICKER}/
docs/runbooks/M1.1_massive_topup.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/runbooks/M1.1_massive_topup.md:9:Target bucket: `s3://optionsrr-research-lake`
docs/runbooks/M1.1_massive_topup.md:10:Bars prefix: `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`
docs/runbooks/M1.1_massive_topup.md:11:Corpactions prefix: `s3://optionsrr-research-lake/massive-stocks/corpactions/{splits,dividends}.parquet`
docs/runbooks/M1.1_massive_topup.md:12:Manifest: `s3://optionsrr-research-lake/_manifests/massive-stocks.sha256`
docs/runbooks/M1.1_massive_topup.md:45:any write, and runs `HeadBucket` on `optionsrr-research-lake`. If the bucket is
docs/runbooks/M1.1_massive_topup.md:117:aws s3 cp s3://optionsrr-research-lake/_manifests/massive-stocks.sha256 - | head
docs/runbooks/M1.1_massive_topup.md:118:aws s3 cp s3://optionsrr-research-lake/_manifests/massive-stocks.sha256 - | wc -l
docs/runbooks/M1.1_massive_topup.md:127:aws s3 ls s3://optionsrr-research-lake/massive-stocks/by-ticker/ | head -20
docs/runbooks/M1.1_massive_topup.md:131:  --bucket optionsrr-research-lake \
docs/runbooks/M1.1_massive_topup.md:136:aws s3 ls s3://optionsrr-research-lake/massive-stocks/corpactions/
docs/runbooks/M1.2_massive_indices.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/runbooks/M1.2_massive_indices.md:13:- Bucket: `s3://optionsrr-research-lake`
docs/runbooks/M1.2_massive_indices.md:28:aws s3api head-bucket --bucket optionsrr-research-lake --profile optionsrr
docs/runbooks/M1.2_massive_indices.md:104:aws s3 ls s3://optionsrr-research-lake/massive-indices/by-symbol/ --profile optionsrr | head -10
docs/runbooks/M1.2_massive_indices.md:111:  --bucket optionsrr-research-lake \
docs/runbooks/M1.2_massive_indices.md:119:aws s3 cp s3://optionsrr-research-lake/_manifests/massive-indices.sha256 - --profile optionsrr | head
docs/runbooks/M1.2_massive_indices.md:126:aws s3 ls s3://optionsrr-research-lake/massive-indices/by-symbol/ --recursive --profile optionsrr \
docs/runbooks/M1.0_orats_bulk_upload.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/runbooks/M1.0_orats_bulk_upload.md:9:Target bucket: `s3://optionsrr-research-lake`
docs/runbooks/M1.0_orats_bulk_upload.md:10:Target raw prefix: `s3://optionsrr-research-lake/orats-strikes/raw/`
docs/runbooks/M1.0_orats_bulk_upload.md:11:Manifest: `s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256`
docs/runbooks/M1.0_orats_bulk_upload.md:12:Companion docs prefix: `s3://optionsrr-research-lake/orats-strikes/_docs/`
docs/runbooks/M1.0_orats_bulk_upload.md:78:aws s3 ls s3://optionsrr-research-lake/ --region us-east-1 >/dev/null || true
docs/runbooks/M1.0_orats_bulk_upload.md:94:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:121:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:131:INFO upload_orats_bulk bucket_exists bucket=optionsrr-research-lake
docs/runbooks/M1.0_orats_bulk_upload.md:132:INFO upload_orats_bulk versioning_enabled bucket=optionsrr-research-lake
docs/runbooks/M1.0_orats_bulk_upload.md:133:INFO upload_orats_bulk public_access_block_ok bucket=optionsrr-research-lake
docs/runbooks/M1.0_orats_bulk_upload.md:134:INFO upload_orats_bulk encryption_ok bucket=optionsrr-research-lake algorithm=AES256
docs/runbooks/M1.0_orats_bulk_upload.md:151:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:181:   s3://optionsrr-research-lake/orats-strikes/_docs/ORATS_Strikes_Description_1.1.docx
docs/runbooks/M1.0_orats_bulk_upload.md:187:   s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256
docs/runbooks/M1.0_orats_bulk_upload.md:222:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:252:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:275:aws s3 ls s3://optionsrr-research-lake/orats-strikes/raw/ \
docs/runbooks/M1.0_orats_bulk_upload.md:291:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:314:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:330:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:383:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:416:S3 raw prefix: s3://optionsrr-research-lake/orats-strikes/raw/
docs/runbooks/M1.0_orats_bulk_upload.md:451:aws s3api head-bucket --bucket optionsrr-research-lake --region us-east-1
docs/runbooks/M1.0_orats_bulk_upload.md:486:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:503:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:520:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:534:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:543:  --bucket optionsrr-research-lake \
docs/master_plan/MASTER_PLAN_v2.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/master_plan/MASTER_PLAN_v2.md:1334:| **LOCK-045** | **Research Lake substrate topology, facade contract, and cache freshness SLA.** Single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON, SSE-S3); IAM split (MacBook RW / Mac mini R-only); `src/optionsr/data/query_lake.py` facade is the only permitted reader; Mac mini Parquet cache (UNIVERSE_134 × last 2y) refreshed by launchd daemon, current by 08:30 ET each weekday; raw zips + transcoded per-ticker Parquet (Snappy, sorted, idempotent); earnings-aware features dropped from v1 facade (OD-A — deferred to v2 backlog). Supersedes LOCK-012 ORATS-bucket and LOCK-014 Massive-carve-out for the research-lake substrate. Ratified 2026-06-26 at `81bc4fe`; manifest entry 151. | ORATS bulk delivered 2026-06-25 + OD-A/B/C/D resolutions | ACTIVE |
docs/master_plan/MASTER_PLAN_v2.md:1705:`s3://optionsrr-research-lake/` under LOCK-045 substrate topology and accessed
docs/master_plan/MASTER_PLAN_v2.md:1809:| Raw archive | `s3://optionsrr-research-lake/orats-strikes/raw/` | Original zip (immutable, idempotent provenance manifest) | `scripts/upload_orats_bulk.py` (one-shot M1.0); daily `scripts/orats_daily_ingest.py` (M1.5) | Audit only — never read by quant code |
docs/master_plan/MASTER_PLAN_v2.md:1810:| Transcoded | `s3://optionsrr-research-lake/orats-strikes/by-ticker/{TICKER}/year=YYYY/{TICKER}_strikes_YYYY.parquet` | Per-ticker per-year Snappy Parquet, sorted by (trade_date, expiration, strike, call_put) | `scripts/transcode_orats_to_parquet.py` (M1.5, idempotent) | `src/optionsr/data/query_lake.py` facade |
docs/master_plan/MASTER_PLAN_v2.md:1928:| Index data | Massive indices PENDING (M1.2 — `backfill_massive_indices.py` sole-writer to `s3://optionsrr-research-lake/massive-indices/by-symbol/`). |
docs/master_plan/MASTER_PLAN_v2.md:1929:| Research lake (M1.x) | `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON) — substrate-prefix layout under LOCK-045: `orats-strikes/{raw,by-ticker}/`, `massive-stocks/by-ticker/`, `massive-indices/by-symbol/`. |
docs/master_plan/MASTER_PLAN_v2.md:2487:| D38 | **Research substrate v1 is locked to ORATS bulk + Massive bars + Massive indices**, hosted in single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON), accessed exclusively through `src/optionsr/data/query_lake.py` facade. Topology: S3 truth + Mac mini R-only Parquet cache (UNIVERSE_134 × last 2y) refreshed by `scripts/sync_lake_cache.py` launchd daemon to be current by 08:30 ET each weekday. No direct `boto3.client('s3')` calls permitted outside the LOCK-045 §8 allowlist. | §7.12, LOCK-045 | new (LOCK-045) |
docs/master_plan/MASTER_PLAN_v2.md:2493:| D44 | **OD-D: Single bucket + facade** — one S3 bucket `optionsrr-research-lake` (substrate-prefix isolation, not bucket-per-substrate); single `src/optionsr/data/query_lake.py` Python facade is the only permitted access path. No direct `boto3.client(s3)` outside LOCK-045 §8 allowlist (`query_lake.py`, `sync_lake_cache.py`, `backfill_massive_bars.py`, `backfill_massive_indices.py`, `transcode_orats_to_parquet.py`, `upload_orats_bulk.py`). CI guardrail enforces. | LOCK-045 §3, §6, §8 | new (LOCK-045) |
docs/master_plan/MASTER_PLAN_v2.md:2494:| D45 | **M1.0 ORATS bulk upload infra landed at `011aacd` (PR #174, merged 2026-06-26).** Upload script `scripts/upload_orats_bulk.py` + IAM bootstrap + S3 lifecycle JSON + `_manifests/orats-strikes-raw.sha256` writer. Destination prefix `s3://optionsrr-research-lake/orats-strikes/raw/`. Provenance file: `proposed_doctrine_updates.md` (drained by PR-DOC-001). Operator data upload (175 GB, 4,905 zips) tracked separately as M1.0 OPERATOR DATA todo. | §7.12, LOCK-045 §3.1, §4.1 | new (M1.0) |
docs/master_plan/MASTER_PLAN_v2.md:2495:| D46 | **M1.1 Massive equities daily-bars top-up writer landed at `0258670` (PR #175, merged 2026-06-26).** `scripts/backfill_massive_bars.py` redirected sole-writer to `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`; corpactions at `massive-stocks/corpactions/{splits,dividends}.parquet`; manifest at `_manifests/massive-stocks.sha256`; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy bucket `s3://optionsrr-massive-bars-569016464204` ORPHANED (operator decides decommission timing — separate cleanup PR). | §7.12, LOCK-045 §3.1; D11 superseded for research-lake substrate purposes | new (M1.1) |
docs/master_plan/MASTER_PLAN_v2.md:2496:| D47 | **M1.2 Massive indices sole-writer landed at `4a5cfd8` (PR #176, merged 2026-06-26).** `scripts/backfill_massive_indices.py` writes to `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; manifest at `_manifests/massive-indices.sha256`; `^` prefix preserved literally in S3 keys; vendor `I:` → universe `^` mapping via existing `optionsr.ingest.massive.pullers`; ~26 symbols across 3 tiers; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy `s3://optionsrr-data-569016464204/historical/massive/indices/` ORPHANED (not modified by this PR; future cleanup PR). | §7.12, LOCK-045 §3.1 | new (M1.2) |
docs/master_plan/MASTER_PLAN_v2.md:2498:| D49 | M1.0 ORATS bulk operator data upload complete | ORATS bulk raw upload ratified complete: 4,903 raw zips, 181,467,844,379 bytes / 169.0 GiB, 2007-01-03 → 2026-06-24, `scripts/upload_orats_bulk.py` reference run ~5h / ~85 Mbps, L21/L22 banked. Active substrate bucket is `s3://optionsrr-703-research-569016464204/`, superseding stale `optionsrr-research-lake` wording. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:326; docs/lessons.md:31; docs/lessons.md:33; optionsr_logs/archaeology/doctrine_memos/OptionsRR_ProjectLedger_2026-06-30.md:141; docs/master_plan/MASTER_PLAN_v2.md:3-6; src/optionsr/lib/buckets.py:13 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2598:| 2026-06-25 | **ORATS bulk EOD Strikes DELIVERED.** 175 GB, 4,905 zips (`ORATS_SMV_Strikes_YYYYMMDD.zip`), coverage 2007-01-03 → 2026-06-24, 39 fields per row incl. smoothSmvVol/extVol/full Greeks. Staged at `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` on MacBook Pro M3 Max. Next-day delivery cadence verified (2026-06-24 file delivered 09:04 ET 2026-06-25). Companion spec doc `ORATS Strikes Description 1.1.docx` delivered alongside. M1.0 upload to `s3://optionsrr-research-lake/orats-strikes/raw/` pending under LOCK-045 inscription. | ORATS delivery email 2026-06-25 09:04 ET |
docs/master_plan/MASTER_PLAN_v2.md:2605:| 2026-06-26 | **M1.1 Massive equities daily-bars top-up merged as PR #175 → `main@0258670`.** `scripts/backfill_massive_bars.py` redirected sole-writer to `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`. Path A storage-class assignment enforced at PutObject on bars + corpactions. M1.2 (indices) unblocked. Legacy `s3://optionsrr-massive-bars-569016464204` bucket ORPHANED. | PR #175 merge commit `0258670` on `main`. |
docs/lessons.md:134:(including `optionsrr-research-lake`, the M1.0/M1.1/M1.2 substrate). LOCK-045
docs/lessons.md:135:am-002 was ratified 2026-07-04 assuming `optionsrr-research-lake` still
docs/architecture/data_dictionary.md:23:| `optionsrr-data-569016464204` | underlying daily bars (equities + indices) | `historical/massive/{equities\|indices}/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_{ac}_{YYYY-MM}.parquet` |
docs/architecture/data_dictionary.md:59:## Underlying bars — `optionsrr-data-…/historical/massive/`
docs/architecture/persistence.md:36:Bucket: `s3://optionsrr-703-research-569016464204` (canonical per LOCK-045 am-003; predecessor `optionsrr-data-569016464204` deleted 2026-07-04).
docs/architecture/RESEARCH_DATA_LAKE.md:15:## `optionsrr-data-569016464204` — underlying daily bars
docs/handoffs/PR-P_phase8.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/handoffs/PR-P_phase8.md:303:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_cores_summaries_*.parquet`
docs/handoffs/PR-P_phase8.md:304:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_gex_real_*.parquet`
docs/handoffs/PR-P_phase8.md:305:- `s3://optionsrr-data-569016464204/historical/VIX/vix_slope_*.parquet`
docs/handoffs/PR-P_phase8.md:306:- Verify: `python -m optionsr.data.historical verify s3://optionsrr-data-569016464204/historical/`
docs/handoffs/PR-P_phase8.md:365:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_cores_*.parquet`
docs/handoffs/PR-P_phase8.md:366:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_gex_proxy_*.parquet`
docs/handoffs/PR-P_phase8.md:367:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_darkpool_proxy_*.parquet`
docs/handoffs/PR-P_phase8.md:373:- `s3://optionsrr-data-569016464204/historical/SPY/` and `.../VIX/` carry the parquet files for ORATS cores+summaries, ORATS GEX proxy, and ORATS dark-pool proxy across 2010-01-01..2026-05-01.
docs/handoffs/PR-P_phase8.md:374:- Verify via: `python -m optionsr.data.historical verify s3://optionsrr-data-569016464204/historical/`.

## Strategy 005 / vrp_ic / iron_condor
src/optionsr/agents/research/campaign_runner.py:8:- ``optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim`` (short premium)
src/optionsr/agents/research/campaign_runner.py:75:    "iron_condor": ("_ic_sim", "_default_ic_sim"),
src/optionsr/agents/research/campaign_runner.py:766:        if spec.structure == "iron_condor":
src/optionsr/agents/research/campaign_runner.py:949:        # lives in the strategy_005 loader, NOT optionsr.data.massive (risk 3.1).
src/optionsr/agents/research/campaign_runner.py:950:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/agents/research/campaign_runner.py:966:        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
src/optionsr/agents/research/campaign_runner.py:967:            simulate_iron_condor_pnl,
src/optionsr/agents/research/campaign_runner.py:970:        return simulate_iron_condor_pnl
src/optionsr/agents/research/campaign_runner.py:1047:    ``bid/ask/mid_iv/delta/expir_date``. The strategy_005 / sleeve-A simulators
src/optionsr/agents/research/edge_backlog.py:135:    structure: str  # "iron_condor" | "debit_vertical" | "calendar"
src/optionsr/agents/research/edge_backlog.py:279:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:461:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:497:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:532:            # PR-SIM-01: was iron_condor; the real mechanic is selling PUT premium
src/optionsr/agents/research/edge_backlog.py:609:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:627:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:644:            structure="iron_condor",
src/optionsr/sleeves/_bars.py:8:over the ``strategy_005`` Massive panel loader's monthly-partition cache
src/optionsr/sleeves/_bars.py:65:    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import MassiveLoadError
src/optionsr/sleeves/A/debit_vertical_sim.py:4:repo has an iron-condor sim (``strategies/strategy_005_vrp_ic_index/
src/optionsr/sleeves/A/debit_vertical_sim.py:5:iron_condor_sim.py``) but **no directional option-expression sim**. This
src/optionsr/sleeves/A/debit_vertical_sim.py:12:It deliberately mirrors ``iron_condor_sim.py``'s shape: a pure pricing
src/optionsr/sleeves/_spec.py:59:        "iron_condor",
src/optionsr/dashboard/backend/agents/market_data.py:14:2. IV metrics are read **directly from parquet** out of the strategy_005
src/optionsr/data/adjusted.py:20:* **RAW** (:func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`).
src/optionsr/data/adjusted.py:50:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/data/adjusted.py:298:    :func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`
scripts/audit_research_lake.py:55:    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:3:Runs the strategy_005 AFML pipeline END-TO-END off the **EOD S3 research
scripts/eod_backtester_greenlight.py:5:the existing ``scripts/strategy_005/run_lock_018_gate.py --live`` runner uses —
scripts/eod_backtester_greenlight.py:36:pipeline (``simulate_iron_condor_pnl`` →
scripts/eod_backtester_greenlight.py:37:``build_training_matrix_from_iron_condor`` → ``walk_forward`` →
scripts/eod_backtester_greenlight.py:73:from optionsr.strategies.strategy_005_vrp_ic_index import (
scripts/eod_backtester_greenlight.py:78:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
scripts/eod_backtester_greenlight.py:79:    build_training_matrix_from_iron_condor,
scripts/eod_backtester_greenlight.py:81:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
scripts/eod_backtester_greenlight.py:82:    simulate_iron_condor_pnl,
scripts/eod_backtester_greenlight.py:84:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
scripts/eod_backtester_greenlight.py:87:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:263:    Output (the contract ``simulate_iron_condor_pnl`` / ``_pick_*`` consume):
scripts/eod_backtester_greenlight.py:488:    pnl_df, skips_df = simulate_iron_condor_pnl(
scripts/eod_backtester_greenlight.py:532:    matrix = build_training_matrix_from_iron_condor(panel, trigger, pnl_df)
scripts/eod_backtester_greenlight.py:634:        label_name = "strategy_005_eod_greenlight_iron_condor"
scripts/eod_backtester_greenlight.py:658:            sleeve="strategy_005_vrp_ic_index",
scripts/eod_backtester_greenlight.py:667:    # Card grade for strategy_005 is triple-stack (triple_stack in card).
scripts/eod_backtester_greenlight.py:818:        "iron_condor_sim": {
scripts/eod_backtester_greenlight.py:876:                "skip_pct": results["iron_condor_sim"]["skip_pct"],
scripts/sleeve_A/prewarm_chains.py:4:build_events.py) and pulls each chain via the strategy_005 chain_loader,
scripts/sleeve_A/prewarm_chains.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import load_chain
scripts/sleeve_A/run_underlying_diagnostic.py:48:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/run_beta_alpha_diagnostic.py:51:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/run_campaign.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import make_cached_chain_loader
scripts/sleeve_A/run_campaign.py:26:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import load_massive_panel
scripts/sleeve_A/run_campaign.py:27:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/build_events.py:17:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
tests/strategies/test_strategy_005_live_panel.py:17:from optionsr.strategies.strategy_005_vrp_ic_index import live_panel
tests/strategies/test_strategy_005_live_panel.py:18:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_live_panel.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
tests/strategies/test_strategy_005_live_panel.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
tests/strategies/test_strategy_005_extractors.py:132:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:153:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:169:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:187:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:205:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:224:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:239:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:259:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:279:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_gate_smoke.py:3:Runs ``scripts/strategy_005/run_lock_018_gate.py --synthetic`` as a
tests/strategies/test_strategy_005_gate_smoke.py:26:_SCRIPT = _REPO_ROOT / "scripts" / "strategy_005" / "run_lock_018_gate.py"
tests/strategies/test_strategy_005_meta_labeler.py:8:from optionsr.strategies.strategy_005_vrp_ic_index import build_meta_labeler
tests/strategies/test_strategy_005_l1_features.py:1:"""Tests for ``strategy_005_vrp_ic_index.l1_features``.
tests/strategies/test_strategy_005_l1_features.py:15:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
tests/strategies/test_strategy_005_band_sensitivity_record.py:11:from scripts.strategy_005.band_sensitivity_sweep import (
tests/strategies/test_strategy_005_training_matrix.py:12:from optionsr.strategies.strategy_005_vrp_ic_index import (
tests/strategies/test_strategy_005_training_matrix.py:16:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:11:_CARD_PATH = _REPO_ROOT / "feature_registry" / "feature_cards" / "strategy_005_vrp_ic_index.yaml"
tests/strategies/test_strategy_005_card_runtime_consistency.py:21:    assert card["strategy_id"] == "strategy_005_vrp_ic_index"
tests/strategies/test_strategy_005_card_runtime_consistency.py:36:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:48:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:57:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:67:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:78:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:88:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:99:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_massive_loader.py:1:"""Tests for ``strategy_005_vrp_ic_index.massive_loader``.
tests/strategies/test_strategy_005_massive_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
tests/strategies/test_strategy_005_sensitivity_record.py:11:from scripts.strategy_005.sensitivity_sweep import (
tests/strategies/test_strategy_005_sensitivity_sweep.py:9:from scripts.strategy_005 import sensitivity_sweep as sweep
tests/strategies/test_strategy_005_sensitivity_sweep.py:10:from scripts.strategy_005.sensitivity_sweep import (
tests/strategies/test_strategy_005_sensitivity_sweep.py:116:    assert (tmp_path / "diagnostics" / f"strategy_005_vrp_sensitivity_{today}.json").is_file()
tests/strategies/test_strategy_005_orats_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index import orats_loader
tests/strategies/test_strategy_005_orats_loader.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
tests/strategies/test_strategy_005_orats_loader.py:23:    build_panels_for_strategy_005,
tests/strategies/test_strategy_005_orats_loader.py:147:def test_build_panels_for_strategy_005_shape(mock_orats, tmp_path: Path) -> None:
tests/strategies/test_strategy_005_orats_loader.py:151:    summaries, ivrank = build_panels_for_strategy_005(raw)
tests/strategies/test_strategy_005_orats_loader.py:168:    summ, iv = build_panels_for_strategy_005(pd.DataFrame())
tests/strategies/test_strategy_005_orats_loader.py:185:    summ, iv = build_panels_for_strategy_005(panel)
tests/strategies/test_strategy_005_primary_rule.py:37:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:49:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:61:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:72:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:83:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:93:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:110:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_band_sensitivity.py:7:from scripts.strategy_005.band_sensitivity_sweep import (
tests/agents/research/test_generated_hypothesis.py:121:        "structure": "iron_condor",
tests/agents/research/test_generated_hypothesis.py:417:        structure="iron_condor",
tests/agents/research/test_generated_hypothesis.py:460:        structure="iron_condor",
tests/agents/research/test_generated_hypothesis.py:555:    assert spec.structure == "iron_condor"
tests/agents/research/test_generated_hypothesis.py:569:            structure="iron_condor",
tests/agents/research/test_edge_backlog.py:54:            "iron_condor",
tests/agents/research/test_edge_backlog.py:122:    assert spec.structure == "iron_condor"
tests/agents/research/test_edge_backlog.py:161:        structure="iron_condor",
tests/agents/research/test_dispatch_table.py:39:    assert set(_SIM_DISPATCH) == {"iron_condor", "debit_vertical", *NEW_STRUCTURES}
tests/agents/research/test_system_campaign_e2e.py:43:    "structures": ["iron_condor"],
tests/agents/research/test_system_campaign_e2e.py:113:    assert spec.primary_structure == "iron_condor"
tests/agents/research/test_reports.py:29:        params={"trigger": "cores.iv_pctile_1y > 95", "structure": "iron_condor"},
tests/agents/research/test_campaign_runner_coverage.py:61:        "structure": "iron_condor",
tests/agents/research/memo/test_composer.py:54:            "structure": "iron_condor",
tests/agents/research/memo/snapshots/full_memo.md:37:| structure | iron_condor |
tests/agents/research/test_campaign_runner_system_seam.py:39:    "structure": "iron_condor",
tests/agents/research/test_reports_upgrade.py:53:            "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:95:            "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:172:  "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:254:            "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:451:        "structure": "iron_condor",
tests/agents/research/test_campaign_runner.py:41:    # EDGE-02 (iv_pctile_1y > 95, iron_condor) — runnable with a known column.
tests/agents/research/test_campaign_runner.py:150:    # EDGE-06 is iron_condor structure, dealer_flow family: gex available -> not
tests/agents/broker/test_alpaca_adapter.py:171:def _iron_condor() -> OrderSpec:
tests/agents/broker/test_alpaca_adapter.py:343:def test_four_leg_iron_condor_payload() -> None:
tests/agents/broker/test_alpaca_adapter.py:344:    payload = _build_order_payload(_iron_condor())
tests/sleeves/test_spec.py:35:    "structures": ["iron_condor", "calendar"],
tests/sleeves/test_spec.py:55:    assert spec.primary_structure == "iron_condor"
tests/sleeves/test_spec.py:171:        ({"structures": ["calendar", "iron_condor"]}, "no wired campaign engine"),
tests/dashboard/test_import_boundary.py:66:    # The canonical bar loader chain (optionsr.data.adjusted -> strategy_005
tests/dashboard/test_import_boundary.py:67:    # massive_loader) executes the strategy_005 package __init__, whose eager
tests/data/test_lake_conventions.py:66:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
tests/sims/test_zero_dte_pricer.py:129:def test_iron_condor_converges_to_settlement_into_the_close():
config/feature_slots.yml:66:  strategy_005_vrp_ic_index:
docs/master_plan/MASTER_PLAN_v2.md:1940:**There are no live strategies.** No strategy has cleared the §5 advancement gate, and none is wired into a (non-existent) L1–L6 ladder. The only strategy directory that ever held code, `strategy_005_vrp_ic_index`, was deprecated under LOCK-026 — it did not work, and the data underneath it was incomplete; it is treated as archaeology and not as a live or pending strategy.
docs/architecture/autonomous_loop.md:130:the edge's structure by **reusing the proven simulators** — `iron_condor_sim`
docs/architecture/RESEARCH_DATA_LAKE.md:53:   (VRP, IC, term-structure, skew, vol-carry) — the strategy_005 VRP/IC family is

## UW imports/calls reachable candidates in src/scripts
src/optionsr/indicators/tsp/flow_panel.py:98:    from optionsr.data.uw import UwClient
src/optionsr/indicators/tsp/flow_panel.py:661:    missing data raises (via :class:`~optionsr.data.uw.UwClient`); it never
src/optionsr/indicators/tsp/flow_panel.py:675:        optionsr.data.uw.UwAuthError: if no UW token is available.
src/optionsr/indicators/tsp/flow_panel.py:676:        optionsr.data.uw.UwApiError: on any UW transport / parse failure.
src/optionsr/indicators/tsp/flow_panel.py:679:    from optionsr.data.uw import UwClient as _UwClient
src/optionsr/indicators/tsp/dark_pool_levels.py:99:    from optionsr.data.uw import UwClient
src/optionsr/indicators/tsp/dark_pool_levels.py:376:    from optionsr.data.uw import UwClient as _UwClient
src/optionsr/signals/S_DP/client.py:3:Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
src/optionsr/signals/S_DP/client.py:17:LOCK-007: this module imports from :mod:`optionsr.data.uw` only.  No
src/optionsr/signals/S_DP/client.py:25:from optionsr.data.uw import (
src/optionsr/signals/S_DP/__init__.py:9:LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` only.  No
src/optionsr/signals/S_FLOW/client.py:3:Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
src/optionsr/signals/S_FLOW/client.py:25:LOCK-007: this module imports from :mod:`optionsr.data.uw` only.  No
src/optionsr/signals/S_FLOW/client.py:33:from optionsr.data.uw import (
src/optionsr/signals/S_FLOW/__init__.py:15:LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` and
src/optionsr/signals/S_NETP/client.py:3:Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
src/optionsr/signals/S_NETP/client.py:14:LOCK-007: this module imports from :mod:`optionsr.data.uw` only.  No
src/optionsr/signals/S_NETP/client.py:22:from optionsr.data.uw import (
src/optionsr/signals/S_NETP/__init__.py:10:LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` only.  No
src/optionsr/signals/S_GEX/client.py:3:Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
src/optionsr/signals/S_GEX/client.py:17:LOCK-007: this module imports from :mod:`optionsr.data.uw` only.  No
src/optionsr/signals/S_GEX/client.py:25:from optionsr.data.uw import (
src/optionsr/signals/S_GEX/__init__.py:11:LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` and the
src/optionsr/signals/S_SM/client.py:3:Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
src/optionsr/signals/S_SM/client.py:16:LOCK-007: this module imports from :mod:`optionsr.data.uw` only.  No
src/optionsr/signals/S_SM/client.py:24:from optionsr.data.uw import (
src/optionsr/signals/S_SM/__init__.py:12:LOCK-007: signal sleeve.  Imports from ``optionsr.data.uw`` only.  No
src/optionsr/data/massive.py:8:Auth mirrors :func:`optionsr.data.uw.resolve_uw_token`: the token is the single
src/optionsr/data/massive.py:35:from optionsr.data.uw import _load_dotfile_value
src/optionsr/data/intraday.py:26:from optionsr.data.uw import resolve_uw_token
src/optionsr/sims/zero_dte_study/tier_f.py:929:            ``resolve_uw_token`` (lazy import of ``optionsr.data.uw``).
src/optionsr/sims/zero_dte_study/tier_f.py:943:        - Import of ``optionsr.data.uw`` is lazy (inside the function body) to
src/optionsr/sims/zero_dte_study/tier_f.py:951:    from optionsr.data.uw import UwAuthError, resolve_uw_token  # noqa: F401
scripts/zero_dte/capture_spx.py:42:from optionsr.data.uw import resolve_uw_token

## guild runtime substrate
src/optionsr/agents/swarm/queue.py:12:guild may claim its order.
src/optionsr/agents/swarm/queue.py:21:from optionsr.agents.swarm.work_order import Guild, WorkOrder
src/optionsr/agents/swarm/queue.py:26:    "GuildMismatchError",
src/optionsr/agents/swarm/queue.py:48:class GuildMismatchError(RuntimeError):
src/optionsr/agents/swarm/queue.py:49:    """A guild tried to claim a WorkOrder routed to a different guild."""
src/optionsr/agents/swarm/queue.py:101:    def peek(self, guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:102:        """The oldest still-``queued`` order (optionally for one guild), or None.
src/optionsr/agents/swarm/queue.py:114:            if guild is not None and wo.guild != guild:
src/optionsr/agents/swarm/queue.py:123:        """Atomically claim a queued order for ``owner`` (its guild).
src/optionsr/agents/swarm/queue.py:125:        Raises :class:`GuildMismatchError` if ``owner`` is not the order's guild,
src/optionsr/agents/swarm/queue.py:130:        if owner != wo.guild:
src/optionsr/agents/swarm/queue.py:131:            raise GuildMismatchError(
src/optionsr/agents/swarm/queue.py:132:                f"{owner!r} may not claim WorkOrder {work_order_id} routed to {wo.guild!r}"
src/optionsr/agents/swarm/queue.py:163:        A guild that hits an allow-list wall self-reports here with a
src/optionsr/agents/swarm/queue.py:164:        ``requires_other_guild`` reason rather than touching foreign paths.
src/optionsr/agents/swarm/queue.py:184:def peek(guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:185:    return _DEFAULT.peek(guild)
src/optionsr/agents/swarm/dispatch.py:3:Polls the WorkOrder queue and spawns a Lead for each unclaimed order whose guild
src/optionsr/agents/swarm/dispatch.py:4:is free (≤ 1 Lead per guild). Everything is logged to
src/optionsr/agents/swarm/dispatch.py:25:from optionsr.agents.swarm.launcher import GuildBusyError, LeadInvocation, spawn_lead
src/optionsr/agents/swarm/dispatch.py:27:from optionsr.agents.swarm.work_order import GUILDS
src/optionsr/agents/swarm/dispatch.py:44:# Guild lock TTL: a lock older than this (in hours) is considered stale regardless
src/optionsr/agents/swarm/dispatch.py:77:    """Return True if the guild lock at *lock* is stale.
src/optionsr/agents/swarm/dispatch.py:123:def _guild_busy(
src/optionsr/agents/swarm/dispatch.py:124:    guild: str,
src/optionsr/agents/swarm/dispatch.py:130:    """Return True iff a live guild lock exists for *guild*.
src/optionsr/agents/swarm/dispatch.py:135:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/dispatch.py:153:                correlation_id=guild,
src/optionsr/agents/swarm/dispatch.py:154:                guild=guild,
src/optionsr/agents/swarm/dispatch.py:173:    """One dispatch pass: for each free guild, claim+spawn its oldest queued order.
src/optionsr/agents/swarm/dispatch.py:184:    for guild in GUILDS:
src/optionsr/agents/swarm/dispatch.py:185:        if _guild_busy(guild, lock_dir, log_path=log_path):
src/optionsr/agents/swarm/dispatch.py:187:        wo = q.peek(guild)
src/optionsr/agents/swarm/dispatch.py:191:            result = spawn(guild, wo.id, worktree_root=worktree_root, queue=q, dry_run=dry_run)
src/optionsr/agents/swarm/dispatch.py:192:        except GuildBusyError:
src/optionsr/agents/swarm/dispatch.py:196:            _log(f"{now} DRY dispatch {guild} {wo.id}: {result.command_preview()}", log_path)
src/optionsr/agents/swarm/dispatch.py:198:            _log(f"{now} dispatch {guild} {wo.id}", log_path)
src/optionsr/agents/swarm/__init__.py:5:works inside its own git worktree under a per-guild path allow-list (enforced by
src/optionsr/agents/swarm/__init__.py:6:``.claude/hooks/guild-check.sh``), and opens a PR — **never** self-merging.
src/optionsr/agents/swarm/__init__.py:9:launcher, and the guild-allow-list checker. Wiring the research loop to *emit*
src/optionsr/agents/swarm/__init__.py:24:from optionsr.agents.swarm.work_order import GUILDS, WorkOrder
src/optionsr/agents/swarm/__init__.py:27:    "GUILDS",
src/optionsr/agents/swarm/spawn.py:7:``ACTIVE_GUILD`` in the env, without creating a worktree or spawning anything.
src/optionsr/agents/swarm/spawn.py:42:        wo.guild,
src/optionsr/agents/swarm/spawn.py:57:        print(f"# env ACTIVE_GUILD={result.env.get('ACTIVE_GUILD')}")
src/optionsr/agents/swarm/spawn.py:61:    queue.claim(wo.id, wo.guild)
src/optionsr/agents/swarm/spawn.py:62:    print(f"spawned {wo.guild} Lead for {wo.id} (pid {result.pid})")
src/optionsr/agents/swarm/work_order.py:22:    "GUILDS",
src/optionsr/agents/swarm/work_order.py:23:    "Guild",
src/optionsr/agents/swarm/work_order.py:29:# The six swarm guild identities. lead-a/b/c are the Quants sub-leads (they share
src/optionsr/agents/swarm/work_order.py:31:# are the Devs leads. Mirrored in ``.claude/guild_allowlists.yaml``.
src/optionsr/agents/swarm/work_order.py:32:Guild = Literal["lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime"]
src/optionsr/agents/swarm/work_order.py:33:GUILDS: tuple[Guild, ...] = (
src/optionsr/agents/swarm/work_order.py:66:    """One unit of swarm work, routed to exactly one guild.
src/optionsr/agents/swarm/work_order.py:68:    ``owner_lead`` MUST equal ``guild`` (the lead that owns a guild *is* that
src/optionsr/agents/swarm/work_order.py:69:    guild for routing purposes); a mismatch is a construction error. ``result``
src/optionsr/agents/swarm/work_order.py:79:    guild: Guild
src/optionsr/agents/swarm/work_order.py:89:    def _owner_matches_guild(self) -> WorkOrder:
src/optionsr/agents/swarm/work_order.py:90:        if self.owner_lead != self.guild:
src/optionsr/agents/swarm/work_order.py:92:                f"owner_lead {self.owner_lead!r} must match guild {self.guild!r}"
src/optionsr/agents/swarm/work_order.py:103:        field, wrong type, or owner/guild mismatch."""
src/optionsr/agents/swarm/launcher.py:1:"""Spawn a guild Lead as an autonomous Claude Code subprocess.
src/optionsr/agents/swarm/launcher.py:4:- ``ACTIVE_GUILD`` exported (the guild hook reads it),
src/optionsr/agents/swarm/launcher.py:8:  self-merge", and the requires-other-guild escape hatch.
src/optionsr/agents/swarm/launcher.py:10:Concurrency: ≤ 1 Lead per guild (an ``O_EXCL`` lock under
src/optionsr/agents/swarm/launcher.py:11:``optionsr_logs/work_orders/_locks/<guild>.lock``).
src/optionsr/agents/swarm/launcher.py:28:from optionsr.agents.swarm.guild_check import load_allowlists
src/optionsr/agents/swarm/launcher.py:30:from optionsr.agents.swarm.work_order import GUILDS, WorkOrder
src/optionsr/agents/swarm/launcher.py:33:    "GuildBusyError",
src/optionsr/agents/swarm/launcher.py:41:_GUILD_HOOK = _REPO_ROOT / ".claude" / "hooks" / "guild-check.sh"
src/optionsr/agents/swarm/launcher.py:86:# the per-worktree guild-check.sh hook gates pre-commit/pre-push by allowlist,
src/optionsr/agents/swarm/launcher.py:91:class GuildBusyError(RuntimeError):
src/optionsr/agents/swarm/launcher.py:92:    """A Lead for this guild is already active (the guild lock is held)."""
src/optionsr/agents/swarm/launcher.py:99:    guild: str
src/optionsr/agents/swarm/launcher.py:110:        return f"ACTIVE_GUILD={self.env.get('ACTIVE_GUILD')} " + " ".join(shown)
src/optionsr/agents/swarm/launcher.py:113:def _guild_role(guild: str, allowlists: dict[str, dict[str, object]]) -> str:
src/optionsr/agents/swarm/launcher.py:114:    spec = allowlists.get(guild, {})
src/optionsr/agents/swarm/launcher.py:116:    return str(role) if role else guild
src/optionsr/agents/swarm/launcher.py:120:    guild: str, wo: WorkOrder, allowlists: dict[str, dict[str, object]] | None = None
src/optionsr/agents/swarm/launcher.py:122:    """The guild-pinning system prompt (A1.2 + the A1.4 no-merge clause)."""
src/optionsr/agents/swarm/launcher.py:124:    if guild not in al:
src/optionsr/agents/swarm/launcher.py:125:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:126:    spec = al[guild]
src/optionsr/agents/swarm/launcher.py:129:    role = _guild_role(guild, al)
src/optionsr/agents/swarm/launcher.py:134:            f"You are {guild} ({role}), an autonomous Lead in the OptionsRR build swarm.",
src/optionsr/agents/swarm/launcher.py:149:            f"   optionsr.agents.swarm.queue.fail({wo.id!r}, 'requires_other_guild: <path> -> <guild>')",
src/optionsr/agents/swarm/launcher.py:150:            "   and state which guild must take it.",
src/optionsr/agents/swarm/launcher.py:187:    guild: str,
src/optionsr/agents/swarm/launcher.py:199:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:200:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:201:    system_prompt = build_system_prompt(guild, wo, allowlists)
src/optionsr/agents/swarm/launcher.py:220:    env["ACTIVE_GUILD"] = guild  # the hook reads this
src/optionsr/agents/swarm/launcher.py:230:        guild=guild,
src/optionsr/agents/swarm/launcher.py:244:def _acquire_guild_lock(guild: str, lock_dir: Path, work_order_id: str = "") -> Path:
src/optionsr/agents/swarm/launcher.py:246:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/launcher.py:257:        raise GuildBusyError(f"a {guild} Lead is already active ({lock})") from exc
src/optionsr/agents/swarm/launcher.py:277:def _install_guild_hook(worktree: Path) -> None:
src/optionsr/agents/swarm/launcher.py:278:    """Install the guild hook as the worktree's pre-commit/pre-push (worktree-scoped).
src/optionsr/agents/swarm/launcher.py:289:        hook.write_text(f'#!/usr/bin/env bash\nexec "{_GUILD_HOOK}" {mode}\n', encoding="utf-8")
src/optionsr/agents/swarm/launcher.py:306:    guild: str,
src/optionsr/agents/swarm/launcher.py:320:    spawned); otherwise acquires the guild lock, creates the worktree, installs
src/optionsr/agents/swarm/launcher.py:323:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:324:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:328:    worktree = Path(worktree_root) / f"lead-{guild}-{short}"
src/optionsr/agents/swarm/launcher.py:329:    branch = f"lead/{guild}/{short}"
src/optionsr/agents/swarm/launcher.py:332:        guild,
src/optionsr/agents/swarm/launcher.py:343:    _acquire_guild_lock(guild, q.root / "_locks", wo.id)
src/optionsr/agents/swarm/launcher.py:345:    _install_guild_hook(worktree)
src/optionsr/agents/swarm/guild_check.py:1:"""Per-guild path allow-list enforcement (the swarm firewall).
src/optionsr/agents/swarm/guild_check.py:3:A spawned Lead runs with ``ACTIVE_GUILD`` set; ``.claude/hooks/guild-check.sh``
src/optionsr/agents/swarm/guild_check.py:8:**Closed-by-default:** a missing or unknown ``ACTIVE_GUILD`` is a hard fail. The
src/optionsr/agents/swarm/guild_check.py:14:    python -m optionsr.agents.swarm.guild_check [PATH ...]        # explicit paths
src/optionsr/agents/swarm/guild_check.py:15:    python -m optionsr.agents.swarm.guild_check --staged          # git diff --cached
src/optionsr/agents/swarm/guild_check.py:16:    python -m optionsr.agents.swarm.guild_check --push [BASE]      # vs origin/main
src/optionsr/agents/swarm/guild_check.py:18:Exit 0 = all changed paths allowed; exit 1 = a violation (or no/unknown guild).
src/optionsr/agents/swarm/guild_check.py:35:    "GuildAllowlists",
src/optionsr/agents/swarm/guild_check.py:42:# repo root = .../<repo>/src/optionsr/agents/swarm/guild_check.py -> parents[4]
src/optionsr/agents/swarm/guild_check.py:45:GuildAllowlists = dict[str, dict[str, Any]]
src/optionsr/agents/swarm/guild_check.py:49:    env = os.environ.get("GUILD_ALLOWLISTS")
src/optionsr/agents/swarm/guild_check.py:52:    return _REPO_ROOT / ".claude" / "guild_allowlists.yaml"
src/optionsr/agents/swarm/guild_check.py:56:def _load_cached(path_str: str) -> GuildAllowlists:
src/optionsr/agents/swarm/guild_check.py:58:    guilds = data.get("guilds", {})
src/optionsr/agents/swarm/guild_check.py:59:    if not isinstance(guilds, dict):
src/optionsr/agents/swarm/guild_check.py:60:        raise ValueError(f"{path_str}: top-level 'guilds' mapping missing or malformed")
src/optionsr/agents/swarm/guild_check.py:61:    return guilds
src/optionsr/agents/swarm/guild_check.py:64:def load_allowlists(path: Path | str | None = None) -> GuildAllowlists:
src/optionsr/agents/swarm/guild_check.py:65:    """Load and cache the guild → {allow, deny, carveouts} mapping."""
src/optionsr/agents/swarm/guild_check.py:98:def is_allowed(path: str, guild_spec: dict[str, Any]) -> bool:
src/optionsr/agents/swarm/guild_check.py:100:    allow = list(guild_spec.get("allow", [])) + list(guild_spec.get("carveouts", []))
src/optionsr/agents/swarm/guild_check.py:101:    deny = list(guild_spec.get("deny", []))
src/optionsr/agents/swarm/guild_check.py:108:    guild: str, paths: list[str], allowlists: GuildAllowlists | None = None
src/optionsr/agents/swarm/guild_check.py:110:    """Return the subset of ``paths`` the ``guild`` may NOT write. Raises
src/optionsr/agents/swarm/guild_check.py:111:    ``KeyError`` for an unknown guild (the caller maps that to a hard fail)."""
src/optionsr/agents/swarm/guild_check.py:113:    if guild not in al:
src/optionsr/agents/swarm/guild_check.py:114:        raise KeyError(guild)
src/optionsr/agents/swarm/guild_check.py:115:    spec = al[guild]
src/optionsr/agents/swarm/guild_check.py:129:    parser = argparse.ArgumentParser(prog="guild-check", description=__doc__)
src/optionsr/agents/swarm/guild_check.py:134:    parser.add_argument("--allowlists", default=None, help="override guild_allowlists.yaml path")
src/optionsr/agents/swarm/guild_check.py:137:    guild = os.environ.get("ACTIVE_GUILD", "").strip()
src/optionsr/agents/swarm/guild_check.py:138:    if not guild:
src/optionsr/agents/swarm/guild_check.py:139:        print("BLOCKED: ACTIVE_GUILD not set (closed-by-default)", file=sys.stderr)
src/optionsr/agents/swarm/guild_check.py:143:    if guild not in allowlists:
src/optionsr/agents/swarm/guild_check.py:145:            f"BLOCKED: ACTIVE_GUILD={guild} is not a known guild (closed-by-default)",
src/optionsr/agents/swarm/guild_check.py:155:    bad = violations_for(guild, paths, allowlists)
src/optionsr/agents/swarm/guild_check.py:158:            print(f"BLOCKED: guild={guild} attempted to write {p}", file=sys.stderr)
src/optionsr/agents/monitor.py:66:    ``agents/`` can use ``isinstance`` checks without cross-guild contract
src/optionsr/agents/__init__.py:3:Public surface for the Devs Guild runtime nodes.  Cross-group contracts
scripts/swarm/clear_stale_locks.py:2:"""Operator utility: list and remove stale guild locks.
scripts/swarm/clear_stale_locks.py:4:Stale locks are guild concurrency locks
scripts/swarm/clear_stale_locks.py:5:(``optionsr_logs/work_orders/_locks/<guild>.lock``) that are either:
scripts/swarm/clear_stale_locks.py:42:    """Return (is_stale, reason) for a guild lock file."""
scripts/swarm/clear_stale_locks.py:80:        description="List and optionally remove stale swarm guild locks.",
scripts/swarm/clear_stale_locks.py:86:        help=f"Directory containing guild .lock files (default: {_DEFAULT_LOCK_DIR})",
scripts/swarm/clear_stale_locks.py:117:        # Only inspect guild locks (e.g. lead-a.lock), not wo-<id>.lock claim locks.
scripts/swarm/clear_stale_locks.py:133:        print("no stale guild locks found")
config/universe.yaml:2:# Owner: Lead-Platform (Devs Guild)
.claude/guild_allowlists.yaml:1:# Machine-readable mirror of CLAUDE.md §Guild allow/deny — the per-guild path
.claude/guild_allowlists.yaml:2:# allow-lists the swarm hook (.claude/hooks/guild-check.sh) enforces.
.claude/guild_allowlists.yaml:17:# separately by the drift test); `tests/**` is a universal addition (every guild
.claude/guild_allowlists.yaml:20:guilds:

## zero_dte / 0dte excluding sims
src/optionsr/indicators/tsp/flow_panel.py:37:* DTE handling (lines 242-246): a 0DTE row is dropped unless ``include0DTE``;
src/optionsr/indicators/tsp/flow_panel.py:81:The local data lake has no flow table (the 0DTE capture store holds only
src/optionsr/indicators/tsp/flow_panel.py:125:    ``minSize=10``, ``minDTE=7``, ``maxDTE=14``, ``include0DTE=False``,
src/optionsr/indicators/tsp/flow_panel.py:132:    include_0dte: bool = False
src/optionsr/indicators/tsp/flow_panel.py:206:    def zero_dte(cls) -> FlowPanel:
src/optionsr/indicators/tsp/flow_panel.py:207:        """0DTE preset for the SPX 0DTE track: ``minDTE=maxDTE=0``, 0DTE on.
src/optionsr/indicators/tsp/flow_panel.py:210:        premium, OTM+ITM). Only 0DTE rows survive the DTE filter.
src/optionsr/indicators/tsp/flow_panel.py:212:        return cls(FlowPanelParams(min_dte=0, max_dte=0, include_0dte=True))
src/optionsr/indicators/tsp/flow_panel.py:332:        is_0dte = dte_round == 0
src/optionsr/indicators/tsp/flow_panel.py:333:        if not p.include_0dte:
src/optionsr/indicators/tsp/flow_panel.py:334:            keep &= ~is_0dte
src/optionsr/indicators/tsp/flow_panel.py:490:            "include_0dte": p.include_0dte,
src/optionsr/indicators/tsp/flow_panel.py:519:# The 0DTE capture store (tables: spot/chain/gex/tide) has NO flow table yet, so
src/optionsr/indicators/tsp/flow_panel.py:659:    The 0DTE capture store has no flow table today, so this pulls LIVE from UW
src/optionsr/indicators/tsp/__init__.py:3:The instrument substrate for the discretionary SPX 0DTE track, built directly
src/optionsr/indicators/tsp/dark_pool_levels.py:43:dark-pool print table (the 0DTE capture store currently carries only
src/optionsr/indicators/tsp/dark_pool_levels.py:349:    1. The SPX 0DTE capture store, *if* it ever grows a dark-pool table. It
src/optionsr/agents/research/edge_backlog.py:21:Boundaries (operator, 2026-06-08): EOD / swing edges only. 0DTE / intraday /
src/optionsr/agents/research/edge_backlog.py:22:time-of-day edges are the deferred "next frontier" (0DTE paused). TrendSpider
src/optionsr/agents/broker/symbology.py:22:all weeklies / end-of-month / daily-0DTE contracts (PM-settled) list under
src/optionsr/agents/broker/symbology.py:185:    a 3rd Friday (e.g. a 0DTE that happens to fall on monthly expiration).
src/optionsr/agents/broker/tastytrade_adapter.py:314:        # weekly/0DTE root). Iterate all roots, not just chains[0], or the core
src/optionsr/agents/broker/tastytrade_adapter.py:315:        # SPX 0DTE strikes (which live under SPXW) would be silently dropped.
src/optionsr/sleeves/H0/__init__.py:1:"""H0 — the 0DTE book (intraday expected hold). LOCK-034 D1 layout.
src/optionsr/sleeves/H0/__init__.py:4:``0DTE-Dir``, ``0DTE-PC``, ``MOMO-intraday``, ``TM-expert`` — all currently
src/optionsr/sleeves/H0/__init__.py:7:Each system lives in its own subpackage (e.g. ``H0/0dte_dir/``) added by its
src/optionsr/lib/afml/gates.py:3:**Single source of truth** for the 0DTE study engine's screen / advancement
src/optionsr/lib/afml/gates.py:6:(``optionsr.sims.zero_dte_study.*``) calls the functions in this module rather
src/optionsr/lib/afml/gates.py:8:the LOCK-025 gate fix was silently re-broken the day after it shipped (the 0DTE
src/optionsr/lib/afml/gates.py:252:    0DTE cells span ~2 years and resolve to ~72–90 events/yr."""
src/optionsr/data/massive.py:1:"""Massive.com REST client — equities / index / options aggregates (PR-0DTE-Data-Expansion).
src/optionsr/data/massive.py:6:the operator 2026-06-04 to deepen 0DTE intraday history.
src/optionsr/data/intraday.py:1:"""Intraday underlying candles for the 0DTE track (PR-0DTE-Data-Foundation).
src/optionsr/data/intraday.py:46:# Massive minute-bar store (PR-0DTE-Data-Expansion): month-partitioned parquet
src/optionsr/data/intraday.py:305:                "run scripts/zero_dte/backfill_massive_intraday.py first"
src/optionsr/data/intraday.py:315:                "docs/zero_dte/DATA_FOUNDATION.md for the basis-risk caveat."
src/optionsr/data/intraday.py:321:                "run scripts/zero_dte/backfill_intraday.py (UW) or "
scripts/research/run_loop_cycle.py:57:_CHARTER_PATH = _REPO_ROOT / "docs" / "zero_dte" / "EDGE_RESEARCH_CHARTER.md"
scripts/zero_dte/validate_pricer.py:1:"""Validate the 0DTE pricer against captured real chain mids (Task 3 hook).
scripts/zero_dte/validate_pricer.py:3:As the forward capture (``capture_spx.py``) accrues real SPXW 0DTE marks, this
scripts/zero_dte/validate_pricer.py:10:Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/validate_pricer.py
scripts/zero_dte/validate_pricer.py:20:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure
scripts/zero_dte/validate_pricer.py:22:CAPTURE = "data/capture/zero_dte"
scripts/zero_dte/validate_pricer.py:36:        print("no captured chains yet — run scripts/zero_dte/capture_spx.py first.")
scripts/zero_dte/run_excursion_exit.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_excursion_exit.py
scripts/zero_dte/run_excursion_exit.py:21:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_excursion_exit.py:28:from optionsr.sims.zero_dte_study.excursion import (
scripts/zero_dte/run_excursion_exit.py:33:from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_excursion_exit.py:34:from optionsr.sims.zero_dte_study.scoreboard import (
scripts/zero_dte/run_excursion_exit.py:38:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
scripts/zero_dte/run_excursion_exit.py:40:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_excursion_exit.py:156:    from optionsr.sims.zero_dte_study.structure_pnl import summarize, translate
scripts/zero_dte/backfill_massive_intraday.py:1:"""Massive minute-bar backfill (PR-0DTE-Data-Expansion Task 2) — resumable.
scripts/zero_dte/backfill_massive_intraday.py:15:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_massive_intraday.py \
scripts/zero_dte/backfill_intraday.py:1:"""Backfill SPY intraday candles for the 0DTE underlying proxy (Task 2).
scripts/zero_dte/backfill_intraday.py:9:Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_intraday.py
scripts/zero_dte/run_nearmiss_oos.py:1:"""Reproducible driver for the IC-screen near-miss OOS re-adjudication (4th 0DTE campaign).
scripts/zero_dte/run_nearmiss_oos.py:8:``optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md`` (committed before
scripts/zero_dte/run_nearmiss_oos.py:13:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_nearmiss_oos.py
scripts/zero_dte/run_nearmiss_oos.py:24:from optionsr.sims.zero_dte_study.nearmiss_oos import (
scripts/zero_dte/run_nearmiss_oos.py:29:from optionsr.sims.zero_dte_study.oos_trial import QUARANTINE_START
scripts/zero_dte/run_nearmiss_oos.py:31:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_nearmiss_oos.py:47:            f"0dte_nearmiss_{c['indicator']}_{c['frame']}_{c['direction']}_"
scripts/zero_dte/run_nearmiss_oos.py:56:                "sleeve_id": "_0DTE",
scripts/zero_dte/capture_spx.py:1:"""SPX 0DTE forward-capture daemon — the data clock (Task 1).
scripts/zero_dte/capture_spx.py:5:``docs/zero_dte/CAPTURE_SETUP.md``) fires it every 30 min RTH and once at/after
scripts/zero_dte/capture_spx.py:10:    0DTE chain (option-contracts), GEX by strike (greek-exposure/strike-expiry),
scripts/zero_dte/capture_spx.py:14:  * **ORATS** (EOD authoritative): the SPX 0DTE strikes chain (bid/ask/IV/greeks/
scripts/zero_dte/capture_spx.py:21:Output: append-only partitioned parquet under ``data/capture/zero_dte/<table>/
scripts/zero_dte/capture_spx.py:27:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py [--eod] [--strike-pct 0.05]
scripts/zero_dte/capture_spx.py:44:LOGGER = logging.getLogger("zero_dte.capture")
scripts/zero_dte/capture_spx.py:45:ROOT = Path("data/capture/zero_dte")
scripts/zero_dte/capture_spx.py:477:    print(f"  SPX spot={rec['spot']:.2f}  0DTE expiry={rec['expiry']}")
scripts/zero_dte/run_delta1_momcont_oos.py:1:"""Reproducible driver for the OOS delta-1 MomentumContinuation trial (3rd 0DTE campaign).
scripts/zero_dte/run_delta1_momcont_oos.py:7:``optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md`` (committed
scripts/zero_dte/run_delta1_momcont_oos.py:12:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_delta1_momcont_oos.py
scripts/zero_dte/run_delta1_momcont_oos.py:23:from optionsr.sims.zero_dte_study.confluence import resample_ohlcv_1m, to_indexed
scripts/zero_dte/run_delta1_momcont_oos.py:24:from optionsr.sims.zero_dte_study.oos_trial import (
scripts/zero_dte/run_delta1_momcont_oos.py:31:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_delta1_momcont_oos.py:43:        sid = f"0dte_delta1_MomentumContinuation_15m_OPEN_long_cell{c['cell']}_hold{c['hold_min']}"
scripts/zero_dte/run_delta1_momcont_oos.py:50:                "sleeve_id": "_0DTE",
scripts/zero_dte/generate_trade_assistant.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_trade_assistant.py
scripts/zero_dte/generate_trade_assistant.py:30:# Layer-2 execution companion for 0DTE. Paste onto your 3/5/15m $SPX (or SPY) chart.
scripts/zero_dte/generate_trade_assistant.py:82:Alert(mark60, "TradeAssistant: 60-min HARD MAX — flatten (0DTE)", Alert.ONCE, Sound.Chimes);
scripts/zero_dte/generate_marketstate.py:14:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_marketstate.py
scripts/zero_dte/generate_marketstate.py:36:# Generated for {as_of.isoformat()} | Layer-1 Market/regime read for 0DTE.
scripts/zero_dte/generate_marketstate.py:145:    from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_scoreboard.py:1:"""Driver for the 0DTE indicator scoreboard (visual-trading package, DESCRIPTIVE).
scripts/zero_dte/run_scoreboard.py:9:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_scoreboard.py
scripts/zero_dte/run_scoreboard.py:19:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_scoreboard.py:26:from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_scoreboard.py:27:from optionsr.sims.zero_dte_study.scoreboard import (
scripts/zero_dte/run_scoreboard.py:33:OUT_CSV = Path("optionsr_logs/zero_dte_study/indicator_scoreboard.csv")
scripts/zero_dte/run_scoreboard.py:34:OUT_MD = Path("docs/zero_dte/INDICATOR_SCOREBOARD.md")
scripts/zero_dte/generate_tos_levels.py:9:TOS once each morning (the 60-second routine is in ``docs/zero_dte/DISCRETIONARY_PLAYBOOK.md``).
scripts/zero_dte/generate_tos_levels.py:13:support-touch long), but the 0DTE *option-structure* expression of it FAILED the four-metric
scripts/zero_dte/generate_tos_levels.py:27:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py \
scripts/zero_dte/generate_tos_levels.py:44:CAPTURE_ROOT = Path("data/capture/zero_dte")
scripts/zero_dte/run_signal_study.py:1:"""Reproducible driver for the SPX 0DTE signal study (Tier-H Stage-A + Stage-B).
scripts/zero_dte/run_signal_study.py:6:``optionsr_logs/zero_dte_study/``, appends FAILs to ``data/cemetery.parquet``, and
scripts/zero_dte/run_signal_study.py:8:frozen by ``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md``.
scripts/zero_dte/run_signal_study.py:11:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_signal_study.py
scripts/zero_dte/run_signal_study.py:23:from optionsr.sims.zero_dte_costs import calibrate_cost_model
scripts/zero_dte/run_signal_study.py:24:from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, run_stage_a
scripts/zero_dte/run_signal_study.py:25:from optionsr.sims.zero_dte_study.stage_b import run_stage_b
scripts/zero_dte/run_signal_study.py:26:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
scripts/zero_dte/run_signal_study.py:28:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_signal_study.py:107:            f"0dte_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
scripts/zero_dte/run_signal_study.py:115:                "sleeve_id": "_0DTE",
scripts/zero_dte/run_signal_study.py:117:                "retirement_reason": "0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844",
scripts/zero_dte/run_signal_study.py:148:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
scripts/zero_dte/run_signal_study.py:150:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
scripts/zero_dte/probe_massive.py:1:"""Massive entitlement probe (PR-0DTE-Data-Expansion Task 0) — measure, don't assume.
scripts/zero_dte/probe_massive.py:4:0DTE program: SPY minute-bar lookback depth, I:SPX index aggregates, options
scripts/zero_dte/probe_massive.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/probe_massive.py
scripts/zero_dte/verify_capture_fired.py:1:"""Self-test: did the SPX 0DTE capture scheduler fire on schedule today?
scripts/zero_dte/verify_capture_fired.py:11:writing anything. See docs/zero_dte/CAPTURE_SETUP.md.
scripts/zero_dte/verify_capture_fired.py:13:Usage:  python scripts/zero_dte/verify_capture_fired.py [BASELINE_RUN_COUNT]
scripts/zero_dte/verify_capture_fired.py:23:MANIFEST = Path("data/capture/zero_dte/capture_manifest.json")
scripts/zero_dte/verify_capture_fired.py:54:            f"See docs/zero_dte/CAPTURE_SETUP.md. Verify with: launchctl list | grep optionsrr"
scripts/zero_dte/run_confluence_study.py:1:"""Reproducible driver for the SPY-signal confluence 0DTE study (Tier-H).
scripts/zero_dte/run_confluence_study.py:3:Runs the second 0DTE campaign end-to-end from on-disk data (SPY + I:SPX minute bars
scripts/zero_dte/run_confluence_study.py:6:``optionsr_logs/zero_dte_study/``, appends Stage-B FAILs to ``data/cemetery.parquet``,
scripts/zero_dte/run_confluence_study.py:8:FROZEN by ``optionsr_logs/decisions/ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md``
scripts/zero_dte/run_confluence_study.py:17:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_confluence_study.py
scripts/zero_dte/run_confluence_study.py:29:from optionsr.sims.zero_dte_costs import calibrate_cost_model
scripts/zero_dte/run_confluence_study.py:30:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_confluence_study.py:41:from optionsr.sims.zero_dte_study.stage_b import run_stage_b
scripts/zero_dte/run_confluence_study.py:43:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_confluence_study.py:141:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
scripts/zero_dte/run_confluence_study.py:143:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
scripts/zero_dte/run_confluence_study.py:187:    reason = f"0DTE confluence study Stage-B FAIL: gate not cleared at N_study2={n_study2}"
scripts/zero_dte/run_confluence_study.py:197:        sid = f"0dte_conf_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
scripts/zero_dte/run_confluence_study.py:204:                "sleeve_id": "_0DTE",
tests/indicators/tsp/test_dark_pool_levels.py:4:that is NOT in the local lake (the lake holds only SPY OHLCV; the 0DTE capture
tests/indicators/tsp/test_flow_panel.py:8:   ordering, dominant-expiry pick, nearest strike, and the 0DTE preset.
tests/indicators/tsp/test_flow_panel.py:79:            _row(typ="CALL", size=50, strike=105.0, dte=0, premium=9999.0),  # 0DTE off
tests/indicators/tsp/test_flow_panel.py:205:# Moneyness toggles + 0DTE preset
tests/indicators/tsp/test_flow_panel.py:232:    def test_zero_dte_preset_filters_to_0dte_only(self) -> None:
tests/indicators/tsp/test_flow_panel.py:235:            _row(typ="CALL", size=30, strike=105.0, dte=0, premium=3000.0),  # 0DTE
tests/indicators/tsp/test_flow_panel.py:236:            _row(typ="PUT", size=20, strike=95.0, dte=0, premium=2000.0),  # 0DTE
tests/indicators/tsp/test_flow_panel.py:240:        res = FlowPanel.zero_dte().compute(_frame(rows), spot=spot, as_of=TS)
tests/indicators/tsp/test_flow_panel.py:248:    def test_default_preset_drops_0dte(self) -> None:
tests/indicators/tsp/test_flow_panel.py:471:        res = FlowPanel.zero_dte()  # nothing is 0DTE here
tests/indicators/tsp/test_flow_panel.py:473:        assert out.metadata["kept"] == 0  # rows are 9-10 DTE, dropped by 0DTE preset
tests/indicators/tos/test_intraday_branches.py:5:SPX 0DTE track the indicators must also be usable on 5-min / 15-min bars. Per the
tests/signals/S_IV/conftest.py:67:    return _load_fixture("strikes_SPY_30dte.json")
tests/signals/S_IV/test_features_compute.py:148:def test_f5_smirk_30dte(strikes_payload: dict) -> None:
tests/agents/broker/test_symbology.py:66:    # 3rd-Friday monthly -> SPX; any other day (incl. 0DTE) -> SPXW.
tests/zero_dte/test_capture_candles.py:1:"""Tests for the SPX-0DTE capture daemon's intraday-candles partition.
tests/zero_dte/test_capture_candles.py:4:``scripts/zero_dte/capture_spx.py``: the Massive bar field mapping and the
tests/zero_dte/test_capture_candles.py:17:_CAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "capture_spx.py"
tests/zero_dte/test_generate_studies.py:12:_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte"
tests/zero_dte/test_capture_darkpool.py:1:"""Tests for the SPX-0DTE capture daemon's dark-pool partition.
tests/zero_dte/test_capture_darkpool.py:3:Covers the new ``darkpool`` partition added to ``scripts/zero_dte/capture_spx.py``:
tests/zero_dte/test_capture_darkpool.py:21:_CAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "capture_spx.py"
tests/zero_dte/test_generate_tos_levels.py:1:"""Hermetic tests for scripts/zero_dte/generate_tos_levels.py.
tests/zero_dte/test_generate_tos_levels.py:20:_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "generate_tos_levels.py"
tests/fixtures/lake/_build_synthetic_lake.py:9:``tests/signals/S_IV/fixtures/strikes_SPY_30dte.json`` (smvVol, extSmvVol,
tests/data/test_intraday_massive_source.py:1:"""Tests for Massive-store source routing in ``load_intraday`` (0DTE data expansion).
tests/data/test_intraday.py:1:"""Tests for the intraday loader (PR-0DTE-Data-Foundation, Task 2).
```

## K46 four-probe outputs

```text
# K46 four-probe evidence

## pattern: ib_async
### src/
### scripts/
### tests/
### configs+docs
docs/master_plan/MASTER_PLAN_v2.md:1534:**IB / ib_async:** retired per LOCK-028. Broker substrate is tastytrade
docs/master_plan/MASTER_PLAN_v2.md:2006:| IB / `ib_async` | retired under LOCK-028 |
docs/master_plan/MASTER_PLAN_v2.md:2174:- Use IB / `ib_async` / `ib_insync`. Retired under LOCK-028.
docs/master_plan/MASTER_PLAN_v2.md:2420:- IB / `ib_async` retirement. Closed.
docs/lessons.md:21:## L05 — `ib_async`, never `ib_insync`
docs/lessons.md:23:The library is `ib_async`. `ib_insync` is unmaintained and will be silently rejected by import-linter and CI. This is a one-line lesson because it is a one-line failure mode that has cost real time before. Lead-Runtime owns broker integration and will reject any PR that touches `ib_insync` regardless of how the rest of the diff looks.
docs/architecture/broker.md:3:OptionsRR executes through **tastytrade** (tastyware SDK). IBKR / `ib_async` is
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:21:  broker amendment (IBKR/`ib_async` → tastytrade), `BrokerAdapter` stable contract,
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:75:favorable for verticals. Consequences: `ib_async` rule retired with IBKR (the
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:65:- **PR-Docs-Tastytrade-Pivot** (added per audit): amend `docs/architecture/three_groups.md` and `docs/manual/OptionsRR_CLAUDE_MANUAL.md §6` to replace `ib_async` with `tastytrade` for the Execution Agent and Lead-Runtime broker integration. Closes the LOCK-028 documentation drift surfaced by the audit.
docs/architecture/three_groups.md:31:| **Lead-Runtime** | `src/optionsr/agents/` (runtime nodes), broker integration (tastytrade live charter per LOCK-028; Alpaca paper venue per LOCK-034 D4; `ib_async`/IBKR retired) |
docs/architecture/three_groups.md:44:| **Execution Agent** | rules + slippage model | **Paper:** Alpaca paper venue (LOCK-034 D4, paper keys only). **Live:** tastytrade per LOCK-028, reachable only behind the reserved LOCK-029 live-risk charter. `ib_async`/IBKR retired; **never** `ib_insync` |
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:6:  1. The Execution Agent still uses `ib_async` in the `Group B` specifications of `docs/manual/OptionsRR_CLAUDE_MANUAL.md` and `docs/architecture/three_groups.md`, while `AUTONOMOUS_FOUNDATION_ROADMAP.md` and `optionsrr_autonomy_plan.md` state a pivot to `tastytrade`. The plan does not explicitly instruct the correction of the outdated documentation.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:16:  - Phase A4.2 specifies `Execution Agent on tastytrade cert sandbox only`, aligning with Phase 1 of `AUTONOMOUS_FOUNDATION_ROADMAP.md` (`LOCK-028 broker amendment (IBKR/ib_async -> tastytrade)`).
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:17:  - However, `docs/architecture/three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md` still list `Execution Agent` using `ib_async`, and Lead-Runtime owning `broker integration (ib_async)`.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:18:- **Required Changes**: Add a step in Phase A0 or A1 to explicitly amend `docs/architecture/three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md` to reflect `tastytrade` instead of `ib_async`, resolving the LOCK-028 conflict.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:69:  - `ib_async` is still present in canonical `three_groups.md` and `OptionsRR_CLAUDE_MANUAL.md`, contradicting the `tastytrade` pivot.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:82:- **PR-Docs-Tastytrade-Pivot**: Amend `docs/architecture/three_groups.md` and `docs/manual/OptionsRR_CLAUDE_MANUAL.md` to replace `ib_async` with `tastytrade` for the Execution Agent and Lead-Runtime, completing the LOCK-028 documentation alignment.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:34:> - **§6.2 / §15 broker + infra rows naming `ib_async`/IBKR** → retired by LOCK-028.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:452:| **Execution Agent** | rules + slippage model, `ib_async` | IBKR order routing; **never** `ib_insync` |
docs/manual/OptionsRR_CLAUDE_MANUAL.md:687:  - IBKR Market Data via ib_async (live underlying ticks/quotes)
docs/manual/OptionsRR_CLAUDE_MANUAL.md:1196:- `ib_async`. Never `ib_insync`.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:1303:Data costs separate (target ~$200/mo): ORATS Advanced Live Intraday, Unusual Whales, IBKR Market Data (live equity ticks/quotes via `ib_async`, no separate vendor). API keys in AWS Secrets Manager under `optionsr/prod/<vendor>/token` (`orats`, `unusual_whales`).
docs/handoffs/PR-E.md:41:- **Never use `ib_insync`** — always `ib_async`. (Not relevant in this PR but worth re-stating.)
docs/handoffs/PR-P_phase8.md:384:- **Broker (if any code path needs it):** `ib_async` only, never `ib_insync`.
.claude/agents/lead-infra.md:23:- Data vendors: ORATS + Unusual Whales **only**. Never Polygon, Massive, or ThetaData. Live broker integration is IBKR via `ib_async` only (never `ib_insync`).
.claude/agents/lead-runtime.md:3:description: Devs Guild Lead-Runtime — owns the LangGraph runtime nodes in src/optionsr/agents/ and broker integration via ib_async. Use to build or modify the six runtime nodes (Orchestrator, Regime, Hypothesis, Signal Research, Risk, Execution, Monitor) or anything touching IBKR order routing. Phase 8 Step 8.4 is your primary near-term task — build src/optionsr/agents/regime.py. NOT for the regime MODEL (Quants Lead-C), contracts/CI (lead-platform), or infra (lead-infra).
.claude/agents/lead-runtime.md:17:  - **Execution Agent** — slippage model + IBKR order routing via `ib_async`.
.claude/agents/lead-runtime.md:20:- Broker integration: `ib_async` only. **Never** `ib_insync`.

## pattern: interactive.?broker
### src/
### scripts/
### tests/
### configs+docs
config/costs.yaml:14:# https://www.interactivebrokers.com/en/pricing/commissions-options.php
config/costs.yaml:74:# - IBKR pricing: https://www.interactivebrokers.com/en/pricing/commissions-options.php

## pattern: intrinio
### src/
### scripts/
### tests/
### configs+docs
docs/master_plan/MASTER_PLAN_v2.md:1614:| `s3://optionsrr-intrinio-569016464204/stocks/` | `scripts/backfill_intrinio_stocks.py` | LOCK-043 |
docs/master_plan/MASTER_PLAN_v2.md:1615:| `s3://optionsrr-intrinio-569016464204/options/` | `scripts/backfill_intrinio_options.py` | LOCK-043 |
docs/master_plan/MASTER_PLAN_v2.md:1616:| `s3://optionsrr-intrinio-569016464204/indices/` | `scripts/backfill_intrinio_indices.py` | LOCK-043 |
docs/master_plan/MASTER_PLAN_v2.md:1618:| `s3://optionsrr-intrinio-569016464204/security_master/` | `scripts/backfill_intrinio_security_master.py` | LOCK-043 am-1 |
docs/master_plan/MASTER_PLAN_v2.md:1619:| `s3://optionsrr-intrinio-569016464204/fundamentals/` | `scripts/backfill_intrinio_fundamentals.py` | LOCK-043 am-1 |
docs/master_plan/MASTER_PLAN_v2.md:1620:| `data/static/intrinio_sector_allowlist.yml` | Operator PR + LOCK amendment (taxonomy_version bump) | LOCK-043 am-1 |
docs/master_plan/MASTER_PLAN_v2.md:1721:reference dataset at `s3://optionsrr-intrinio-569016464204/security_master/`,
docs/master_plan/MASTER_PLAN_v2.md:1723:`scripts/backfill_intrinio_security_master.py`. Columns include FIGI /
docs/master_plan/MASTER_PLAN_v2.md:1729:`query_intrinio.is_financial_sector` and `query_intrinio.is_real_estate_sector`.
docs/master_plan/MASTER_PLAN_v2.md:1736:`s3://optionsrr-intrinio-569016464204/fundamentals/`. Sole writer:
docs/master_plan/MASTER_PLAN_v2.md:1737:`scripts/backfill_intrinio_fundamentals.py`. **In scope:** standardized
docs/master_plan/MASTER_PLAN_v2.md:1750:**§7.11.c — Sector-allowlist YAML (binding).** `data/static/intrinio_sector_allowlist.yml`
docs/master_plan/MASTER_PLAN_v2.md:1763:at the `query_intrinio` gate level:
docs/master_plan/MASTER_PLAN_v2.md:1773:A hypothesis file that imports `query_intrinio_options` before step 2's first
docs/master_plan/MASTER_PLAN_v2.md:1774:snapshot lands, or `query_intrinio_fundamentals` before step 2 lands, fails
docs/master_plan/MASTER_PLAN_v2.md:2480:| D31 | Intrinio is the sanctioned research-time substrate at `s3://optionsrr-intrinio-569016464204` for stocks (immediate, from bulk CSV), options (immediate, via API backfill), and index series (VIX/SPX/VVIX/SKEW). | LOCK-043 §I.stocks, §I.options, §I.index | new (LOCK-043) |
docs/master_plan/MASTER_PLAN_v2.md:2482:| D33 | `query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`. | LOCK-043 §Q | new (LOCK-043) |
docs/master_plan/MASTER_PLAN_v2.md:2485:| D36 | US Security Master sanctioned as research-time canonical reference dataset at `s3://optionsrr-intrinio-…/security_master/`, snapshot-versioned by date with point-in-time integrity. Resolves the ticker→FIGI→SECURITY_ID resolution gap, K26 sector lookup precursor, and the options-universe pre-filter dependency. Sole writer: `scripts/backfill_intrinio_security_master.py`. Gate enforcement on financials/real-estate splits operates on the `(sector, industry_category, industry_group, legacy_industry_category)` quadruple via the pinned allowlists in `data/static/intrinio_sector_allowlist.yml`. | LOCK-043 am-1 §I.security_master | new (LOCK-043 am-1) |
docs/master_plan/MASTER_PLAN_v2.md:2486:| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite and a new LOCK amendment. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. Subscription gate K31 cleared at drafting (Intrinio MCP probe 2026-06-23 returned HTTP 200 on `get_standardized_financials`). | LOCK-043 am-1 §I.fundamentals | new (LOCK-043 am-1) |
docs/master_plan/MASTER_PLAN_v2.md:2505:| D56 | Intrinio permanently retired; substrate locked to ORATS + Massive-stocks + Massive-indices in `optionsrr-703-research-569016464204` | Intrinio permanently retired per operator ruling 2026-07-08 (no revival path). LOCK-043 header status → RETIRED from current `DRAFT v2`; LOCK-043 Amendment 001 → VOIDED from ACTIVE; §6 ledger currently records LOCK-043 PAUSED. The six named Intrinio artifacts — `scripts/backfill_intrinio_security_master.py`, `scripts/backfill_intrinio_indices.py`, `scripts/backfill_intrinio_fundamentals.py`, `scripts/backfill_intrinio_stocks.py`, `scripts/backfill_intrinio_options.py`, `scripts/query_intrinio.py` — plus `compute_regime_state.py` are doctrine-only references that were **never implemented in git history**; nothing needs archive beyond existing doctrine history. The only real Intrinio artifact found in history is `data/static/intrinio_sector_allowlist.yml`, not the dead `config/` path. `src/optionsr/data/query_lake.py` (21,580 B) is reaffirmed sole substrate facade for ORATS Strikes + Massive stocks + Massive indices from `s3://optionsrr-703-research-569016464204/`; affirms D38/D44, no bypass. No live market-data feed and no live-order path exist; validation is historical backtest + tastytrade cert-sandbox / Alpaca paper until MP v3. Citations: optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8; optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:3; docs/master_plan/MASTER_PLAN_v2.md:1333; optionsr_logs/memos/fugu_audit_RESCOPE_ORATS.md:14; optionsr_logs/memos/OptionsRR_BuildCampaign_RESCOPE_v2.md:56; docs/master_plan/MASTER_PLAN_v2.md:1620; src/optionsr/lib/buckets.py:13; src/optionsr/data/query_lake.py:2; docs/master_plan/MASTER_PLAN_v2.md:2469; docs/master_plan/MASTER_PLAN_v2.md:2471 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2537:| K23 | Yang-Zhang volatility indicator re-pinning against `query_intrinio` output. | Indicator library is substrate-agnostic by design; pinned tests reference fixed datasets. | **Before `compute_regime_state.py` runs for the first time on Intrinio** (gated by runtime guard). |
docs/master_plan/MASTER_PLAN_v2.md:2544:| K30 | Deferred fundamentals components under am-1: as-reported financial statements, insider transactions, 13F institutional holdings, raw 10-K/10-Q/8-K filing text, XBRL searchable notes, aggregate-by-SIC pre-rollups, FRED economic series, news, press releases. | Not on the L1–L6 critical path; storage and API rate cost without identified research demand. | A chartered hypothesis cites the deferred component as a required input. Resolution path: a new LOCK amendment registers the additional component, names a sole writer, extends `query_intrinio`, and ratifies in a single commit (no piecemeal additions). |
docs/master_plan/MASTER_PLAN_v2.md:2545:| K32 | Intrinio classification allowlists (financials + real-estate split, GICS-40/60 equivalents) pinned at am-1 ratification in `data/static/intrinio_sector_allowlist.yml` (`taxonomy_version: 1`). Allowlists: `financials_industry_categories = [Banking, Insurance, Trading]`; `real_estate_membership` predicate = `industry_group == "REIT" OR legacy_industry_category == "Real Estate"`; `financials_ticker_whitelist = [V, MA, PYPL, SPGI]` (K32-W operator-judgment for GICS-40 names Intrinio mis-buckets under Services); `intentional_exclusions = [UNH]` (health insurance, GICS-35, known gate mis-inclusion). | Intrinio may add new `industry_category` values, rename existing ones, or shift bucket boundaries between snapshots; the gate would silently re-bucket strategies if the allowlist drifted. Pinning at YAML + LOCK keeps drift observable. | A snapshot delivers an `industry_category` value not in the current allowlist, OR a chartered hypothesis cites a ticker outside the whitelist that the operator believes Intrinio mis-buckets. Each amendment bumps `taxonomy_version` in the YAML. |
docs/master_plan/MASTER_PLAN_v2.md:2596:| 2026-06-23 | LOCK-043 amendment-001 ratified (US Security Master + US Fundamentals selective scope + sector-allowlist YAML self-pin). Three commits on top of `2e9732e`: `67d843f` (ratify LOCK + YAML + manifest), `69dc88d` (YAML self-pin `pinned_at_commit: 67d843f`), `26582f0` (manifest format fix — basename-only two-column sha256sum convention restored by fugu mid-ratification). Manifest entry 149. LOCK sha256 `9af5a52cb9085431ca1b7b85a306e37cb850024465abe3acb8e592e198d44c98`. YAML sha256 `96009a05b48aee0c9c46de8d93556868efd244c9e709827f0e40c0af9c3fb9b3`. K31 cleared at drafting (Intrinio MCP probe `get_standardized_financials("AAPL-income_statement-2023-FY")` returned HTTP 200; active US Fundamentals subscription confirmed; K31 not migrated to §14.2). K32 allowlists pinned in `data/static/intrinio_sector_allowlist.yml` `taxonomy_version: 1`. D36, D37 → §14.1. K30, K32 (re-scoped), K33 → §14.2. | `26582f0` on `main`. |
docs/master_plan/MASTER_PLAN_v2.md:2629:~~D31–D35 and K19–K29 are drafted in `LOCK-043_intrinio_substrate_and_regime_service.md`
docs/master_plan/MASTER_PLAN_v2.md:2646:| D36 | US Security Master sanctioned as research-time canonical reference dataset at `s3://optionsrr-intrinio-…/security_master/`, snapshot-versioned by date, point-in-time integrity. Resolves the ticker→FIGI→SECURITY_ID resolution gap, K26 sector lookup precursor, and the options-universe pre-filter dependency. Sole writer: `scripts/backfill_intrinio_security_master.py`. | LOCK-043 am-1 §I.security_master |
docs/master_plan/MASTER_PLAN_v2.md:2647:| D37 | US Fundamentals sanctioned in *limited scope* at `s3://optionsrr-intrinio-…/fundamentals/`: standardized income/BS/CF statements, 130+ calculated ratios & metrics, company metadata (SIC, sector, industry, employees), IPO history. As-reported, insider, 13F, raw filing text, XBRL searchable notes, aggregate-by-SIC, FRED series, news, and press releases are explicitly **out of scope** under am-1; future inclusion requires a chartered hypothesis cite. Sole writer: `scripts/backfill_intrinio_fundamentals.py`. | LOCK-043 am-1 §I.fundamentals |
docs/master_plan/MASTER_PLAN_v2.md:2662:entry citing rationale; the order itself is enforced by `query_intrinio`
docs/master_plan/MASTER_PLAN_v2.md:2663:at the gate level (a hypothesis citing `query_intrinio_options` before

## pattern: optionsrr-research-lake
### src/
src/optionsr/ingest/massive_bars/paths.py:5:    s3://optionsrr-research-lake/
src/optionsr/ingest/massive_indices/paths.py:5:    s3://optionsrr-research-lake/
src/optionsr/lib/buckets.py:7:# Successor to optionsrr-research-lake (deleted 2026-07-04 00:47:52 EDT).
### scripts/
scripts/backfill_massive_indices.py:4:``s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet``.
scripts/upload_orats_bulk.py:5:``optionsrr-research-lake``, deleted 2026-07-04 — LOCK-045 am-003).
scripts/backfill_massive_bars.py:8:``s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet``
### tests/
### configs+docs
docs/runbooks/M1.1_massive_topup.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/runbooks/M1.1_massive_topup.md:9:Target bucket: `s3://optionsrr-research-lake`
docs/runbooks/M1.1_massive_topup.md:10:Bars prefix: `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`
docs/runbooks/M1.1_massive_topup.md:11:Corpactions prefix: `s3://optionsrr-research-lake/massive-stocks/corpactions/{splits,dividends}.parquet`
docs/runbooks/M1.1_massive_topup.md:12:Manifest: `s3://optionsrr-research-lake/_manifests/massive-stocks.sha256`
docs/runbooks/M1.1_massive_topup.md:45:any write, and runs `HeadBucket` on `optionsrr-research-lake`. If the bucket is
docs/runbooks/M1.1_massive_topup.md:117:aws s3 cp s3://optionsrr-research-lake/_manifests/massive-stocks.sha256 - | head
docs/runbooks/M1.1_massive_topup.md:118:aws s3 cp s3://optionsrr-research-lake/_manifests/massive-stocks.sha256 - | wc -l
docs/runbooks/M1.1_massive_topup.md:127:aws s3 ls s3://optionsrr-research-lake/massive-stocks/by-ticker/ | head -20
docs/runbooks/M1.1_massive_topup.md:131:  --bucket optionsrr-research-lake \
docs/runbooks/M1.1_massive_topup.md:136:aws s3 ls s3://optionsrr-research-lake/massive-stocks/corpactions/
docs/runbooks/M1.2_massive_indices.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/runbooks/M1.2_massive_indices.md:13:- Bucket: `s3://optionsrr-research-lake`
docs/runbooks/M1.2_massive_indices.md:28:aws s3api head-bucket --bucket optionsrr-research-lake --profile optionsrr
docs/runbooks/M1.2_massive_indices.md:104:aws s3 ls s3://optionsrr-research-lake/massive-indices/by-symbol/ --profile optionsrr | head -10
docs/runbooks/M1.2_massive_indices.md:111:  --bucket optionsrr-research-lake \
docs/runbooks/M1.2_massive_indices.md:119:aws s3 cp s3://optionsrr-research-lake/_manifests/massive-indices.sha256 - --profile optionsrr | head
docs/runbooks/M1.2_massive_indices.md:126:aws s3 ls s3://optionsrr-research-lake/massive-indices/by-symbol/ --recursive --profile optionsrr \
docs/runbooks/M1.0_orats_bulk_upload.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/runbooks/M1.0_orats_bulk_upload.md:9:Target bucket: `s3://optionsrr-research-lake`
docs/runbooks/M1.0_orats_bulk_upload.md:10:Target raw prefix: `s3://optionsrr-research-lake/orats-strikes/raw/`
docs/runbooks/M1.0_orats_bulk_upload.md:11:Manifest: `s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256`
docs/runbooks/M1.0_orats_bulk_upload.md:12:Companion docs prefix: `s3://optionsrr-research-lake/orats-strikes/_docs/`
docs/runbooks/M1.0_orats_bulk_upload.md:78:aws s3 ls s3://optionsrr-research-lake/ --region us-east-1 >/dev/null || true
docs/runbooks/M1.0_orats_bulk_upload.md:94:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:121:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:131:INFO upload_orats_bulk bucket_exists bucket=optionsrr-research-lake
docs/runbooks/M1.0_orats_bulk_upload.md:132:INFO upload_orats_bulk versioning_enabled bucket=optionsrr-research-lake
docs/runbooks/M1.0_orats_bulk_upload.md:133:INFO upload_orats_bulk public_access_block_ok bucket=optionsrr-research-lake
docs/runbooks/M1.0_orats_bulk_upload.md:134:INFO upload_orats_bulk encryption_ok bucket=optionsrr-research-lake algorithm=AES256
docs/runbooks/M1.0_orats_bulk_upload.md:151:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:181:   s3://optionsrr-research-lake/orats-strikes/_docs/ORATS_Strikes_Description_1.1.docx
docs/runbooks/M1.0_orats_bulk_upload.md:187:   s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256
docs/runbooks/M1.0_orats_bulk_upload.md:222:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:252:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:275:aws s3 ls s3://optionsrr-research-lake/orats-strikes/raw/ \
docs/runbooks/M1.0_orats_bulk_upload.md:291:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:314:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:330:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:383:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:416:S3 raw prefix: s3://optionsrr-research-lake/orats-strikes/raw/
docs/runbooks/M1.0_orats_bulk_upload.md:451:aws s3api head-bucket --bucket optionsrr-research-lake --region us-east-1
docs/runbooks/M1.0_orats_bulk_upload.md:486:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:503:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:520:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:534:  --bucket optionsrr-research-lake \
docs/runbooks/M1.0_orats_bulk_upload.md:543:  --bucket optionsrr-research-lake \
docs/master_plan/MASTER_PLAN_v2.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
docs/master_plan/MASTER_PLAN_v2.md:1334:| **LOCK-045** | **Research Lake substrate topology, facade contract, and cache freshness SLA.** Single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON, SSE-S3); IAM split (MacBook RW / Mac mini R-only); `src/optionsr/data/query_lake.py` facade is the only permitted reader; Mac mini Parquet cache (UNIVERSE_134 × last 2y) refreshed by launchd daemon, current by 08:30 ET each weekday; raw zips + transcoded per-ticker Parquet (Snappy, sorted, idempotent); earnings-aware features dropped from v1 facade (OD-A — deferred to v2 backlog). Supersedes LOCK-012 ORATS-bucket and LOCK-014 Massive-carve-out for the research-lake substrate. Ratified 2026-06-26 at `81bc4fe`; manifest entry 151. | ORATS bulk delivered 2026-06-25 + OD-A/B/C/D resolutions | ACTIVE |
docs/master_plan/MASTER_PLAN_v2.md:1705:`s3://optionsrr-research-lake/` under LOCK-045 substrate topology and accessed
docs/master_plan/MASTER_PLAN_v2.md:1809:| Raw archive | `s3://optionsrr-research-lake/orats-strikes/raw/` | Original zip (immutable, idempotent provenance manifest) | `scripts/upload_orats_bulk.py` (one-shot M1.0); daily `scripts/orats_daily_ingest.py` (M1.5) | Audit only — never read by quant code |
docs/master_plan/MASTER_PLAN_v2.md:1810:| Transcoded | `s3://optionsrr-research-lake/orats-strikes/by-ticker/{TICKER}/year=YYYY/{TICKER}_strikes_YYYY.parquet` | Per-ticker per-year Snappy Parquet, sorted by (trade_date, expiration, strike, call_put) | `scripts/transcode_orats_to_parquet.py` (M1.5, idempotent) | `src/optionsr/data/query_lake.py` facade |
docs/master_plan/MASTER_PLAN_v2.md:1928:| Index data | Massive indices PENDING (M1.2 — `backfill_massive_indices.py` sole-writer to `s3://optionsrr-research-lake/massive-indices/by-symbol/`). |
docs/master_plan/MASTER_PLAN_v2.md:1929:| Research lake (M1.x) | `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON) — substrate-prefix layout under LOCK-045: `orats-strikes/{raw,by-ticker}/`, `massive-stocks/by-ticker/`, `massive-indices/by-symbol/`. |
docs/master_plan/MASTER_PLAN_v2.md:2487:| D38 | **Research substrate v1 is locked to ORATS bulk + Massive bars + Massive indices**, hosted in single bucket `s3://optionsrr-research-lake/` (us-east-1, Intelligent-Tiering, versioning ON), accessed exclusively through `src/optionsr/data/query_lake.py` facade. Topology: S3 truth + Mac mini R-only Parquet cache (UNIVERSE_134 × last 2y) refreshed by `scripts/sync_lake_cache.py` launchd daemon to be current by 08:30 ET each weekday. No direct `boto3.client('s3')` calls permitted outside the LOCK-045 §8 allowlist. | §7.12, LOCK-045 | new (LOCK-045) |
docs/master_plan/MASTER_PLAN_v2.md:2493:| D44 | **OD-D: Single bucket + facade** — one S3 bucket `optionsrr-research-lake` (substrate-prefix isolation, not bucket-per-substrate); single `src/optionsr/data/query_lake.py` Python facade is the only permitted access path. No direct `boto3.client(s3)` outside LOCK-045 §8 allowlist (`query_lake.py`, `sync_lake_cache.py`, `backfill_massive_bars.py`, `backfill_massive_indices.py`, `transcode_orats_to_parquet.py`, `upload_orats_bulk.py`). CI guardrail enforces. | LOCK-045 §3, §6, §8 | new (LOCK-045) |
docs/master_plan/MASTER_PLAN_v2.md:2494:| D45 | **M1.0 ORATS bulk upload infra landed at `011aacd` (PR #174, merged 2026-06-26).** Upload script `scripts/upload_orats_bulk.py` + IAM bootstrap + S3 lifecycle JSON + `_manifests/orats-strikes-raw.sha256` writer. Destination prefix `s3://optionsrr-research-lake/orats-strikes/raw/`. Provenance file: `proposed_doctrine_updates.md` (drained by PR-DOC-001). Operator data upload (175 GB, 4,905 zips) tracked separately as M1.0 OPERATOR DATA todo. | §7.12, LOCK-045 §3.1, §4.1 | new (M1.0) |
docs/master_plan/MASTER_PLAN_v2.md:2495:| D46 | **M1.1 Massive equities daily-bars top-up writer landed at `0258670` (PR #175, merged 2026-06-26).** `scripts/backfill_massive_bars.py` redirected sole-writer to `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`; corpactions at `massive-stocks/corpactions/{splits,dividends}.parquet`; manifest at `_manifests/massive-stocks.sha256`; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy bucket `s3://optionsrr-massive-bars-569016464204` ORPHANED (operator decides decommission timing — separate cleanup PR). | §7.12, LOCK-045 §3.1; D11 superseded for research-lake substrate purposes | new (M1.1) |
docs/master_plan/MASTER_PLAN_v2.md:2496:| D47 | **M1.2 Massive indices sole-writer landed at `4a5cfd8` (PR #176, merged 2026-06-26).** `scripts/backfill_massive_indices.py` writes to `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; manifest at `_manifests/massive-indices.sha256`; `^` prefix preserved literally in S3 keys; vendor `I:` → universe `^` mapping via existing `optionsr.ingest.massive.pullers`; ~26 symbols across 3 tiers; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy `s3://optionsrr-data-569016464204/historical/massive/indices/` ORPHANED (not modified by this PR; future cleanup PR). | §7.12, LOCK-045 §3.1 | new (M1.2) |
docs/master_plan/MASTER_PLAN_v2.md:2498:| D49 | M1.0 ORATS bulk operator data upload complete | ORATS bulk raw upload ratified complete: 4,903 raw zips, 181,467,844,379 bytes / 169.0 GiB, 2007-01-03 → 2026-06-24, `scripts/upload_orats_bulk.py` reference run ~5h / ~85 Mbps, L21/L22 banked. Active substrate bucket is `s3://optionsrr-703-research-569016464204/`, superseding stale `optionsrr-research-lake` wording. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:326; docs/lessons.md:31; docs/lessons.md:33; optionsr_logs/archaeology/doctrine_memos/OptionsRR_ProjectLedger_2026-06-30.md:141; docs/master_plan/MASTER_PLAN_v2.md:3-6; src/optionsr/lib/buckets.py:13 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2598:| 2026-06-25 | **ORATS bulk EOD Strikes DELIVERED.** 175 GB, 4,905 zips (`ORATS_SMV_Strikes_YYYYMMDD.zip`), coverage 2007-01-03 → 2026-06-24, 39 fields per row incl. smoothSmvVol/extVol/full Greeks. Staged at `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` on MacBook Pro M3 Max. Next-day delivery cadence verified (2026-06-24 file delivered 09:04 ET 2026-06-25). Companion spec doc `ORATS Strikes Description 1.1.docx` delivered alongside. M1.0 upload to `s3://optionsrr-research-lake/orats-strikes/raw/` pending under LOCK-045 inscription. | ORATS delivery email 2026-06-25 09:04 ET |
docs/master_plan/MASTER_PLAN_v2.md:2605:| 2026-06-26 | **M1.1 Massive equities daily-bars top-up merged as PR #175 → `main@0258670`.** `scripts/backfill_massive_bars.py` redirected sole-writer to `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`. Path A storage-class assignment enforced at PutObject on bars + corpactions. M1.2 (indices) unblocked. Legacy `s3://optionsrr-massive-bars-569016464204` bucket ORPHANED. | PR #175 merge commit `0258670` on `main`. |
docs/lessons.md:134:(including `optionsrr-research-lake`, the M1.0/M1.1/M1.2 substrate). LOCK-045
docs/lessons.md:135:am-002 was ratified 2026-07-04 assuming `optionsrr-research-lake` still
docs/handoffs/PR-P_phase8.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are

## pattern: optionsrr-data-
### src/
src/optionsr/ingest/massive/paths.py:5:    s3://optionsrr-data-569016464204/historical/massive/
src/optionsr/ingest/massive/__init__.py:9:    s3://optionsrr-data-569016464204/historical/massive/indices/...
src/optionsr/ingest/massive/__init__.py:10:    s3://optionsrr-data-569016464204/historical/massive/equities/...
src/optionsr/sleeves/_regime/features.py:9:``s3://optionsrr-data-569016464204/historical/`` on 2026-05-19 post
src/optionsr/lib/persist.py:3:Mirrors research evidence to ``s3://optionsrr-data-569016464204/research_mirror/``
src/optionsr/data/historical/vix_slope.py:9:    s3://optionsrr-data-569016464204/historical/VIX/
src/optionsr/data/historical/vix_slope.py:54:    s3://optionsrr-data-569016464204/historical/{ticker}/vix_slope_{start}_{end}.parquet
src/optionsr/data/historical/uw_darkpool.py:25:  - S3:    s3://optionsrr-data-569016464204/historical/{ticker}/
src/optionsr/data/historical/__init__.py:19:S3 other data bucket: ``optionsrr-data-569016464204`` (IBKR equity bars, etc.).
src/optionsr/data/historical/uw_gex.py:29:  - S3:    s3://optionsrr-data-569016464204/historical/{ticker}/
### scripts/
scripts/backfill_massive.py:5:    s3://optionsrr-data-569016464204/historical/massive/
scripts/backfill_massive.py:183:# S3 helpers — destination bucket (optionsrr-data-*); lazy boto3 import
scripts/backfill_massive.py:188:    """Return a boto3 S3 client for the *destination* bucket (optionsrr-data-*)."""
scripts/persist/mirror_research_artifacts.py:5:``s3://optionsrr-data-569016464204/research_mirror/<hostname>/...``
### tests/
tests/lib/test_persist.py:418:        raise ConnectionError(f"Access denied: key={secret_key} bucket=optionsrr-data-123")
### configs+docs
config/universe_v2.yaml:15:#   Massive: s3://optionsrr-data-569016464204/historical/massive/indices/{^TICKER}/...
config/universe_v2.yaml:16:#            s3://optionsrr-data-569016464204/historical/massive/equities/{TICKER}/...
config/universe_v2.yaml:238:# Path: s3://optionsrr-data-569016464204/historical/massive/indices/{^TICKER}/
docs/master_plan/MASTER_PLAN_v2.md:2496:| D47 | **M1.2 Massive indices sole-writer landed at `4a5cfd8` (PR #176, merged 2026-06-26).** `scripts/backfill_massive_indices.py` writes to `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; manifest at `_manifests/massive-indices.sha256`; `^` prefix preserved literally in S3 keys; vendor `I:` → universe `^` mapping via existing `optionsr.ingest.massive.pullers`; ~26 symbols across 3 tiers; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited). Legacy `s3://optionsrr-data-569016464204/historical/massive/indices/` ORPHANED (not modified by this PR; future cleanup PR). | §7.12, LOCK-045 §3.1 | new (M1.2) |
docs/architecture/data_dictionary.md:23:| `optionsrr-data-569016464204` | underlying daily bars (equities + indices) | `historical/massive/{equities\|indices}/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_{ac}_{YYYY-MM}.parquet` |
docs/architecture/data_dictionary.md:59:## Underlying bars — `optionsrr-data-…/historical/massive/`
docs/architecture/persistence.md:36:Bucket: `s3://optionsrr-703-research-569016464204` (canonical per LOCK-045 am-003; predecessor `optionsrr-data-569016464204` deleted 2026-07-04).
docs/architecture/RESEARCH_DATA_LAKE.md:15:## `optionsrr-data-569016464204` — underlying daily bars
docs/handoffs/PR-P_phase8.md:303:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_cores_summaries_*.parquet`
docs/handoffs/PR-P_phase8.md:304:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_gex_real_*.parquet`
docs/handoffs/PR-P_phase8.md:305:- `s3://optionsrr-data-569016464204/historical/VIX/vix_slope_*.parquet`
docs/handoffs/PR-P_phase8.md:306:- Verify: `python -m optionsr.data.historical verify s3://optionsrr-data-569016464204/historical/`
docs/handoffs/PR-P_phase8.md:365:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_cores_*.parquet`
docs/handoffs/PR-P_phase8.md:366:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_gex_proxy_*.parquet`
docs/handoffs/PR-P_phase8.md:367:- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_darkpool_proxy_*.parquet`
docs/handoffs/PR-P_phase8.md:373:- `s3://optionsrr-data-569016464204/historical/SPY/` and `.../VIX/` carry the parquet files for ORATS cores+summaries, ORATS GEX proxy, and ORATS dark-pool proxy across 2010-01-01..2026-05-01.
docs/handoffs/PR-P_phase8.md:374:- Verify via: `python -m optionsr.data.historical verify s3://optionsrr-data-569016464204/historical/`.

## pattern: strategy_005
### src/
src/optionsr/agents/research/campaign_runner.py:8:- ``optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim`` (short premium)
src/optionsr/agents/research/campaign_runner.py:949:        # lives in the strategy_005 loader, NOT optionsr.data.massive (risk 3.1).
src/optionsr/agents/research/campaign_runner.py:950:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/agents/research/campaign_runner.py:966:        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
src/optionsr/agents/research/campaign_runner.py:1047:    ``bid/ask/mid_iv/delta/expir_date``. The strategy_005 / sleeve-A simulators
src/optionsr/sleeves/_bars.py:8:over the ``strategy_005`` Massive panel loader's monthly-partition cache
src/optionsr/sleeves/_bars.py:65:    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import MassiveLoadError
src/optionsr/sleeves/A/debit_vertical_sim.py:4:repo has an iron-condor sim (``strategies/strategy_005_vrp_ic_index/
src/optionsr/dashboard/backend/agents/market_data.py:14:2. IV metrics are read **directly from parquet** out of the strategy_005
src/optionsr/data/adjusted.py:20:* **RAW** (:func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`).
src/optionsr/data/adjusted.py:50:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/data/adjusted.py:298:    :func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`
### scripts/
scripts/audit_research_lake.py:55:    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:3:Runs the strategy_005 AFML pipeline END-TO-END off the **EOD S3 research
scripts/eod_backtester_greenlight.py:5:the existing ``scripts/strategy_005/run_lock_018_gate.py --live`` runner uses —
scripts/eod_backtester_greenlight.py:73:from optionsr.strategies.strategy_005_vrp_ic_index import (
scripts/eod_backtester_greenlight.py:78:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
scripts/eod_backtester_greenlight.py:81:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
scripts/eod_backtester_greenlight.py:84:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
scripts/eod_backtester_greenlight.py:87:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:634:        label_name = "strategy_005_eod_greenlight_iron_condor"
scripts/eod_backtester_greenlight.py:658:            sleeve="strategy_005_vrp_ic_index",
scripts/eod_backtester_greenlight.py:667:    # Card grade for strategy_005 is triple-stack (triple_stack in card).
scripts/sleeve_A/prewarm_chains.py:4:build_events.py) and pulls each chain via the strategy_005 chain_loader,
scripts/sleeve_A/prewarm_chains.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import load_chain
scripts/sleeve_A/run_underlying_diagnostic.py:48:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/run_beta_alpha_diagnostic.py:51:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/run_campaign.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import make_cached_chain_loader
scripts/sleeve_A/run_campaign.py:26:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import load_massive_panel
scripts/sleeve_A/run_campaign.py:27:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/build_events.py:17:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
### tests/
tests/strategies/test_strategy_005_live_panel.py:17:from optionsr.strategies.strategy_005_vrp_ic_index import live_panel
tests/strategies/test_strategy_005_live_panel.py:18:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_live_panel.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
tests/strategies/test_strategy_005_live_panel.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
tests/strategies/test_strategy_005_extractors.py:132:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:153:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:169:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:187:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:205:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:224:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:239:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:259:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:279:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_gate_smoke.py:3:Runs ``scripts/strategy_005/run_lock_018_gate.py --synthetic`` as a
tests/strategies/test_strategy_005_gate_smoke.py:26:_SCRIPT = _REPO_ROOT / "scripts" / "strategy_005" / "run_lock_018_gate.py"
tests/strategies/test_strategy_005_meta_labeler.py:8:from optionsr.strategies.strategy_005_vrp_ic_index import build_meta_labeler
tests/strategies/test_strategy_005_l1_features.py:1:"""Tests for ``strategy_005_vrp_ic_index.l1_features``.
tests/strategies/test_strategy_005_l1_features.py:15:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
tests/strategies/test_strategy_005_band_sensitivity_record.py:11:from scripts.strategy_005.band_sensitivity_sweep import (
tests/strategies/test_strategy_005_training_matrix.py:12:from optionsr.strategies.strategy_005_vrp_ic_index import (
tests/strategies/test_strategy_005_training_matrix.py:16:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:11:_CARD_PATH = _REPO_ROOT / "feature_registry" / "feature_cards" / "strategy_005_vrp_ic_index.yaml"
tests/strategies/test_strategy_005_card_runtime_consistency.py:21:    assert card["strategy_id"] == "strategy_005_vrp_ic_index"
tests/strategies/test_strategy_005_card_runtime_consistency.py:36:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:48:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:57:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:67:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:78:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:88:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:99:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_massive_loader.py:1:"""Tests for ``strategy_005_vrp_ic_index.massive_loader``.
tests/strategies/test_strategy_005_massive_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
tests/strategies/test_strategy_005_sensitivity_record.py:11:from scripts.strategy_005.sensitivity_sweep import (
tests/strategies/test_strategy_005_sensitivity_sweep.py:9:from scripts.strategy_005 import sensitivity_sweep as sweep
tests/strategies/test_strategy_005_sensitivity_sweep.py:10:from scripts.strategy_005.sensitivity_sweep import (
tests/strategies/test_strategy_005_sensitivity_sweep.py:116:    assert (tmp_path / "diagnostics" / f"strategy_005_vrp_sensitivity_{today}.json").is_file()
tests/strategies/test_strategy_005_orats_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index import orats_loader
tests/strategies/test_strategy_005_orats_loader.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
tests/strategies/test_strategy_005_orats_loader.py:23:    build_panels_for_strategy_005,
tests/strategies/test_strategy_005_orats_loader.py:147:def test_build_panels_for_strategy_005_shape(mock_orats, tmp_path: Path) -> None:
tests/strategies/test_strategy_005_orats_loader.py:151:    summaries, ivrank = build_panels_for_strategy_005(raw)
tests/strategies/test_strategy_005_orats_loader.py:168:    summ, iv = build_panels_for_strategy_005(pd.DataFrame())
tests/strategies/test_strategy_005_orats_loader.py:185:    summ, iv = build_panels_for_strategy_005(panel)
tests/strategies/test_strategy_005_primary_rule.py:37:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:49:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:61:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:72:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:83:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:93:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:110:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_band_sensitivity.py:7:from scripts.strategy_005.band_sensitivity_sweep import (
tests/dashboard/test_import_boundary.py:66:    # The canonical bar loader chain (optionsr.data.adjusted -> strategy_005
tests/dashboard/test_import_boundary.py:67:    # massive_loader) executes the strategy_005 package __init__, whose eager
tests/data/test_lake_conventions.py:66:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
### configs+docs
config/feature_slots.yml:66:  strategy_005_vrp_ic_index:
docs/master_plan/MASTER_PLAN_v2.md:1940:**There are no live strategies.** No strategy has cleared the §5 advancement gate, and none is wired into a (non-existent) L1–L6 ladder. The only strategy directory that ever held code, `strategy_005_vrp_ic_index`, was deprecated under LOCK-026 — it did not work, and the data underneath it was incomplete; it is treated as archaeology and not as a live or pending strategy.
docs/architecture/RESEARCH_DATA_LAKE.md:53:   (VRP, IC, term-structure, skew, vol-carry) — the strategy_005 VRP/IC family is

## pattern: vrp_ic
### src/
src/optionsr/agents/research/campaign_runner.py:8:- ``optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim`` (short premium)
src/optionsr/agents/research/campaign_runner.py:950:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/agents/research/campaign_runner.py:966:        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
src/optionsr/sleeves/_bars.py:65:    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import MassiveLoadError
src/optionsr/sleeves/A/debit_vertical_sim.py:4:repo has an iron-condor sim (``strategies/strategy_005_vrp_ic_index/
src/optionsr/data/adjusted.py:20:* **RAW** (:func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`).
src/optionsr/data/adjusted.py:50:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/data/adjusted.py:298:    :func:`optionsr.strategies.strategy_005_vrp_ic_index.massive_loader.load_massive_panel`
### scripts/
scripts/audit_research_lake.py:55:    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:73:from optionsr.strategies.strategy_005_vrp_ic_index import (
scripts/eod_backtester_greenlight.py:78:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
scripts/eod_backtester_greenlight.py:81:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
scripts/eod_backtester_greenlight.py:84:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
scripts/eod_backtester_greenlight.py:87:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:658:            sleeve="strategy_005_vrp_ic_index",
scripts/sleeve_A/prewarm_chains.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import load_chain
scripts/sleeve_A/run_underlying_diagnostic.py:48:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/run_beta_alpha_diagnostic.py:51:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/run_campaign.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import make_cached_chain_loader
scripts/sleeve_A/run_campaign.py:26:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import load_massive_panel
scripts/sleeve_A/run_campaign.py:27:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
scripts/sleeve_A/build_events.py:17:from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23
### tests/
tests/strategies/test_strategy_005_live_panel.py:17:from optionsr.strategies.strategy_005_vrp_ic_index import live_panel
tests/strategies/test_strategy_005_live_panel.py:18:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_live_panel.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
tests/strategies/test_strategy_005_live_panel.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
tests/strategies/test_strategy_005_extractors.py:132:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:153:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:169:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:187:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:205:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:224:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:239:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:259:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:279:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_meta_labeler.py:8:from optionsr.strategies.strategy_005_vrp_ic_index import build_meta_labeler
tests/strategies/test_strategy_005_l1_features.py:1:"""Tests for ``strategy_005_vrp_ic_index.l1_features``.
tests/strategies/test_strategy_005_l1_features.py:15:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
tests/strategies/test_strategy_005_training_matrix.py:12:from optionsr.strategies.strategy_005_vrp_ic_index import (
tests/strategies/test_strategy_005_training_matrix.py:16:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:11:_CARD_PATH = _REPO_ROOT / "feature_registry" / "feature_cards" / "strategy_005_vrp_ic_index.yaml"
tests/strategies/test_strategy_005_card_runtime_consistency.py:21:    assert card["strategy_id"] == "strategy_005_vrp_ic_index"
tests/strategies/test_strategy_005_card_runtime_consistency.py:36:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:48:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:57:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:67:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:78:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:88:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:99:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_massive_loader.py:1:"""Tests for ``strategy_005_vrp_ic_index.massive_loader``.
tests/strategies/test_strategy_005_massive_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
tests/strategies/test_strategy_005_orats_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index import orats_loader
tests/strategies/test_strategy_005_orats_loader.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
tests/strategies/test_strategy_005_primary_rule.py:37:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:49:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:61:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:72:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:83:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:93:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:110:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/data/test_lake_conventions.py:66:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
### configs+docs
config/feature_slots.yml:66:  strategy_005_vrp_ic_index:
docs/master_plan/MASTER_PLAN_v2.md:1940:**There are no live strategies.** No strategy has cleared the §5 advancement gate, and none is wired into a (non-existent) L1–L6 ladder. The only strategy directory that ever held code, `strategy_005_vrp_ic_index`, was deprecated under LOCK-026 — it did not work, and the data underneath it was incomplete; it is treated as archaeology and not as a live or pending strategy.

## pattern: iron_condor
### src/
src/optionsr/agents/research/campaign_runner.py:8:- ``optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim`` (short premium)
src/optionsr/agents/research/campaign_runner.py:75:    "iron_condor": ("_ic_sim", "_default_ic_sim"),
src/optionsr/agents/research/campaign_runner.py:766:        if spec.structure == "iron_condor":
src/optionsr/agents/research/campaign_runner.py:966:        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
src/optionsr/agents/research/campaign_runner.py:967:            simulate_iron_condor_pnl,
src/optionsr/agents/research/campaign_runner.py:970:        return simulate_iron_condor_pnl
src/optionsr/agents/research/edge_backlog.py:135:    structure: str  # "iron_condor" | "debit_vertical" | "calendar"
src/optionsr/agents/research/edge_backlog.py:279:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:461:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:497:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:532:            # PR-SIM-01: was iron_condor; the real mechanic is selling PUT premium
src/optionsr/agents/research/edge_backlog.py:609:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:627:            structure="iron_condor",
src/optionsr/agents/research/edge_backlog.py:644:            structure="iron_condor",
src/optionsr/sleeves/A/debit_vertical_sim.py:5:iron_condor_sim.py``) but **no directional option-expression sim**. This
src/optionsr/sleeves/A/debit_vertical_sim.py:12:It deliberately mirrors ``iron_condor_sim.py``'s shape: a pure pricing
src/optionsr/sleeves/_spec.py:59:        "iron_condor",
### scripts/
scripts/eod_backtester_greenlight.py:36:pipeline (``simulate_iron_condor_pnl`` →
scripts/eod_backtester_greenlight.py:37:``build_training_matrix_from_iron_condor`` → ``walk_forward`` →
scripts/eod_backtester_greenlight.py:78:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
scripts/eod_backtester_greenlight.py:79:    build_training_matrix_from_iron_condor,
scripts/eod_backtester_greenlight.py:81:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
scripts/eod_backtester_greenlight.py:82:    simulate_iron_condor_pnl,
scripts/eod_backtester_greenlight.py:263:    Output (the contract ``simulate_iron_condor_pnl`` / ``_pick_*`` consume):
scripts/eod_backtester_greenlight.py:488:    pnl_df, skips_df = simulate_iron_condor_pnl(
scripts/eod_backtester_greenlight.py:532:    matrix = build_training_matrix_from_iron_condor(panel, trigger, pnl_df)
scripts/eod_backtester_greenlight.py:634:        label_name = "strategy_005_eod_greenlight_iron_condor"
scripts/eod_backtester_greenlight.py:818:        "iron_condor_sim": {
scripts/eod_backtester_greenlight.py:876:                "skip_pct": results["iron_condor_sim"]["skip_pct"],
### tests/
tests/agents/research/test_generated_hypothesis.py:121:        "structure": "iron_condor",
tests/agents/research/test_generated_hypothesis.py:417:        structure="iron_condor",
tests/agents/research/test_generated_hypothesis.py:460:        structure="iron_condor",
tests/agents/research/test_generated_hypothesis.py:555:    assert spec.structure == "iron_condor"
tests/agents/research/test_generated_hypothesis.py:569:            structure="iron_condor",
tests/agents/research/test_edge_backlog.py:54:            "iron_condor",
tests/agents/research/test_edge_backlog.py:122:    assert spec.structure == "iron_condor"
tests/agents/research/test_edge_backlog.py:161:        structure="iron_condor",
tests/agents/research/test_dispatch_table.py:39:    assert set(_SIM_DISPATCH) == {"iron_condor", "debit_vertical", *NEW_STRUCTURES}
tests/agents/research/test_system_campaign_e2e.py:43:    "structures": ["iron_condor"],
tests/agents/research/test_system_campaign_e2e.py:113:    assert spec.primary_structure == "iron_condor"
tests/agents/research/test_reports.py:29:        params={"trigger": "cores.iv_pctile_1y > 95", "structure": "iron_condor"},
tests/agents/research/test_campaign_runner_coverage.py:61:        "structure": "iron_condor",
tests/agents/research/memo/test_composer.py:54:            "structure": "iron_condor",
tests/agents/research/memo/snapshots/full_memo.md:37:| structure | iron_condor |
tests/agents/research/test_campaign_runner_system_seam.py:39:    "structure": "iron_condor",
tests/agents/research/test_reports_upgrade.py:53:            "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:95:            "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:172:  "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:254:            "structure": "iron_condor",
tests/agents/research/test_campaign_runner_grid.py:451:        "structure": "iron_condor",
tests/agents/research/test_campaign_runner.py:41:    # EDGE-02 (iv_pctile_1y > 95, iron_condor) — runnable with a known column.
tests/agents/research/test_campaign_runner.py:150:    # EDGE-06 is iron_condor structure, dealer_flow family: gex available -> not
tests/agents/broker/test_alpaca_adapter.py:171:def _iron_condor() -> OrderSpec:
tests/agents/broker/test_alpaca_adapter.py:343:def test_four_leg_iron_condor_payload() -> None:
tests/agents/broker/test_alpaca_adapter.py:344:    payload = _build_order_payload(_iron_condor())
tests/sleeves/test_spec.py:35:    "structures": ["iron_condor", "calendar"],
tests/sleeves/test_spec.py:55:    assert spec.primary_structure == "iron_condor"
tests/sleeves/test_spec.py:171:        ({"structures": ["calendar", "iron_condor"]}, "no wired campaign engine"),
tests/sims/test_zero_dte_pricer.py:129:def test_iron_condor_converges_to_settlement_into_the_close():
### configs+docs
docs/architecture/autonomous_loop.md:130:the edge's structure by **reusing the proven simulators** — `iron_condor_sim`

## pattern: zero_dte
### src/
src/optionsr/indicators/tsp/flow_panel.py:206:    def zero_dte(cls) -> FlowPanel:
src/optionsr/lib/afml/gates.py:6:(``optionsr.sims.zero_dte_study.*``) calls the functions in this module rather
src/optionsr/data/intraday.py:305:                "run scripts/zero_dte/backfill_massive_intraday.py first"
src/optionsr/data/intraday.py:315:                "docs/zero_dte/DATA_FOUNDATION.md for the basis-risk caveat."
src/optionsr/data/intraday.py:321:                "run scripts/zero_dte/backfill_intraday.py (UW) or "
src/optionsr/sims/zero_dte_pricer.py:15:forward-capture (``scripts/zero_dte/capture_spx.py``) has something to be
src/optionsr/sims/zero_dte_pricer.py:31:``scripts/zero_dte/validate_pricer.py`` once captured chains accrue — it is NOT
src/optionsr/sims/zero_dte_costs.py:4:captured ORATS/UW 0DTE chain snapshots (`data/capture/zero_dte/chain`), with a
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:41:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:50:from optionsr.sims.zero_dte_study.oos_trial import (
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:54:from optionsr.sims.zero_dte_study.stage_a import run_stage_a
src/optionsr/sims/zero_dte_study/scoreboard.py:27:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/scoreboard.py:32:from optionsr.sims.zero_dte_study.regime import RegimeModel
src/optionsr/sims/zero_dte_study/scoreboard.py:33:from optionsr.sims.zero_dte_study.stage_a import WINDOWS
src/optionsr/sims/zero_dte_study/scoreboard.py:34:from optionsr.sims.zero_dte_study.triggers import (
src/optionsr/sims/zero_dte_study/confluence.py:33:from optionsr.sims.zero_dte_study.stage_a import WINDOWS, run_stage_a
src/optionsr/sims/zero_dte_study/confluence.py:34:from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers
src/optionsr/sims/zero_dte_study/confluence.py:36:LOGGER = logging.getLogger("optionsr.sims.zero_dte_study.confluence")
src/optionsr/sims/zero_dte_study/oos_trial.py:30:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/oos_trial.py:35:from optionsr.sims.zero_dte_study.stage_a import run_stage_a
src/optionsr/sims/zero_dte_study/oos_trial.py:36:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
src/optionsr/sims/zero_dte_study/structure_pnl.py:4:Reuses the study-1 machinery ONLY (``zero_dte_pricer`` + ``zero_dte_costs`` + the 39
src/optionsr/sims/zero_dte_study/structure_pnl.py:22:from optionsr.sims.zero_dte_costs import (
src/optionsr/sims/zero_dte_study/structure_pnl.py:28:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure, year_fraction_to_close
src/optionsr/sims/zero_dte_study/structure_pnl.py:29:from optionsr.sims.zero_dte_study.stage_b import (
src/optionsr/sims/zero_dte_study/structure_pnl.py:86:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
src/optionsr/sims/zero_dte_study/structure_pnl.py:88:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
src/optionsr/sims/zero_dte_study/stage_a.py:38:from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers
src/optionsr/sims/zero_dte_study/__init__.py:8:``scripts/zero_dte/run_signal_study.py``.
src/optionsr/sims/zero_dte_study/__init__.py:11:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/__init__.py:26:from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, StageACell, run_stage_a
src/optionsr/sims/zero_dte_study/__init__.py:27:from optionsr.sims.zero_dte_study.stage_b import (
src/optionsr/sims/zero_dte_study/__init__.py:34:from optionsr.sims.zero_dte_study.tier_f import (
src/optionsr/sims/zero_dte_study/__init__.py:40:from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers
src/optionsr/sims/zero_dte_study/excursion.py:22:from optionsr.sims.zero_dte_study.regime import RegimeModel
src/optionsr/sims/zero_dte_study/excursion.py:23:from optionsr.sims.zero_dte_study.stage_a import WINDOWS
src/optionsr/sims/zero_dte_study/stage_b.py:5:the **frozen prior-EOD ORATS smile** (`zero_dte_pricer`) + the spread-crossing
src/optionsr/sims/zero_dte_study/stage_b.py:27:from optionsr.sims.zero_dte_costs import CostModel
src/optionsr/sims/zero_dte_study/stage_b.py:28:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure, year_fraction_to_close
src/optionsr/sims/zero_dte_study/tier_f.py:58:# CAPTURE-STORE NOTE: the capture store (scripts/zero_dte/capture_spx.py) does NOT
src/optionsr/sims/zero_dte_study/tier_f.py:73:    zero_dte: float | None  # None if is_0dte column absent
src/optionsr/sims/zero_dte_study/tier_f.py:250:                zero_dte=_rolling_sum_at_last(dte0_s, w) if dte0_s is not None else None,
src/optionsr/sims/zero_dte_study/tier_f.py:987:        is_0dte = bool(record.get("is_zero_dte") or record.get("is_0dte") or False)
### scripts/
scripts/research/run_loop_cycle.py:57:_CHARTER_PATH = _REPO_ROOT / "docs" / "zero_dte" / "EDGE_RESEARCH_CHARTER.md"
scripts/zero_dte/validate_pricer.py:10:Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/validate_pricer.py
scripts/zero_dte/validate_pricer.py:20:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure
scripts/zero_dte/validate_pricer.py:22:CAPTURE = "data/capture/zero_dte"
scripts/zero_dte/validate_pricer.py:36:        print("no captured chains yet — run scripts/zero_dte/capture_spx.py first.")
scripts/zero_dte/run_excursion_exit.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_excursion_exit.py
scripts/zero_dte/run_excursion_exit.py:21:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_excursion_exit.py:28:from optionsr.sims.zero_dte_study.excursion import (
scripts/zero_dte/run_excursion_exit.py:33:from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_excursion_exit.py:34:from optionsr.sims.zero_dte_study.scoreboard import (
scripts/zero_dte/run_excursion_exit.py:38:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
scripts/zero_dte/run_excursion_exit.py:40:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_excursion_exit.py:156:    from optionsr.sims.zero_dte_study.structure_pnl import summarize, translate
scripts/zero_dte/backfill_massive_intraday.py:15:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_massive_intraday.py \
scripts/zero_dte/backfill_intraday.py:9:Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_intraday.py
scripts/zero_dte/run_nearmiss_oos.py:13:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_nearmiss_oos.py
scripts/zero_dte/run_nearmiss_oos.py:24:from optionsr.sims.zero_dte_study.nearmiss_oos import (
scripts/zero_dte/run_nearmiss_oos.py:29:from optionsr.sims.zero_dte_study.oos_trial import QUARANTINE_START
scripts/zero_dte/run_nearmiss_oos.py:31:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/capture_spx.py:5:``docs/zero_dte/CAPTURE_SETUP.md``) fires it every 30 min RTH and once at/after
scripts/zero_dte/capture_spx.py:21:Output: append-only partitioned parquet under ``data/capture/zero_dte/<table>/
scripts/zero_dte/capture_spx.py:27:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py [--eod] [--strike-pct 0.05]
scripts/zero_dte/capture_spx.py:44:LOGGER = logging.getLogger("zero_dte.capture")
scripts/zero_dte/capture_spx.py:45:ROOT = Path("data/capture/zero_dte")
scripts/zero_dte/run_delta1_momcont_oos.py:12:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_delta1_momcont_oos.py
scripts/zero_dte/run_delta1_momcont_oos.py:23:from optionsr.sims.zero_dte_study.confluence import resample_ohlcv_1m, to_indexed
scripts/zero_dte/run_delta1_momcont_oos.py:24:from optionsr.sims.zero_dte_study.oos_trial import (
scripts/zero_dte/run_delta1_momcont_oos.py:31:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/generate_trade_assistant.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_trade_assistant.py
scripts/zero_dte/generate_marketstate.py:14:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_marketstate.py
scripts/zero_dte/generate_marketstate.py:145:    from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_scoreboard.py:9:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_scoreboard.py
scripts/zero_dte/run_scoreboard.py:19:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_scoreboard.py:26:from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_scoreboard.py:27:from optionsr.sims.zero_dte_study.scoreboard import (
scripts/zero_dte/run_scoreboard.py:33:OUT_CSV = Path("optionsr_logs/zero_dte_study/indicator_scoreboard.csv")
scripts/zero_dte/run_scoreboard.py:34:OUT_MD = Path("docs/zero_dte/INDICATOR_SCOREBOARD.md")
scripts/zero_dte/generate_tos_levels.py:9:TOS once each morning (the 60-second routine is in ``docs/zero_dte/DISCRETIONARY_PLAYBOOK.md``).
scripts/zero_dte/generate_tos_levels.py:27:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py \
scripts/zero_dte/generate_tos_levels.py:44:CAPTURE_ROOT = Path("data/capture/zero_dte")
scripts/zero_dte/run_signal_study.py:6:``optionsr_logs/zero_dte_study/``, appends FAILs to ``data/cemetery.parquet``, and
scripts/zero_dte/run_signal_study.py:11:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_signal_study.py
scripts/zero_dte/run_signal_study.py:23:from optionsr.sims.zero_dte_costs import calibrate_cost_model
scripts/zero_dte/run_signal_study.py:24:from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, run_stage_a
scripts/zero_dte/run_signal_study.py:25:from optionsr.sims.zero_dte_study.stage_b import run_stage_b
scripts/zero_dte/run_signal_study.py:26:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
scripts/zero_dte/run_signal_study.py:28:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_signal_study.py:148:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
scripts/zero_dte/run_signal_study.py:150:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
scripts/zero_dte/probe_massive.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/probe_massive.py
scripts/zero_dte/verify_capture_fired.py:11:writing anything. See docs/zero_dte/CAPTURE_SETUP.md.
scripts/zero_dte/verify_capture_fired.py:13:Usage:  python scripts/zero_dte/verify_capture_fired.py [BASELINE_RUN_COUNT]
scripts/zero_dte/verify_capture_fired.py:23:MANIFEST = Path("data/capture/zero_dte/capture_manifest.json")
scripts/zero_dte/verify_capture_fired.py:54:            f"See docs/zero_dte/CAPTURE_SETUP.md. Verify with: launchctl list | grep optionsrr"
scripts/zero_dte/run_confluence_study.py:6:``optionsr_logs/zero_dte_study/``, appends Stage-B FAILs to ``data/cemetery.parquet``,
scripts/zero_dte/run_confluence_study.py:17:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_confluence_study.py
scripts/zero_dte/run_confluence_study.py:29:from optionsr.sims.zero_dte_costs import calibrate_cost_model
scripts/zero_dte/run_confluence_study.py:30:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_confluence_study.py:41:from optionsr.sims.zero_dte_study.stage_b import run_stage_b
scripts/zero_dte/run_confluence_study.py:43:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_confluence_study.py:141:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
scripts/zero_dte/run_confluence_study.py:143:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
### tests/
tests/indicators/tsp/test_flow_panel.py:232:    def test_zero_dte_preset_filters_to_0dte_only(self) -> None:
tests/indicators/tsp/test_flow_panel.py:240:        res = FlowPanel.zero_dte().compute(_frame(rows), spot=spot, as_of=TS)
tests/indicators/tsp/test_flow_panel.py:471:        res = FlowPanel.zero_dte()  # nothing is 0DTE here
tests/zero_dte/test_capture_candles.py:4:``scripts/zero_dte/capture_spx.py``: the Massive bar field mapping and the
tests/zero_dte/test_capture_candles.py:17:_CAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "capture_spx.py"
tests/zero_dte/test_generate_studies.py:12:_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte"
tests/zero_dte/test_capture_darkpool.py:3:Covers the new ``darkpool`` partition added to ``scripts/zero_dte/capture_spx.py``:
tests/zero_dte/test_capture_darkpool.py:21:_CAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "capture_spx.py"
tests/zero_dte/test_generate_tos_levels.py:1:"""Hermetic tests for scripts/zero_dte/generate_tos_levels.py.
tests/zero_dte/test_generate_tos_levels.py:20:_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "generate_tos_levels.py"
tests/sims/test_zero_dte_costs.py:8:from optionsr.sims.zero_dte_costs import TICK, CostModel, calibrate_cost_model
tests/sims/test_zero_dte_pricer.py:16:from optionsr.sims.zero_dte_pricer import (
tests/sims/zero_dte_study/test_excursion_exit.py:16:from optionsr.sims.zero_dte_pricer import Smile, price_structure, year_fraction_to_close
tests/sims/zero_dte_study/test_excursion_exit.py:17:from optionsr.sims.zero_dte_study.excursion import (
tests/sims/zero_dte_study/test_excursion_exit.py:21:from optionsr.sims.zero_dte_study.structure_pnl import (
tests/sims/zero_dte_study/test_tier_f.py:15:from optionsr.sims.zero_dte_study.tier_f import (
tests/sims/zero_dte_study/test_tier_f.py:227:        assert line.zero_dte is not None
tests/sims/zero_dte_study/test_tier_f.py:232:        assert result.windows[0].zero_dte is None
tests/sims/zero_dte_study/test_tier_f.py:801:        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw
tests/sims/zero_dte_study/test_tier_f.py:814:                            "is_zero_dte": True,
tests/sims/zero_dte_study/test_tier_f.py:826:        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw
tests/sims/zero_dte_study/test_tier_f.py:838:        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw
tests/sims/zero_dte_study/test_tier_f.py:859:        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw
tests/sims/zero_dte_study/test_tier_f.py:880:        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw
tests/sims/zero_dte_study/test_tier_f.py:902:        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw
tests/sims/zero_dte_study/test_stage_a.py:14:from optionsr.sims.zero_dte_study.stage_a import (
tests/sims/zero_dte_study/test_oos_trial.py:17:from optionsr.sims.zero_dte_study.oos_trial import (
tests/sims/zero_dte_study/test_stage_b.py:11:from optionsr.sims.zero_dte_costs import CostModel
tests/sims/zero_dte_study/test_stage_b.py:12:from optionsr.sims.zero_dte_pricer import Smile
tests/sims/zero_dte_study/test_stage_b.py:13:from optionsr.sims.zero_dte_study.stage_b import (
tests/sims/zero_dte_study/test_nearmiss_oos.py:17:from optionsr.sims.zero_dte_study.nearmiss_oos import (
tests/sims/zero_dte_study/test_nearmiss_oos.py:27:from optionsr.sims.zero_dte_study.oos_trial import QUARANTINE_START
tests/sims/zero_dte_study/test_nearmiss_oos.py:179:    from optionsr.sims.zero_dte_study.confluence import resample_ohlcv_1m, to_indexed
tests/sims/zero_dte_study/test_nearmiss_oos.py:180:    from optionsr.sims.zero_dte_study.nearmiss_oos import FRAME_MIN
tests/sims/zero_dte_study/test_confluence.py:18:from optionsr.sims.zero_dte_study.confluence import (
tests/sims/zero_dte_study/test_confluence.py:32:from optionsr.sims.zero_dte_study.stage_a import WINDOWS
tests/sims/zero_dte_study/test_confluence.py:33:from optionsr.sims.zero_dte_study.triggers import TriggerSignals
tests/sims/zero_dte_study/test_scoreboard.py:17:from optionsr.sims.zero_dte_study.confluence import _hold_excursion
tests/sims/zero_dte_study/test_scoreboard.py:18:from optionsr.sims.zero_dte_study.regime import (
tests/sims/zero_dte_study/test_scoreboard.py:26:from optionsr.sims.zero_dte_study.scoreboard import (
tests/sims/zero_dte_study/test_scoreboard.py:119:        from optionsr.sims.zero_dte_study.regime import trend_bin as tb
### configs+docs
docs/master_plan/MASTER_PLAN_v2.md:425:Today there is one charter file, `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`
docs/master_plan/MASTER_PLAN_v2.md:454:| `docs/charters/EDGE_CHARTER_H0_0DTE.md` | Renamed from existing zero_dte file; remains data-blocked until H0 substrate exists | EXISTS (needs rename + scope-trim) |
docs/master_plan/QuantArmyCharter_v1_1.md:172:| `docs/charters/EDGE_CHARTER_H0_0DTE.md` | Renamed from existing `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`; remains data-blocked until H0 substrate exists | EXISTS (needs rename + scope-trim) |
docs/master_plan/QuantArmyCharter_v1_1.md:309:| 0DTE-only charter coupling | `docs/zero_dte/EDGE_RESEARCH_CHARTER.md` as sole charter | Replaced by 5-file charter system (§4) |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:132:   PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:313:| Levels generator | Daily KDE S/R + flip/walls/max-pain → dated `.ts` + CSV | `PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:314:| `OptionsRR_MarketState` | Layer-1 regime header (regenerate when cuts/date change) | `scripts/zero_dte/generate_marketstate.py` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:315:| `OptionsRR_TradeAssistant` | Entry → target/stop lines + minute counters + alerts | `scripts/zero_dte/generate_trade_assistant.py` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:317:| Indicator scoreboard | Per-regime descriptive rankings (29,450 cells) | `docs/zero_dte/INDICATOR_SCOREBOARD.md` + CSV |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:318:| Exit playbook | The §5 pages in full detail | `docs/zero_dte/EXIT_PLAYBOOK.md` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:319:| Chart loadout | Exact keep/remove lists per chart | `docs/zero_dte/CHART_LOADOUT.md` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:320:| Daily driver | The one-page routine | `docs/zero_dte/DAILY_DRIVER.md` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:59:   `PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py`
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:57:(`docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md` §5). These overlays are **Tier-F and
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:104:**1-tick ($0.05) per-leg-per-side floor** (`src/optionsr/sims/zero_dte_costs.py`, LOCK-005
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:120:PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py   # --as-of YYYY-MM-DD optional
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:177:  (`optionsr.sims.zero_dte_study.tier_f`) alongside the week's `trades.csv` rows, and re-tally
docs/zero_dte/DAILY_DRIVER.md:107:PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py   # --as-of YYYY-MM-DD optional
docs/zero_dte/DATA_FOUNDATION.md:46:    `scripts/zero_dte/backfill_massive_intraday.py`. Store layout:
docs/zero_dte/DATA_FOUNDATION.md:86:`scripts/zero_dte/capture_spx.py` (see `CAPTURE_SETUP.md`) appends, per snapshot:
docs/zero_dte/DATA_FOUNDATION.md:90:close. Append-only partitioned parquet under `data/capture/zero_dte/<table>/
docs/zero_dte/DATA_FOUNDATION.md:113:2. **0DTE option pricing → frozen prior-EOD smile** (`optionsr.sims.zero_dte_pricer`).
docs/zero_dte/DATA_FOUNDATION.md:123:`scripts/zero_dte/validate_pricer.py` reprices captured legs with the frozen
docs/zero_dte/CAPTURE_SETUP.md:3:`scripts/zero_dte/capture_spx.py` captures **one snapshot per invocation**. The scheduler
docs/zero_dte/CAPTURE_SETUP.md:17:> (`data/capture/zero_dte/capture_manifest.json` → `clock_start`). The scheduler keeps it
docs/zero_dte/CAPTURE_SETUP.md:68:cp scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist ~/Library/LaunchAgents/
docs/zero_dte/CAPTURE_SETUP.md:69:cp scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist      ~/Library/LaunchAgents/
docs/zero_dte/CAPTURE_SETUP.md:81:PYTHONPATH=src .venv/bin/python -c "import json;m=json.load(open('data/capture/zero_dte/capture_manifest.json'));print('runs',len(m['runs']),'last',m['last_run'])"
docs/zero_dte/CAPTURE_SETUP.md:100:cp scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist ~/Library/LaunchAgents/
docs/zero_dte/CAPTURE_SETUP.md:112:# 30,0 10-15 * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py            >> ...
docs/zero_dte/CAPTURE_SETUP.md:113:# 30   9     * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py            >> ...
docs/zero_dte/CAPTURE_SETUP.md:114:# 5    16    * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py --eod      >> ...
docs/zero_dte/CAPTURE_SETUP.md:117:`scripts/zero_dte/verify_capture_fired.py [BASELINE]` is a stdlib-only self-test that reads the
docs/zero_dte/CAPTURE_SETUP.md:126:data/capture/zero_dte/
docs/zero_dte/CAPTURE_SETUP.md:136:The GEX + chain partitions feed `scripts/zero_dte/generate_tos_levels.py`, which derives the
docs/zero_dte/CAPTURE_SETUP.md:138:levels study — see `docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`.
docs/zero_dte/CAPTURE_SETUP.md:141:`scripts/zero_dte/backfill_massive_intraday.py` → `data/cache/intraday_massive/`, read via
docs/zero_dte/CAPTURE_SETUP.md:156:PYTHONPATH=src .venv/bin/python -c "import json; m=json.load(open('data/capture/zero_dte/capture_manifest.json')); print('clock_start', m['clock_start'], '| runs', len(m['runs']), '| last', m['last_run'])"
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:34:| **UW (probed + docs)** | Market/sector/ETF Tide (net ask-side − bid-side premium, 1m); Net Prem Ticks (per-ticker, incl. `net_delta`); **greek-flow** (`/stock/{t}/greek-flow[,/{expiry}]`: per-minute dir delta/vega flow = HIRO-equivalent, pre-aggregated); **spot-exposures** (1-min GEX/VEX/CEX, OI- *and* volume- *and* directionalized-volume-based); GEX by strike/expiry (+charm/vanna); zero-dte net flow; flow alerts (sweep/floor/rules); per-trade tape w/ side tags; OI change; max pain; dark pool | GEX assumption **dealers short calls, long puts** (opposite of SpotGamma's index DDOI — documented disagreement worth remembering); side = bid/ask proximity, mid excluded | `/zero-dte` dashboard; `expiration=zero_dte` filter; per-expiry greek flow & spot-GEX; ticker GEX page shows a **"Volatility Regime: Dampening/Amplifying" badge + closest-levels-by-proximity + 0DTE GEX share + gamma decay ladder** (the guidance pattern to copy) |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:83:`net-flow/expiry?expiration=zero_dte`; `flow-per-strike-intraday`; `oi-change`.
docs/lessons.md:75:~80 phantom ` 2.`-suffixed sibling files including source, `__pycache__`, parked code, and `data/capture/zero_dte/gex/date=2026-06-08 2.parquet` (real data). Root cause: iCloud sync collision resolution. `.gitignore` guard staged in `stash@{0}`. Long-term cure is moving the repo out of `~/Documents/`.

## pattern: 0dte
### src/
src/optionsr/indicators/tsp/flow_panel.py:132:    include_0dte: bool = False
src/optionsr/indicators/tsp/flow_panel.py:212:        return cls(FlowPanelParams(min_dte=0, max_dte=0, include_0dte=True))
src/optionsr/indicators/tsp/flow_panel.py:332:        is_0dte = dte_round == 0
src/optionsr/indicators/tsp/flow_panel.py:333:        if not p.include_0dte:
src/optionsr/indicators/tsp/flow_panel.py:334:            keep &= ~is_0dte
src/optionsr/indicators/tsp/flow_panel.py:490:            "include_0dte": p.include_0dte,
src/optionsr/sleeves/H0/__init__.py:7:Each system lives in its own subpackage (e.g. ``H0/0dte_dir/``) added by its
src/optionsr/sims/zero_dte_study/structure_pnl.py:37:_SMILE_CACHE = Path("data/cache/orats_0dte_smiles")
src/optionsr/sims/zero_dte_study/stage_b.py:11:and cached to ``data/cache/orats_0dte_smiles/`` (gitignored). `ORATS_BASE_URL` is
src/optionsr/sims/zero_dte_study/stage_b.py:30:_SMILE_CACHE = Path("data/cache/orats_0dte_smiles")
src/optionsr/sims/zero_dte_study/tier_f.py:73:    zero_dte: float | None  # None if is_0dte column absent
src/optionsr/sims/zero_dte_study/tier_f.py:199:            Optional columns: ``is_0dte`` (bool), ``right`` ('C'/'P').
src/optionsr/sims/zero_dte_study/tier_f.py:225:    has_0dte = "is_0dte" in df.columns
src/optionsr/sims/zero_dte_study/tier_f.py:240:    dte0_s = _make_ts_series(df["is_0dte"].astype(bool)) if has_0dte else None
src/optionsr/sims/zero_dte_study/tier_f.py:919:        timestamp, side_sign, delta, size, spot, [is_0dte], [right]
src/optionsr/sims/zero_dte_study/tier_f.py:933:        ``spot``, ``is_0dte``.  Empty DataFrame if the endpoint returns no rows.
src/optionsr/sims/zero_dte_study/tier_f.py:968:        return pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"])
src/optionsr/sims/zero_dte_study/tier_f.py:987:        is_0dte = bool(record.get("is_zero_dte") or record.get("is_0dte") or False)
src/optionsr/sims/zero_dte_study/tier_f.py:1009:                "is_0dte": is_0dte,
src/optionsr/sims/zero_dte_study/tier_f.py:1014:        return pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"])
### scripts/
scripts/zero_dte/run_nearmiss_oos.py:47:            f"0dte_nearmiss_{c['indicator']}_{c['frame']}_{c['direction']}_"
scripts/zero_dte/run_delta1_momcont_oos.py:43:        sid = f"0dte_delta1_MomentumContinuation_15m_OPEN_long_cell{c['cell']}_hold{c['hold_min']}"
scripts/zero_dte/run_signal_study.py:107:            f"0dte_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
scripts/zero_dte/run_confluence_study.py:197:        sid = f"0dte_conf_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
### tests/
tests/indicators/tsp/test_flow_panel.py:232:    def test_zero_dte_preset_filters_to_0dte_only(self) -> None:
tests/indicators/tsp/test_flow_panel.py:248:    def test_default_preset_drops_0dte(self) -> None:
tests/signals/S_IV/conftest.py:67:    return _load_fixture("strikes_SPY_30dte.json")
tests/signals/S_IV/test_features_compute.py:148:def test_f5_smirk_30dte(strikes_payload: dict) -> None:
tests/fixtures/lake/_build_synthetic_lake.py:9:``tests/signals/S_IV/fixtures/strikes_SPY_30dte.json`` (smvVol, extSmvVol,
tests/sims/zero_dte_study/test_tier_f.py:42:    is_0dte: list[bool] | None = None,
tests/sims/zero_dte_study/test_tier_f.py:54:    if is_0dte is not None:
tests/sims/zero_dte_study/test_tier_f.py:55:        data["is_0dte"] = is_0dte
tests/sims/zero_dte_study/test_tier_f.py:221:    def test_0dte_line_when_column_present(self) -> None:
tests/sims/zero_dte_study/test_tier_f.py:223:        df = _make_flow_df(n_rows=n, is_0dte=[True] * 5 + [False] * 5)
tests/sims/zero_dte_study/test_tier_f.py:229:    def test_0dte_line_absent_when_column_missing(self) -> None:
tests/sims/zero_dte_study/test_tier_f.py:769:            is_0dte=[True] * 20 + [False] * 15,
tests/sims/zero_dte_study/test_tier_f.py:823:        assert result["is_0dte"].iloc[0] == True  # noqa: E712 — numpy.bool_ is not `True` identity
tests/sims/zero_dte_study/test_tier_f.py:898:        for col in ["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"]:
### configs+docs
docs/indicators/originals/ORIGINALS_simplertrading.md:9:be a setting or a better combination to have edge trading 0dte but of course I dont want
docs/sleeves/catalog.md:75:  H0/   0dte_dir/  0dte_pc/  momo_intraday/  tm_expert/
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:299:  delta1_spy/delta1_mes/0dte_call/0dte_vertical/skip; `notes` carries the regime page,
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:167:  | `structure` | `delta1_spy` / `delta1_mes` / `0dte_call` / `0dte_vertical` / `skip` |
docs/zero_dte/DAILY_DRIVER.md:175:- `structure`: `delta1_spy` / `delta1_mes` / `0dte_call` / `0dte_vertical` / `skip`

## pattern: agents/swarm
### src/
src/optionsr/agents/research/autoroute.py:83:    "`agents/swarm/**`",
src/optionsr/agents/research/autoroute.py:611:        "- No edits to `lib/afml/**`, `models/registry.yaml`, `agents/swarm/**`, or `infra/**`."
src/optionsr/agents/swarm/guild_check.py:42:# repo root = .../<repo>/src/optionsr/agents/swarm/guild_check.py -> parents[4]
### scripts/
### tests/
tests/swarm/test_guild_check.py:17:        ("lead-a", "src/optionsr/agents/swarm/queue.py", False),  # Quants deny agents/**
tests/swarm/test_guild_check.py:21:        ("lead-platform", "src/optionsr/agents/swarm/queue.py", True),  # carve-out
tests/swarm/test_guild_check.py:24:        ("lead-runtime", "src/optionsr/agents/swarm/queue.py", False),  # swarm = platform
tests/swarm/test_allowlists_match_claude_md.py:76:    # The agents/swarm carve-out is intentionally NOT in CLAUDE.md; it must live
tests/swarm/test_allowlists_match_claude_md.py:80:    assert "src/optionsr/agents/swarm/**" in carve
tests/swarm/test_allowlists_match_claude_md.py:81:    assert not _claude_has("src/optionsr/agents/swarm/**")  # genuinely an addition
tests/fixtures/autoroute/expected_PR-AUTO-CAMP-14b3bce9484748dc.md:53:- `agents/swarm/**`
tests/fixtures/autoroute/expected_PR-AUTO-CAMP-14b3bce9484748dc.md:60:- No edits to `lib/afml/**`, `models/registry.yaml`, `agents/swarm/**`, or `infra/**`.
### configs+docs
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:35:| A | Quants Lead-A/B/C autonomous spawn | ❌ | No `src/optionsr/agents/swarm/` orchestrator; today's "Lead" is one Claude Code session played by hand |
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:74:Build `src/optionsr/agents/swarm/` per the spec:
docs/architecture/swarm_runbook.md:17:| WorkOrder schema | `src/optionsr/agents/swarm/work_order.py` |
docs/architecture/swarm_runbook.md:18:| File queue (+ `HASHLOG.txt`) | `src/optionsr/agents/swarm/queue.py` → `optionsr_logs/work_orders/` |
docs/architecture/swarm_runbook.md:19:| Lead launcher | `src/optionsr/agents/swarm/launcher.py` |
docs/architecture/swarm_runbook.md:20:| Guild allow-list matcher | `src/optionsr/agents/swarm/guild_check.py` |
docs/architecture/swarm_runbook.md:30:owns the swarm package (`agents/swarm`, a documented **carve-out**).
.claude/guild_allowlists.yaml:52:      - "src/optionsr/agents/swarm/**"
.claude/guild_allowlists.yaml:74:      - "src/optionsr/agents/swarm/**"      # swarm infra = Lead-Platform (carve-out)

## pattern: guild
### src/
src/optionsr/agents/swarm/queue.py:12:guild may claim its order.
src/optionsr/agents/swarm/queue.py:49:    """A guild tried to claim a WorkOrder routed to a different guild."""
src/optionsr/agents/swarm/queue.py:101:    def peek(self, guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:102:        """The oldest still-``queued`` order (optionally for one guild), or None.
src/optionsr/agents/swarm/queue.py:114:            if guild is not None and wo.guild != guild:
src/optionsr/agents/swarm/queue.py:123:        """Atomically claim a queued order for ``owner`` (its guild).
src/optionsr/agents/swarm/queue.py:125:        Raises :class:`GuildMismatchError` if ``owner`` is not the order's guild,
src/optionsr/agents/swarm/queue.py:130:        if owner != wo.guild:
src/optionsr/agents/swarm/queue.py:132:                f"{owner!r} may not claim WorkOrder {work_order_id} routed to {wo.guild!r}"
src/optionsr/agents/swarm/queue.py:163:        A guild that hits an allow-list wall self-reports here with a
src/optionsr/agents/swarm/queue.py:164:        ``requires_other_guild`` reason rather than touching foreign paths.
src/optionsr/agents/swarm/queue.py:184:def peek(guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:185:    return _DEFAULT.peek(guild)
src/optionsr/agents/swarm/dispatch.py:3:Polls the WorkOrder queue and spawns a Lead for each unclaimed order whose guild
src/optionsr/agents/swarm/dispatch.py:4:is free (≤ 1 Lead per guild). Everything is logged to
src/optionsr/agents/swarm/dispatch.py:77:    """Return True if the guild lock at *lock* is stale.
src/optionsr/agents/swarm/dispatch.py:123:def _guild_busy(
src/optionsr/agents/swarm/dispatch.py:124:    guild: str,
src/optionsr/agents/swarm/dispatch.py:130:    """Return True iff a live guild lock exists for *guild*.
src/optionsr/agents/swarm/dispatch.py:135:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/dispatch.py:153:                correlation_id=guild,
src/optionsr/agents/swarm/dispatch.py:154:                guild=guild,
src/optionsr/agents/swarm/dispatch.py:173:    """One dispatch pass: for each free guild, claim+spawn its oldest queued order.
src/optionsr/agents/swarm/dispatch.py:184:    for guild in GUILDS:
src/optionsr/agents/swarm/dispatch.py:185:        if _guild_busy(guild, lock_dir, log_path=log_path):
src/optionsr/agents/swarm/dispatch.py:187:        wo = q.peek(guild)
src/optionsr/agents/swarm/dispatch.py:191:            result = spawn(guild, wo.id, worktree_root=worktree_root, queue=q, dry_run=dry_run)
src/optionsr/agents/swarm/dispatch.py:196:            _log(f"{now} DRY dispatch {guild} {wo.id}: {result.command_preview()}", log_path)
src/optionsr/agents/swarm/dispatch.py:198:            _log(f"{now} dispatch {guild} {wo.id}", log_path)
src/optionsr/agents/swarm/__init__.py:5:works inside its own git worktree under a per-guild path allow-list (enforced by
src/optionsr/agents/swarm/__init__.py:6:``.claude/hooks/guild-check.sh``), and opens a PR — **never** self-merging.
src/optionsr/agents/swarm/__init__.py:9:launcher, and the guild-allow-list checker. Wiring the research loop to *emit*
src/optionsr/agents/swarm/spawn.py:42:        wo.guild,
src/optionsr/agents/swarm/spawn.py:61:    queue.claim(wo.id, wo.guild)
src/optionsr/agents/swarm/spawn.py:62:    print(f"spawned {wo.guild} Lead for {wo.id} (pid {result.pid})")
src/optionsr/agents/swarm/work_order.py:29:# The six swarm guild identities. lead-a/b/c are the Quants sub-leads (they share
src/optionsr/agents/swarm/work_order.py:31:# are the Devs leads. Mirrored in ``.claude/guild_allowlists.yaml``.
src/optionsr/agents/swarm/work_order.py:66:    """One unit of swarm work, routed to exactly one guild.
src/optionsr/agents/swarm/work_order.py:68:    ``owner_lead`` MUST equal ``guild`` (the lead that owns a guild *is* that
src/optionsr/agents/swarm/work_order.py:69:    guild for routing purposes); a mismatch is a construction error. ``result``
src/optionsr/agents/swarm/work_order.py:79:    guild: Guild
src/optionsr/agents/swarm/work_order.py:89:    def _owner_matches_guild(self) -> WorkOrder:
src/optionsr/agents/swarm/work_order.py:90:        if self.owner_lead != self.guild:
src/optionsr/agents/swarm/work_order.py:92:                f"owner_lead {self.owner_lead!r} must match guild {self.guild!r}"
src/optionsr/agents/swarm/work_order.py:103:        field, wrong type, or owner/guild mismatch."""
src/optionsr/agents/swarm/launcher.py:1:"""Spawn a guild Lead as an autonomous Claude Code subprocess.
src/optionsr/agents/swarm/launcher.py:4:- ``ACTIVE_GUILD`` exported (the guild hook reads it),
src/optionsr/agents/swarm/launcher.py:8:  self-merge", and the requires-other-guild escape hatch.
src/optionsr/agents/swarm/launcher.py:10:Concurrency: ≤ 1 Lead per guild (an ``O_EXCL`` lock under
src/optionsr/agents/swarm/launcher.py:11:``optionsr_logs/work_orders/_locks/<guild>.lock``).
src/optionsr/agents/swarm/launcher.py:28:from optionsr.agents.swarm.guild_check import load_allowlists
src/optionsr/agents/swarm/launcher.py:41:_GUILD_HOOK = _REPO_ROOT / ".claude" / "hooks" / "guild-check.sh"
src/optionsr/agents/swarm/launcher.py:86:# the per-worktree guild-check.sh hook gates pre-commit/pre-push by allowlist,
src/optionsr/agents/swarm/launcher.py:92:    """A Lead for this guild is already active (the guild lock is held)."""
src/optionsr/agents/swarm/launcher.py:99:    guild: str
src/optionsr/agents/swarm/launcher.py:113:def _guild_role(guild: str, allowlists: dict[str, dict[str, object]]) -> str:
src/optionsr/agents/swarm/launcher.py:114:    spec = allowlists.get(guild, {})
src/optionsr/agents/swarm/launcher.py:116:    return str(role) if role else guild
src/optionsr/agents/swarm/launcher.py:120:    guild: str, wo: WorkOrder, allowlists: dict[str, dict[str, object]] | None = None
src/optionsr/agents/swarm/launcher.py:122:    """The guild-pinning system prompt (A1.2 + the A1.4 no-merge clause)."""
src/optionsr/agents/swarm/launcher.py:124:    if guild not in al:
src/optionsr/agents/swarm/launcher.py:125:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:126:    spec = al[guild]
src/optionsr/agents/swarm/launcher.py:129:    role = _guild_role(guild, al)
src/optionsr/agents/swarm/launcher.py:134:            f"You are {guild} ({role}), an autonomous Lead in the OptionsRR build swarm.",
src/optionsr/agents/swarm/launcher.py:149:            f"   optionsr.agents.swarm.queue.fail({wo.id!r}, 'requires_other_guild: <path> -> <guild>')",
src/optionsr/agents/swarm/launcher.py:150:            "   and state which guild must take it.",
src/optionsr/agents/swarm/launcher.py:187:    guild: str,
src/optionsr/agents/swarm/launcher.py:199:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:200:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:201:    system_prompt = build_system_prompt(guild, wo, allowlists)
src/optionsr/agents/swarm/launcher.py:220:    env["ACTIVE_GUILD"] = guild  # the hook reads this
src/optionsr/agents/swarm/launcher.py:230:        guild=guild,
src/optionsr/agents/swarm/launcher.py:244:def _acquire_guild_lock(guild: str, lock_dir: Path, work_order_id: str = "") -> Path:
src/optionsr/agents/swarm/launcher.py:246:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/launcher.py:257:        raise GuildBusyError(f"a {guild} Lead is already active ({lock})") from exc
src/optionsr/agents/swarm/launcher.py:277:def _install_guild_hook(worktree: Path) -> None:
src/optionsr/agents/swarm/launcher.py:278:    """Install the guild hook as the worktree's pre-commit/pre-push (worktree-scoped).
src/optionsr/agents/swarm/launcher.py:306:    guild: str,
src/optionsr/agents/swarm/launcher.py:320:    spawned); otherwise acquires the guild lock, creates the worktree, installs
src/optionsr/agents/swarm/launcher.py:323:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:324:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:328:    worktree = Path(worktree_root) / f"lead-{guild}-{short}"
src/optionsr/agents/swarm/launcher.py:329:    branch = f"lead/{guild}/{short}"
src/optionsr/agents/swarm/launcher.py:332:        guild,
src/optionsr/agents/swarm/launcher.py:343:    _acquire_guild_lock(guild, q.root / "_locks", wo.id)
src/optionsr/agents/swarm/launcher.py:345:    _install_guild_hook(worktree)
src/optionsr/agents/swarm/guild_check.py:1:"""Per-guild path allow-list enforcement (the swarm firewall).
src/optionsr/agents/swarm/guild_check.py:3:A spawned Lead runs with ``ACTIVE_GUILD`` set; ``.claude/hooks/guild-check.sh``
src/optionsr/agents/swarm/guild_check.py:14:    python -m optionsr.agents.swarm.guild_check [PATH ...]        # explicit paths
src/optionsr/agents/swarm/guild_check.py:15:    python -m optionsr.agents.swarm.guild_check --staged          # git diff --cached
src/optionsr/agents/swarm/guild_check.py:16:    python -m optionsr.agents.swarm.guild_check --push [BASE]      # vs origin/main
src/optionsr/agents/swarm/guild_check.py:18:Exit 0 = all changed paths allowed; exit 1 = a violation (or no/unknown guild).
src/optionsr/agents/swarm/guild_check.py:42:# repo root = .../<repo>/src/optionsr/agents/swarm/guild_check.py -> parents[4]
src/optionsr/agents/swarm/guild_check.py:52:    return _REPO_ROOT / ".claude" / "guild_allowlists.yaml"
src/optionsr/agents/swarm/guild_check.py:58:    guilds = data.get("guilds", {})
src/optionsr/agents/swarm/guild_check.py:59:    if not isinstance(guilds, dict):
src/optionsr/agents/swarm/guild_check.py:60:        raise ValueError(f"{path_str}: top-level 'guilds' mapping missing or malformed")
src/optionsr/agents/swarm/guild_check.py:61:    return guilds
src/optionsr/agents/swarm/guild_check.py:65:    """Load and cache the guild → {allow, deny, carveouts} mapping."""
src/optionsr/agents/swarm/guild_check.py:98:def is_allowed(path: str, guild_spec: dict[str, Any]) -> bool:
src/optionsr/agents/swarm/guild_check.py:100:    allow = list(guild_spec.get("allow", [])) + list(guild_spec.get("carveouts", []))
src/optionsr/agents/swarm/guild_check.py:101:    deny = list(guild_spec.get("deny", []))
src/optionsr/agents/swarm/guild_check.py:108:    guild: str, paths: list[str], allowlists: GuildAllowlists | None = None
src/optionsr/agents/swarm/guild_check.py:110:    """Return the subset of ``paths`` the ``guild`` may NOT write. Raises
src/optionsr/agents/swarm/guild_check.py:111:    ``KeyError`` for an unknown guild (the caller maps that to a hard fail)."""
src/optionsr/agents/swarm/guild_check.py:113:    if guild not in al:
src/optionsr/agents/swarm/guild_check.py:114:        raise KeyError(guild)
src/optionsr/agents/swarm/guild_check.py:115:    spec = al[guild]
src/optionsr/agents/swarm/guild_check.py:129:    parser = argparse.ArgumentParser(prog="guild-check", description=__doc__)
src/optionsr/agents/swarm/guild_check.py:134:    parser.add_argument("--allowlists", default=None, help="override guild_allowlists.yaml path")
src/optionsr/agents/swarm/guild_check.py:137:    guild = os.environ.get("ACTIVE_GUILD", "").strip()
src/optionsr/agents/swarm/guild_check.py:138:    if not guild:
src/optionsr/agents/swarm/guild_check.py:143:    if guild not in allowlists:
src/optionsr/agents/swarm/guild_check.py:145:            f"BLOCKED: ACTIVE_GUILD={guild} is not a known guild (closed-by-default)",
src/optionsr/agents/swarm/guild_check.py:155:    bad = violations_for(guild, paths, allowlists)
src/optionsr/agents/swarm/guild_check.py:158:            print(f"BLOCKED: guild={guild} attempted to write {p}", file=sys.stderr)
src/optionsr/agents/monitor.py:66:    ``agents/`` can use ``isinstance`` checks without cross-guild contract
### scripts/
scripts/swarm/clear_stale_locks.py:2:"""Operator utility: list and remove stale guild locks.
scripts/swarm/clear_stale_locks.py:4:Stale locks are guild concurrency locks
scripts/swarm/clear_stale_locks.py:5:(``optionsr_logs/work_orders/_locks/<guild>.lock``) that are either:
scripts/swarm/clear_stale_locks.py:42:    """Return (is_stale, reason) for a guild lock file."""
scripts/swarm/clear_stale_locks.py:80:        description="List and optionally remove stale swarm guild locks.",
scripts/swarm/clear_stale_locks.py:86:        help=f"Directory containing guild .lock files (default: {_DEFAULT_LOCK_DIR})",
scripts/swarm/clear_stale_locks.py:117:        # Only inspect guild locks (e.g. lead-a.lock), not wo-<id>.lock claim locks.
scripts/swarm/clear_stale_locks.py:133:        print("no stale guild locks found")
### tests/
tests/swarm/test_dispatch.py:18:    _guild_busy,
tests/swarm/test_dispatch.py:52:def _enqueue(q: WorkOrderQueue, guild: str, created: str) -> WorkOrder:
tests/swarm/test_dispatch.py:55:        guild=guild,
tests/swarm/test_dispatch.py:56:        owner_lead=guild,  # type: ignore[arg-type]
tests/swarm/test_dispatch.py:64:def test_dispatch_once_fans_out_to_free_guilds(tmp_path: Path) -> None:
tests/swarm/test_dispatch.py:65:    # Use a dispatch that records (guild, id) and never really spawns.
tests/swarm/test_dispatch.py:71:    def fake_spawn(guild: str, wo_id: str, **kw: object) -> None:
tests/swarm/test_dispatch.py:72:        calls.append((guild, wo_id))
tests/swarm/test_dispatch.py:87:def test_dispatch_skips_busy_guild(tmp_path: Path) -> None:
tests/swarm/test_dispatch.py:88:    """A fresh guild lock (live PID, recent mtime) must block dispatch."""
tests/swarm/test_dispatch.py:123:    """A lock older than TTL must be reaped and the guild reported free."""
tests/swarm/test_dispatch.py:135:    busy = _guild_busy("lead-a", lock_dir, ttl_hours=0.5, log_path=tmp_path / "d.log")
tests/swarm/test_dispatch.py:169:    busy = _guild_busy("lead-b", lock_dir, ttl_hours=24.0, log_path=tmp_path / "d.log")
tests/swarm/test_dispatch.py:175:    """A fresh lock with a live PID must report the guild as busy."""
tests/swarm/test_dispatch.py:190:    busy = _guild_busy("lead-c", lock_dir, ttl_hours=12.0, log_path=tmp_path / "d.log")
tests/swarm/test_dispatch.py:202:    busy = _guild_busy("lead-d", lock_dir, ttl_hours=12.0, log_path=tmp_path / "d.log")
tests/swarm/test_dispatch.py:218:    busy = _guild_busy("lead-e", lock_dir, ttl_hours=1.0, log_path=tmp_path / "d.log")
tests/swarm/test_dispatch.py:258:        spawn=lambda guild, wo_id, **kw: calls.append(guild) or None,
tests/swarm/test_launcher_activity_root.py:22:def _wo(guild: str = "lead-platform") -> WorkOrder:
tests/swarm/test_launcher_activity_root.py:26:        guild=guild,
tests/swarm/test_launcher_activity_root.py:27:        owner_lead=guild,
tests/swarm/test_launcher_activity_root.py:135:    monkeypatch.setattr(launcher_mod, "_acquire_guild_lock", lambda *a, **k: None)
tests/swarm/test_launcher_activity_root.py:137:    monkeypatch.setattr(launcher_mod, "_install_guild_hook", lambda *a, **k: None)
tests/swarm/test_work_order.py:15:        guild="lead-platform",
tests/swarm/test_work_order.py:31:def test_owner_must_match_guild() -> None:
tests/swarm/test_work_order.py:32:    with pytest.raises(ValidationError, match="must match guild"):
tests/swarm/test_work_order.py:33:        _wo(guild="lead-a", owner_lead="lead-b")
tests/swarm/test_work_order.py:36:def test_six_guilds_are_the_swarm_identities() -> None:
tests/swarm/test_work_order.py:48:        '{"kind":"bug_report","guild":"lead-a","owner_lead":"lead-a",'
tests/swarm/test_work_order.py:62:    moved = wo.with_status("failed", failure_reason="requires_other_guild: infra/ -> lead-infra")
tests/swarm/test_work_order.py:65:    assert moved.failure_reason and "requires_other_guild" in moved.failure_reason
tests/swarm/test_queue.py:20:def _wo(guild: str = "lead-platform", **kw: object) -> WorkOrder:
tests/swarm/test_queue.py:22:        kind="spec_amend", guild=guild, owner_lead=guild, source_correlation_id="t", **kw  # type: ignore[arg-type]
tests/swarm/test_queue.py:46:def test_peek_orders_by_created_at_and_filters_by_guild(tmp_path: Path) -> None:
tests/swarm/test_queue.py:48:    early = _wo(guild="lead-a", created_at="2026-06-09T01:00:00Z")
tests/swarm/test_queue.py:49:    late = _wo(guild="lead-a", created_at="2026-06-09T09:00:00Z")
tests/swarm/test_queue.py:50:    other = _wo(guild="lead-platform", created_at="2026-06-09T00:00:00Z")
tests/swarm/test_queue.py:70:def test_claim_rejects_wrong_guild(tmp_path: Path) -> None:
tests/swarm/test_queue.py:72:    wo = _wo(guild="lead-a")
tests/swarm/test_queue.py:103:    failed = q.fail(wo.id, "requires_other_guild: infra/x.tf -> lead-infra")
tests/swarm/test_queue.py:105:    assert "requires_other_guild" in (failed.failure_reason or "")
tests/swarm/test_guild_check.py:1:"""Hermetic tests for the guild path-allow-list matcher (Phase A1.3)."""
tests/swarm/test_guild_check.py:7:from optionsr.agents.swarm import guild_check as gc
tests/swarm/test_guild_check.py:13:    "guild,path,allowed",
tests/swarm/test_guild_check.py:28:def test_path_matching(guild: str, path: str, allowed: bool) -> None:
tests/swarm/test_guild_check.py:29:    assert (gc.violations_for(guild, [path], _AL) == []) is allowed
tests/swarm/test_guild_check.py:32:def test_unknown_guild_raises() -> None:  # case 5 (lib level)
tests/swarm/test_guild_check.py:44:def test_main_unset_active_guild_blocks(monkeypatch: pytest.MonkeyPatch) -> None:  # case 4
tests/swarm/test_guild_check.py:49:def test_main_unknown_guild_blocks(monkeypatch: pytest.MonkeyPatch) -> None:  # case 5 (CLI)
tests/swarm/test_launcher.py:19:def _wo(guild: str = "lead-platform") -> WorkOrder:
tests/swarm/test_launcher.py:21:        kind="spec_amend", payload={"x": 1}, guild=guild, owner_lead=guild,
tests/swarm/test_launcher.py:26:def test_system_prompt_pins_guild_allowlist_and_rules() -> None:
tests/swarm/test_launcher.py:34:    assert "requires_other_guild" in sp
tests/swarm/test_launcher.py:37:def test_invocation_is_headless_with_active_guild() -> None:
tests/swarm/test_launcher.py:58:def test_unknown_guild_rejected() -> None:
tests/swarm/test_launcher.py:93:    monkeypatch.setattr(launcher_mod, "_acquire_guild_lock", lambda *a, **k: None)
tests/swarm/test_launcher.py:95:    monkeypatch.setattr(launcher_mod, "_install_guild_hook", lambda *a, **k: None)
tests/swarm/test_merge_prevention.py:23:        kind="bug_report", guild="lead-runtime", owner_lead="lead-runtime",
tests/swarm/test_allowlists_match_claude_md.py:1:"""CI check (A1.3): guild_allowlists.yaml is a faithful mirror of CLAUDE.md.
tests/swarm/test_allowlists_match_claude_md.py:5:(b) the YAML guild they map to carries them — catching drift in either file.
tests/swarm/test_allowlists_match_claude_md.py:13:from optionsr.agents.swarm import guild_check as gc
tests/swarm/test_allowlists_match_claude_md.py:18:# CLAUDE.md-derived path globs, by the guild(s) they map to.
tests/swarm/test_allowlists_match_claude_md.py:39:def test_six_guilds_present() -> None:
tests/swarm/test_allowlists_match_claude_md.py:84:def test_claude_md_has_guild_section() -> None:
### configs+docs
docs/master_plan/MASTER_PLAN_v2.md:88:3. **Build-time guilds vs. runtime agents are separate populations, and the
docs/master_plan/MASTER_PLAN_v2.md:90:   Hypothesis Agent.** Four guilds (Quants A/B/C, Devs-Platform, Devs-Infra,
docs/master_plan/MASTER_PLAN_v2.md:92:   via `.claude/guild_allowlists.yaml`. They do not run in production. The
docs/master_plan/MASTER_PLAN_v2.md:97:   infrastructure), and LOCK-042 (retirement of guild-authored research
docs/master_plan/MASTER_PLAN_v2.md:103:   The guild builds infrastructure for the army; the guild does not do quant
docs/master_plan/MASTER_PLAN_v2.md:264:   - **Quant Runner** (guild-built, deterministic). Spawns N quants per
docs/master_plan/MASTER_PLAN_v2.md:393:A research cycle begins when the **Quant Runner** (③, guild-built,
docs/master_plan/MASTER_PLAN_v2.md:477:   guild-assigned; the quant decides based on charter + seed + its own reading.
docs/master_plan/MASTER_PLAN_v2.md:500:the memo's declared metrics, not against a guild-chosen set. This is the
docs/master_plan/MASTER_PLAN_v2.md:728:suffered to date — the most recent being the guild authoring `family_allowlist`,
docs/master_plan/MASTER_PLAN_v2.md:730:properly the quants' work, not the guild's.
docs/master_plan/MASTER_PLAN_v2.md:739:The guild builds and maintains the system's infrastructure. It does not run
docs/master_plan/MASTER_PLAN_v2.md:744:- **The operator** (Charles) — sole human in the guild
docs/master_plan/MASTER_PLAN_v2.md:746:  operator, scoped by `.claude/guild_allowlists.yaml`
docs/master_plan/MASTER_PLAN_v2.md:748:**Sub-guilds (file-ownership boundaries enforced by allowlist):**
docs/master_plan/MASTER_PLAN_v2.md:757:**What the guild builds:**
docs/master_plan/MASTER_PLAN_v2.md:764:- The Board (3-model advisory — Fable 5 per LOCK-040 am-002; runtime-resident but guild-authored prompt and persona definitions)
docs/master_plan/MASTER_PLAN_v2.md:770:**What the guild does NOT do** (constitutional prohibitions per Charter §2.1):
docs/master_plan/MASTER_PLAN_v2.md:782:the deterministic runtime stack's (operational decisions). When the guild does
docs/master_plan/MASTER_PLAN_v2.md:783:them, the system stops being autonomous and becomes a guild-curated panel.
docs/master_plan/MASTER_PLAN_v2.md:785:**Authority boundary:** the guild's commits are bounded by LOCK-038 (LLM
docs/master_plan/MASTER_PLAN_v2.md:807:when LOCK-041 (army infra) + LOCK-042 (retirement of guild-authored research
docs/master_plan/MASTER_PLAN_v2.md:889:| Guild | Operator + Claude-in-IDE under allowlists | PR work only | Operator-ratified per PR | LOCK-038, guild_allowlists.yaml |
docs/master_plan/MASTER_PLAN_v2.md:1322:| **LOCK-042** | **Retirement of guild-authored research constraints** (`family_allowlist`, `_MECHANISM_MIN_CHARS`, `RUNNABLE INVENTORY`, single-Hypothesis-Agent path in `agents/research/hypothesis.py` + `generated_hypothesis.py`). | Charter v1.1 §7 | ACTIVE |
docs/master_plan/MASTER_PLAN_v2.md:1632:guild:
docs/master_plan/MASTER_PLAN_v2.md:2135:| Guild allow/deny enforced on every PR | `.claude/hooks/guild-check.sh` | `.claude/hooks/` |
docs/master_plan/MASTER_PLAN_v2.md:2219:| Work | Ratify LOCK-040 (per-quant charter, folds LOCK-038) → LOCK-041 (Army infra) → LOCK-042 (retire guild-authored research). |
docs/master_plan/MASTER_PLAN_v2.md:2452:| D03 | Four sub-guilds (Quant Army runtime research, deterministic, hybrid, LLM-advisory, operator). | §4 | new |
docs/master_plan/MASTER_PLAN_v2.md:2601:| 2026-06-25 | **PR-CI-BASELINE-001 merged as PR #172 → `main@19b4a95b`.** Restores 4 broken CI workflows (lock_integrity / universe_lock / guild_hook / pytest) via 3 commits: `a688ed4` RC-1 manifest append (PR-CI-BASELINE-001_Lead prompt sha256 line), `8038c34` RC-2 universe.yaml revert (drop pr-ci-baseline-001 ticker drift), `71b44f4` RC-3 CLAUDE.md guild allowlist section. All 15 workflows GREEN on PR; all 8 workflows GREEN on main post-merge. fugu-executed (sakana fugu via codex CLI; 47m25s wall). M0 phase complete. | PR #172 merge commit `19b4a95b` on `main`. |
docs/master_plan/QuantArmyCharter_v1_1.md:15:OptionsRR was originally conceived as an **army of LLM quants**, not as a guild
docs/master_plan/QuantArmyCharter_v1_1.md:16:building a single Hypothesis Agent that the guild itself half-quants for. The
docs/master_plan/QuantArmyCharter_v1_1.md:19:M3 pipeline are all examples of **the guild doing the quants' jobs**.
docs/master_plan/QuantArmyCharter_v1_1.md:25:- What the guild builds *for* quants
docs/master_plan/QuantArmyCharter_v1_1.md:26:- What the guild does *not* build (because it would be quant work)
docs/master_plan/QuantArmyCharter_v1_1.md:42:The **guild** is the population of humans (the operator) plus Claude-in-IDE
docs/master_plan/QuantArmyCharter_v1_1.md:43:working through PRs. The guild's job is to build and maintain the *infrastructure*
docs/master_plan/QuantArmyCharter_v1_1.md:57:The guild **does not**:
docs/master_plan/QuantArmyCharter_v1_1.md:85:- Construct any features it needs (these features live in its memo, not in a guild-curated library)
docs/master_plan/QuantArmyCharter_v1_1.md:99:## 3 — The contracts between guild and army
docs/master_plan/QuantArmyCharter_v1_1.md:106:The guild guarantees that the following deterministic tools exist, are versioned,
docs/master_plan/QuantArmyCharter_v1_1.md:123:The guild publishes one or more Edge Research Charters (see §4). Each charter
docs/master_plan/QuantArmyCharter_v1_1.md:135:The guild guarantees that any memo submitted via `memo.submit` will be:
docs/master_plan/QuantArmyCharter_v1_1.md:146:guild does not modify it, re-window it, or apply post-hoc metric substitutions.
docs/master_plan/QuantArmyCharter_v1_1.md:193:Each research cycle, the **Quant Runner** (guild-built, deterministic) spawns
docs/master_plan/QuantArmyCharter_v1_1.md:301:When LOCK-041 (Quant Army infrastructure) lands, the following guild-authored
docs/master_plan/QuantArmyCharter_v1_1.md:306:| `family_allowlist` | `agents/research/generated_hypothesis.py` (~line 85) | Guild enumerating valid hypothesis families is guild-doing-quant-work |
docs/master_plan/QuantArmyCharter_v1_1.md:312:These retirements are tracked under **LOCK-042** (Retirement of guild-authored
docs/master_plan/QuantArmyCharter_v1_1.md:331:ambitious mode and the one most damaged by the current guild-authored
docs/master_plan/QuantArmyCharter_v1_1.md:341:- **Quant specialization personas** (vol / microstructure / dealer-flow / cross-section) — quants self-declare today; whether the guild ever publishes recommended persona templates is a future question
docs/master_plan/QuantArmyCharter_v1_1.md:354:- **Master Plan v2 §1** — third asymmetry (guilds vs agents) gets a one-paragraph amendment naming the army explicitly
docs/master_plan/QuantArmyCharter_v1_1.md:361:  - **LOCK-042** Retirement of guild-authored research constraints
docs/architecture/autonomous_loop.md:228:### Stale guild lock cleanup
docs/architecture/autonomous_loop.md:230:If the swarm dispatcher was interrupted with active guild locks, the 0-byte lock
docs/architecture/AUTONOMOUS_FOUNDATION_ROADMAP.md:41:**Dev agents (build/maintain — the existing guild lanes):**
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:37:| A | Allow-list enforcement via hooks | 🟡 | `.claude/hooks/ship-rule-check.sh` exists; per-guild path enforcement does not |
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:77:- Typed dataclass: `WorkOrder(id, kind, payload, guild, owner_lead, source_correlation_id, created_at, status)`.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:85:- Hooks (`.claude/hooks/guild-check.sh`) enforce the path allow-list as a pre-commit guard.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:86:- Concurrency cap: ≤ 1 Lead per guild active at a time (sleeve subagents under a Lead can fan out).
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:88:**A1.3 — Per-guild hook enforcement**
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:89:- Pre-commit hook (`.claude/hooks/guild-check.sh`) reads `git diff --name-only` and rejects writes outside the active guild's allow-list. Lead-Platform editing `sleeves/**` should hard-fail at commit time, not at PR review.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:90:- **Active-guild identity** (added per audit): the Lead spawner in A1.2 MUST export `ACTIVE_GUILD=<role>` (one of `lead-a`, `lead-b`, `lead-c`, `lead-platform`, `lead-infra`, `lead-runtime`) into the subprocess environment. The hook reads `$ACTIVE_GUILD`, looks up the allow-list from `CLAUDE.md`, and exits non-zero on any diff path outside that allow-list. Missing/unknown `ACTIVE_GUILD` is also a hard-fail (closed-by-default).
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:91:- **Test coverage gate**: ship `tests/hooks/test_guild_check.sh` exercising at least: (a) Lead-A touching `infra/` rejected, (b) Lead-Infra touching `sleeves/` rejected, (c) Lead-Platform touching `lib/afml/` accepted, (d) unset `ACTIVE_GUILD` rejected. Hook tests run in CI and must pass before Phase A1 merges.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md:181:- **Hook enforcement is the firewall.** If the per-guild allow-list hooks fail, a Lead could write outside its guild. Bash-test every hook before Phase A1 lands.
docs/architecture/swarm_runbook.md:5:per-guild path allow-list, and **opens a PR — never self-merging**. This page is
docs/architecture/swarm_runbook.md:20:| Guild allow-list matcher | `src/optionsr/agents/swarm/guild_check.py` |
docs/architecture/swarm_runbook.md:21:| Guild allow-lists (mirror of `CLAUDE.md`) | `.claude/guild_allowlists.yaml` |
docs/architecture/swarm_runbook.md:22:| Pre-commit/push hook | `.claude/hooks/guild-check.sh` |
docs/architecture/swarm_runbook.md:50:      guild='lead-platform', owner_lead='lead-platform',
docs/architecture/swarm_runbook.md:56:# 3. Real dispatch pass (≤ 1 Lead per guild; logs to optionsr_logs/swarm/dispatch.log):
docs/architecture/swarm_runbook.md:60:A spawned Lead runs `claude -p` with `--append-system-prompt` pinning its guild,
docs/architecture/swarm_runbook.md:63:guild's allow-list **hard-fails** at commit time.
docs/architecture/swarm_runbook.md:96:- The guild hook is **closed-by-default**: a missing/unknown `ACTIVE_GUILD`
docs/architecture/swarm_runbook.md:101:- A Lead that needs a path outside its guild must **fail** its WorkOrder with a
docs/architecture/swarm_runbook.md:102:  `requires_other_guild` reason rather than reach across the line.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:7:  2. The Hook-Enforced Guild Allow-Lists check in Phase A1 (A1.3) does not explicitly describe *how* it determines the active guild to correctly apply the pre-commit guard, as well as test coverage for the hooks before A1 lands (as called out in §4 of the plan).
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:51:  - Phase A1.3 specifies a pre-commit hook (`.claude/hooks/guild-check.sh`) but does not detail how the active guild is passed to the hook.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:53:- **Required Changes**: Modify A1.3 to specify that the active guild is exported as an environment variable (`ACTIVE_GUILD`) by the Lead Spawner, which the hook reads. Also, explicitly add the bash-testing of the hook to Phase A1.3.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:67:  - Active guild identity passing mechanism to pre-commit hook is undefined.
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:87:**A1.3 - Per-guild hook enforcement**
docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md:88:- Pre-commit hook (`.claude/hooks/guild-check.sh`) that reads `git diff --name-only` and rejects writes outside the active guild's allow-list. 
docs/manual/OptionsRR_CLAUDE_MANUAL.md:33:> - **§6.1 guild sleeve ownership** → Leads own books (see `three_groups.md`).
docs/manual/OptionsRR_CLAUDE_MANUAL.md:560:│   ├── guilds/{quants.md, devs.md}
docs/manual/OptionsRR_CLAUDE_MANUAL.md:750:mkdir -p docs/{architecture,guilds,sleeves,signals,indicators/proposals}
docs/manual/OptionsRR_CLAUDE_MANUAL.md:790:**Step 2.2** `[USER]` Write `docs/guilds/quants.md` with the Quants Guild allow/deny lists from §6.1.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:792:**Step 2.3** `[USER]` Write `docs/guilds/devs.md` with Lead-Platform / Lead-Infra / Lead-Runtime ownership from §6.1.
docs/manual/OptionsRR_CLAUDE_MANUAL.md:810:git commit -m "docs: constitution (architecture, guilds, sleeves, signals, indicators, lessons, CLAUDE.md)"
docs/handoffs/PR-P_2_1_promote_sha256.md:5:**LOCK refs:** LOCK-001 (guild invariants), LOCK-002 (registry write-path).
.claude/agents/lead-b.md:3:description: Quants Guild Lead-B — Mean reversion & quick fade. Owns strategy sleeves B3, MR, QB, D and signal sleeves S-DP, S-SM. Spawns per-sleeve Opus quant subagents in parallel worktrees. Active after Phase 9 Sleeve A template lands (Phase 11). NOT for trend/continuation (lead-a), intraday/macro (lead-c), runtime (lead-runtime), or platform/infra (Devs guild).
.claude/agents/lead-b.md:83:Source of truth: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5, §6.1, §11, and `docs/guilds/quants.md`.
.claude/agents/lead-infra.md:3:description: Devs Guild Lead-Infra — owns Terraform infrastructure, AWS resources, secrets management, and the registry write path. Use for anything touching infra/, AWS (S3 buckets, IAM, Secrets Manager), broker/data-vendor credentials, scripts/promote.py, or models/registry.yaml. NOT for contracts/CI (use lead-platform), runtime nodes (use lead-runtime), or strategy code (Quants guild).
.claude/agents/lead-infra.md:68:Source of truth: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §6.1 and `docs/guilds/devs.md`.
.claude/agents/lead-platform.md:3:description: Devs Guild Lead-Platform — owns contracts, lib, build system, CI, and hooks. Use for anything touching @stable_contract types, pyproject.toml, ruff/mypy config, GitHub Actions workflows, pre-commit hooks, or import-linter rules. NOT for runtime nodes (use lead-runtime), infra (use lead-infra), or strategy/signal/indicator code (Quants guild only).
.claude/agents/lead-platform.md:62:Source of truth: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §6.1 and `docs/guilds/devs.md`.
.claude/agents/lead-c.md:3:description: Quants Guild Lead-C — Intraday & macro. Owns strategy sleeves I39, I78, 0DTE, M and signal sleeves S-GEX, S-NETP. ALSO builds the Regime Agent MODEL in Phase 8 Step 8.1 (4-state HMM + LightGBM twin on 6-vector regime input). Spawns per-sleeve Opus quant subagents in parallel worktrees. NOT for trend/continuation (lead-a), mean-reversion (lead-b), runtime nodes (lead-runtime), or platform/infra (Devs guild).
.claude/agents/lead-c.md:105:Source of truth: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5, §6.1, §10 (Phase 8 Step 8.1 + Phase 10), and `docs/guilds/quants.md`.
.claude/agents/lead-runtime.md:83:Source of truth: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §6.1, §6.2, §10 (Phase 8), and `docs/guilds/devs.md`.
.claude/agents/lead-a.md:3:description: Quants Guild Lead-A — Trend & continuation. Owns strategy sleeves A, A-195, A2, B1 and signal sleeves S-IV, S-FLOW. Phase 9 Sleeve A is your primary near-term task — build the first end-to-end strategy sleeve in worktrees/sleeve-A-v0.1.0/. Spawns per-sleeve Opus quant subagents in parallel worktrees. NOT for mean-reversion sleeves (lead-b), intraday/macro sleeves (lead-c), runtime nodes (lead-runtime), or platform/infra (Devs guild).
.claude/agents/lead-a.md:101:Source of truth: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5, §6.1, §10 (Phase 9), and `docs/guilds/quants.md`.
.claude/guild_allowlists.yaml:1:# Machine-readable mirror of CLAUDE.md §Guild allow/deny — the per-guild path
.claude/guild_allowlists.yaml:2:# allow-lists the swarm hook (.claude/hooks/guild-check.sh) enforces.
.claude/guild_allowlists.yaml:17:# separately by the drift test); `tests/**` is a universal addition (every guild
.claude/guild_allowlists.yaml:20:guilds:

## pattern: quants/hermes
### src/
### scripts/
### tests/
### configs+docs

## pattern: hermes
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/A
### src/
src/optionsr/indicators/__init__.py:10:    ``sleeves/A/*``) keep computing byte-identically; nothing new may depend on
src/optionsr/sleeves/H2/weekly_wires/spec.yaml:72:# this PR: sleeves/A/put_credit_vertical_sim.py joins the None-defaulting
src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml:75:# sleeves/A/debit_vertical_sim.py; the sim's frozen 0.50/0.30, 18-28 DTE
src/optionsr/sleeves/_common/sim_helpers.py:3:Extracted from ``sleeves/A/debit_vertical_sim.py`` so the Sleeve-A directional /
### scripts/
### tests/
tests/swarm/test_guild_check.py:15:        ("lead-a", "src/optionsr/sleeves/A.py", True),
tests/swarm/test_guild_check.py:18:        ("lead-infra", "src/optionsr/sleeves/A.py", False),  # case 2
### configs+docs

## pattern: sleeves/A2
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/A_195
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/B1
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/B3
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/D
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/I39
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/I78
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/M
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/MR
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/QB
### src/
### scripts/
### tests/
### configs+docs

## pattern: sleeves/_0DTE
### src/
### scripts/
### tests/
### configs+docs

## pattern: S_FLOW_meta
### src/
src/optionsr/pipeline/backfill.py:57:        ``tests/sleeves/S_FLOW_meta/conftest.py`` — in-memory
src/optionsr/sleeves/S_FLOW_meta/config.yaml:1:# S_FLOW_meta — Phase-8 meta-labeler config (PR-M).
src/optionsr/sleeves/S_FLOW_meta/__init__.py:1:"""S_FLOW_meta sleeve — Phase-8 proof-of-concept meta-labeler (PR-M).
src/optionsr/sleeves/S_FLOW_meta/__init__.py:3:The "meta" in S_FLOW_meta refers to **meta-features** — f8 and f9 are
src/optionsr/sleeves/S_FLOW_meta/__init__.py:17:from optionsr.sleeves.S_FLOW_meta.model import SFlowMetaModel
src/optionsr/sleeves/S_FLOW_meta/__init__.py:18:from optionsr.sleeves.S_FLOW_meta.universe import resolve_all_s_flow_eligible
src/optionsr/sleeves/S_FLOW_meta/model.py:33:    """Read and validate ``S_FLOW_meta/config.yaml``.
src/optionsr/sleeves/S_FLOW_meta/model.py:65:    ``S_FLOW_meta/config.yaml`` via :func:`_load_default_config`).
src/optionsr/sleeves/A/meta_labeler.py:3:Mirrors ``sleeves/S_FLOW_meta/model.py`` (same frozen hyperparameters loaded
src/optionsr/sleeves/A/meta_labeler.py:6:``bull_aligned``-onset side-model — not S_FLOW_meta's 3-class triple-barrier
src/optionsr/sleeves/A/config.yaml:1:# Sleeve-A (Strategy 006) meta-labeler config — mirrors S_FLOW_meta/config.yaml
src/optionsr/sleeves/A/config.yaml:5:# S_FLOW_meta's multi:softprob num_class=3 (which exists because that sleeve's
### scripts/
scripts/eod_backtester_greenlight.py:95:# S_FLOW_meta/config.yaml (model.seed). No other stochastic component exists in
scripts/compute_ship_metrics.py:35:from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel
scripts/compute_ship_metrics.py:42:# — mirrors tests/sleeves/S_FLOW_meta/test_integration.py:243-246.
scripts/compute_ship_metrics.py:44:    "S_FLOW_meta": SFlowMetaModel,
scripts/compute_ship_metrics.py:81:            from optionsr.sleeves.S_FLOW_meta import resolve_all_s_flow_eligible
scripts/compute_ship_metrics.py:124:    parser.add_argument("--sleeve", required=True, help="sleeve name (e.g. S_FLOW_meta)")
### tests/
tests/pipeline/test_ship_metrics.py:293:        sleeve="S_FLOW_meta",
tests/pipeline/test_ship_metrics.py:311:        sleeve="S_FLOW_meta",
tests/pipeline/test_models.py:207:        sleeve="S_FLOW_meta",
tests/pipeline/test_models.py:271:            sleeve="S_FLOW_meta",
tests/strategies/test_strategy_005_meta_labeler.py:7:from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel
tests/strategies/test_strategy_005_meta_labeler.py:15:        "Strategy 005 must mirror the S_FLOW_meta XGBoost template; "
tests/sleeves/S_FLOW_meta/test_model.py:21:from optionsr.sleeves.S_FLOW_meta.model import SFlowMetaModel
tests/sleeves/S_FLOW_meta/conftest.py:1:"""Synthetic fixtures for S_FLOW_meta integration tests (PR-M).
tests/sleeves/S_FLOW_meta/test_integration.py:1:"""End-to-end integration tests for S_FLOW_meta (PR-M).
tests/sleeves/S_FLOW_meta/test_integration.py:30:from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel, resolve_all_s_flow_eligible
tests/sleeves/S_FLOW_meta/test_integration.py:250:        sleeve="S_FLOW_meta",
tests/sleeves/S_FLOW_meta/test_integration.py:258:    assert ship_report.sleeve == "S_FLOW_meta"
tests/scripts/conftest.py:2:chain helpers from tests/sleeves/S_FLOW_meta/conftest.py.
tests/scripts/conftest.py:16:from tests.sleeves.S_FLOW_meta.conftest import (
tests/scripts/test_compute_ship_metrics.py:73:            "S_FLOW_meta",
tests/scripts/test_compute_ship_metrics.py:128:    assert payload["sleeve"] == "S_FLOW_meta"
tests/scripts/test_compute_ship_metrics.py:175:            "S_FLOW_meta",
tests/scripts/test_compute_ship_metrics.py:215:            "S_FLOW_meta",
### configs+docs
docs/design/phase8.md:84:**Status: PARTIAL.** Directories exist for `A`, `A2`, `A_195`, `B1`, `B3`, `D`, `I39`, `I78`, `M`, `MR`, `QB`, `_0DTE`, `_regime` — but these are **strategy** sleeves (consumers), not signal sleeves. Phase 8 ships the *meta-labeler*, which is a per-signal-sleeve concept, not a per-strategy-sleeve concept. The `ship-rule.yml` "detect which sleeves changed" step currently scans `src/optionsr/sleeves/*/` — Phase 8 must extend this to also scan `src/optionsr/signals/*/`, or pivot the meta-labeler under `src/optionsr/sleeves/`. **Recommended: ship the meta-labeler under `src/optionsr/sleeves/` per signal sleeve (e.g. `sleeves/S_FLOW_meta/`), so `ship-rule.yml`'s existing sleeve discovery works unchanged.**
docs/design/phase8.md:96:| `src/optionsr/sleeves/S_<X>_meta/__init__.py`     | One meta-labeler per signal sleeve (proof-of-concept: `S_FLOW_meta` only in Phase 8) |
docs/design/phase8.md:104:| `tests/sleeves/S_FLOW_meta/test_model.py`         | Meta-labeler fits & scores on a synthetic fixture |
docs/design/phase8.md:170:  "sleeve": "S_FLOW_meta",
docs/design/phase8.md:550:    # _meta suffix because the meta-labeler lives in sleeves/S_FLOW_meta/ even when triggered by signals/S_FLOW/ changes
docs/design/phase8.md:559:## 10. The proof-of-concept meta-labeler — `src/optionsr/sleeves/S_FLOW_meta/`
docs/design/phase8.md:615:| **PR-M** | S_FLOW_meta sleeve | `sleeves/S_FLOW_meta/*`, `tests/sleeves/S_FLOW_meta/*` | Yes — but ship-rule is still a no-op until PR-N lands the CLI |
docs/design/phase8.md:652:optionsr.sleeves.S_FLOW_meta CAN import from:
docs/design/phase8.md:675:3. **Universe scope for PR-M.** ✅ **Full 113-ticker universe**, filtered by `signal_eligibility_defaults` from `config/universe.yaml`. For S_FLOW this is ~99 eligible tickers (excludes optionsrr_macro and optionsrr_index_vol buckets). The `ALL_S_FLOW_ELIGIBLE` resolver in `sleeves/S_FLOW_meta/config.yaml` does this lookup.
docs/design/phase8.md:682:7. **`n_trials` accounting.** PR-M = 1 trial. Each subsequent config edit on `S_FLOW_meta/config.yaml` increments `n_trials` if and only if the edit changes a hyperparam that affects fit (not e.g. `cost_bps`, which is post-fit). PR-O flipping to hard mode does NOT count as a trial — it's a threshold change, not a model change. The provenance is recorded per-PR in the ship-run JSON.
docs/design/phase8.md:693:- [ ] `optionsr_logs/ship_runs/S_FLOW_meta-pr-*.json` exists for the merging PR-O and shows `ship_rule.passed: true` AND `ship_rule.mode == "hard"` AND `ship_rule.cost_bps == 5.0`.
docs/design/phase8.md:694:- [ ] `tests/pipeline/` and `tests/sleeves/S_FLOW_meta/` together add ≥ 30 new tests; total `uv run pytest` count is ≥ 555.
docs/handoffs/PR-O.md:51:python scripts/compute_ship_metrics.py --sleeve S_FLOW_meta || echo "expected: hard-mode thresholds apply"
docs/handoffs/PR-N.md:90:  --sleeve SLEEVE              [required] sleeve name, e.g. S_FLOW_meta
docs/handoffs/PR-N.md:400:| **ship-rule** | **green — FIRST REAL RUN against S_FLOW_meta in soft mode** |
docs/handoffs/PR-N.md:418:S_FLOW_meta sleeve. PR-O (≤7 days from merge) reverts the one-line
docs/handoffs/PR-N.md:556:    `tests/sleeves/S_FLOW_meta/test_integration.py:243-246` pattern
docs/handoffs/PR-N.md:558:    Sole entry for Phase 8 PoC is `"S_FLOW_meta": SFlowMetaModel`.
docs/handoffs/PR-N.md:595:- ship-rule CI passes against S_FLOW_meta in hard mode (cost_bps=5.0,
docs/handoffs/PR-N.md:597:  S_FLOW_meta's PoC alpha doesn't survive hard thresholds — surface and
docs/handoffs/PR-M.md:1:# PR-M — Phase 8 S_FLOW_meta sleeve (proof-of-concept meta-labeler)
docs/handoffs/PR-M.md:5:> The "meta" in `S_FLOW_meta` is **meta-features** — f8 and f9 are
docs/handoffs/PR-M.md:35:ls src/optionsr/sleeves/             # expect: A, A2, ..., M, MR, QB, _0DTE, _regime (no S_FLOW_meta yet)
docs/handoffs/PR-M.md:36:ls tests/sleeves/                    # expect: __init__.py only (no S_FLOW_meta yet)
docs/handoffs/PR-M.md:52:src/optionsr/sleeves/S_FLOW_meta/__init__.py             # NEW — package init + re-exports
docs/handoffs/PR-M.md:53:src/optionsr/sleeves/S_FLOW_meta/model.py                # NEW — XGBoost wrapper (~120 LOC)
docs/handoffs/PR-M.md:54:src/optionsr/sleeves/S_FLOW_meta/config.yaml             # NEW — frozen hyperparams (per §10)
docs/handoffs/PR-M.md:55:src/optionsr/sleeves/S_FLOW_meta/universe.py             # NEW — ALL_S_FLOW_ELIGIBLE resolver (~80 LOC)
docs/handoffs/PR-M.md:57:tests/sleeves/S_FLOW_meta/__init__.py                    # NEW — empty
docs/handoffs/PR-M.md:58:tests/sleeves/S_FLOW_meta/conftest.py                    # NEW — SyntheticUWReplayClient fixture (~120 LOC)
docs/handoffs/PR-M.md:59:tests/sleeves/S_FLOW_meta/test_model.py                  # NEW — XGBoost unit tests (~80 LOC)
docs/handoffs/PR-M.md:60:tests/sleeves/S_FLOW_meta/test_integration.py            # NEW — end-to-end chain (~180 LOC)
docs/handoffs/PR-M.md:75:  ignore (`optionsr.sleeves.S_FLOW_meta -> optionsr.pipeline`) was
docs/handoffs/PR-M.md:78:  ignore *active* (S_FLOW_meta now exists and DOES import from
docs/handoffs/PR-M.md:88:### 3.1 `sleeves/S_FLOW_meta/model.py`
docs/handoffs/PR-M.md:127:### 3.2 `sleeves/S_FLOW_meta/config.yaml`
docs/handoffs/PR-M.md:155:### 3.3 `sleeves/S_FLOW_meta/universe.py`
docs/handoffs/PR-M.md:191:      * SyntheticUWReplayClient (tests/sleeves/S_FLOW_meta/conftest.py)
docs/handoffs/PR-M.md:251:2. **`sleeves/S_FLOW_meta/__init__.py`** + **`config.yaml`**. Empty
docs/handoffs/PR-M.md:253:3. **`sleeves/S_FLOW_meta/universe.py`**. Implement
docs/handoffs/PR-M.md:257:4. **`sleeves/S_FLOW_meta/model.py`**. Implement `SFlowMetaModel`.
docs/handoffs/PR-M.md:356:### `tests/sleeves/S_FLOW_meta/test_model.py` (5 tests)
docs/handoffs/PR-M.md:366:### `tests/sleeves/S_FLOW_meta/test_integration.py` (4 tests)
docs/handoffs/PR-M.md:414:uv run ruff check src/optionsr/sleeves/S_FLOW_meta/ \
docs/handoffs/PR-M.md:416:                  tests/sleeves/S_FLOW_meta/
docs/handoffs/PR-M.md:417:uv run ruff format --check src/optionsr/sleeves/S_FLOW_meta/ \
docs/handoffs/PR-M.md:419:                           tests/sleeves/S_FLOW_meta/
docs/handoffs/PR-M.md:420:uv run pytest tests/sleeves/S_FLOW_meta/ -v          # expect 9 passed (5 model + 4 integration)
docs/handoffs/PR-M.md:426:If `lint-imports` flags the `S_FLOW_meta -> pipeline` import as
docs/handoffs/PR-M.md:434:feat(sleeves): PR-M — Phase 8 S_FLOW_meta sleeve (synthetic PoC)
docs/handoffs/PR-M.md:436:- New src/optionsr/sleeves/S_FLOW_meta/ package: model.py (XGBoost
docs/handoffs/PR-M.md:472:- 6 contracts kept (Contract 5's `S_FLOW_meta -> pipeline` ignore
docs/handoffs/PR-M.md:482:`S_FLOW_meta` is a 3-class XGBoost classifier of PR-I's triple-barrier
docs/handoffs/PR-M.md:576:`tests/sleeves/S_FLOW_meta/` ships TWO test files:
docs/handoffs/PR-M.md:592:`tests/sleeves/S_FLOW_meta/test_model.py` as a deliverable.
docs/handoffs/pr-ci-hygiene.md:177:> PR-M | S_FLOW_meta sleeve | ... | Yes — but ship-rule is still a
```

## Anchor proof greps

```text
# Anchor proof-of-read grep -Hn lines
docs/master_plan/MASTER_PLAN_v2.md:8:**Signed off:** 2026-06-21 (Phase A; §14.3 conditions 1–4 met)
docs/master_plan/MASTER_PLAN_v2.md:9:**Last canonical update:** 2026-07-07 (Δ22.A text reconciliation; running log of all updates in §14.5)
docs/master_plan/MASTER_PLAN_v2.md:10:**Status:** Binding (per §14.3). Amendments after this revision require a new LOCK or a v3 master plan.
docs/master_plan/MASTER_PLAN_v2.md:43:| LOCK-043 amendment-001 ratified (Security Master + Fundamentals selective) | `67d843f` → `69dc88d` → `26582f0` | LOCK-043 am-1 | S07 §7.6 + new §7.11; S14 D36/D37 + K30/K32/K33; §14.5 status log |
docs/master_plan/MASTER_PLAN_v2.md:47:## §1 — Thesis
docs/master_plan/QuantArmyCharter_v1_1.md:1:# OptionsRR — Quant Army Charter
docs/master_plan/QuantArmyCharter_v1_1.md:18:`RUNNABLE INVENTORY`, the 0DTE-only Edge Research Charter, and the single-agent
docs/master_plan/QuantArmyCharter_v1_1.md:73:- The Edge Research Charter for the book it is working in
docs/master_plan/QuantArmyCharter_v1_1.md:121:### 3.2 — Charter contract
docs/master_plan/QuantArmyCharter_v1_1.md:123:The guild publishes one or more Edge Research Charters (see §4). Each charter
docs/architecture/optionsrr_arch_2a_research.dot:1:digraph OptionsRR_2a_research {
docs/architecture/optionsrr_arch_2a_research.dot:3:  label=<<B>Diagram 2a — Research &amp; Approve side (Quant Army)</B><BR/><FONT POINT-SIZE="12">lake → N parallel Fable 5 quants → memos → gate → Fable 5 board → A1 → operator squash-merge via Cursor</FONT><BR/><FONT POINT-SIZE="10" COLOR="#5f3dc4">v2 · 2026-07-03 · reflects audit checkpoint OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md</FONT>>;
docs/architecture/optionsrr_arch_2a_research.dot:23:    label=<<FONT COLOR="#5c4700">⑧ PRIOR-ART STATE (research/)</FONT>>;
docs/architecture/optionsrr_arch_2a_research.dot:42:    lock040     [label=<LOCK-040<BR/>per_quant_charter<BR/>+ am-001 research_governance<BR/><FONT COLOR="#0b7a0b">BUILT · CONSTITUTIONAL</FONT>>, shape=note, style=filled, fillcolor="#fcc2d7"];
docs/architecture/optionsrr_arch_2a_research.dot:50:    label=<<FONT COLOR="#3b1d8f">③ QUANT ARMY (LOCK-041 quant_worktree_infra · research/ BUILT)</FONT>>;
docs/architecture/optionsrr_arch_2b_live.dot:1:digraph OptionsRR_2b_live {
docs/architecture/optionsrr_arch_2b_live.dot:16:  subgraph cluster_live {
docs/architecture/optionsrr_arch_2b_live.dot:20:    L1 [label=<L1 · Signal generation<BR/>per-strategy live scan<BR/><FONT COLOR="#a03a02">UNBUILT · orchestrator missing<BR/>signals/S_*/ substrate present</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:30:  tt     [label=<tastytrade<BR/>cert sandbox<BR/>(live post-A2)<BR/><FONT COLOR="#0b7a0b">hard-asserts cert · LOCK-028</FONT>>, shape=cylinder, style="filled,dashed", fillcolor="#fff3bf"];
docs/architecture/optionsrr_arch_2b_live.dot:43:    r_a2 [label=<A2 pre-live<BR/>(once per strategy)<BR/><FONT COLOR="#a37200">TEMPLATE PENDING</FONT>>, shape=note, style=filled, fillcolor="#c3fae8"];
docs/architecture/autonomous_loop.md:1:# Autonomous research loop (LOCK-030)
docs/architecture/autonomous_loop.md:6:(real capital) is **PROHIBITED to the loop** and stays human-gated. **There is no
docs/architecture/autonomous_loop.md:9:## The cycle (`src/optionsr/agents/research/loop.py::run_cycle`)
docs/architecture/autonomous_loop.md:42:`current_paper` tier only** so those three signatures may be produced **autonomously** by
docs/architecture/autonomous_loop.md:43:the loop's Board agents. The signed record is the append-only, **hash-logged**
docs/architecture/broker.md:1:# Broker integration — tastytrade (LOCK-028)
docs/architecture/broker.md:16:| `optionsr.contracts.BrokerAdapter` | `@stable_contract` Protocol (mypy --strict surface). |
docs/architecture/broker.md:18:| `optionsr.agents.broker.TastytradeAdapter` | Adapter over the pinned SDK; cert enforcement + logging. |
docs/architecture/broker.md:19:| `optionsr.agents.broker.symbology` | OCC + DXLink symbol construction (SPX/SPXW/SPY/XSP). |
docs/architecture/broker.md:20:| `optionsr.agents.broker.config` | Credential resolution (env -> git-ignored `.env`), redacting repr. |
docs/architecture/broker.md:22:| `scripts/broker/verify_sandbox.py` | Operator-run cert order-plumbing checklist. |
docs/architecture/broker.md:23:| `scripts/broker/verify_quotes.py` | Operator-run prod read-only quote smoke test. |
docs/architecture/broker.md:58:from optionsr.agents.broker import TastytradeAdapter
docs/architecture/three_groups.md:5:OptionsRR runs on three groups. Each group has a fixed scope, a fixed model class, and a fixed write-allow list. There is no cross-talk except via the three legal interfaces.
docs/architecture/three_groups.md:31:| **Lead-Runtime** | `src/optionsr/agents/` (runtime nodes), broker integration (tastytrade live charter per LOCK-028; Alpaca paper venue per LOCK-034 D4; `ib_async`/IBKR retired) |
docs/architecture/three_groups.md:44:| **Execution Agent** | rules + slippage model | **Paper:** Alpaca paper venue (LOCK-034 D4, paper keys only). **Live:** tastytrade per LOCK-028, reachable only behind the reserved LOCK-029 live-risk charter. `ib_async`/IBKR retired; **never** `ib_insync` |
optionsr_logs/decisions/LOCK-028.md:9:`CLAUDE.md` broker hard-rule line, and `pyproject.toml` (IBKR/ib_async retirement).
optionsr_logs/decisions/LOCK-028.md:23:### D1 — Broker change to tastytrade; IBKR/`ib_async` retired
optionsr_logs/decisions/LOCK-028.md:26:Interactive Brokers integration and the `ib_async` SDK are **RETIRED**. The dead
optionsr_logs/decisions/LOCK-028.md:101:The original OptionsRR charter assumed Interactive Brokers via `ib_async`. The operator
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:16:trading stack** (L1–L6 ladder + Reporting Agent + broker adapters). The
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:32:> 3. `agents/broker/` code accretes; sub-LOCKs L3/L4/L5/L6 ratified as warranted (LOCK-044+)
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:46:| **L1 Intent** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:47:| **L2 Sizing** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:48:| **L3 Risk** | deterministic | unbuilt (`risk.py` empty) |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:49:| **L4 Execution — tastytrade cert adapter** | deterministic | built (LOCK-028) |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:50:| **L4 Execution — Alpaca paper adapter** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:51:| **L5 Reconciliation** | deterministic | unbuilt |
optionsr_logs/decisions/LOCK-034_charter_v2.md:9:NO code, NO gate constants, NO contracts.py, NO registry slots, NO LOCK file edits.
optionsr_logs/decisions/LOCK-034_charter_v2.md:29:   four-metric gate → Board sign-off → **paper trading (Alpaca)** → eventually **live trading
optionsr_logs/decisions/LOCK-034_charter_v2.md:30:   (tastytrade, human-gated behind the reserved LOCK-029 live-risk charter)** — running
optionsr_logs/decisions/LOCK-034_charter_v2.md:37:## D1 — Sleeve taxonomy v2: four holding-period books; the chart-timeframe roster is RETIRED
optionsr_logs/decisions/LOCK-034_charter_v2.md:42:now four **holding-period books**, keyed to expected trade duration (which is what actually
optionsr_logs/decisions/LOCK-034_charter_v2.md:43:determines structure, DTE, exits, and the gate's √(events/yr) annualization basis):
optionsr_logs/decisions/LOCK-034_charter_v2.md:54:canonical gate continues to annualize per-event Sharpe by √(events/yr) (LOCK-027 §3,
optionsr_logs/decisions/LOCK-034_charter_v2.md:73:`system_score` column whose threshold is a gridded, BH-FDR-controlled campaign parameter.
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:1:# LOCK-036 — The generated-family counter must be git-durable, monotonic, and fail-closed
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:5:**Status:** ACTIVE (mechanism + fail-closed default; ratified by the three-Opus Board on the
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:16:**Tagline (commit):** LOCK-036 — generated counter is git-durable, monotonic, fail-closed
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:26:counter that floors a GENERATED edge's effective `n_study` (`n_study = max(local_grid,
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:31:volume. The deflation is only as honest as the counter is durable.
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:35:### D1 — The counter is git-durable under a sole writer (mirror LOCK-011)
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:43:and the push. It is the SEPARATE counter from the global manifest — `log_trial.py` and
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:50:`X-Generated-Trial-Logged-By: log_generated_trial.py` trailer fails the check. The manifest is only
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:58:working-tree counter is below that committed mark — a reset / fresh clone / drift —
optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:68:all proceed. A present-but-corrupt manifest still raises (LOCK-035 honest-failure-over-undercount).
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:1:# LOCK-038 — folded into LOCK-040
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:5:**Folded into:** [LOCK-040 — Per-quant charter rule (and LLM authority boundary, folded)](LOCK-040_per_quant_charter.md), §D6.
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:7:The LLM authority boundary draft that lived in workspace as
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:8:`LOCK-038_llm_authority_boundary.md` was never ratified standalone. Its content
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:9:is absorbed verbatim in intent into LOCK-040 §D6 (LLM authority boundary):
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:21:canonical pointer to where its content lives. The LOCK-040 manifest line
optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:25:**Reference:** Master Plan v2 §6 D09; LOCK-040 §D8 (last bullet).
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:1:# LOCK-040 — Per-quant charter rule (and LLM authority boundary, folded)
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:6:**Folds:** LOCK-038 (LLM authority boundary, never ratified standalone). LOCK-038's content
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:10:**Scope:** `quants/**` (new directory), `optionsr_logs/decisions/LOCK-040.md`,
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:11:`scripts/lint_quant_charter.py` (new), `.claude/hooks/quant-charter-check.sh` (new),
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:18:**Tagline (commit):** LOCK-040 — per-quant charter rule + LLM authority boundary folded
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:26:Master Plan v2 settles the Quant Army as the runtime-research authority model and retires
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:27:guild-authored research (LOCK-042 will close the retirement). Before any quant can be
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:28:instantiated under LOCK-041, the rule that **every instantiated quant carries its own
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:29:charter** must be binding. Without LOCK-040, a quant's authority class (deterministic /
optionsr_logs/decisions/LOCK-040_per_quant_charter.md:30:hybrid / LLM-advisory / operator) is implicit, the LLM authority boundary (LOCK-038) is
optionsr_logs/decisions/LOCK-040_amendment_001_research_governance.md:7:**Authority:** Master Plan v2 §4 (Quant Army populations), §5 (advancement gate), §8 (decisions & debt). LOCK-040 establishes the Quant Army as three peer quants with equal authority; this amendment governs *what they research and how they prove it*, leaving the per-quant operational charter (worktrees, branches, sign-offs) untouched.
optionsr_logs/decisions/LOCK-040_amendment_001_research_governance.md:16:LOCK-040 established three peer quants (Q-A, Q-B, Q-C) with equal authority to submit strategies through the advancement gate. The charter is silent on three structural questions that the build is about to force:
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:1:# LOCK-040 Amendment 002 — Fable 5 Reactivation: Runtime Model Authority for Research-Loop Roles
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:9:**Supporting evidence:** PR #187 (merged as `6746c76a7bb4fdd3cd9b06b0d9e0e6047769f34d`, 2026-07-03 16:58 EDT); PR #160 superseded by PR #187 (not GitHub auto-close — "Supersedes" is not an auto-close keyword; PR #160 closed manually or via merge of #187); Anthropic API smoke-test 2026-07-03; `OptionsRR_Checkpoint_2026-07-03.md` (four-orchestrator handoff)
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:19:1. **Fable 5 was decommissioned then reactivated.** During the decommissioning period, PR #160 was drafted to repoint hypothesis_agent + board_reviewer from Fable 5 → Opus 4.8. On 2026-07-03 Anthropic reactivated Fable 5; PR #187 flipped `FABLE5_HYPOTHESIS` and `FABLE5_BOARD` feature-flag defaults `false → true`, and PR #160 was superseded by PR #187 (closed as no-longer-needed).
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:20:2. **PR #187 was the first post-D55 PR-flow merge**, applying doctrine (D55 sole commit seam via Cursor) that had not yet been captured in any LOCK-*. Without a doctrine anchor, the *policy* (who can invoke Fable 5, under what conditions, with what fallback) drifts back into operational flag files that lack D40 protection scope.
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:24:The user correction of record — **"fable 5 is claude anthropic and the most powerful model"** — is treated as the doctrinal statement of Fable 5's status; this amendment expresses that status operationally.
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:34:The three research-loop roles are bound to Fable 5 as **primary**, Opus 4.8 as **fallback**, per the following table. This table is the doctrine source of truth; `config/claude_models.yaml` and `models/registry.yaml` are the operational reflection generated via `scripts/promote.py` (LOCK-002 sole-writer discipline).
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:38:| `hypothesis_agent` | `claude-fable-5` | `claude-opus-4-8` | `FABLE5_HYPOTHESIS` | `true` | Generative hypothesis authoring for Q-A/Q-B/Q-C |
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:39:| `board_reviewer` | `claude-fable-5` | `claude-opus-4-8` | `FABLE5_BOARD` | `true` | Board review of submitted hypotheses; three-model concurrence per LOCK-040 |
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:40:| `audit_agent` | `claude-fable-5` | `claude-opus-4-8` | (already default `true` since PR #145) | `true` | Post-run audit of strategy artifacts |
optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:42:**Effective behavior:** all three roles call Fable 5 on every generative or review run with no operator flag flip required. Silent fallback to Opus 4.8 is permitted **only** on Anthropic API outage or Fable 5 decommissioning event; any such fallback must be logged to `optionsr_logs/audits/model_fallback_<YYYY-MM-DD>.md` with reason and duration.
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:1:# LOCK-041 — Quant army infrastructure (git worktree per quant)
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:6:**Depends on:** LOCK-040 (per-quant charter rule; authority classes; write_scope contract).
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:8:**Amends:** none. Additive infrastructure.
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:9:**Scope:** `quants/_template/**`, `quants/_registry.yaml`, `scripts/new_quant.sh`,
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:10:`scripts/lint_quant_registry.py`, `.claude/hooks/quant-write-scope-check.sh`,
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:11:`.github/workflows/quant_write_scope.yml`, `optionsr_logs/decisions/LOCK-041.md`.
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:17:LOCK-040 ratified the charter rule (every quant has `charter.yaml` declaring
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:19:quant's code lives, *how* their work reaches `main`, or *what* enforces
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:25:- (b) git worktree per quant
optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:26:- (c) fork per quant
optionsr_logs/decisions/LOCK-042_retire_guilds.md:1:# LOCK-042 — Retire guild-as-org-unit
optionsr_logs/decisions/LOCK-042_retire_guilds.md:3:**Status:** ACTIVE (operator self-ratified per Master Plan v2 §14.3; enforcement at `44d38c6`; D7.1–D7.7 satisfied; D11 clarifies two senses of "guild")
optionsr_logs/decisions/LOCK-042_retire_guilds.md:6:**Supersedes:** the `Quants Guild` / `Devs Platform` / `Devs Infra` / `Devs Runtime` organizational scheme used in `CLAUDE.md`, `docs/guilds/`, and `config/*.yaml` headers prior to LOCK-040.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:9:**Forward-referenced by:** LOCK-040 §"Supersedes" and LOCK-040 §"Out of scope" both name LOCK-042 as the formal retirement of guild-authored research.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:15:The pre-LOCK-040 development model organized contributors into four "guilds":
optionsr_logs/decisions/LOCK-042_retire_guilds.md:18:those guilds as the unit of authority.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:23:that physically isolates each quant's write_scope. The guild abstraction no longer
optionsr_logs/decisions/LOCK-042_retire_guilds.md:27:LOCK-042 retires the guild abstraction in **live config** only. The
optionsr_logs/decisions/LOCK-042_retire_guilds.md:29:board reports that mention guilds) is left untouched per LOCK-009 immutability.
optionsr_logs/decisions/LOCK-042_retire_guilds.md:35:### D1 — Scope of retirement
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:1:# LOCK-043 — Intrinio Interim Research Substrate, Regime Classifier Service, and Live-Substrate Dormancy
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8:**Status:** RETIRED (permanent, no revival path; superseded by D56 on 2026-07-08)
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:15:**Trigger:** Operator pivot 2026-06-23 to Intrinio-primary research substrate for cost reasons; ORATS and Massive subscriptions paused. This trigger **supersedes** the original §7.8 wording ("Massive options + indices ingest event"); the original trigger is now a historical artifact, not an alternative path.
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:29:The operator has paused both ORATS and Massive subscriptions for cost reasons and pivoted to Intrinio as the primary data source for the OptionsRR research substrate. The pivot is **research-only** — live trading remains paused as it was before this LOCK, and the L1–L6 ladder is not rewired. The Quant Army needs a sanctioned dataset to author memos and run backtests; without LOCK-043 the bucket is unwritable per §7.6 of the master plan (every substrate artifact requires a LOCK with a sole writer).
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:36:| **I.stocks** | Intrinio EOD stocks bucket + ingest correctness rules |
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:37:| **I.options** | Intrinio EOD options API backfill path |
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:42:This is the largest substrate change since LOCK-029 named the Massive bars lake as canonical. Three independent adversarial reviewers (governance, ingest, quant) examined the v1 draft; their union of 12 blockers is resolved in this v2 text.
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:92:When a proxy is retired to canonical (LOCK-043 amendment), the gate re-validates all existing memos against the new axis definition. Memos that empirically relied on proxy-specific behavior must be re-submitted; the gate does not auto-promote.
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:100:### I.stocks — Intrinio EOD Stocks Sanction (immediate)
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:104:**Source dataset:** Intrinio US Composite EOD (`stock_prices_uscomp_since_2020-01-24_file-{1..27}.csv`), 27 CSVs, ~3.9 GB uncompressed, ~22.25M rows, 2020-01-24 through 2026-06-22, est. ~32K tickers (broader than Massive due to OTC + preferreds + warrants inclusion).
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:7:**Amends:** LOCK-043 — adds a selective Intrinio security-master, company-classification, and standardized-fundamentals sanction.
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:8:**Folds:** Intrinio MCP probe `am-1` (2026-06-23): `/securities/AAPL`, `/companies/AAPL`, `/fundamentals/AAPL-income_statement-2023-FY/standardized_financials`; follow-up sector taxonomy probes over financials/REIT and non-financial representative universes.
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:15:LOCK-043 sanctioned Intrinio as the interim research substrate but did not yet pin the exact security-master and fundamentals fields that downstream code may rely on. This amendment ratifies the narrow field surface verified through the Intrinio MCP probe on 2026-06-23 and records the observed sector/industry taxonomy needed to distinguish financials from REITs while Intrinio exposes SIC-division-style sectors rather than GICS sectors.
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:218:The K31 subscription-gate probe for `/fundamentals/AAPL-income_statement-2023-FY/standardized_financials` returned data and did **not** return 401/403. The first three returned standardized rows were:
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:226:Selective standardized-fundamentals reads are therefore sanctioned for research use through Intrinio MCP/tooling, subject to these constraints:
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:232:5. Any later 401/403 on standardized financials reopens K31 and must be recorded as substrate debt before new fundamentals-dependent research is chartered.
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:242:| `optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md` | Human-readable LOCK amendment ratification record. |
optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:251:- **K31:** If standardized financials later return 401/403, pause fundamentals-dependent research and record the subscription gap.
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:6:> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:24:LOCK-045 inscribes the **substrate topology** for OptionsRR's research lake and the **facade contract** all quant + agent code MUST use to access it. It is the canonical authority for:
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:27:2. **How** data is laid out (single bucket, prefix-isolated substrates, dual-format upload)
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:46:| **OD-D** | Single bucket + facade | §3 (bucket), §6 (facade), §8 (CI guardrails) |
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:56:**Bucket:** `s3://optionsrr-research-lake/`
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:59:**Versioning:** ENABLED on the bucket (cheap forensic recovery)
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:61:**Encryption:** SSE-S3 (AES-256) bucket default
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:71:**Cache path:** `~/.optionsrr/lake-cache/`
optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:74:**Refresh mechanism:** `scripts/sync_lake_cache.py` daemon, managed by `launchd` plist `com.optionsrr.lake-cache-sync.plist`
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:4:> `optionsrr-research-lake` (and other legacy buckets) in this document are
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:12:**Authority:** Operator ruling 2026-07-04 ("proceed — push authorized" sequence, Item 3: vendor-mirror bucket carve-out); PR-INGEST-703-001 Lead prompt
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:25:renamed to `LOCK-045_amendment_003_vendor_mirror_bucket.md` before
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:32:PR-INGEST-703-001 creates a **verbatim vendor-mirror S3 bucket**
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:34:holding byte-identical copies of three vendor datasets: Massive stocks
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:38:LOCK-045 OD-D established a **single-bucket doctrine** for the research
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:40:bucket, to minimize IAM/lifecycle/CloudTrail surface area (§4.2). A second
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:41:bucket therefore requires an explicit doctrine carve-out, not a silent
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:44:**Why a separate bucket rather than a prefix in the lake:** the mirror
optionsr_logs/decisions/LOCK-045_amendment_002_vendor_mirror_bucket.md:45:tier is (a) verbatim vendor bytes with no transcode/curation — mixing it
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:10:The S3 bucket `optionsrr-research-lake` — named as the research substrate in
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:13:legacy buckets. The successor substrate is
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:14:**`optionsrr-703-research-569016464204`**, created 2026-07-04 01:29:16 EDT and
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:30:- 01:29:16 `optionsrr-703-research-569016464204`
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:34:1. **Canonical bucket name:** `optionsrr-703-research-569016464204`.
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:35:2. **Symbolic access:** all Python code MUST reference the bucket via
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:36:   `optionsr.lib.buckets.OPTIONSRR_RESEARCH_BUCKET`. Literal
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:37:   `optionsrr-703-research-569016464204` is a lint failure **except**:
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:38:   (a) `src/optionsr/lib/buckets.py` (source of truth for the default),
optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:44:   045 body, 045 am-002) retain their original bucket names as ratified.
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:6:**Supersedes / amends:** none (additive — preserves LOCK-003 `RegimeState`, LOCK-006 `regime_v0_1_0`, LOCK-015 `MarketState` v1.2.0 byte-for-byte)
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:11:- `LOCK-045_research_lake_substrate_and_facade.md` (§6.2 facade for regime inputs)
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:20:Regime Feature Surface (Role 2), and ratifies the **two-role + one-snapshot
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:21:reconciliation** of the three regime-coded artifacts that previously coexisted
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:27:authority for the discrete regime label.
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:37:| Q3 | Runtime artifact path | **`optionsr_logs/runtime/regime-state.json`** (gitignored; directory created by this PR). |
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:38:| Q4 | Axis-math layer | **`indicators/regime_axes.py`** (RESCOPE-v2 forward-compat #1; precedent `indicators/b3_ensemble.py`). |
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:49:| **Role 1 — Classifier (preserved)** | `agents/regime.py` HMM+LightGBM `regime_v0_1_0` | `RegimeState` 5-label + distribution | LOCK-003, LOCK-006 | Untouched; sole authority for the M2.3 Risk veto label. |
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:50:| **Role 2 — EOD Regime Feature Surface (new)** | `indicators/regime_axes.py` (math) + `agents/regime_features.py` (orchestration + writer) | `RegimeFeatures` + `RegimeSnapshot`, serialized to `optionsr_logs/runtime/regime-state.json` | **LOCK-046** | Ships v1 in PR-REGIME-001. |
optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:51:| **Card (rewrite-renamed)** | `feature_registry/cards/regime_state.yaml` → `regime_features.yaml` | n/a | n/a | Renamed to remove confusability with the locked `RegimeState`. |
src/optionsr/lib/buckets.py:9:# in src/** or scripts/** where the literal bucket name may appear; all
src/optionsr/lib/buckets.py:10:# other code imports OPTIONSRR_RESEARCH_BUCKET from here.
src/optionsr/lib/buckets.py:11:OPTIONSRR_RESEARCH_BUCKET: str = os.environ.get(
src/optionsr/lib/buckets.py:12:    "OPTIONSRR_RESEARCH_BUCKET",
src/optionsr/lib/buckets.py:13:    "optionsrr-703-research-569016464204",
```

## S3 bucket probe

```text
# S3 bucket layout probe (read/list only)
## aws version
aws-cli/2.34.25 Python/3.14.3 Darwin/25.5.0 source/arm64
## canonical bucket top-level
                           PRE _manifests/
                           PRE massive-stocks/
                           PRE massive/
                           PRE orats/
## recursive first 300
2026-07-05 19:32:00      75715 _manifests/ingest_703_indices_2026-07-05.json
2026-07-06 10:03:53     525969 _manifests/ingest_703_orats_2026-07-06.json
2026-07-04 10:57:36    1344076 _manifests/ingest_703_stocks_2026-07-04.json
2026-07-06 22:03:15        219 _manifests/massive-stocks.sha256
2026-07-06 22:03:01  148153709 massive-stocks/corpactions/dividends.parquet
2026-07-06 20:38:09    2180768 massive-stocks/corpactions/splits.parquet
2026-07-04 13:43:52      76440 massive/us_indices/day_aggs_v1/2023/02/2023-02-14.csv.gz
2026-07-04 13:43:55     343035 massive/us_indices/day_aggs_v1/2023/02/2023-02-15.csv.gz
2026-07-04 13:43:54     338919 massive/us_indices/day_aggs_v1/2023/02/2023-02-16.csv.gz
2026-07-04 13:43:56     340055 massive/us_indices/day_aggs_v1/2023/02/2023-02-17.csv.gz
2026-07-04 13:43:55     248435 massive/us_indices/day_aggs_v1/2023/02/2023-02-20.csv.gz
2026-07-04 13:43:55     330049 massive/us_indices/day_aggs_v1/2023/02/2023-02-21.csv.gz
2026-07-04 13:43:59     346309 massive/us_indices/day_aggs_v1/2023/02/2023-02-22.csv.gz
2026-07-04 13:44:02     346978 massive/us_indices/day_aggs_v1/2023/02/2023-02-23.csv.gz
2026-07-04 13:43:55     329849 massive/us_indices/day_aggs_v1/2023/02/2023-02-24.csv.gz
2026-07-04 13:43:54     340609 massive/us_indices/day_aggs_v1/2023/02/2023-02-27.csv.gz
2026-07-04 13:43:56     344216 massive/us_indices/day_aggs_v1/2023/02/2023-02-28.csv.gz
2026-07-04 13:43:54     343119 massive/us_indices/day_aggs_v1/2023/03/2023-03-01.csv.gz
2026-07-04 13:43:55     344182 massive/us_indices/day_aggs_v1/2023/03/2023-03-02.csv.gz
2026-07-04 13:43:55     338097 massive/us_indices/day_aggs_v1/2023/03/2023-03-03.csv.gz
2026-07-04 13:43:55     348530 massive/us_indices/day_aggs_v1/2023/03/2023-03-06.csv.gz
2026-07-04 13:43:55     348907 massive/us_indices/day_aggs_v1/2023/03/2023-03-07.csv.gz
2026-07-04 13:43:56     354504 massive/us_indices/day_aggs_v1/2023/03/2023-03-08.csv.gz
2026-07-04 13:43:57     354384 massive/us_indices/day_aggs_v1/2023/03/2023-03-09.csv.gz
2026-07-04 13:44:01     345474 massive/us_indices/day_aggs_v1/2023/03/2023-03-10.csv.gz
2026-07-04 13:43:55     352550 massive/us_indices/day_aggs_v1/2023/03/2023-03-13.csv.gz
2026-07-04 13:43:57     352491 massive/us_indices/day_aggs_v1/2023/03/2023-03-14.csv.gz
2026-07-04 13:43:55     343241 massive/us_indices/day_aggs_v1/2023/03/2023-03-15.csv.gz
2026-07-04 13:43:55     358229 massive/us_indices/day_aggs_v1/2023/03/2023-03-16.csv.gz
2026-07-04 13:43:54     346551 massive/us_indices/day_aggs_v1/2023/03/2023-03-17.csv.gz
2026-07-04 13:43:57     350459 massive/us_indices/day_aggs_v1/2023/03/2023-03-20.csv.gz
2026-07-04 13:43:56     339953 massive/us_indices/day_aggs_v1/2023/03/2023-03-21.csv.gz
2026-07-04 13:44:01     354373 massive/us_indices/day_aggs_v1/2023/03/2023-03-22.csv.gz
2026-07-04 13:43:58     357262 massive/us_indices/day_aggs_v1/2023/03/2023-03-23.csv.gz
2026-07-04 13:43:58     351844 massive/us_indices/day_aggs_v1/2023/03/2023-03-24.csv.gz
2026-07-04 13:44:01     352190 massive/us_indices/day_aggs_v1/2023/03/2023-03-27.csv.gz
2026-07-04 13:43:58     355046 massive/us_indices/day_aggs_v1/2023/03/2023-03-28.csv.gz
2026-07-04 13:43:57     347283 massive/us_indices/day_aggs_v1/2023/03/2023-03-29.csv.gz
2026-07-04 13:43:58     349902 massive/us_indices/day_aggs_v1/2023/03/2023-03-30.csv.gz
2026-07-04 13:43:58     344670 massive/us_indices/day_aggs_v1/2023/03/2023-03-31.csv.gz
2026-07-04 13:43:59     357231 massive/us_indices/day_aggs_v1/2023/04/2023-04-03.csv.gz
2026-07-04 13:44:00     359065 massive/us_indices/day_aggs_v1/2023/04/2023-04-04.csv.gz
2026-07-04 13:43:58     350600 massive/us_indices/day_aggs_v1/2023/04/2023-04-05.csv.gz
2026-07-04 13:44:00     351163 massive/us_indices/day_aggs_v1/2023/04/2023-04-06.csv.gz
2026-07-04 13:43:59     222950 massive/us_indices/day_aggs_v1/2023/04/2023-04-07.csv.gz
2026-07-04 13:44:00     336722 massive/us_indices/day_aggs_v1/2023/04/2023-04-10.csv.gz
2026-07-04 13:44:01     350084 massive/us_indices/day_aggs_v1/2023/04/2023-04-11.csv.gz
2026-07-04 13:44:04     358827 massive/us_indices/day_aggs_v1/2023/04/2023-04-12.csv.gz
2026-07-04 13:44:01     355685 massive/us_indices/day_aggs_v1/2023/04/2023-04-13.csv.gz
2026-07-04 13:44:04     358407 massive/us_indices/day_aggs_v1/2023/04/2023-04-14.csv.gz
2026-07-04 13:44:02     355223 massive/us_indices/day_aggs_v1/2023/04/2023-04-17.csv.gz
2026-07-04 13:44:00     359065 massive/us_indices/day_aggs_v1/2023/04/2023-04-18.csv.gz
2026-07-04 13:44:02     354205 massive/us_indices/day_aggs_v1/2023/04/2023-04-19.csv.gz
2026-07-04 13:44:01     350093 massive/us_indices/day_aggs_v1/2023/04/2023-04-20.csv.gz
2026-07-04 13:44:03     355400 massive/us_indices/day_aggs_v1/2023/04/2023-04-21.csv.gz
2026-07-04 13:44:04     356295 massive/us_indices/day_aggs_v1/2023/04/2023-04-24.csv.gz
2026-07-04 13:44:07     342510 massive/us_indices/day_aggs_v1/2023/04/2023-04-25.csv.gz
2026-07-04 13:44:04     356086 massive/us_indices/day_aggs_v1/2023/04/2023-04-26.csv.gz
2026-07-04 13:44:03     349497 massive/us_indices/day_aggs_v1/2023/04/2023-04-27.csv.gz
2026-07-04 13:44:04     359268 massive/us_indices/day_aggs_v1/2023/04/2023-04-28.csv.gz
2026-07-04 13:44:04     338342 massive/us_indices/day_aggs_v1/2023/05/2023-05-01.csv.gz
2026-07-04 13:44:05     346974 massive/us_indices/day_aggs_v1/2023/05/2023-05-02.csv.gz
2026-07-04 13:44:04     357554 massive/us_indices/day_aggs_v1/2023/05/2023-05-03.csv.gz
2026-07-04 13:44:04     351153 massive/us_indices/day_aggs_v1/2023/05/2023-05-04.csv.gz
2026-07-04 13:44:05     342801 massive/us_indices/day_aggs_v1/2023/05/2023-05-05.csv.gz
2026-07-04 13:44:07     357965 massive/us_indices/day_aggs_v1/2023/05/2023-05-08.csv.gz
2026-07-04 13:44:04     355958 massive/us_indices/day_aggs_v1/2023/05/2023-05-09.csv.gz
2026-07-04 13:44:06     360949 massive/us_indices/day_aggs_v1/2023/05/2023-05-10.csv.gz
2026-07-04 13:44:05     351777 massive/us_indices/day_aggs_v1/2023/05/2023-05-11.csv.gz
2026-07-04 13:44:06     360069 massive/us_indices/day_aggs_v1/2023/05/2023-05-12.csv.gz
2026-07-04 13:44:08     356995 massive/us_indices/day_aggs_v1/2023/05/2023-05-15.csv.gz
2026-07-04 13:44:10     345230 massive/us_indices/day_aggs_v1/2023/05/2023-05-16.csv.gz
2026-07-04 13:44:08     354182 massive/us_indices/day_aggs_v1/2023/05/2023-05-17.csv.gz
2026-07-04 13:44:06     342481 massive/us_indices/day_aggs_v1/2023/05/2023-05-18.csv.gz
2026-07-04 13:44:07     352798 massive/us_indices/day_aggs_v1/2023/05/2023-05-19.csv.gz
2026-07-04 13:44:05     358210 massive/us_indices/day_aggs_v1/2023/05/2023-05-22.csv.gz
2026-07-04 13:44:07     352553 massive/us_indices/day_aggs_v1/2023/05/2023-05-23.csv.gz
2026-07-04 13:44:08     349701 massive/us_indices/day_aggs_v1/2023/05/2023-05-24.csv.gz
2026-07-04 13:44:08     353536 massive/us_indices/day_aggs_v1/2023/05/2023-05-25.csv.gz
2026-07-04 13:44:08     356850 massive/us_indices/day_aggs_v1/2023/05/2023-05-26.csv.gz
2026-07-04 13:44:07     249800 massive/us_indices/day_aggs_v1/2023/05/2023-05-29.csv.gz
2026-07-04 13:44:07     357238 massive/us_indices/day_aggs_v1/2023/05/2023-05-30.csv.gz
2026-07-04 13:44:11     353412 massive/us_indices/day_aggs_v1/2023/05/2023-05-31.csv.gz
2026-07-04 13:44:09     360140 massive/us_indices/day_aggs_v1/2023/06/2023-06-01.csv.gz
2026-07-04 13:44:09     347124 massive/us_indices/day_aggs_v1/2023/06/2023-06-02.csv.gz
2026-07-04 13:44:10     351309 massive/us_indices/day_aggs_v1/2023/06/2023-06-05.csv.gz
2026-07-04 13:44:11     357408 massive/us_indices/day_aggs_v1/2023/06/2023-06-06.csv.gz
2026-07-04 13:44:10     359842 massive/us_indices/day_aggs_v1/2023/06/2023-06-07.csv.gz
2026-07-04 13:44:11     359597 massive/us_indices/day_aggs_v1/2023/06/2023-06-08.csv.gz
2026-07-04 13:44:09     360907 massive/us_indices/day_aggs_v1/2023/06/2023-06-09.csv.gz
2026-07-04 13:44:10     360331 massive/us_indices/day_aggs_v1/2023/06/2023-06-12.csv.gz
2026-07-04 13:44:12     357141 massive/us_indices/day_aggs_v1/2023/06/2023-06-13.csv.gz
2026-07-04 13:44:11     364069 massive/us_indices/day_aggs_v1/2023/06/2023-06-14.csv.gz
2026-07-04 13:44:12     364781 massive/us_indices/day_aggs_v1/2023/06/2023-06-15.csv.gz
2026-07-04 13:44:14     360581 massive/us_indices/day_aggs_v1/2023/06/2023-06-16.csv.gz
2026-07-04 13:44:14     261689 massive/us_indices/day_aggs_v1/2023/06/2023-06-19.csv.gz
2026-07-04 13:44:10     354731 massive/us_indices/day_aggs_v1/2023/06/2023-06-20.csv.gz
2026-07-04 13:44:12     362861 massive/us_indices/day_aggs_v1/2023/06/2023-06-21.csv.gz
2026-07-04 13:44:13     355933 massive/us_indices/day_aggs_v1/2023/06/2023-06-22.csv.gz
2026-07-04 13:44:12     343859 massive/us_indices/day_aggs_v1/2023/06/2023-06-23.csv.gz
2026-07-04 13:44:11     360456 massive/us_indices/day_aggs_v1/2023/06/2023-06-26.csv.gz
2026-07-04 13:44:13     358465 massive/us_indices/day_aggs_v1/2023/06/2023-06-27.csv.gz
2026-07-04 13:44:13     359472 massive/us_indices/day_aggs_v1/2023/06/2023-06-28.csv.gz
2026-07-04 13:44:13     359715 massive/us_indices/day_aggs_v1/2023/06/2023-06-29.csv.gz
2026-07-04 13:44:13     355913 massive/us_indices/day_aggs_v1/2023/06/2023-06-30.csv.gz
2026-07-04 13:44:15     360698 massive/us_indices/day_aggs_v1/2023/07/2023-07-03.csv.gz
2026-07-04 13:44:12     258567 massive/us_indices/day_aggs_v1/2023/07/2023-07-04.csv.gz
2026-07-04 13:44:16     355161 massive/us_indices/day_aggs_v1/2023/07/2023-07-05.csv.gz
2026-07-04 13:44:14     345319 massive/us_indices/day_aggs_v1/2023/07/2023-07-06.csv.gz
2026-07-04 13:44:15     360672 massive/us_indices/day_aggs_v1/2023/07/2023-07-07.csv.gz
2026-07-04 13:44:15     359922 massive/us_indices/day_aggs_v1/2023/07/2023-07-10.csv.gz
2026-07-04 13:44:15     355865 massive/us_indices/day_aggs_v1/2023/07/2023-07-11.csv.gz
2026-07-04 13:44:16     356791 massive/us_indices/day_aggs_v1/2023/07/2023-07-12.csv.gz
2026-07-04 13:44:17     358439 massive/us_indices/day_aggs_v1/2023/07/2023-07-13.csv.gz
2026-07-04 13:44:17     357919 massive/us_indices/day_aggs_v1/2023/07/2023-07-14.csv.gz
2026-07-04 13:44:15     364009 massive/us_indices/day_aggs_v1/2023/07/2023-07-17.csv.gz
2026-07-04 13:44:15     360822 massive/us_indices/day_aggs_v1/2023/07/2023-07-18.csv.gz
2026-07-04 13:44:17     359350 massive/us_indices/day_aggs_v1/2023/07/2023-07-19.csv.gz
2026-07-04 13:44:18     358531 massive/us_indices/day_aggs_v1/2023/07/2023-07-20.csv.gz
2026-07-04 13:44:16     357733 massive/us_indices/day_aggs_v1/2023/07/2023-07-21.csv.gz
2026-07-04 13:44:16     361650 massive/us_indices/day_aggs_v1/2023/07/2023-07-24.csv.gz
2026-07-04 13:44:16     360840 massive/us_indices/day_aggs_v1/2023/07/2023-07-25.csv.gz
2026-07-04 13:44:16     364048 massive/us_indices/day_aggs_v1/2023/07/2023-07-26.csv.gz
2026-07-04 13:44:17     365012 massive/us_indices/day_aggs_v1/2023/07/2023-07-27.csv.gz
2026-07-04 13:44:19     357249 massive/us_indices/day_aggs_v1/2023/07/2023-07-28.csv.gz
2026-07-04 13:44:18     358352 massive/us_indices/day_aggs_v1/2023/07/2023-07-31.csv.gz
2026-07-04 13:44:17     358451 massive/us_indices/day_aggs_v1/2023/08/2023-08-01.csv.gz
2026-07-04 13:44:18     354793 massive/us_indices/day_aggs_v1/2023/08/2023-08-02.csv.gz
2026-07-04 13:44:18     360079 massive/us_indices/day_aggs_v1/2023/08/2023-08-03.csv.gz
2026-07-04 13:44:20     362009 massive/us_indices/day_aggs_v1/2023/08/2023-08-04.csv.gz
2026-07-04 13:44:18     355031 massive/us_indices/day_aggs_v1/2023/08/2023-08-07.csv.gz
2026-07-04 13:44:17     355839 massive/us_indices/day_aggs_v1/2023/08/2023-08-08.csv.gz
2026-07-04 13:44:19     361696 massive/us_indices/day_aggs_v1/2023/08/2023-08-09.csv.gz
2026-07-04 13:44:20     364501 massive/us_indices/day_aggs_v1/2023/08/2023-08-10.csv.gz
2026-07-04 13:44:24     361060 massive/us_indices/day_aggs_v1/2023/08/2023-08-11.csv.gz
2026-07-04 13:44:20     357485 massive/us_indices/day_aggs_v1/2023/08/2023-08-14.csv.gz
2026-07-04 13:44:19     345840 massive/us_indices/day_aggs_v1/2023/08/2023-08-15.csv.gz
2026-07-04 13:44:19     359393 massive/us_indices/day_aggs_v1/2023/08/2023-08-16.csv.gz
2026-07-04 13:44:20     362308 massive/us_indices/day_aggs_v1/2023/08/2023-08-17.csv.gz
2026-07-04 13:44:22     359230 massive/us_indices/day_aggs_v1/2023/08/2023-08-18.csv.gz
2026-07-04 13:44:21     363120 massive/us_indices/day_aggs_v1/2023/08/2023-08-21.csv.gz
2026-07-04 13:44:19     363621 massive/us_indices/day_aggs_v1/2023/08/2023-08-22.csv.gz
2026-07-04 13:44:20     354156 massive/us_indices/day_aggs_v1/2023/08/2023-08-23.csv.gz
2026-07-04 13:44:22     359787 massive/us_indices/day_aggs_v1/2023/08/2023-08-24.csv.gz
2026-07-04 13:44:23     363456 massive/us_indices/day_aggs_v1/2023/08/2023-08-25.csv.gz
2026-07-04 13:44:22     352441 massive/us_indices/day_aggs_v1/2023/08/2023-08-28.csv.gz
2026-07-04 13:44:21     364293 massive/us_indices/day_aggs_v1/2023/08/2023-08-29.csv.gz
2026-07-04 13:44:23     362574 massive/us_indices/day_aggs_v1/2023/08/2023-08-30.csv.gz
2026-07-04 13:44:24     360540 massive/us_indices/day_aggs_v1/2023/08/2023-08-31.csv.gz
2026-07-04 13:44:24     356230 massive/us_indices/day_aggs_v1/2023/09/2023-09-01.csv.gz
2026-07-04 13:44:22     261180 massive/us_indices/day_aggs_v1/2023/09/2023-09-04.csv.gz
2026-07-04 13:44:22     350967 massive/us_indices/day_aggs_v1/2023/09/2023-09-05.csv.gz
2026-07-04 13:44:25     364371 massive/us_indices/day_aggs_v1/2023/09/2023-09-06.csv.gz
2026-07-04 13:44:26     358503 massive/us_indices/day_aggs_v1/2023/09/2023-09-07.csv.gz
2026-07-04 13:44:24     360578 massive/us_indices/day_aggs_v1/2023/09/2023-09-08.csv.gz
2026-07-04 13:44:24     361099 massive/us_indices/day_aggs_v1/2023/09/2023-09-11.csv.gz
2026-07-04 13:44:26     360911 massive/us_indices/day_aggs_v1/2023/09/2023-09-12.csv.gz
2026-07-04 13:44:27     362419 massive/us_indices/day_aggs_v1/2023/09/2023-09-13.csv.gz
2026-07-04 13:44:24     354208 massive/us_indices/day_aggs_v1/2023/09/2023-09-14.csv.gz
2026-07-04 13:44:23     356090 massive/us_indices/day_aggs_v1/2023/09/2023-09-15.csv.gz
2026-07-04 13:44:25     360921 massive/us_indices/day_aggs_v1/2023/09/2023-09-18.csv.gz
2026-07-04 13:44:26     363107 massive/us_indices/day_aggs_v1/2023/09/2023-09-19.csv.gz
2026-07-04 13:44:25     362539 massive/us_indices/day_aggs_v1/2023/09/2023-09-20.csv.gz
2026-07-04 13:44:26     347540 massive/us_indices/day_aggs_v1/2023/09/2023-09-21.csv.gz
2026-07-04 13:44:26     360499 massive/us_indices/day_aggs_v1/2023/09/2023-09-22.csv.gz
2026-07-04 13:44:29     362689 massive/us_indices/day_aggs_v1/2023/09/2023-09-25.csv.gz
2026-07-04 13:44:26     354637 massive/us_indices/day_aggs_v1/2023/09/2023-09-26.csv.gz
2026-07-04 13:44:27     363250 massive/us_indices/day_aggs_v1/2023/09/2023-09-27.csv.gz
2026-07-04 13:44:25     361911 massive/us_indices/day_aggs_v1/2023/09/2023-09-28.csv.gz
2026-07-04 13:44:27     361995 massive/us_indices/day_aggs_v1/2023/09/2023-09-29.csv.gz
2026-07-04 13:44:27     346869 massive/us_indices/day_aggs_v1/2023/10/2023-10-02.csv.gz
2026-07-04 13:44:29     358383 massive/us_indices/day_aggs_v1/2023/10/2023-10-03.csv.gz
2026-07-04 13:44:28     362317 massive/us_indices/day_aggs_v1/2023/10/2023-10-04.csv.gz
2026-07-04 13:44:30     363333 massive/us_indices/day_aggs_v1/2023/10/2023-10-05.csv.gz
2026-07-04 13:44:27     364482 massive/us_indices/day_aggs_v1/2023/10/2023-10-06.csv.gz
2026-07-04 13:44:28     361659 massive/us_indices/day_aggs_v1/2023/10/2023-10-09.csv.gz
2026-07-04 13:44:27     355266 massive/us_indices/day_aggs_v1/2023/10/2023-10-10.csv.gz
2026-07-04 13:44:37     363301 massive/us_indices/day_aggs_v1/2023/10/2023-10-11.csv.gz
2026-07-04 13:44:30     362025 massive/us_indices/day_aggs_v1/2023/10/2023-10-12.csv.gz
2026-07-04 13:44:29     362597 massive/us_indices/day_aggs_v1/2023/10/2023-10-13.csv.gz
2026-07-04 13:44:28     357893 massive/us_indices/day_aggs_v1/2023/10/2023-10-16.csv.gz
2026-07-04 13:44:29     365594 massive/us_indices/day_aggs_v1/2023/10/2023-10-17.csv.gz
2026-07-04 13:44:29     353706 massive/us_indices/day_aggs_v1/2023/10/2023-10-18.csv.gz
2026-07-04 13:44:32     363278 massive/us_indices/day_aggs_v1/2023/10/2023-10-19.csv.gz
2026-07-04 13:44:32     361199 massive/us_indices/day_aggs_v1/2023/10/2023-10-20.csv.gz
2026-07-04 13:44:29     364308 massive/us_indices/day_aggs_v1/2023/10/2023-10-23.csv.gz
2026-07-04 13:44:33     351134 massive/us_indices/day_aggs_v1/2023/10/2023-10-24.csv.gz
2026-07-04 13:44:30     355963 massive/us_indices/day_aggs_v1/2023/10/2023-10-25.csv.gz
2026-07-04 13:44:33     361943 massive/us_indices/day_aggs_v1/2023/10/2023-10-26.csv.gz
2026-07-04 13:44:30     362546 massive/us_indices/day_aggs_v1/2023/10/2023-10-27.csv.gz
2026-07-04 13:44:31     358349 massive/us_indices/day_aggs_v1/2023/10/2023-10-30.csv.gz
2026-07-04 13:44:30     361423 massive/us_indices/day_aggs_v1/2023/10/2023-10-31.csv.gz
2026-07-04 13:44:32     360238 massive/us_indices/day_aggs_v1/2023/11/2023-11-01.csv.gz
2026-07-04 13:44:31     345669 massive/us_indices/day_aggs_v1/2023/11/2023-11-02.csv.gz
2026-07-04 13:44:32     349215 massive/us_indices/day_aggs_v1/2023/11/2023-11-03.csv.gz
2026-07-04 13:44:32     364194 massive/us_indices/day_aggs_v1/2023/11/2023-11-06.csv.gz
2026-07-04 13:44:32     362095 massive/us_indices/day_aggs_v1/2023/11/2023-11-07.csv.gz
2026-07-04 13:44:35     364137 massive/us_indices/day_aggs_v1/2023/11/2023-11-08.csv.gz
2026-07-04 13:44:34     363449 massive/us_indices/day_aggs_v1/2023/11/2023-11-09.csv.gz
2026-07-04 13:44:34     361652 massive/us_indices/day_aggs_v1/2023/11/2023-11-10.csv.gz
2026-07-04 13:44:32     361952 massive/us_indices/day_aggs_v1/2023/11/2023-11-13.csv.gz
2026-07-04 13:44:32     348708 massive/us_indices/day_aggs_v1/2023/11/2023-11-14.csv.gz
2026-07-04 13:44:36     363456 massive/us_indices/day_aggs_v1/2023/11/2023-11-15.csv.gz
2026-07-04 13:44:34     361990 massive/us_indices/day_aggs_v1/2023/11/2023-11-16.csv.gz
2026-07-04 13:44:38     357330 massive/us_indices/day_aggs_v1/2023/11/2023-11-17.csv.gz
2026-07-04 13:44:37     365342 massive/us_indices/day_aggs_v1/2023/11/2023-11-20.csv.gz
2026-07-04 13:44:34     358968 massive/us_indices/day_aggs_v1/2023/11/2023-11-21.csv.gz
2026-07-04 13:44:35     362235 massive/us_indices/day_aggs_v1/2023/11/2023-11-22.csv.gz
2026-07-04 13:44:34     263644 massive/us_indices/day_aggs_v1/2023/11/2023-11-23.csv.gz
2026-07-04 13:44:34     359856 massive/us_indices/day_aggs_v1/2023/11/2023-11-24.csv.gz
2026-07-04 13:44:36     362276 massive/us_indices/day_aggs_v1/2023/11/2023-11-27.csv.gz
2026-07-04 13:44:35     364572 massive/us_indices/day_aggs_v1/2023/11/2023-11-28.csv.gz
2026-07-04 13:44:35     360352 massive/us_indices/day_aggs_v1/2023/11/2023-11-29.csv.gz
2026-07-04 13:44:36     365458 massive/us_indices/day_aggs_v1/2023/11/2023-11-30.csv.gz
2026-07-04 13:44:35     365278 massive/us_indices/day_aggs_v1/2023/12/2023-12-01.csv.gz
2026-07-04 13:44:36     364889 massive/us_indices/day_aggs_v1/2023/12/2023-12-04.csv.gz
2026-07-04 13:44:37     358109 massive/us_indices/day_aggs_v1/2023/12/2023-12-05.csv.gz
2026-07-04 13:44:37     358869 massive/us_indices/day_aggs_v1/2023/12/2023-12-06.csv.gz
2026-07-04 13:44:36     365221 massive/us_indices/day_aggs_v1/2023/12/2023-12-07.csv.gz
2026-07-04 13:44:38     364346 massive/us_indices/day_aggs_v1/2023/12/2023-12-08.csv.gz
2026-07-04 13:44:37     362099 massive/us_indices/day_aggs_v1/2023/12/2023-12-11.csv.gz
2026-07-04 13:44:37     363547 massive/us_indices/day_aggs_v1/2023/12/2023-12-12.csv.gz
2026-07-04 13:44:38     367002 massive/us_indices/day_aggs_v1/2023/12/2023-12-13.csv.gz
2026-07-04 13:44:39     358565 massive/us_indices/day_aggs_v1/2023/12/2023-12-14.csv.gz
2026-07-04 13:44:39     364016 massive/us_indices/day_aggs_v1/2023/12/2023-12-15.csv.gz
2026-07-04 13:44:38     364817 massive/us_indices/day_aggs_v1/2023/12/2023-12-18.csv.gz
2026-07-04 13:44:39     356714 massive/us_indices/day_aggs_v1/2023/12/2023-12-19.csv.gz
2026-07-04 13:44:40     365484 massive/us_indices/day_aggs_v1/2023/12/2023-12-20.csv.gz
2026-07-04 13:44:40     358654 massive/us_indices/day_aggs_v1/2023/12/2023-12-21.csv.gz
2026-07-04 13:44:38     359565 massive/us_indices/day_aggs_v1/2023/12/2023-12-22.csv.gz
2026-07-04 13:44:39     236842 massive/us_indices/day_aggs_v1/2023/12/2023-12-25.csv.gz
2026-07-04 13:44:39     343090 massive/us_indices/day_aggs_v1/2023/12/2023-12-26.csv.gz
2026-07-04 13:44:40     368156 massive/us_indices/day_aggs_v1/2023/12/2023-12-27.csv.gz
2026-07-04 13:44:39     364788 massive/us_indices/day_aggs_v1/2023/12/2023-12-28.csv.gz
2026-07-04 13:44:40     358912 massive/us_indices/day_aggs_v1/2023/12/2023-12-29.csv.gz
2026-07-04 13:44:56     204146 massive/us_indices/day_aggs_v1/2024/01/2024-01-01.csv.gz
2026-07-04 13:44:59     362983 massive/us_indices/day_aggs_v1/2024/01/2024-01-02.csv.gz
2026-07-04 13:44:58     354895 massive/us_indices/day_aggs_v1/2024/01/2024-01-03.csv.gz
2026-07-04 13:45:00     366504 massive/us_indices/day_aggs_v1/2024/01/2024-01-04.csv.gz
2026-07-04 13:44:59     366264 massive/us_indices/day_aggs_v1/2024/01/2024-01-05.csv.gz
2026-07-04 13:45:21     361369 massive/us_indices/day_aggs_v1/2024/01/2024-01-08.csv.gz
2026-07-04 13:45:00     358348 massive/us_indices/day_aggs_v1/2024/01/2024-01-09.csv.gz
2026-07-04 13:45:00     365931 massive/us_indices/day_aggs_v1/2024/01/2024-01-10.csv.gz
2026-07-04 13:44:58     363523 massive/us_indices/day_aggs_v1/2024/01/2024-01-11.csv.gz
2026-07-04 13:44:59     367396 massive/us_indices/day_aggs_v1/2024/01/2024-01-12.csv.gz
2026-07-04 13:45:01     258175 massive/us_indices/day_aggs_v1/2024/01/2024-01-15.csv.gz
2026-07-04 13:44:59     358410 massive/us_indices/day_aggs_v1/2024/01/2024-01-16.csv.gz
2026-07-04 13:45:00     358572 massive/us_indices/day_aggs_v1/2024/01/2024-01-17.csv.gz
2026-07-04 13:44:57     365778 massive/us_indices/day_aggs_v1/2024/01/2024-01-18.csv.gz
2026-07-04 13:44:57     364329 massive/us_indices/day_aggs_v1/2024/01/2024-01-19.csv.gz
2026-07-04 13:44:58     360297 massive/us_indices/day_aggs_v1/2024/01/2024-01-22.csv.gz
2026-07-04 13:45:01     366737 massive/us_indices/day_aggs_v1/2024/01/2024-01-23.csv.gz
2026-07-04 13:44:58     366629 massive/us_indices/day_aggs_v1/2024/01/2024-01-24.csv.gz
2026-07-04 13:44:58     361955 massive/us_indices/day_aggs_v1/2024/01/2024-01-25.csv.gz
2026-07-04 13:44:58     358649 massive/us_indices/day_aggs_v1/2024/01/2024-01-26.csv.gz
2026-07-04 13:45:02     367308 massive/us_indices/day_aggs_v1/2024/01/2024-01-29.csv.gz
2026-07-04 13:44:58     363519 massive/us_indices/day_aggs_v1/2024/01/2024-01-30.csv.gz
2026-07-04 13:44:58     366626 massive/us_indices/day_aggs_v1/2024/01/2024-01-31.csv.gz
2026-07-04 13:44:57     364712 massive/us_indices/day_aggs_v1/2024/02/2024-02-01.csv.gz
2026-07-04 13:45:00     363918 massive/us_indices/day_aggs_v1/2024/02/2024-02-02.csv.gz
2026-07-04 13:45:02     353034 massive/us_indices/day_aggs_v1/2024/02/2024-02-05.csv.gz
2026-07-04 13:45:00     367480 massive/us_indices/day_aggs_v1/2024/02/2024-02-06.csv.gz
2026-07-04 13:45:00     365816 massive/us_indices/day_aggs_v1/2024/02/2024-02-07.csv.gz
2026-07-04 13:45:01     363907 massive/us_indices/day_aggs_v1/2024/02/2024-02-08.csv.gz
2026-07-04 13:45:00     363630 massive/us_indices/day_aggs_v1/2024/02/2024-02-09.csv.gz
2026-07-04 13:45:02     360960 massive/us_indices/day_aggs_v1/2024/02/2024-02-12.csv.gz
2026-07-04 13:45:06     357348 massive/us_indices/day_aggs_v1/2024/02/2024-02-13.csv.gz
2026-07-04 13:45:02     360235 massive/us_indices/day_aggs_v1/2024/02/2024-02-14.csv.gz
2026-07-04 13:45:03     359535 massive/us_indices/day_aggs_v1/2024/02/2024-02-15.csv.gz
2026-07-04 13:45:02     363036 massive/us_indices/day_aggs_v1/2024/02/2024-02-16.csv.gz
2026-07-04 13:45:03     261476 massive/us_indices/day_aggs_v1/2024/02/2024-02-19.csv.gz
2026-07-04 13:45:01     361248 massive/us_indices/day_aggs_v1/2024/02/2024-02-20.csv.gz
2026-07-04 13:45:03     365821 massive/us_indices/day_aggs_v1/2024/02/2024-02-21.csv.gz
2026-07-04 13:45:04     357862 massive/us_indices/day_aggs_v1/2024/02/2024-02-22.csv.gz
2026-07-04 13:45:03     364466 massive/us_indices/day_aggs_v1/2024/02/2024-02-23.csv.gz
2026-07-04 13:45:04     366613 massive/us_indices/day_aggs_v1/2024/02/2024-02-26.csv.gz
2026-07-04 13:45:07     364981 massive/us_indices/day_aggs_v1/2024/02/2024-02-27.csv.gz
2026-07-04 13:45:05     367320 massive/us_indices/day_aggs_v1/2024/02/2024-02-28.csv.gz
2026-07-04 13:45:08     365487 massive/us_indices/day_aggs_v1/2024/02/2024-02-29.csv.gz
2026-07-04 13:45:04     364233 massive/us_indices/day_aggs_v1/2024/03/2024-03-01.csv.gz
2026-07-04 13:45:08     365882 massive/us_indices/day_aggs_v1/2024/03/2024-03-04.csv.gz
2026-07-04 13:45:04     366670 massive/us_indices/day_aggs_v1/2024/03/2024-03-05.csv.gz
2026-07-04 13:45:05     363928 massive/us_indices/day_aggs_v1/2024/03/2024-03-06.csv.gz
2026-07-04 13:45:08     362199 massive/us_indices/day_aggs_v1/2024/03/2024-03-07.csv.gz
2026-07-04 13:45:04     366501 massive/us_indices/day_aggs_v1/2024/03/2024-03-08.csv.gz
2026-07-04 13:45:07     359760 massive/us_indices/day_aggs_v1/2024/03/2024-03-11.csv.gz
2026-07-04 13:45:07     366112 massive/us_indices/day_aggs_v1/2024/03/2024-03-12.csv.gz
2026-07-04 13:45:06     366311 massive/us_indices/day_aggs_v1/2024/03/2024-03-13.csv.gz
2026-07-04 13:45:06     364304 massive/us_indices/day_aggs_v1/2024/03/2024-03-14.csv.gz
2026-07-04 13:45:08     364759 massive/us_indices/day_aggs_v1/2024/03/2024-03-15.csv.gz
2026-07-04 13:45:08     367359 massive/us_indices/day_aggs_v1/2024/03/2024-03-18.csv.gz
2026-07-04 13:45:07     365316 massive/us_indices/day_aggs_v1/2024/03/2024-03-19.csv.gz
2026-07-04 13:45:08     366953 massive/us_indices/day_aggs_v1/2024/03/2024-03-20.csv.gz
2026-07-04 13:45:09     360036 massive/us_indices/day_aggs_v1/2024/03/2024-03-21.csv.gz
2026-07-04 13:45:10     364634 massive/us_indices/day_aggs_v1/2024/03/2024-03-22.csv.gz
2026-07-04 13:45:07     362371 massive/us_indices/day_aggs_v1/2024/03/2024-03-25.csv.gz
2026-07-04 13:45:08     363570 massive/us_indices/day_aggs_v1/2024/03/2024-03-26.csv.gz
2026-07-04 13:45:08     355320 massive/us_indices/day_aggs_v1/2024/03/2024-03-27.csv.gz
2026-07-04 13:45:09     358153 massive/us_indices/day_aggs_v1/2024/03/2024-03-28.csv.gz
2026-07-04 13:45:08     226406 massive/us_indices/day_aggs_v1/2024/03/2024-03-29.csv.gz
## old bucket probes
### optionsrr-research-lake

aws: [ERROR]: An error occurred (NoSuchBucket) when calling the ListObjectsV2 operation: The specified bucket does not exist
### optionsrr-data-569016464204

aws: [ERROR]: An error occurred (NoSuchBucket) when calling the ListObjectsV2 operation: The specified bucket does not exist
### optionsrr-intrinio-569016464204

aws: [ERROR]: An error occurred (NoSuchBucket) when calling the ListObjectsV2 operation: The specified bucket does not exist
```

## Stage 3 loop evidence

```text
# Stage 3 loop evidence (grep -Hn exact lines)

## Spawn: run_loop_cycle imports / CLI / env / pipeline
scripts/research/run_loop_cycle.py:19:  over the lake (``EdgeCampaignRunner``) -> the deterministic four-metric gate
scripts/research/run_loop_cycle.py:20:  decides (``evaluate_gate``, binding) -> on a survivor the three-Opus Board
scripts/research/run_loop_cycle.py:21:  signs off (``ClaudeBoardReviewer`` x3) -> an edge report is written -> a
scripts/research/run_loop_cycle.py:22:  survivor self-promotes to ``current_paper`` (paper ONLY).
scripts/research/run_loop_cycle.py:24:Safety (unchanged): the loop self-promotes to ``current_paper`` ONLY (it passes
scripts/research/run_loop_cycle.py:25:``initiated_by="research_loop"`` so ``promote.py`` rejects any ``current_live``);
scripts/research/run_loop_cycle.py:27:``anthropic`` SDK + ``ANTHROPIC_API_KEY`` in ``~/.optionsrr/.env`` when armed.
scripts/research/run_loop_cycle.py:54:_CAP_STATE = _RESEARCH_DIR / "promotion_cap_state.json"
scripts/research/run_loop_cycle.py:60:_REPORTS_DIR = _REPO_ROOT / "optionsr_logs" / "reports"
scripts/research/run_loop_cycle.py:135:    """{basename: sha256hex} for a ``file://`` artifact (LOCK-002 paper-slot req)."""
scripts/research/run_loop_cycle.py:150:def _make_promote_fn() -> Callable[..., None]:
scripts/research/run_loop_cycle.py:151:    """Adapter: the loop calls promote_fn(**kwargs); promote() needs force + sha256.
scripts/research/run_loop_cycle.py:153:    Loads ``scripts/promote.py`` in-process and calls its ``promote()`` (the sole
scripts/research/run_loop_cycle.py:154:    registry writer; it commits with its own ``promote.py`` git trailer). The loop
scripts/research/run_loop_cycle.py:155:    only ever passes ``slot='current_paper'`` + ``initiated_by='research_loop'``,
scripts/research/run_loop_cycle.py:156:    so ``current_live`` stays unreachable (fail-closed allowlist in promote.py).
scripts/research/run_loop_cycle.py:158:    promote_mod = _load_script_module(_REPO_ROOT / "scripts" / "promote.py", "_loop_promote_mod")
scripts/research/run_loop_cycle.py:160:    def _promote(
scripts/research/run_loop_cycle.py:168:        promoted_by: str | None,
scripts/research/run_loop_cycle.py:170:        promote_mod.promote(
scripts/research/run_loop_cycle.py:179:            promoted_by=promoted_by,
scripts/research/run_loop_cycle.py:182:    return _promote
scripts/research/run_loop_cycle.py:224:    The count fn (read-before-gate) and the increment fn (after-gate) both target
scripts/research/run_loop_cycle.py:392:    ``persist.push_failed`` and returns normally — never propagates.
scripts/research/run_loop_cycle.py:447:    (called at step 0 of each ``run_cycle``) mints a ``CAMP-<hex>`` id and
scripts/research/run_loop_cycle.py:456:    from optionsr.agents.research.board import ClaudeBoardReviewer
scripts/research/run_loop_cycle.py:457:    from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
scripts/research/run_loop_cycle.py:462:    from optionsr.agents.research.reports import write_edge_report
scripts/research/run_loop_cycle.py:465:    # (step 7) — both within the same run_cycle call.
scripts/research/run_loop_cycle.py:482:        promotion_cap=int(os.environ.get("RESEARCH_LOOP_PROMOTION_CAP", "1")),
scripts/research/run_loop_cycle.py:507:        campaign_runner=EdgeCampaignRunner(
scripts/research/run_loop_cycle.py:514:        promote_fn=_make_promote_fn(),
scripts/research/run_loop_cycle.py:525:        report_fn=functools.partial(write_edge_report, _REPORTS_DIR),
scripts/research/run_loop_cycle.py:535:        # gate_fn defaults to evaluate_gate (lib/afml; no hand-rolled literals).
scripts/research/run_loop_cycle.py:536:        board_on_every_cycle=os.environ.get("RESEARCH_BOARD_EVERY_CYCLE", "").strip().lower()
scripts/research/run_loop_cycle.py:575:def main() -> int:
scripts/research/run_loop_cycle.py:584:        promotion_cap=int(os.environ.get("RESEARCH_LOOP_PROMOTION_CAP", "1")),
scripts/research/run_loop_cycle.py:594:    from optionsr.agents.research.loop import run_cycle
scripts/research/run_loop_cycle.py:599:    # except handler even if the exception escapes before run_cycle returns a
scripts/research/run_loop_cycle.py:601:    # never fired (e.g. exception thrown before run_cycle entered).
scripts/research/run_loop_cycle.py:615:        outcome = run_cycle(cfg)
scripts/research/run_loop_cycle.py:637:        print(f"  edge={outcome.hypothesis.edge_id} promoted={outcome.promoted}")
src/optionsr/agents/research/loop.py:5:the FULL deterministic gate (binding) -> trial manifest +1 -> cemetery-write
src/optionsr/agents/research/loop.py:6:failures -> on a gate-clearing survivor, unanimous three-Opus Board sign-off ->
src/optionsr/agents/research/loop.py:7:self-promote to ``current_paper`` (only) + write the auto-promotion record.
src/optionsr/agents/research/loop.py:10:- the deterministic gate is the binding pass/fail; the Board is only consulted on
src/optionsr/agents/research/loop.py:12:- the loop self-promotes to ``current_paper`` ONLY (it passes
src/optionsr/agents/research/loop.py:13:  ``initiated_by="research_loop"`` so ``promote.py`` rejects any ``current_live``);
src/optionsr/agents/research/loop.py:14:- the kill file is checked at the top AND mid-cycle; the promotion cap and
src/optionsr/agents/research/loop.py:26:from optionsr.agents.research.board import run_board, write_auto_promotion_record
src/optionsr/agents/research/loop.py:29:from optionsr.agents.research.gate import evaluate_gate
src/optionsr/agents/research/loop.py:31:from optionsr.agents.research.protocols import BoardReviewer, CampaignRunner, HypothesisAgent
src/optionsr/agents/research/loop.py:35:    CampaignResult,
src/optionsr/agents/research/loop.py:53:# promote_fn signature: (*, slot, key, artifact_uri, metrics, lock_ref,
src/optionsr/agents/research/loop.py:54:#                         initiated_by, promoted_by) -> None
src/optionsr/agents/research/loop.py:57:# report_fn signature: (*, hypothesis, campaign, gate, board, outcome,
src/optionsr/agents/research/loop.py:59:# edge calibration report. The production default binds
src/optionsr/agents/research/loop.py:60:# reports.write_edge_report to a reports dir; tests inject a recorder.
src/optionsr/agents/research/loop.py:68:    ``board_on_every_cycle`` (default False) also consults the three-Opus Board on
src/optionsr/agents/research/loop.py:69:    FAIL / UNDERPOWERED / BLOCKED cycles, report-only (PR-REPORT-UPGRADE-036): the
src/optionsr/agents/research/loop.py:70:    verdicts enrich the edge report and the CycleOutcome but never feed promotion,
src/optionsr/agents/research/loop.py:71:    cemetery, anomaly, or halt logic — the deterministic gate stays binding.
src/optionsr/agents/research/loop.py:76:    campaign_runner: CampaignRunner
src/optionsr/agents/research/loop.py:78:    promote_fn: PromoteFn
src/optionsr/agents/research/loop.py:104:    # BLOCKED cycles (not only on a gate ADVANCE), so the auditor / tester / risk
src/optionsr/agents/research/loop.py:105:    # lenses sharpen those reports too (PR-REPORT-UPGRADE-036). It is REPORT-ONLY:
src/optionsr/agents/research/loop.py:106:    # an every-cycle Board never feeds the promotion, cemetery, anomaly, or halt
src/optionsr/agents/research/loop.py:107:    # paths. Default False -> zero behaviour change for existing callers; the gate
src/optionsr/agents/research/loop.py:109:    board_on_every_cycle: bool = False
src/optionsr/agents/research/loop.py:111:    # The deterministic gate. Production default routes through lib/afml/gates.py
src/optionsr/agents/research/loop.py:113:    # loop's promotion/halt logic without crafting gate-passing data.
src/optionsr/agents/research/loop.py:114:    gate_fn: Callable[[CampaignResult], GateOutcome] = evaluate_gate
src/optionsr/agents/research/loop.py:119:    # of them today) gates BYTE-IDENTICALLY. Production wires both in
src/optionsr/agents/research/loop.py:124:    # per config/generated_multiplicity.yaml). Read BEFORE the gate so the current
src/optionsr/agents/research/loop.py:129:    # AFTER the gate adjudicates it (mirroring trial_increment_fn's position), so
src/optionsr/agents/research/loop.py:137:    # EVERY campaign writes an edge report (pass / fail / blocked); a
src/optionsr/agents/research/loop.py:139:    report_fn: ReportFn | None = None
src/optionsr/agents/research/loop.py:169:        "The deterministic four-metric advancement gate disposes; the Hypothesis "
src/optionsr/agents/research/loop.py:176:def _board_context(hypothesis: Hypothesis, campaign: CampaignResult, gate: GateOutcome) -> str:
src/optionsr/agents/research/loop.py:177:    metrics = ", ".join(f"{k}={v:.4f}" for k, v in sorted(gate.metrics.items()))
src/optionsr/agents/research/loop.py:179:        f"Review sleeve {hypothesis.sleeve_id} (edge {hypothesis.edge_id}) for promotion to "
src/optionsr/agents/research/loop.py:181:        f"Deterministic gate: {gate.verdict} (advanced={gate.advanced}); metrics: {metrics}\n"
src/optionsr/agents/research/loop.py:184:        "You may BLOCK but cannot override the deterministic gate."
src/optionsr/agents/research/loop.py:188:def _every_cycle_board(
src/optionsr/agents/research/loop.py:191:    campaign: CampaignResult,
src/optionsr/agents/research/loop.py:192:    gate: GateOutcome | None,
src/optionsr/agents/research/loop.py:194:    """Report-only Board on a non-advance cycle (``board_on_every_cycle``).
src/optionsr/agents/research/loop.py:196:    Returns None unless the flag is set. The verdicts enrich the report and the
src/optionsr/agents/research/loop.py:197:    CycleOutcome only -- they NEVER feed the promotion, cemetery, anomaly, or halt
src/optionsr/agents/research/loop.py:198:    logic (the gate stays binding; this cannot promote a FAIL).
src/optionsr/agents/research/loop.py:200:    if not cfg.board_on_every_cycle:
src/optionsr/agents/research/loop.py:207:    elif gate is not None:
src/optionsr/agents/research/loop.py:208:        metrics = ", ".join(f"{k}={v:.4f}" for k, v in sorted(gate.metrics.items()))
src/optionsr/agents/research/loop.py:210:            f"Deterministic gate: {gate.verdict} (advanced={gate.advanced}); metrics: {metrics}. "
src/optionsr/agents/research/loop.py:211:            "The gate is BINDING; you cannot overturn it."
src/optionsr/agents/research/loop.py:214:        detail = "No gate result available."
src/optionsr/agents/research/loop.py:218:        "Sharpen the FAIL / UNDERPOWERED / BLOCKED read. You cannot promote anything here; "
src/optionsr/agents/research/loop.py:221:    board = run_board(cfg.reviewers, context=context)
src/optionsr/agents/research/loop.py:222:    for v in board.verdicts:
src/optionsr/agents/research/loop.py:223:        _log(cfg, "research.board_verdict", campaign.correlation_id, role=v.role, verdict=v.verdict)
src/optionsr/agents/research/loop.py:224:    return board
src/optionsr/agents/research/loop.py:228:    cfg: LoopConfig, hypothesis: Hypothesis, gate: GateOutcome, cid: str, dissent: str
src/optionsr/agents/research/loop.py:234:        f"Sleeve {hypothesis.sleeve_id} cleared the deterministic gate ({gate.verdict}) "
src/optionsr/agents/research/loop.py:241:    cfg: LoopConfig, hypothesis: Hypothesis, campaign: CampaignResult, cid: str
src/optionsr/agents/research/loop.py:264:def _write_report(
src/optionsr/agents/research/loop.py:267:    campaign: CampaignResult,
src/optionsr/agents/research/loop.py:268:    gate: GateOutcome | None,
src/optionsr/agents/research/loop.py:269:    board: BoardOutcome | None,
src/optionsr/agents/research/loop.py:273:    """Write the per-campaign edge report (every campaign, pass / fail / blocked)."""
src/optionsr/agents/research/loop.py:274:    if cfg.report_fn is None:
src/optionsr/agents/research/loop.py:276:    path = cfg.report_fn(
src/optionsr/agents/research/loop.py:279:        gate=gate,
src/optionsr/agents/research/loop.py:280:        board=board,
src/optionsr/agents/research/loop.py:285:    _log(cfg, "research.edge_report_written", cid, report_path=str(path), outcome=outcome)
src/optionsr/agents/research/loop.py:288:def run_cycle(cfg: LoopConfig) -> CycleOutcome:
src/optionsr/agents/research/loop.py:369:    #     still write the edge report. The gate never runs on a non-"ok" result.
src/optionsr/agents/research/loop.py:372:        board = _every_cycle_board(cfg, hypothesis, campaign, None)
src/optionsr/agents/research/loop.py:373:        _write_report(cfg, hypothesis, campaign, None, board, "blocked", cid)
src/optionsr/agents/research/loop.py:375:        return CycleOutcome(stage="blocked", correlation_id=cid, hypothesis=hypothesis, board=board)
src/optionsr/agents/research/loop.py:377:    # 5c. PR-GATE-GLOBAL-MULTIPLICITY: a GENERATED edge's gate must deflate
src/optionsr/agents/research/loop.py:379:    #     grid. Source the effective n_study floor here, BEFORE the gate, and
src/optionsr/agents/research/loop.py:381:    #     manifest increment lands AFTER the gate (step 7b), mirroring the global
src/optionsr/agents/research/loop.py:383:    #     gates.py is untouched: only how n_study is SOURCED changes, via the
src/optionsr/agents/research/loop.py:384:    #     existing stage_b_gate / delta1_oos_verdict n_study/n_trials signatures.
src/optionsr/agents/research/loop.py:389:        # PR-GEN-MANIFEST-DURABILITY (LOCK-036): the read-before-gate seam runs the
src/optionsr/agents/research/loop.py:393:        # CRITICAL anomaly and HALT rather than gate against a stale, too-low count.
src/optionsr/agents/research/loop.py:416:    # 6. evaluate the deterministic gate (BINDING; lib/afml/gates.py only)
src/optionsr/agents/research/loop.py:417:    gate = cfg.gate_fn(campaign)
src/optionsr/agents/research/loop.py:420:        "research.gate_result",
src/optionsr/agents/research/loop.py:422:        verdict=gate.verdict,
src/optionsr/agents/research/loop.py:423:        advanced=gate.advanced,
src/optionsr/agents/research/loop.py:424:        **{k: round(v, 4) for k, v in gate.metrics.items()},
src/optionsr/agents/research/loop.py:433:    #     generated-family manifest (its configuration count) AFTER the gate has
src/optionsr/agents/research/loop.py:436:    #     after the gate (the read at 5c added this cycle synthetically), so the
src/optionsr/agents/research/loop.py:437:    #     family count the gate saw this cycle and the disk state stay consistent.
src/optionsr/agents/research/loop.py:447:    if gate.verdict == "FAIL":
src/optionsr/agents/research/loop.py:450:        # cemetery. The predicate is deterministic (data_coverage); the gate
src/optionsr/agents/research/loop.py:465:                verdict=gate.verdict,
src/optionsr/agents/research/loop.py:489:            board = _every_cycle_board(cfg, hypothesis, campaign, gate)
src/optionsr/agents/research/loop.py:490:            _write_report(cfg, hypothesis, campaign, gate, board, "fail_provisional_data", cid)
src/optionsr/agents/research/loop.py:495:                gate=gate,
src/optionsr/agents/research/loop.py:496:                board=board,
src/optionsr/agents/research/loop.py:504:        board = _every_cycle_board(cfg, hypothesis, campaign, gate)
src/optionsr/agents/research/loop.py:505:        _write_report(cfg, hypothesis, campaign, gate, board, "gate_fail", cid)
src/optionsr/agents/research/loop.py:507:            stage="gate_fail", correlation_id=cid, hypothesis=hypothesis, gate=gate, board=board
src/optionsr/agents/research/loop.py:510:    if gate.verdict == "UNDERPOWERED":
src/optionsr/agents/research/loop.py:511:        _log(cfg, "research.gate_underpowered", cid)  # no FAIL, no cemetery (LOCK-027)
src/optionsr/agents/research/loop.py:512:        board = _every_cycle_board(cfg, hypothesis, campaign, gate)
src/optionsr/agents/research/loop.py:513:        _write_report(cfg, hypothesis, campaign, gate, board, "gate_underpowered", cid)
src/optionsr/agents/research/loop.py:515:            stage="gate_underpowered",
src/optionsr/agents/research/loop.py:518:            gate=gate,
src/optionsr/agents/research/loop.py:519:            board=board,
src/optionsr/agents/research/loop.py:522:    # gate.verdict == "ADVANCE": a survivor. ONLY now is the Board consulted, so a
src/optionsr/agents/research/loop.py:524:    context = _board_context(hypothesis, campaign, gate)
src/optionsr/agents/research/loop.py:525:    board = run_board(cfg.reviewers, context=context)
src/optionsr/agents/research/loop.py:526:    for v in board.verdicts:
src/optionsr/agents/research/loop.py:529:            "research.board_verdict",
src/optionsr/agents/research/loop.py:533:            report_uri=v.report_uri,
src/optionsr/agents/research/loop.py:536:    if not board.unanimous_pass:
src/optionsr/agents/research/loop.py:537:        dissent = ", ".join(f"{v.role}:{v.verdict}" for v in board.dissent)
src/optionsr/agents/research/loop.py:541:        errored = any(v.errored for v in board.dissent)
src/optionsr/agents/research/loop.py:542:        cfg.controls.anomaly.record("board_dissent", dissent, critical=errored)
src/optionsr/agents/research/loop.py:543:        _route_needs_human_review(cfg, hypothesis, gate, cid, dissent)
src/optionsr/agents/research/loop.py:544:        _write_report(cfg, hypothesis, campaign, gate, board, "board_blocked", cid)
src/optionsr/agents/research/loop.py:545:        _log(cfg, "research.board_blocked", cid, dissent=dissent, errored=errored)
src/optionsr/agents/research/loop.py:547:            stage="board_blocked", correlation_id=cid, hypothesis=hypothesis, gate=gate, board=board
src/optionsr/agents/research/loop.py:550:    # 9. unanimous PASS + ADVANCE -> consume a cap slot, write the record, promote.
src/optionsr/agents/research/loop.py:551:    #    Consume the per-period promotion-cap slot BEFORE the registry write
src/optionsr/agents/research/loop.py:552:    #    (fail-safe ordering: if promote_fn fails, the cap is over-counted, never
src/optionsr/agents/research/loop.py:553:    #    under-counted, so a failed write can never let an extra promotion slip).
src/optionsr/agents/research/loop.py:554:    cfg.controls.record_promotion()
src/optionsr/agents/research/loop.py:555:    record_path = write_auto_promotion_record(
src/optionsr/agents/research/loop.py:559:        gate=gate,
src/optionsr/agents/research/loop.py:560:        board=board,
src/optionsr/agents/research/loop.py:563:    _log(cfg, "research.auto_promotion_record_written", cid, record_path=str(record_path))
src/optionsr/agents/research/loop.py:565:    cfg.promote_fn(
src/optionsr/agents/research/loop.py:569:        metrics=gate.metrics,
src/optionsr/agents/research/loop.py:572:        promoted_by=f"AUTO-PROMO-{cid}",
src/optionsr/agents/research/loop.py:574:    cfg.controls.anomaly.record("promotion", hypothesis.sleeve_id)
src/optionsr/agents/research/loop.py:575:    _write_report(cfg, hypothesis, campaign, gate, board, "promoted", cid)
src/optionsr/agents/research/loop.py:578:        "research.promotion",
src/optionsr/agents/research/loop.py:583:        promoted_by=f"AUTO-PROMO-{cid}",
src/optionsr/agents/research/loop.py:586:        stage="promoted",
src/optionsr/agents/research/loop.py:589:        gate=gate,
src/optionsr/agents/research/loop.py:590:        board=board,
src/optionsr/agents/research/loop.py:591:        promoted=True,
src/optionsr/agents/research/loop.py:592:        auto_promotion_record=str(record_path),
scripts/research/smoke_generative_cycle.py:2:"""Operator-run supervised smoke: ONE GENERATIVE cycle (PR-HYP-GEN-049 §5). NOT CI.
scripts/research/smoke_generative_cycle.py:8:    ORIGINATE edge spec (Claude, generative) -> validate (deterministic) ->
scripts/research/smoke_generative_cycle.py:27:    PYTHONPATH=src python scripts/research/smoke_generative_cycle.py
scripts/research/smoke_generative_cycle.py:29:Safety: identical to smoke_one_cycle — the cycle self-promotes to ``current_paper``
scripts/research/smoke_generative_cycle.py:49:    from run_loop_cycle import (  # type: ignore[import-not-found]
scripts/research/smoke_generative_cycle.py:61:        print(f"smoke: ABORT -- {exc}", file=sys.stderr)
scripts/research/smoke_generative_cycle.py:64:    print("smoke: arming ONE supervised GENERATIVE cycle (paper-only; live unreachable)...")
scripts/research/smoke_generative_cycle.py:66:    # Force the curated backlog empty so the generative branch fires this cycle.
scripts/research/smoke_one_cycle.py:2:"""Operator-run supervised smoke: ONE real autonomous cycle (Task 7). NOT CI.
scripts/research/smoke_one_cycle.py:22:    PYTHONPATH=src python scripts/research/smoke_one_cycle.py
scripts/research/smoke_one_cycle.py:42:    from run_loop_cycle import _ACTIVITY_ROOT, build_loop_config  # type: ignore[import-not-found]
scripts/research/smoke_one_cycle.py:51:        print(f"smoke: ABORT -- {exc}", file=sys.stderr)
scripts/research/smoke_one_cycle.py:54:    print("smoke: arming ONE supervised cycle (paper-only; live is unreachable)...")
scripts/research/smoke_one_cycle.py:82:            f"smoke: CYCLE ERROR -- cid={last_cid[0]} " f"{type(exc).__name__}: {exc}",

## Invent: generated_hypothesis model/tool/data access
src/optionsr/agents/research/generated_hypothesis.py:1:"""Generative hypothesis mode — the fund proposes its own edges (PR-HYP-GEN-049).
src/optionsr/agents/research/generated_hypothesis.py:12:admission gate. The model call + the single (syntactic-only) repair pass live on
src/optionsr/agents/research/generated_hypothesis.py:13:the agent (``hypothesis.py``); everything here is pure/data so the admission gate
src/optionsr/agents/research/generated_hypothesis.py:16:Zero trading authority is unchanged (Invariant 3 / LOCK-004): the model returns a
src/optionsr/agents/research/generated_hypothesis.py:19:(data), markdown ``write_text`` (the audit trail), and the next prompt — never an
src/optionsr/agents/research/generated_hypothesis.py:20:``eval``/``exec``/``os.system`` sink or a shell-meaningful ``subprocess`` argv
src/optionsr/agents/research/generated_hypothesis.py:21:element (the FABLE5_FULL_AUDIT §7.5 / S7-V5 no-execution invariant, asserted by
src/optionsr/agents/research/generated_hypothesis.py:22:``tests/agents/research/test_generated_hypothesis.py``). The ``GEN-`` id is
src/optionsr/agents/research/generated_hypothesis.py:23:regex-pinned so even the one model-authored value that DOES reach a list-form
src/optionsr/agents/research/generated_hypothesis.py:24:``subprocess`` argv (``log_generated_trial.py --edge-id``) cannot carry a
src/optionsr/agents/research/generated_hypothesis.py:29:the generated-family multiplicity already applies (LOCK-035/036) — activated here
src/optionsr/agents/research/generated_hypothesis.py:30:by ``EdgeSpec.generated=True`` flowing through ``hypothesis.params`` to the
src/optionsr/agents/research/generated_hypothesis.py:36:import itertools
src/optionsr/agents/research/generated_hypothesis.py:73:    "build_generation_prompt",
src/optionsr/agents/research/generated_hypothesis.py:85:# model-authored string that reaches a list-form subprocess argv
src/optionsr/agents/research/generated_hypothesis.py:88:# subprocess is already shell-free (list-form argv) — defense in depth for the
src/optionsr/agents/research/generated_hypothesis.py:92:# The families an EdgeSpec may declare (mirrors edge_backlog's family constants).
src/optionsr/agents/research/generated_hypothesis.py:101:# false positive: only prompt-instruction echoes and explicit placeholders.
src/optionsr/agents/research/generated_hypothesis.py:121:    """A SYNTACTIC failure parsing the model's JSON into a proposal.
src/optionsr/agents/research/generated_hypothesis.py:126:    column-existence). Substantive rejections never reach the model again.
src/optionsr/agents/research/generated_hypothesis.py:132:    """Discovery-window distribution summary for a thresholdable lake column.
src/optionsr/agents/research/generated_hypothesis.py:134:    Materialised from the lake at inventory-build time (never the disjoint OOS
src/optionsr/agents/research/generated_hypothesis.py:234:    """The strict structured spec the model returns (parsed, never executed)."""
src/optionsr/agents/research/generated_hypothesis.py:238:    family: str
src/optionsr/agents/research/generated_hypothesis.py:262:    structure / grid shape / id format) MAY be fed back to the model once.
src/optionsr/agents/research/generated_hypothesis.py:297:    Loaded from ``config/generated_hypothesis.yaml``; a missing/partial file
src/optionsr/agents/research/generated_hypothesis.py:355:    """Parse the model's JSON into a :class:`GeneratedEdgeProposal` (strict).
src/optionsr/agents/research/generated_hypothesis.py:408:            family=str(_require(data, "family", str)),
src/optionsr/agents/research/generated_hypothesis.py:441:    but the model commonly restates the column as ``"<dataset>.<column>"`` (the
src/optionsr/agents/research/generated_hypothesis.py:487:    for (x0, y0), (x1, y1) in itertools.pairwise(knots):
src/optionsr/agents/research/generated_hypothesis.py:540:    """Collapse an operator to its threshold DIRECTION ('gt' | 'lt')."""
src/optionsr/agents/research/generated_hypothesis.py:561:       generated family would test the same trigger twice — defeating the
src/optionsr/agents/research/generated_hypothesis.py:637:    trusts the model. Returns a :class:`ValidationOutcome`; on PASS the
src/optionsr/agents/research/generated_hypothesis.py:639:    runner DIRECTLY (the runner rebuilds it from ``hypothesis.params``;
src/optionsr/agents/research/generated_hypothesis.py:666:    # -- family (syntactic) ---------------------------------------------------
src/optionsr/agents/research/generated_hypothesis.py:667:    if proposal.family not in _FAMILIES:
src/optionsr/agents/research/generated_hypothesis.py:670:                "syntactic", "schema", f"family {proposal.family!r} not in {sorted(_FAMILIES)}"
src/optionsr/agents/research/generated_hypothesis.py:685:    # -- dataset+column EXIST in the inventory (syntactic; never trust model) --
src/optionsr/agents/research/generated_hypothesis.py:720:    if any(b <= a for a, b in itertools.pairwise(grid)):
src/optionsr/agents/research/generated_hypothesis.py:810:        family=proposal.family,
src/optionsr/agents/research/generated_hypothesis.py:944:    operator-facing backlog shows the autonomous-discovery provenance.
src/optionsr/agents/research/generated_hypothesis.py:947:    ``hypothesis.params`` directly, never a re-draw of this section.
src/optionsr/agents/research/generated_hypothesis.py:955:        f"- **Family:** {proposal.family}\n"
src/optionsr/agents/research/generated_hypothesis.py:995:    raw model text + parse error when it never parsed — so the audit trail survives
src/optionsr/agents/research/generated_hypothesis.py:1001:    (reusing the activity-log redactor) so model-authored text can never leak a
src/optionsr/agents/research/generated_hypothesis.py:1039:# inventory builder (production; injectable lake/stat seams for hermetic tests)
src/optionsr/agents/research/generated_hypothesis.py:1050:    lake_stats_fn: Any,
src/optionsr/agents/research/generated_hypothesis.py:1059:    ``lake_stats_fn() -> dict[dataset, dict[column, ColumnStats]]`` and
src/optionsr/agents/research/generated_hypothesis.py:1061:    injectable seams: production binds them to lake/registry samplers
src/optionsr/agents/research/generated_hypothesis.py:1063:    expensive lake materialisation is cached as ``column_stats.json``; coverage
src/optionsr/agents/research/generated_hypothesis.py:1079:        for source in (lake_stats_fn(), system_stats_fn()):
src/optionsr/agents/research/generated_hypothesis.py:1133:# prompt builder (the inventory/charter/cemetery context handed to the model)
src/optionsr/agents/research/generated_hypothesis.py:1137:def build_generation_prompt(
src/optionsr/agents/research/generated_hypothesis.py:1147:    """Compose the generative prompt: charter rules + a machine-generated literal
src/optionsr/agents/research/generated_hypothesis.py:1151:    The model must reply with STRICT JSON matching the GeneratedEdgeProposal
src/optionsr/agents/research/generated_hypothesis.py:1152:    schema; the deterministic validator does the real admission, so the prompt is
src/optionsr/agents/research/generated_hypothesis.py:1176:        "You are the OptionsRR discovery quant. ORIGINATE ONE novel, "
src/optionsr/agents/research/generated_hypothesis.py:1195:        "the generated family and its gate deflates against the cumulative family count — propose "
src/optionsr/agents/research/generated_hypothesis.py:1201:        '  "family": "vol_pricing|dealer_flow|confluence|system_primary",\n'

## Memo: composer/critique/empirics/literature/charts
src/optionsr/agents/research/memo/__init__.py:3:Literature (Claude Sonnet) + empirics (numpy/pandas) + charts (matplotlib, Agg) +
src/optionsr/agents/research/memo/__init__.py:4:critique (the three-Opus Board, framed) -> composed markdown memo. Each layer is
src/optionsr/agents/research/memo/__init__.py:5:optional: the composer renders an honest "not requested / not computed" line when
src/optionsr/agents/research/memo/__init__.py:11:from optionsr.agents.research.memo.charts import CHART_NAMES, write_charts
src/optionsr/agents/research/memo/__init__.py:12:from optionsr.agents.research.memo.composer import compose_memo
src/optionsr/agents/research/memo/__init__.py:13:from optionsr.agents.research.memo.critique import CritiqueBundle, framing_for, run_critique
src/optionsr/agents/research/memo/__init__.py:14:from optionsr.agents.research.memo.empirics import EmpiricalSummary, compute_empirics
src/optionsr/agents/research/memo/__init__.py:15:from optionsr.agents.research.memo.literature import (
src/optionsr/agents/research/memo/__init__.py:18:    parse_literature_note,
src/optionsr/agents/research/memo/__init__.py:28:    "compose_memo",
src/optionsr/agents/research/memo/__init__.py:29:    "compute_empirics",
src/optionsr/agents/research/memo/__init__.py:31:    "parse_literature_note",
src/optionsr/agents/research/memo/__init__.py:32:    "run_critique",
src/optionsr/agents/research/memo/__init__.py:34:    "write_charts",
src/optionsr/agents/research/memo/charts.py:1:"""Matplotlib chart writer for the quant memo (PR-REPORT-UPGRADE-036).
src/optionsr/agents/research/memo/charts.py:3:Renders the five memo charts as PNGs next to the markdown. Headless only:
src/optionsr/agents/research/memo/charts.py:6:regime model pulls it transitively), so this adds no new dependency. Every chart
src/optionsr/agents/research/memo/charts.py:22:from optionsr.agents.research.memo.empirics import EmpiricalSummary
src/optionsr/agents/research/memo/charts.py:25:__all__ = ["CHART_NAMES", "write_charts"]
src/optionsr/agents/research/memo/charts.py:39:def write_charts(
src/optionsr/agents/research/memo/charts.py:42:    empirics: EmpiricalSummary,
src/optionsr/agents/research/memo/charts.py:46:    """Write the five memo PNGs into ``out_dir``; return ``{chart_name: path}``.
src/optionsr/agents/research/memo/charts.py:48:    Paths are the absolute files written (the composer derives the relative
src/optionsr/agents/research/memo/charts.py:49:    markdown links from the correlation id). All charts use the Agg backend,
src/optionsr/agents/research/memo/charts.py:61:        "per_ticker_bar": _per_ticker_bar(out_dir, empirics),
src/optionsr/agents/research/memo/charts.py:62:        "cost_sensitivity": _cost_sensitivity(out_dir, empirics),
src/optionsr/agents/research/memo/charts.py:66:def _new_ax() -> tuple[plt.Figure, plt.Axes]:
src/optionsr/agents/research/memo/charts.py:70:def _save(fig: plt.Figure, out_dir: Path, name: str) -> Path:
src/optionsr/agents/research/memo/charts.py:77:def _empty(out_dir: Path, name: str, title: str) -> Path:
src/optionsr/agents/research/memo/charts.py:86:def _equity_curve(out_dir: Path, pnls: np.ndarray, oos: np.ndarray, cid: str) -> Path:
src/optionsr/agents/research/memo/charts.py:113:def _return_histogram(out_dir: Path, pnls: np.ndarray) -> Path:
src/optionsr/agents/research/memo/charts.py:136:def _drawdown(out_dir: Path, pnls: np.ndarray) -> Path:
src/optionsr/agents/research/memo/charts.py:151:def _per_ticker_bar(out_dir: Path, empirics: EmpiricalSummary) -> Path:
src/optionsr/agents/research/memo/charts.py:152:    per = empirics.per_ticker
src/optionsr/agents/research/memo/charts.py:157:    pooled_std = float(empirics.pnl_distribution.get("std", 0.0))
src/optionsr/agents/research/memo/charts.py:170:def _cost_sensitivity(out_dir: Path, empirics: EmpiricalSummary) -> Path:
src/optionsr/agents/research/memo/charts.py:171:    cs = empirics.cost_sensitivity
src/optionsr/agents/research/memo/composer.py:1:"""Memo composer for the quant memo (PR-REPORT-UPGRADE-036).
src/optionsr/agents/research/memo/composer.py:4:here -- the literature and Board layers were produced upstream and are only
src/optionsr/agents/research/memo/composer.py:7:input is None (the charter rule).
src/optionsr/agents/research/memo/composer.py:22:from optionsr.agents.research.memo.critique import CritiqueBundle
src/optionsr/agents/research/memo/composer.py:23:from optionsr.agents.research.memo.empirics import EmpiricalSummary
src/optionsr/agents/research/memo/composer.py:24:from optionsr.agents.research.memo.literature import LiteratureNote
src/optionsr/agents/research/memo/composer.py:27:__all__ = ["compose_memo"]
src/optionsr/agents/research/memo/composer.py:58:def _fmt(x: object, places: int = 4) -> str:
src/optionsr/agents/research/memo/composer.py:66:def _spec_field(hypothesis: Hypothesis, key: str, default: str = "(unspecified)") -> str:
src/optionsr/agents/research/memo/composer.py:88:def compose_memo(
src/optionsr/agents/research/memo/composer.py:93:    empirics: EmpiricalSummary | None,
src/optionsr/agents/research/memo/composer.py:94:    charts: dict[str, Path] | None,
src/optionsr/agents/research/memo/composer.py:95:    literature: LiteratureNote | None,
src/optionsr/agents/research/memo/composer.py:96:    critique: CritiqueBundle | None,
src/optionsr/agents/research/memo/composer.py:104:    out += _executive_summary(hypothesis, gate, empirics, outcome)
src/optionsr/agents/research/memo/composer.py:106:    out += _literature(literature)
src/optionsr/agents/research/memo/composer.py:109:    out += _empirics_section(empirics, charts, correlation_id)
src/optionsr/agents/research/memo/composer.py:110:    out += _bootstrap_section(empirics)
src/optionsr/agents/research/memo/composer.py:111:    out += _cemetery_section(empirics)
src/optionsr/agents/research/memo/composer.py:112:    out += _board_section(critique)
src/optionsr/agents/research/memo/composer.py:118:def _header(hypothesis: Hypothesis, outcome: str, cid: str, now: datetime) -> list[str]:
src/optionsr/agents/research/memo/composer.py:130:def _executive_summary(
src/optionsr/agents/research/memo/composer.py:133:    empirics: EmpiricalSummary | None,
src/optionsr/agents/research/memo/composer.py:142:    if empirics is not None:
src/optionsr/agents/research/memo/composer.py:143:        lo, point, hi = empirics.sharpe_bootstrap_ci
src/optionsr/agents/research/memo/composer.py:146:            f"of {empirics.drawdown.get('max_dd', 0.0):.4f}."
src/optionsr/agents/research/memo/composer.py:157:def _one_line(text: str) -> str:
src/optionsr/agents/research/memo/composer.py:166:def _mechanism(hypothesis: Hypothesis) -> list[str]:
src/optionsr/agents/research/memo/composer.py:170:def _literature(literature: LiteratureNote | None) -> list[str]:
src/optionsr/agents/research/memo/composer.py:172:    if literature is None:
src/optionsr/agents/research/memo/composer.py:174:    if literature.prior_strength == "weak" and not (
src/optionsr/agents/research/memo/composer.py:175:        literature.supporting_refs or literature.contradicting_refs
src/optionsr/agents/research/memo/composer.py:178:    lines.append(f"**Prior strength:** {literature.prior_strength}")
src/optionsr/agents/research/memo/composer.py:181:    lines += [f"- {r}" for r in literature.supporting_refs] or ["- (none)"]
src/optionsr/agents/research/memo/composer.py:184:    lines += [f"- {r}" for r in literature.contradicting_refs] or ["- (none)"]
src/optionsr/agents/research/memo/composer.py:187:    lines += [f"- {r}" for r in literature.analogs] or ["- (none)"]
src/optionsr/agents/research/memo/composer.py:189:    if literature.ex_ante_summary:
src/optionsr/agents/research/memo/composer.py:190:        lines += [literature.ex_ante_summary, ""]
src/optionsr/agents/research/memo/composer.py:194:def _edge_spec(hypothesis: Hypothesis) -> list[str]:
src/optionsr/agents/research/memo/composer.py:209:def _minbtl_cell(campaign: CampaignResult | None, gate: GateOutcome | None) -> str:
src/optionsr/agents/research/memo/composer.py:217:def _gate_section(campaign: CampaignResult | None, gate: GateOutcome | None) -> list[str]:
src/optionsr/agents/research/memo/composer.py:247:def _empirics_section(
src/optionsr/agents/research/memo/composer.py:248:    empirics: EmpiricalSummary | None, charts: dict[str, Path] | None, cid: str
src/optionsr/agents/research/memo/composer.py:251:    if empirics is None:
src/optionsr/agents/research/memo/composer.py:254:    def embed(name: str, alt: str) -> list[str]:
src/optionsr/agents/research/memo/composer.py:255:        if charts is not None and name in charts:
src/optionsr/agents/research/memo/composer.py:259:    d = empirics.pnl_distribution
src/optionsr/agents/research/memo/composer.py:277:        f"| max_dd | {_fmt(empirics.drawdown.get('max_dd'))} |",
src/optionsr/agents/research/memo/composer.py:278:        f"| max_dd_duration_days | {_fmt(empirics.drawdown.get('max_dd_duration_days'), 1)} |",
src/optionsr/agents/research/memo/composer.py:279:        f"| recovery_days | {_fmt(empirics.drawdown.get('recovery_days'), 1)} |",
src/optionsr/agents/research/memo/composer.py:289:            for t, s in empirics.per_ticker.items()
src/optionsr/agents/research/memo/composer.py:293:    if len(empirics.per_ticker) <= 1:
src/optionsr/agents/research/memo/composer.py:296:            "portfolio bucket, not a fabricated per-name split._",
src/optionsr/agents/research/memo/composer.py:299:    c = empirics.is_oos_coherence
src/optionsr/agents/research/memo/composer.py:319:            for mult, val in sorted(empirics.cost_sensitivity.items())
src/optionsr/agents/research/memo/composer.py:329:        f"| avg_contracts | {_fmt(empirics.capacity_sketch.get('avg_contracts'), 2)} |",
src/optionsr/agents/research/memo/composer.py:330:        f"| peak_concurrent | {_fmt(empirics.capacity_sketch.get('peak_concurrent'), 1)} |",
src/optionsr/agents/research/memo/composer.py:331:        f"| est_capacity_usd | {_fmt(empirics.capacity_sketch.get('est_capacity_usd'), 0)} |",
src/optionsr/agents/research/memo/composer.py:339:def _coherence_reading(c: dict[str, float]) -> str:
src/optionsr/agents/research/memo/composer.py:351:def _bootstrap_section(empirics: EmpiricalSummary | None) -> list[str]:
src/optionsr/agents/research/memo/composer.py:353:    if empirics is None:
src/optionsr/agents/research/memo/composer.py:355:    lo, point, hi = empirics.sharpe_bootstrap_ci
src/optionsr/agents/research/memo/composer.py:364:def _cemetery_section(empirics: EmpiricalSummary | None) -> list[str]:
src/optionsr/agents/research/memo/composer.py:366:    nearest = empirics.nearest_cemetery if empirics is not None else None
src/optionsr/agents/research/memo/composer.py:379:def _board_section(critique: CritiqueBundle | None) -> list[str]:
src/optionsr/agents/research/memo/composer.py:380:    lines = ["## 8. Board critique", ""]
src/optionsr/agents/research/memo/composer.py:381:    if critique is None:
src/optionsr/agents/research/memo/composer.py:383:    if critique.board is None:
src/optionsr/agents/research/memo/composer.py:386:            f"Board did not run: no reviewers available (framing: {critique.framing}).",
src/optionsr/agents/research/memo/composer.py:389:    by_role = {v.role: v for v in critique.board.verdicts}
src/optionsr/agents/research/memo/composer.py:402:    lines += [f"**Unanimous PASS:** {critique.board.unanimous_pass}", ""]
src/optionsr/agents/research/memo/composer.py:406:def _calibration_section(hypothesis: Hypothesis, outcome: str) -> list[str]:
src/optionsr/agents/research/memo/critique.py:1:"""Board-critique wrapper for the quant memo (PR-REPORT-UPGRADE-036).
src/optionsr/agents/research/memo/critique.py:6:hint from the outcome bucket, builds a context that carries the gate verdict +
src/optionsr/agents/research/memo/critique.py:7:empirics summary, and calls ``board.run_board`` **verbatim** -- it never
src/optionsr/agents/research/memo/critique.py:15:from dataclasses import dataclass
src/optionsr/agents/research/memo/critique.py:18:from optionsr.agents.research.memo.empirics import EmpiricalSummary
src/optionsr/agents/research/memo/critique.py:22:__all__ = ["CritiqueBundle", "framing_for", "run_critique"]
src/optionsr/agents/research/memo/critique.py:44:@dataclass(frozen=True)
src/optionsr/agents/research/memo/critique.py:45:class CritiqueBundle:
src/optionsr/agents/research/memo/critique.py:55:def framing_for(campaign: CampaignResult | None, gate: GateOutcome | None) -> str:
src/optionsr/agents/research/memo/critique.py:56:    """Map the outcome bucket to a framing hint."""
src/optionsr/agents/research/memo/critique.py:67:def _context(
src/optionsr/agents/research/memo/critique.py:72:    empirics: EmpiricalSummary | None,
src/optionsr/agents/research/memo/critique.py:89:    if empirics is not None:
src/optionsr/agents/research/memo/critique.py:90:        dist = empirics.pnl_distribution
src/optionsr/agents/research/memo/critique.py:91:        lo, point, hi = empirics.sharpe_bootstrap_ci
src/optionsr/agents/research/memo/critique.py:95:            f"max drawdown {empirics.drawdown.get('max_dd', 0.0):.4f}."
src/optionsr/agents/research/memo/critique.py:104:def run_critique(
src/optionsr/agents/research/memo/critique.py:109:    empirics: EmpiricalSummary | None,
src/optionsr/agents/research/memo/critique.py:125:        empirics=empirics,
src/optionsr/agents/research/memo/empirics.py:1:"""Pure-numpy/pandas empirical analytics for the quant memo (PR-REPORT-UPGRADE-036).
src/optionsr/agents/research/memo/empirics.py:3:Computes the per-campaign empirical depth layer the thin report lacked: per-ticker
src/optionsr/agents/research/memo/empirics.py:8:Honesty boundary (the charter rule: never fabricate). ``CampaignResult`` carries
src/optionsr/agents/research/memo/empirics.py:16:  portfolio bucket keyed by the sleeve id -- not a fabricated per-name split.
src/optionsr/agents/research/memo/empirics.py:31:from dataclasses import dataclass
src/optionsr/agents/research/memo/empirics.py:39:__all__ = ["EmpiricalSummary", "compute_empirics"]
src/optionsr/agents/research/memo/empirics.py:59:@dataclass(frozen=True)
src/optionsr/agents/research/memo/empirics.py:60:class EmpiricalSummary:
src/optionsr/agents/research/memo/empirics.py:61:    """Per-campaign empirical summary. All fields are derived, never fabricated.
src/optionsr/agents/research/memo/empirics.py:63:    ``per_ticker`` is a single portfolio bucket unless the caller passes
src/optionsr/agents/research/memo/empirics.py:64:    ``event_tickers`` to :func:`compute_empirics`. ``cost_sensitivity`` and
src/optionsr/agents/research/memo/empirics.py:78:def compute_empirics(
src/optionsr/agents/research/memo/empirics.py:86:    """Summarise a campaign's raw per-event series into an :class:`EmpiricalSummary`.
src/optionsr/agents/research/memo/empirics.py:90:    absent it, a single portfolio bucket keyed by the sleeve id is reported.
src/optionsr/agents/research/memo/empirics.py:109:def _sharpe(xs: np.ndarray) -> float:
src/optionsr/agents/research/memo/empirics.py:119:def _hit_rate(xs: np.ndarray) -> float:
src/optionsr/agents/research/memo/empirics.py:125:def _per_ticker(
src/optionsr/agents/research/memo/empirics.py:131:    portfolio bucket keyed by the sleeve id (CampaignResult has no per-event
src/optionsr/agents/research/memo/empirics.py:159:def _pnl_distribution(pnls: np.ndarray) -> dict[str, float]:
src/optionsr/agents/research/memo/empirics.py:185:def _ordered(pnls: np.ndarray, event_times: Sequence[datetime]) -> tuple[np.ndarray, list | None]:
src/optionsr/agents/research/memo/empirics.py:197:def all_is_datetime(times: Sequence[object]) -> bool:
src/optionsr/agents/research/memo/empirics.py:201:def _drawdown(pnls: np.ndarray, event_times: Sequence[datetime]) -> dict[str, float]:
src/optionsr/agents/research/memo/empirics.py:228:    def _span(i0: int, i1: int) -> float:
src/optionsr/agents/research/memo/empirics.py:243:def _sharpe_bootstrap_ci(pnls: np.ndarray, *, seed: int) -> tuple[float, float, float]:
src/optionsr/agents/research/memo/empirics.py:274:def _is_oos_coherence(pnls: np.ndarray, oos: np.ndarray) -> dict[str, float]:
src/optionsr/agents/research/memo/empirics.py:290:def _cost_sensitivity(pnls: np.ndarray, cost_grid: tuple[float, ...]) -> dict[float, float]:
src/optionsr/agents/research/memo/empirics.py:303:def _capacity_sketch(pnls: np.ndarray, event_times: Sequence[datetime]) -> dict[str, float]:
src/optionsr/agents/research/memo/empirics.py:327:def _tokens(text: str) -> set[str]:
src/optionsr/agents/research/memo/empirics.py:333:def _nearest_cemetery(
src/optionsr/agents/research/memo/literature.py:5:and a one-paragraph ex-ante read. The charter rule is absolute: **never fabricate
src/optionsr/agents/research/memo/literature.py:10:Lazy-imports ``anthropic`` (an operator dependency, kept out of hermetic CI);
src/optionsr/agents/research/memo/literature.py:13:used. The pure ``parse_literature_note`` is unit-tested directly.
src/optionsr/agents/research/memo/literature.py:20:from dataclasses import dataclass, field
src/optionsr/agents/research/memo/literature.py:25:if TYPE_CHECKING:  # pragma: no cover - typing only (anthropic is an operator dep)
src/optionsr/agents/research/memo/literature.py:26:    from anthropic import Anthropic
src/optionsr/agents/research/memo/literature.py:28:__all__ = ["LITERATURE_MODEL", "LiteratureAgent", "LiteratureNote", "parse_literature_note"]
src/optionsr/agents/research/memo/literature.py:34:@dataclass(frozen=True)
src/optionsr/agents/research/memo/literature.py:35:class LiteratureNote:
src/optionsr/agents/research/memo/literature.py:36:    """Grounded literature read. Empty refs + a weak prior is the honest default."""
src/optionsr/agents/research/memo/literature.py:45:def weak_empty_note() -> LiteratureNote:
src/optionsr/agents/research/memo/literature.py:56:def _as_str_list(value: object) -> list[str]:
src/optionsr/agents/research/memo/literature.py:62:def parse_literature_note(text: str) -> LiteratureNote:
src/optionsr/agents/research/memo/literature.py:63:    """Parse the model's JSON block into a :class:`LiteratureNote` (never raises).
src/optionsr/agents/research/memo/literature.py:89:class LiteratureAgent:
src/optionsr/agents/research/memo/literature.py:92:    def __init__(
src/optionsr/agents/research/memo/literature.py:100:    def summarize(self, hypothesis: Hypothesis) -> LiteratureNote:
src/optionsr/agents/research/memo/literature.py:107:        return parse_literature_note(text)
src/optionsr/agents/research/memo/literature.py:109:    def _make_client(self) -> Anthropic:
src/optionsr/agents/research/memo/literature.py:114:    def _default_client(self) -> Anthropic:  # pragma: no cover - network/operator dep
src/optionsr/agents/research/memo/literature.py:115:        import anthropic
src/optionsr/agents/research/memo/literature.py:117:        from optionsr.agents.research.auth import resolve_anthropic_key
src/optionsr/agents/research/memo/literature.py:119:        return anthropic.Anthropic(api_key=resolve_anthropic_key())
src/optionsr/agents/research/memo/literature.py:121:    def _prompt(self, hypothesis: Hypothesis) -> str:
src/optionsr/agents/research/memo/literature.py:123:            "You are grounding a quant trading edge in the published literature. "
src/optionsr/agents/research/memo/literature.py:138:    def _call(self, client: Anthropic, hypothesis: Hypothesis) -> str:

## Backtest: campaign runner hardwiring and data loaders
src/optionsr/agents/research/campaign_runner.py:8:- ``optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim`` (short premium)
src/optionsr/agents/research/campaign_runner.py:11:...over the ORATS backtest lake (``optionsr.data.orats_lake``) + Massive
src/optionsr/agents/research/campaign_runner.py:75:    "iron_condor": ("_ic_sim", "_default_ic_sim"),
src/optionsr/agents/research/campaign_runner.py:89:    def __init__(
src/optionsr/agents/research/campaign_runner.py:147:    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
src/optionsr/agents/research/campaign_runner.py:256:    def _coverage_report(self, spec: EdgeSpec, coverage_attrs: dict[str, str]) -> dict[str, object]:
src/optionsr/agents/research/campaign_runner.py:274:    def _run_grid(
src/optionsr/agents/research/campaign_runner.py:471:    def _write_grid_artifact(
src/optionsr/agents/research/campaign_runner.py:545:    def _resolve_spec(self, hypothesis: Hypothesis) -> EdgeSpec:
src/optionsr/agents/research/campaign_runner.py:605:    def _blocked_reason(self, spec: EdgeSpec) -> tuple[str, str] | None:
src/optionsr/agents/research/campaign_runner.py:626:                # function — say so instead of the misleading generic text.
src/optionsr/agents/research/campaign_runner.py:645:    def _blocked_result(
src/optionsr/agents/research/campaign_runner.py:666:    def _build_triggers(
src/optionsr/agents/research/campaign_runner.py:676:        loaders set (``orats_lake.iv_fcst_ratio_coverage_end``), keeping the
src/optionsr/agents/research/campaign_runner.py:682:        instead of the ORATS lake; everything downstream of the loader call —
src/optionsr/agents/research/campaign_runner.py:690:        rows per day (e.g. ``monies_forecast`` ~725 (expiry, delta-bucket) rows),
src/optionsr/agents/research/campaign_runner.py:744:    def _slice(self, triggers: Any, window: tuple[dt.date, dt.date]) -> Any:
src/optionsr/agents/research/campaign_runner.py:752:    def _price(self, spec: EdgeSpec, triggers: Any) -> Any:
src/optionsr/agents/research/campaign_runner.py:766:        if spec.structure == "iron_condor":
src/optionsr/agents/research/campaign_runner.py:767:            # Back-compat: the iron-condor sim keeps its ``orats_chain_loader`` /
src/optionsr/agents/research/campaign_runner.py:771:                orats_chain_loader=chain_loader,
src/optionsr/agents/research/campaign_runner.py:816:    def _series(self, triggers: Any, pnl_df: Any) -> tuple[list[float], list[float], list[Any]]:
src/optionsr/agents/research/campaign_runner.py:835:    def _binom_p(self, net_pnls: list[float]) -> float:
src/optionsr/agents/research/campaign_runner.py:856:    def _write_artifact(
src/optionsr/agents/research/campaign_runner.py:901:    def _default_iv_loader(self) -> Callable[..., Any]:  # pragma: no cover - network/S3
src/optionsr/agents/research/campaign_runner.py:902:        from optionsr.data.orats_lake import load_iv
src/optionsr/agents/research/campaign_runner.py:904:        def _load(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> Any:
src/optionsr/agents/research/campaign_runner.py:912:    def _default_system_loader(self) -> Callable[..., Any]:
src/optionsr/agents/research/campaign_runner.py:922:        def _load(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> Any:
src/optionsr/agents/research/campaign_runner.py:930:    def _default_chain_loader(self) -> Callable[[str, dt.date], Any | None]:  # pragma: no cover
src/optionsr/agents/research/campaign_runner.py:931:        from optionsr.data.orats_lake import load_chain
src/optionsr/agents/research/campaign_runner.py:933:        def _loader(ticker: str, trade_date: dt.date) -> Any | None:
src/optionsr/agents/research/campaign_runner.py:944:    def _default_underlying_loader(
src/optionsr/agents/research/campaign_runner.py:948:        # MUST be raw too (never the split-adjusted dailies). load_massive_panel
src/optionsr/agents/research/campaign_runner.py:949:        # lives in the strategy_005 loader, NOT optionsr.data.massive (risk 3.1).
src/optionsr/agents/research/campaign_runner.py:950:        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
src/optionsr/agents/research/campaign_runner.py:951:            load_massive_panel,
src/optionsr/agents/research/campaign_runner.py:954:        def _loader(ticker: str, on_date: dt.date) -> float | None:
src/optionsr/agents/research/campaign_runner.py:956:                panel = load_massive_panel([ticker], start=on_date, end=on_date)
src/optionsr/agents/research/campaign_runner.py:965:    def _default_ic_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:966:        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
src/optionsr/agents/research/campaign_runner.py:967:            simulate_iron_condor_pnl,
src/optionsr/agents/research/campaign_runner.py:970:        return simulate_iron_condor_pnl
src/optionsr/agents/research/campaign_runner.py:972:    def _default_dv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:977:    def _default_lc_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:982:    def _default_lp_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:987:    def _default_pdv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:992:    def _default_ccv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:997:    def _default_pcv_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
src/optionsr/agents/research/campaign_runner.py:1002:    def _default_cost_model(self) -> Any:  # pragma: no cover - io
src/optionsr/agents/research/campaign_runner.py:1008:def _one_trigger_per_trade_date(triggers: Any) -> Any:
src/optionsr/agents/research/campaign_runner.py:1014:    (``monies_forecast`` has ~725 (expiry, delta-bucket) rows per ticker-date) emit
src/optionsr/agents/research/campaign_runner.py:1043:def _lake_long_to_wide_chain(long_df: Any, trade_date: dt.date) -> Any | None:
src/optionsr/agents/research/campaign_runner.py:1047:    ``bid/ask/mid_iv/delta/expir_date``. The strategy_005 / sleeve-A simulators
src/optionsr/data/orats_lake.py:8:    s3://optionsrr-orats-569016464204/historical/
src/optionsr/data/orats_lake.py:9:        {ticker}/{dataset}/yyyy=YYYY/mm=MM/{ticker}_{dataset}_{YYYY-MM}.parquet
src/optionsr/data/orats_lake.py:11:This module **reads** those already-backfilled parquets — it is the research-side
src/optionsr/data/orats_lake.py:13:(``orats_cores.py`` et al.) which *materialise* the lake from the ORATS API. It
src/optionsr/data/orats_lake.py:21:  (``cores dailies hvs ivrank monies_forecast monies_implied strikes summaries``).
src/optionsr/data/orats_lake.py:22:* :func:`load_chain` — convenience wrapper for ``dataset="strikes"`` (the option
src/optionsr/data/orats_lake.py:25:**IV scale (the audited foot-gun).** ``cores`` IV columns are vendor *percent*
src/optionsr/data/orats_lake.py:26:(``atm_iv_30d`` ≈ 10.7) while ``summaries`` / ``strikes`` IV are *decimals*
src/optionsr/data/orats_lake.py:27:(``iv_30d_smv`` ≈ 0.107, ``mid_iv`` ≈ 0.21). :func:`load_iv` normalises ``cores``
src/optionsr/data/orats_lake.py:37:* ``strikes`` are **as-traded / RAW** — they track the raw underlying. For moneyness,
src/optionsr/data/orats_lake.py:42:**Schema caveat.** The dataset column sets and the ``cores`` percent-IV column list
src/optionsr/data/orats_lake.py:44:the live parquets by the integrity audit (``scripts/audit_research_lake.py``). If the
src/optionsr/data/orats_lake.py:60:from optionsr.data.historical._orats_base import _get_s3_client
src/optionsr/data/orats_lake.py:61:from optionsr.ingest.orats.paths import (
src/optionsr/data/orats_lake.py:78:logger = logging.getLogger("optionsr.data.orats_lake")
src/optionsr/data/orats_lake.py:81:LAKE_OUT = f"s3://{LAKE_BUCKET}/historical/"
src/optionsr/data/orats_lake.py:86:        "cores",
src/optionsr/data/orats_lake.py:92:        "strikes",
src/optionsr/data/orats_lake.py:93:        "summaries",
src/optionsr/data/orats_lake.py:97:#: ETFs that carry full option chains (the ``strikes`` dataset). Single names in the
src/optionsr/data/orats_lake.py:98:#: lake carry ``dailies`` only — requesting ``strikes`` for them raises
src/optionsr/data/orats_lake.py:103:#: ``strikes`` dataset, so all 22 are admitted here; the integrity audit emits the
src/optionsr/data/orats_lake.py:113:#: ``cores`` IV columns quoted in vendor percent (÷100 → decimal). Other ``cores``
src/optionsr/data/orats_lake.py:124:    """Raised when ``strikes`` (the chain) is requested for a non-chain ticker."""
src/optionsr/data/orats_lake.py:127:def _read_partition_s3(
src/optionsr/data/orats_lake.py:128:    bucket: str,
src/optionsr/data/orats_lake.py:132:    """Read one parquet partition from S3, or ``None`` if the key is absent.
src/optionsr/data/orats_lake.py:139:        resp = client.get_object(Bucket=bucket, Key=key)
src/optionsr/data/orats_lake.py:143:            logger.debug("lake partition absent: s3://%s/%s", bucket, key)
src/optionsr/data/orats_lake.py:146:    return pd.read_parquet(io.BytesIO(resp["Body"].read()))
src/optionsr/data/orats_lake.py:149:def _read_partition_local(path: Path) -> pd.DataFrame | None:
src/optionsr/data/orats_lake.py:150:    """Read one parquet partition from a local/``file://`` mirror, or ``None``."""
src/optionsr/data/orats_lake.py:153:    return pd.read_parquet(path)
src/optionsr/data/orats_lake.py:159:    tmp = cache_path.with_suffix(".parquet.tmp")
src/optionsr/data/orats_lake.py:160:    df.to_parquet(tmp)
src/optionsr/data/orats_lake.py:169:            f"orats_lake: {ticker} {dataset} partition missing required column(s) "
src/optionsr/data/orats_lake.py:174:def _normalize_cores_iv(df: pd.DataFrame) -> pd.DataFrame:
src/optionsr/data/orats_lake.py:175:    """Divide the vendor-percent ``cores`` IV columns by 100 (→ decimal)."""
src/optionsr/data/orats_lake.py:188:# change. The on-disk parquet is untouched — this is a read-time enrichment, never
src/optionsr/data/orats_lake.py:191:# Lake schema (audited 2026-06-08 against SPY/monies_forecast parquets):
src/optionsr/data/orats_lake.py:211:    else ``NaN`` (caller logs ``orats_lake.iv_fcst_ratio.no_atm``).
src/optionsr/data/orats_lake.py:244:    ``iv_fcst_ratio = summaries.iv_30d_smv ÷ interp(iv_forecast @ moneyness==50,
src/optionsr/data/orats_lake.py:248:    percentile rank (0-100), shaped like ``cores.iv_pctile_1y``.
src/optionsr/data/orats_lake.py:267:            "orats_lake.iv_fcst_ratio.no_atm: %s of %s %s dates lack an ATM(delta=50) "
src/optionsr/data/orats_lake.py:275:    # 2. 30-day ATM implied IV (already decimal) from summaries over the same window.
src/optionsr/data/orats_lake.py:276:    summaries = load_iv(
src/optionsr/data/orats_lake.py:278:        "summaries",
src/optionsr/data/orats_lake.py:285:    if len(summaries) == 0 or "iv_30d_smv" not in summaries.columns:
src/optionsr/data/orats_lake.py:287:            "orats_lake.iv_fcst_ratio.no_implied: summaries.iv_30d_smv unavailable for "
src/optionsr/data/orats_lake.py:296:    imp = summaries[["trade_date", "iv_30d_smv"]].copy()
src/optionsr/data/orats_lake.py:299:    # Coverage tripwire (S3-V5): warn when summaries implied leg ends before the
src/optionsr/data/orats_lake.py:301:    summaries_max_ts = pd.to_datetime(imp["trade_date"]).max()
src/optionsr/data/orats_lake.py:302:    summaries_max_ts = summaries_max_ts.normalize()
src/optionsr/data/orats_lake.py:303:    summaries_max_date = summaries_max_ts.date()
src/optionsr/data/orats_lake.py:304:    if summaries_max_date < end:
src/optionsr/data/orats_lake.py:305:        # Count forecast dates that fall beyond summaries coverage — these are the
src/optionsr/data/orats_lake.py:309:            int(fcst20.loc[fcst20["_jd"] > summaries_max_ts, "_jd"].nunique())
src/optionsr/data/orats_lake.py:310:            if fcst_max_jd > summaries_max_ts
src/optionsr/data/orats_lake.py:314:            "orats_lake.iv_fcst_ratio.coverage_truncated: summaries implied leg for %s ends %s "
src/optionsr/data/orats_lake.py:317:            summaries_max_date,
src/optionsr/data/orats_lake.py:344:    out.attrs["iv_fcst_ratio_coverage_end"] = summaries_max_date.isoformat()
src/optionsr/data/orats_lake.py:355:    cache_dir: Path | None = Path("data/cache/orats_lake"),
src/optionsr/data/orats_lake.py:357:    client_factory: Callable[[], Any] = _get_s3_client,
src/optionsr/data/orats_lake.py:363:    concatenates, trims to the exact ``[start, end]`` window, and (for ``cores``,
src/optionsr/data/orats_lake.py:370:        out_uri: lake root, ``s3://bucket/historical/`` or ``file:///abs/historical-root``.
src/optionsr/data/orats_lake.py:372:        normalize_iv: divide ``cores`` percent IV columns by 100 (no-op otherwise).
src/optionsr/data/orats_lake.py:373:        client_factory: zero-arg factory returning a boto3 S3 client (injected in tests).
src/optionsr/data/orats_lake.py:382:        NonChainTickerError: ``dataset == "strikes"`` for a non-chain ticker.
src/optionsr/data/orats_lake.py:387:    if dataset == "strikes" and tk not in CHAIN_UNIVERSE:
src/optionsr/data/orats_lake.py:389:            f"{tk} has no option chain in the lake — the chain (strikes) universe is "
src/optionsr/data/orats_lake.py:391:            f"'dailies' only. Requested strikes for {tk}."
src/optionsr/data/orats_lake.py:394:    is_s3, bucket, prefix_base, local_base = parse_out_uri(out_uri)
src/optionsr/data/orats_lake.py:403:            df = pd.read_parquet(cache_path)
src/optionsr/data/orats_lake.py:405:            if is_s3:
src/optionsr/data/orats_lake.py:406:                df = _read_partition_s3(bucket, part.s3_key(prefix_base), client_factory)
src/optionsr/data/orats_lake.py:409:                df = _read_partition_local(part.local_path(local_base))
src/optionsr/data/orats_lake.py:418:        logger.info("orats_lake: no %s data for %s over %s..%s", dataset, tk, start, end)
src/optionsr/data/orats_lake.py:426:    if normalize_iv and dataset == "cores":
src/optionsr/data/orats_lake.py:427:        out = _normalize_cores_iv(out)
src/optionsr/data/orats_lake.py:447:    cache_dir: Path | None = Path("data/cache/orats_lake"),
src/optionsr/data/orats_lake.py:448:    client_factory: Callable[[], Any] = _get_s3_client,
src/optionsr/data/orats_lake.py:450:    """Read the EOD option chain (``strikes``) for ``ticker`` over ``[start, end]``.
src/optionsr/data/orats_lake.py:452:    Thin wrapper over :func:`load_iv` with ``dataset="strikes"``; inherits the
src/optionsr/data/orats_lake.py:457:        "strikes",

## Gate: research gate and AFML thresholds
src/optionsr/agents/research/gate.py:7:clear BOTH the four-metric Stage-B gate (ADVANCE) AND the mandatory disjoint-OOS
src/optionsr/agents/research/gate.py:13:from optionsr.agents.research.types import CampaignResult, GateOutcome
src/optionsr/agents/research/gate.py:25:# Named ship thresholds, imported from lib/afml (display/record only; never a
src/optionsr/agents/research/gate.py:31:    "sharpe_min": SHIP_SHARPE_MIN,
src/optionsr/agents/research/gate.py:35:def evaluate_gate(campaign: CampaignResult) -> GateOutcome:
src/optionsr/agents/research/gate.py:36:    """Route a campaign through the canonical four-metric + disjoint-OOS gates.
src/optionsr/agents/research/gate.py:38:    Returns a ``GateOutcome`` whose ``advanced`` flag is the only thing that lets
src/optionsr/agents/research/gate.py:45:        event_times=campaign.event_times,
src/optionsr/agents/research/gate.py:51:        event_times=campaign.oos_event_times,
src/optionsr/agents/research/gate.py:60:        reason = "four-metric Stage-B ADVANCE + disjoint-OOS delta-1 SURVIVE"
src/optionsr/agents/research/gate.py:61:    elif underpowered and stage_b.verdict != "FAIL" and delta1.verdict != "FAIL":
src/optionsr/agents/research/gate.py:63:        reason = "n_events < minBTL (no FAIL, no cemetery row) per LOCK-027"
src/optionsr/agents/research/gate.py:65:        verdict = "FAIL"
src/optionsr/agents/research/gate.py:68:    metrics = {
src/optionsr/agents/research/gate.py:72:        "net_sharpe": stage_b.net_sharpe,
src/optionsr/agents/research/gate.py:73:        "n_events": float(stage_b.n_events),
src/optionsr/agents/research/gate.py:74:        "min_btl_events": stage_b.min_btl_events,
src/optionsr/agents/research/gate.py:75:        "oos_net_sharpe": delta1.net_sharpe,
src/optionsr/agents/research/gate.py:80:    return GateOutcome(
src/optionsr/agents/research/gate.py:86:        metrics=metrics,
src/optionsr/lib/afml/gates.py:7:than re-implementing the four-metric / minBTL / drift-null logic, which is how
src/optionsr/lib/afml/gates.py:16:  a minimum-economic-effect leg (mean net ≥ 1 bp/event AND cluster-robust
src/optionsr/lib/afml/gates.py:19:* **Stage-B advancement gate (§2/§3):** the four-metric ship rule
src/optionsr/lib/afml/gates.py:21:  advancement, but evaluated only when ``n_events ≥ minBTL`` (else UNDERPOWERED —
src/optionsr/lib/afml/gates.py:22:  reported, no FAIL, no cemetery). Constant-edge rule-based triggers declare AUC
src/optionsr/lib/afml/gates.py:23:  and path-IC N/A-by-design rather than ``NaN → FAIL``. Per-event Sharpe is
src/optionsr/lib/afml/gates.py:24:  annualized by ``√(events/year)`` (the legacy ``√252`` is kept for
src/optionsr/lib/afml/gates.py:46:from optionsr.lib.afml.dsr import deflated_sharpe
src/optionsr/lib/afml/gates.py:56:    "STAGE_A_MIN_EFFECT_BPS",
src/optionsr/lib/afml/gates.py:57:    "STAGE_A_MIN_EVENTS",
src/optionsr/lib/afml/gates.py:58:    "STAGE_A_MIN_TSTAT",
src/optionsr/lib/afml/gates.py:62:    "StageBGateResult",
src/optionsr/lib/afml/gates.py:66:    "events_per_year",
src/optionsr/lib/afml/gates.py:77:# --- pre-registered thresholds (LOCK-027; defined ONCE, here) -----------------
src/optionsr/lib/afml/gates.py:82:STAGE_A_MIN_EVENTS = 30
src/optionsr/lib/afml/gates.py:83:STAGE_A_MIN_EFFECT_BPS = 1.0  # minimum economic effect, basis points per event
src/optionsr/lib/afml/gates.py:84:STAGE_A_MIN_TSTAT = 2.0  # cluster-robust (Newey-West HAC) t on mean net
src/optionsr/lib/afml/gates.py:87:TRADING_DAYS_YEAR = 252.0  # legacy annualization basis (sharpe_legacy252)
src/optionsr/lib/afml/gates.py:92:def _finite(x: object) -> _FloatArray:
src/optionsr/lib/afml/gates.py:101:def benjamini_hochberg(
src/optionsr/lib/afml/gates.py:127:def drift_null_prob(fwd_returns: Sequence[float] | _FloatArray) -> float:
src/optionsr/lib/afml/gates.py:140:def max_overlapping_holds(
src/optionsr/lib/afml/gates.py:141:    event_positions: Sequence[int] | npt.NDArray[np.int_], hold_bars: int
src/optionsr/lib/afml/gates.py:143:    """Maximum number of *subsequent* events whose hold windows overlap a given
src/optionsr/lib/afml/gates.py:144:    event — the overlapping-label autocorrelation horizon used as the Newey-West
src/optionsr/lib/afml/gates.py:145:    lag (LOCK-027 §1(b)). ``event_positions`` are bar indices; two events overlap
src/optionsr/lib/afml/gates.py:146:    iff their entry positions differ by ``< hold_bars``. Returns 0 when events
src/optionsr/lib/afml/gates.py:148:    p = np.sort(np.asarray(event_positions, dtype=np.int64).ravel())
src/optionsr/lib/afml/gates.py:157:def newey_west_tstat(x: Sequence[float] | _FloatArray, lag: int) -> float:
src/optionsr/lib/afml/gates.py:184:def _wilson_bounds(successes: int, n: int, z: float) -> tuple[float, float]:
src/optionsr/lib/afml/gates.py:193:def wilson_score_interval(successes: int, n: int, confidence: float = 0.80) -> tuple[float, float]:
src/optionsr/lib/afml/gates.py:203:def wilson_upper_bound(successes: int, n: int, confidence: float = 0.80) -> float:
src/optionsr/lib/afml/gates.py:216:def paper_protocol_kill(
src/optionsr/lib/afml/gates.py:247:def events_per_year(event_times: Sequence[dt.datetime | dt.date] | pd.Series) -> float:
src/optionsr/lib/afml/gates.py:248:    """Events-per-year measured on the cell's own event series (LOCK-027 §3).
src/optionsr/lib/afml/gates.py:250:    Span is first→last event timestamp. Degenerate spans (≤ 0, or < 2 events)
src/optionsr/lib/afml/gates.py:252:    0DTE cells span ~2 years and resolve to ~72–90 events/yr."""
src/optionsr/lib/afml/gates.py:253:    if event_times is None:
src/optionsr/lib/afml/gates.py:255:    ts = pd.to_datetime(pd.Series(list(event_times)), errors="coerce").dropna()
src/optionsr/lib/afml/gates.py:266:def _annualized_sharpe(arr: _FloatArray, epy: float) -> tuple[float, float]:
src/optionsr/lib/afml/gates.py:267:    """(honest √(events/yr) Sharpe, legacy √252 Sharpe). Both NaN if std == 0."""
src/optionsr/lib/afml/gates.py:282:    """Per-cell Stage-A screen statistics. ``bh_fdr_pass`` / ``passed`` are NOT
src/optionsr/lib/afml/gates.py:285:    n_events: int
src/optionsr/lib/afml/gates.py:298:def stage_a_screen(
src/optionsr/lib/afml/gates.py:307:    ``signed_net`` is the per-event signed net return series (direction already
src/optionsr/lib/afml/gates.py:308:    applied; net of any per-event cost the caller subtracted). ``drift_null`` is
src/optionsr/lib/afml/gates.py:316:            n_events=0,
src/optionsr/lib/afml/gates.py:336:    crit_n = n >= STAGE_A_MIN_EVENTS
src/optionsr/lib/afml/gates.py:338:        mean_net_bps >= STAGE_A_MIN_EFFECT_BPS
src/optionsr/lib/afml/gates.py:340:        and t_stat >= STAGE_A_MIN_TSTAT
src/optionsr/lib/afml/gates.py:343:        n_events=n,
src/optionsr/lib/afml/gates.py:357:def finalize_stage_a_grid(df: pd.DataFrame, *, q: float = BH_FDR_Q) -> pd.DataFrame:
src/optionsr/lib/afml/gates.py:363:    ``crit_n AND crit_economic AND bh_fdr_pass``. Idempotent: safe to call on a
src/optionsr/lib/afml/gates.py:369:    bh = benjamini_hochberg(p, q)
src/optionsr/lib/afml/gates.py:370:    out["bh_fdr_pass"] = bh
src/optionsr/lib/afml/gates.py:371:    out["passed"] = crit_n & out["crit_economic"].to_numpy(dtype=bool) & bh
src/optionsr/lib/afml/gates.py:379:class StageBGateResult:
src/optionsr/lib/afml/gates.py:380:    n_events: int
src/optionsr/lib/afml/gates.py:383:    net_sharpe: float  # honest √(events/yr)
src/optionsr/lib/afml/gates.py:384:    sharpe_legacy252: float
src/optionsr/lib/afml/gates.py:388:    events_per_year: float
src/optionsr/lib/afml/gates.py:389:    min_btl_events: float
src/optionsr/lib/afml/gates.py:395:    verdict: str  # "ADVANCE" | "FAIL" | "UNDERPOWERED"
src/optionsr/lib/afml/gates.py:398:def _auc(y: npt.NDArray[np.int_], score: _FloatArray) -> float:
src/optionsr/lib/afml/gates.py:399:    from sklearn.metrics import roc_auc_score
src/optionsr/lib/afml/gates.py:407:def _constant_edge(edges: _FloatArray) -> bool:
src/optionsr/lib/afml/gates.py:409:    path-IC are undefined by construction (LOCK-027 §2: N/A-by-design, not FAIL)."""
src/optionsr/lib/afml/gates.py:414:def stage_b_gate(
src/optionsr/lib/afml/gates.py:418:    event_times: Sequence[dt.datetime | dt.date] | pd.Series | None,
src/optionsr/lib/afml/gates.py:420:) -> StageBGateResult:
src/optionsr/lib/afml/gates.py:423:    Four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net
src/optionsr/lib/afml/gates.py:424:    Sharpe > 1.0) evaluated only when ``n_events ≥ minBTL``; below that the
src/optionsr/lib/afml/gates.py:425:    verdict is UNDERPOWERED (no FAIL, no cemetery). Constant-edge cells declare
src/optionsr/lib/afml/gates.py:426:    AUC/path-IC N/A-by-design. Per-event Sharpe annualized by √(events/yr) with
src/optionsr/lib/afml/gates.py:427:    the legacy √252 kept as ``sharpe_legacy252``."""
src/optionsr/lib/afml/gates.py:435:    epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR
src/optionsr/lib/afml/gates.py:439:        return StageBGateResult(
src/optionsr/lib/afml/gates.py:460:    net_sharpe, sharpe_legacy252 = _annualized_sharpe(arr, epy)
src/optionsr/lib/afml/gates.py:473:        float(deflated_sharpe(pd.Series(arr), trial_count=n_study, kurtosis_method="pearson"))
src/optionsr/lib/afml/gates.py:474:        if n >= STAGE_A_MIN_EVENTS
src/optionsr/lib/afml/gates.py:477:    min_btl_events = false_strategy_min_backtest_length(
src/optionsr/lib/afml/gates.py:478:        n_trials=n_study, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy
src/optionsr/lib/afml/gates.py:481:    underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events or not np.isfinite(dsr))
src/optionsr/lib/afml/gates.py:483:        return StageBGateResult(
src/optionsr/lib/afml/gates.py:487:            net_sharpe,
src/optionsr/lib/afml/gates.py:488:            sharpe_legacy252,
src/optionsr/lib/afml/gates.py:493:            min_btl_events,
src/optionsr/lib/afml/gates.py:502:    sharpe_leg = bool(np.isfinite(net_sharpe) and net_sharpe > SHIP_SHARPE_MIN)
src/optionsr/lib/afml/gates.py:506:    advanced = bool(sharpe_leg and dsr_leg and auc_leg and pic_leg)
src/optionsr/lib/afml/gates.py:507:    return StageBGateResult(
src/optionsr/lib/afml/gates.py:511:        net_sharpe,
src/optionsr/lib/afml/gates.py:512:        sharpe_legacy252,
src/optionsr/lib/afml/gates.py:517:        min_btl_events,
src/optionsr/lib/afml/gates.py:523:        "ADVANCE" if advanced else "FAIL",
src/optionsr/lib/afml/gates.py:532:    n_events: int
src/optionsr/lib/afml/gates.py:535:    net_sharpe: float  # honest √(events/yr) on net_stopfill
src/optionsr/lib/afml/gates.py:536:    sharpe_legacy252: float
src/optionsr/lib/afml/gates.py:539:    events_per_year: float
src/optionsr/lib/afml/gates.py:540:    min_btl_events: float
src/optionsr/lib/afml/gates.py:544:    verdict: str  # "SURVIVE" | "FAIL" | "UNDERPOWERED"
src/optionsr/lib/afml/gates.py:547:def delta1_oos_verdict(
src/optionsr/lib/afml/gates.py:551:    event_times: Sequence[dt.datetime | dt.date] | pd.Series | None,
src/optionsr/lib/afml/gates.py:557:    √(events/yr) Sharpe > 1.0 AND DSR > 0.95)."""
src/optionsr/lib/afml/gates.py:560:    epy = events_per_year(event_times) if event_times is not None else TRADING_DAYS_YEAR
src/optionsr/lib/afml/gates.py:562:    net_sharpe, sharpe_legacy252 = _annualized_sharpe(arr, epy)
src/optionsr/lib/afml/gates.py:565:        float(deflated_sharpe(pd.Series(arr), trial_count=n_trials, kurtosis_method="pearson"))
src/optionsr/lib/afml/gates.py:566:        if n >= STAGE_A_MIN_EVENTS
src/optionsr/lib/afml/gates.py:569:    min_btl_events = false_strategy_min_backtest_length(
src/optionsr/lib/afml/gates.py:570:        n_trials=n_trials, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy
src/optionsr/lib/afml/gates.py:572:    underpowered = bool(n < STAGE_A_MIN_EVENTS or n < min_btl_events)
src/optionsr/lib/afml/gates.py:577:        and np.isfinite(net_sharpe)
src/optionsr/lib/afml/gates.py:578:        and net_sharpe > SHIP_SHARPE_MIN
src/optionsr/lib/afml/gates.py:587:        verdict = "FAIL"
src/optionsr/lib/afml/gates.py:589:        n_events=n,
src/optionsr/lib/afml/gates.py:592:        net_sharpe=net_sharpe,
src/optionsr/lib/afml/gates.py:593:        sharpe_legacy252=sharpe_legacy252,
src/optionsr/lib/afml/gates.py:596:        events_per_year=epy,
src/optionsr/lib/afml/gates.py:597:        min_btl_events=min_btl_events,

## Board: seats/Fable/hash log
src/optionsr/agents/research/board.py:1:"""Unanimous three-Opus Board sign-off + auto-promotion record (LOCK-030 D2/D3).
src/optionsr/agents/research/board.py:3:On a four-metric-clearing survivor the loop spawns the three Group C Opus
src/optionsr/agents/research/board.py:5:§6.3). ALL THREE must return PASS (unanimity). The Board is veto-only: it can
src/optionsr/agents/research/board.py:9:The §16-satisfying artifact for the paper tier is the append-only, hash-logged
src/optionsr/agents/research/board.py:10:auto-promotion record carrying the three verdicts + report URIs + the gate
src/optionsr/agents/research/board.py:16:import hashlib
src/optionsr/agents/research/board.py:35:    "parse_board_verdict",
src/optionsr/agents/research/board.py:36:    "run_board",
src/optionsr/agents/research/board.py:41:BOARD_MODEL = "claude-opus-4-8"
src/optionsr/agents/research/board.py:42:BOARD_ROLE = "board_reviewer"
src/optionsr/agents/research/board.py:45:def parse_board_verdict(text: str) -> str:
src/optionsr/agents/research/board.py:51:    never turn a deterministic gate FAIL into a pass (LOCK-030 D3).
src/optionsr/agents/research/board.py:61:def run_board(reviewers: Mapping[str, BoardReviewer], *, context: str) -> BoardOutcome:
src/optionsr/agents/research/board.py:62:    """Run the three reviewers independently and aggregate. Unanimity required.
src/optionsr/agents/research/board.py:72:            verdicts.append(
src/optionsr/agents/research/board.py:82:            verdicts.append(
src/optionsr/agents/research/board.py:92:            verdicts.append(
src/optionsr/agents/research/board.py:104:def write_auto_promotion_record(
src/optionsr/agents/research/board.py:110:    board: BoardOutcome,
src/optionsr/agents/research/board.py:113:    """Write the append-only, hash-logged auto-promotion record.
src/optionsr/agents/research/board.py:115:    The record carries the three Board verdicts + report URIs + the four-metric
src/optionsr/agents/research/board.py:116:    gate result + the campaign correlation_id. Its sha256 is appended to
src/optionsr/agents/research/board.py:117:    ``HASHLOG.txt`` (append-only, sha256sum-style) so the signed record is
src/optionsr/agents/research/board.py:131:        "**Tier:** RESEARCH-RESTART -> current_paper (PAPER ONLY; §16 as amended by LOCK-030)",
src/optionsr/agents/research/board.py:148:    for v in board.verdicts:
src/optionsr/agents/research/board.py:149:        lines.append(f"- **{v.role}**: {v.verdict} — {v.report_uri or '(no uri)'}")
src/optionsr/agents/research/board.py:151:            lines.append(f"  - {v.rationale}")
src/optionsr/agents/research/board.py:154:        f"**Unanimous PASS:** {board.unanimous_pass}",
src/optionsr/agents/research/board.py:163:    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
src/optionsr/agents/research/board.py:164:    hashlog = records_dir / "HASHLOG.txt"
src/optionsr/agents/research/board.py:165:    with hashlog.open("a", encoding="utf-8") as fh:
src/optionsr/agents/research/board.py:173:    Lazy-imports ``anthropic``; authenticates via ``ANTHROPIC_API_KEY`` from
src/optionsr/agents/research/board.py:174:    ``~/.optionsrr/.env`` (never logged). Reads the role's ``.claude/agents/*.md``
src/optionsr/agents/research/board.py:178:    def __init__(
src/optionsr/agents/research/board.py:191:    def _resolve_models(self) -> tuple[str, str]:  # pragma: no cover - config path
src/optionsr/agents/research/board.py:192:        """(active, fallback) per the registry claude_models block + feature flag.
src/optionsr/agents/research/board.py:196:        constant -- behaviour identical to pre-FABLE5 wiring.
src/optionsr/agents/research/board.py:208:    def _ensure_client(self) -> object:  # pragma: no cover - network path
src/optionsr/agents/research/board.py:210:            import anthropic
src/optionsr/agents/research/board.py:212:            from optionsr.agents.research.auth import resolve_anthropic_key
src/optionsr/agents/research/board.py:214:            self._client = anthropic.Anthropic(api_key=resolve_anthropic_key())
src/optionsr/agents/research/board.py:217:    def _system_prompt(self, role: str) -> str:  # pragma: no cover - io path
src/optionsr/agents/research/board.py:225:    def _write_report(self, role: str, verdict: str, text: str) -> str:  # pragma: no cover - io
src/optionsr/agents/research/board.py:235:    def review(self, *, role: str, context: str) -> BoardVerdict:  # pragma: no cover - network
src/optionsr/agents/research/board.py:251:        verdict = parse_board_verdict(text)
src/optionsr/agents/research/board.py:253:        return BoardVerdict(role=role, verdict=verdict, report_uri=report_uri, rationale=text[:500])

## Report/A1/Promote
src/optionsr/agents/research/reports.py:1:"""Edge calibration report writer (PR-Autonomous-Team-Wiring, Task 4).
src/optionsr/agents/research/reports.py:3:EVERY campaign writes a report -- pass, fail, or blocked-on-data -- to
src/optionsr/agents/research/reports.py:4:``optionsr_logs/reports/<edge_id>_<date>.md``. There are now two renderers behind
src/optionsr/agents/research/reports.py:7:- the **legacy thin** report (the original calibration-log format), emitted when no
src/optionsr/agents/research/reports.py:13:  writer stays light for callers that only want the thin report).
src/optionsr/agents/research/reports.py:17:first-class, publishable report.
src/optionsr/agents/research/reports.py:40:__all__ = ["edge_report_path", "write_edge_report"]
src/optionsr/agents/research/reports.py:44:    "promoted": "PROMOTED to `current_paper` for forward (paper) calibration.",
src/optionsr/agents/research/reports.py:52:    "gate_underpowered": "UNDERPOWERED (n_events < minBTL; NOT cemeteried, no promotion).",
src/optionsr/agents/research/reports.py:58:def edge_report_path(reports_dir: Path, edge_id: str, *, now: datetime | None = None) -> Path:
src/optionsr/agents/research/reports.py:59:    """Deterministic report path: ``<reports_dir>/<edge_id>_<YYYY-MM-DD>.md``."""
src/optionsr/agents/research/reports.py:63:    return reports_dir / f"{stem}_{stamp}.md"
src/optionsr/agents/research/reports.py:66:def _spec_field(hypothesis: Hypothesis, key: str, default: str = "(unspecified)") -> str:
src/optionsr/agents/research/reports.py:85:def _spec_trigger(spec: object) -> str:
src/optionsr/agents/research/reports.py:96:def _hit_rate(pnls: list[float]) -> float | None:
src/optionsr/agents/research/reports.py:102:def _mean(pnls: list[float]) -> float | None:
src/optionsr/agents/research/reports.py:108:def _fmt(x: float | None, places: int = 4) -> str:
src/optionsr/agents/research/reports.py:112:def _metric(metrics: Mapping[str, float], key: str) -> float | None:
src/optionsr/agents/research/reports.py:117:def _minbtl_legacy(campaign: CampaignResult, metrics: Mapping[str, float]) -> str:
src/optionsr/agents/research/reports.py:129:def write_edge_report(
src/optionsr/agents/research/reports.py:130:    reports_dir: Path,
src/optionsr/agents/research/reports.py:139:    # Memo layers (all default None for back-compat -> legacy thin report):
src/optionsr/agents/research/reports.py:146:    """Write the edge report for one campaign. Returns the path.
src/optionsr/agents/research/reports.py:148:    With no memo inputs the legacy thin report is written (existing call sites are
src/optionsr/agents/research/reports.py:153:    reports_dir.mkdir(parents=True, exist_ok=True)
src/optionsr/agents/research/reports.py:154:    path = edge_report_path(reports_dir, hypothesis.edge_id, now=stamp)
src/optionsr/agents/research/reports.py:160:        content = _memo_report(
src/optionsr/agents/research/reports.py:174:        content = _legacy_report(
src/optionsr/agents/research/reports.py:187:def _memo_report(
src/optionsr/agents/research/reports.py:201:    """Build the quant memo markdown by composing the upstream layers (lazy imports)."""
src/optionsr/agents/research/reports.py:244:def _legacy_report(
src/optionsr/agents/research/reports.py:254:    """The original calibration-log report (byte-compatible with prior call sites)."""
src/optionsr/agents/research/reports.py:262:        f"# Edge report — {hypothesis.edge_id}",
src/optionsr/agents/research/reports.py:268:        # PR-HYP-GEN-049: surface generated provenance so the Board/report shows
src/optionsr/agents/research/reports.py:269:        # origin. Conditional so EVERY curated report stays byte-identical.
src/optionsr/agents/research/reports.py:328:    # PR-DATA-TRUST-048: the deterministic coverage report, when the runner
src/optionsr/agents/research/reports.py:352:            lines.append(f"- **{v.role}**: {v.verdict} — {v.report_uri or '(no uri)'}")
src/optionsr/agents/research/reports.py:362:        "**paper-trading phase** that begins only after promotion to `current_paper`; "
src/optionsr/agents/research/reports.py:363:        "estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) "
src/optionsr/agents/research/generated_manifest.py:85:def _zero_manifest() -> dict[str, Any]:
src/optionsr/agents/research/generated_manifest.py:89:def _default_config_path() -> Path:
src/optionsr/agents/research/generated_manifest.py:94:def load_aggregation_rule(config_path: Path | None = None) -> str:
src/optionsr/agents/research/generated_manifest.py:99:    raises), mirroring the data_coverage registry's missing-file fail-safe. A
src/optionsr/agents/research/generated_manifest.py:115:def read_manifest(path: Path) -> dict[str, Any]:
src/optionsr/agents/research/generated_manifest.py:140:def aggregate(manifest: dict[str, Any], rule: str) -> int:
src/optionsr/agents/research/generated_manifest.py:151:def _counters_from_ref(repo_root: Path, ref: str, relpath: str) -> dict[str, int] | None:
src/optionsr/agents/research/generated_manifest.py:175:def committed_high_water(path: Path, *, repo_root: Path) -> dict[str, int] | None:
src/optionsr/agents/research/generated_manifest.py:205:def check_not_regressed(path: Path, *, repo_root: Path) -> None:
src/optionsr/agents/research/generated_manifest.py:242:def family_count_including(
src/optionsr/agents/research/generated_manifest.py:274:def increment_manifest(
src/optionsr/agents/research/generated_manifest.py:319:def _write_atomic(path: Path, data: dict[str, Any]) -> None:
scripts/promote.py:1:"""scripts/promote.py — sole legal writer for ``models/registry.yaml``.
scripts/promote.py:9:``promote.py`` does **not** upload artifacts — it only records the URI.  Both
scripts/promote.py:15:    python scripts/promote.py \\
scripts/promote.py:16:        --slot current_paper \\
scripts/promote.py:26:    python scripts/promote.py \\
scripts/promote.py:27:        --slot current_paper \\
scripts/promote.py:35:current_paper   — paper-trading slot; default promotion target
scripts/promote.py:41:After writing ``models/registry.yaml`` the script creates a git commit whose
scripts/promote.py:42:message carries the ``X-Promoted-By: promote.py`` trailer required by
scripts/promote.py:43:``.github/workflows/registry_guard.yml`` (LOCK-002).
scripts/promote.py:54:registry.
scripts/promote.py:75:| promoted_at      | ALWAYS preserve (immutable)| preserve                     |
scripts/promote.py:82:``origin/main``) that touches ``models/registry.yaml``.  If any commit that is
scripts/promote.py:84:aborts — ``promote.py`` must own the only diff to that file on any given branch.
scripts/promote.py:89:``current_paper`` or ``current_live`` slots (at least one is required for
scripts/promote.py:91:the registry entry.  In ``--amend`` mode sha256 entries are merged (existing
scripts/promote.py:98:TODO(PR-P.2.1.1): stream each S3 artifact through hashlib.sha256 and compare
scripts/promote.py:104:LOCK-001 (three-group invariants — Infra owns registry write path)
scripts/promote.py:105:LOCK-002 (``models/registry.yaml`` is the A→B firewall; only promote.py writes)
scripts/promote.py:129:REGISTRY_PATH = REPO_ROOT / "models" / "registry.yaml"
scripts/promote.py:130:PROMOTIONS_LOG_DIR = REPO_ROOT / "optionsr_logs" / "promotions"
scripts/promote.py:132:VALID_SLOTS = {"current_paper", "current_live", "cemetery"}
scripts/promote.py:135:SHA256_REQUIRED_SLOTS = {"current_paper", "current_live"}
scripts/promote.py:137:# Per-fold metrics legally storable in registry entries.
scripts/promote.py:153:def _load_registry() -> dict[str, Any]:
scripts/promote.py:154:    """Read the current registry YAML.  Returns an empty skeleton if the file
scripts/promote.py:157:        return {"current_paper": {}, "current_live": {}, "cemetery": {}}
scripts/promote.py:161:        return {"current_paper": {}, "current_live": {}, "cemetery": {}}
scripts/promote.py:164:            f"models/registry.yaml top-level must be a mapping, got {type(data).__name__}"
scripts/promote.py:172:def _write_registry_atomic(data: dict[str, Any]) -> None:
scripts/promote.py:173:    """Write *data* to ``models/registry.yaml`` atomically via a temp file."""
scripts/promote.py:176:        dir=REGISTRY_PATH.parent, prefix=".registry_tmp_", suffix=".yaml"
scripts/promote.py:195:def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
scripts/promote.py:204:def _branch_commits_touching_registry() -> list[str]:
scripts/promote.py:206:    touched ``models/registry.yaml``.  Returns an empty list if origin/main
scripts/promote.py:213:        "models/registry.yaml",
scripts/promote.py:222:def _commit_has_promote_trailer(sha: str) -> bool:
scripts/promote.py:223:    """Return True if the commit message for *sha* carries the promote.py trailer."""
scripts/promote.py:229:            "Signed-off-by: promote.py",
scripts/promote.py:230:            "X-Promoted-By: promote.py",
scripts/promote.py:236:def _check_registry_ownership() -> None:
scripts/promote.py:237:    """Abort if any commit on this branch already touched registry.yaml
scripts/promote.py:238:    without the promote.py trailer — that would mean a foreign writer got in."""
scripts/promote.py:239:    commits = _branch_commits_touching_registry()
scripts/promote.py:241:        if not _commit_has_promote_trailer(sha):
scripts/promote.py:243:                f"ABORT: commit {sha[:12]} modified models/registry.yaml without "
scripts/promote.py:244:                "an 'X-Promoted-By: promote.py' trailer. "
scripts/promote.py:245:                "promote.py must be the sole writer on this branch (LOCK-002).",
scripts/promote.py:251:def _git_commit_registry(key: str, slot: str, mode: str = "create") -> str:
scripts/promote.py:252:    """Stage models/registry.yaml and commit with the required trailers.
scripts/promote.py:255:    - ``"create"`` (default): only ``X-Promoted-By: promote.py``
scripts/promote.py:256:    - ``"force"``: only ``X-Promoted-By: promote.py``
scripts/promote.py:257:    - ``"amend"``: ``X-Promoted-By: promote.py`` + ``X-Promote-Mode: amend``
scripts/promote.py:262:    msg = f"promote(registry): {slot}.{key} via scripts/promote.py (LOCK-002)"
scripts/promote.py:266:        "--trailer=X-Promoted-By: promote.py",
scripts/promote.py:282:def _validate_artifact_sha256(raw_pairs: list[str]) -> dict[str, str]:
scripts/promote.py:340:def _write_promotion_log(entry: dict[str, Any]) -> Path:
scripts/promote.py:342:    ts = entry["promoted_at"].replace(":", "-").replace(".", "-")
scripts/promote.py:349:def _write_amend_log(
scripts/promote.py:359:    """Write a dedicated amend-mode promotion log.
scripts/promote.py:396:def _load_existing_entry(registry: dict[str, Any], slot: str, key: str) -> dict[str, Any] | None:
scripts/promote.py:397:    """Return the existing entry at ``registry[slot][key]``, or ``None`` if absent."""
scripts/promote.py:398:    slot_data: dict[str, Any] = registry.get(slot, {})
scripts/promote.py:403:# Core promotion logic
scripts/promote.py:408:    """Raised when a ``current_live`` promotion lacks an explicit human grant (LOCK-030).
scripts/promote.py:426:def promote(
scripts/promote.py:436:    promoted_by: str | None = None,
scripts/promote.py:438:    """Perform a full (create or force-overwrite) promotion end-to-end."""
scripts/promote.py:448:    #     an explicit human grant is supplied. This fires BEFORE any registry/git
scripts/promote.py:468:    # 3. Require artifact_sha256 for paper/live slots (LOCK-002).
scripts/promote.py:477:    # 4. Check that no foreign commit already modified registry.yaml on this branch
scripts/promote.py:478:    _check_registry_ownership()
scripts/promote.py:480:    # 5. Load registry
scripts/promote.py:481:    registry = _load_registry()
scripts/promote.py:484:    slot_data: dict[str, Any] = registry.setdefault(slot, {})
scripts/promote.py:493:    promoted_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
scripts/promote.py:497:        "promoted_at": promoted_at,
scripts/promote.py:507:    if promoted_by:
scripts/promote.py:508:        entry["promoted_by"] = promoted_by
scripts/promote.py:512:    registry[slot] = slot_data
scripts/promote.py:513:    _write_registry_atomic(registry)
scripts/promote.py:514:    print(f"Wrote {slot}.{key} to models/registry.yaml.")
scripts/promote.py:518:    sha = _git_commit_registry(key, slot, mode=mode)
scripts/promote.py:519:    print(f"Committed registry update: {sha[:12]}")
scripts/promote.py:521:    # 10. Write promotion log
scripts/promote.py:527:        "promoted_at": promoted_at,
scripts/promote.py:536:    log_path = _write_promotion_log(log_entry)
scripts/promote.py:542:def amend(
scripts/promote.py:552:    """Perform a narrow field-update (amend) on an existing registry entry.
scripts/promote.py:555:    field — including ``promoted_at`` — is preserved byte-for-byte.
scripts/promote.py:581:    # 3. Check that no foreign commit already modified registry.yaml on this branch
scripts/promote.py:582:    _check_registry_ownership()
scripts/promote.py:584:    # 4. Load registry
scripts/promote.py:585:    registry = _load_registry()
scripts/promote.py:588:    existing = _load_existing_entry(registry, slot, key)
scripts/promote.py:638:    # promoted_at is ALWAYS preserved — remove from updated if someone tried to supply it.
scripts/promote.py:639:    # (No CLI argument maps to promoted_at, so this is a belt-and-suspenders guard.)
scripts/promote.py:640:    if "promoted_at" not in fields_preserved and "promoted_at" not in fields_updated:
scripts/promote.py:641:        fields_preserved.append("promoted_at")
scripts/promote.py:644:    registry[slot][key] = new_entry
scripts/promote.py:645:    _write_registry_atomic(registry)
scripts/promote.py:646:    print(f"Amended {slot}.{key} in models/registry.yaml.")
scripts/promote.py:649:    sha = _git_commit_registry(key, slot, mode="amend")
scripts/promote.py:650:    print(f"Committed registry update: {sha[:12]}")
scripts/promote.py:652:    # 9. Write amend promotion log
scripts/promote.py:677:def _validate_claude_models_block(block: Any) -> dict[str, Any]:
scripts/promote.py:709:def set_claude_models(config_path: Path) -> None:
scripts/promote.py:710:    """Write the ``claude_models`` block into the registry (sole-writer path).
scripts/promote.py:713:    registry atomically, and commits with the ``X-Promoted-By: promote.py``
scripts/promote.py:714:    trailer required by ``registry_guard.yml`` (LOCK-002). Model-routing config
scripts/promote.py:715:    only -- never touches the current_paper / current_live / cemetery slots.
scripts/promote.py:724:    _check_registry_ownership()
scripts/promote.py:725:    registry = _load_registry()
scripts/promote.py:726:    registry["claude_models"] = block
scripts/promote.py:727:    _write_registry_atomic(registry)
scripts/promote.py:728:    print("Wrote claude_models block to models/registry.yaml.")
scripts/promote.py:731:    msg = "promote(registry): claude_models routing config via scripts/promote.py (LOCK-002)"
scripts/promote.py:734:        "--trailer=X-Promoted-By: promote.py",
scripts/promote.py:740:    print(f"Committed registry update: {sha[:12]}")
scripts/promote.py:742:    log_path = _write_promotion_log(
scripts/promote.py:748:            "promoted_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
scripts/promote.py:762:def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
scripts/promote.py:765:            "Sole legal writer for models/registry.yaml (LOCK-002). "
scripts/promote.py:766:            "Emits an 'X-Promoted-By: promote.py' git trailer recognised by registry_guard.yml."
scripts/promote.py:774:        help="Registry slot to promote into. Required unless --set-claude-models.",
scripts/promote.py:789:            "feature_flag + pricing) into models/registry.yaml from a YAML config "
scripts/promote.py:790:            "file. Mutually exclusive with the slot/key promotion flow. The write "
scripts/promote.py:800:        "promote.py does not upload; it only records the URI. "
scripts/promote.py:813:        help="LOCK file that authorises this registry write. "
scripts/promote.py:824:            "Repeatable. Required for current_paper and current_live slots in "
scripts/promote.py:842:            "other field (including promoted_at) is preserved. "
scripts/promote.py:858:            "Repeatable. Key must be in ALLOWED_PER_FOLD_METRICS (see promote.py source). "
scripts/promote.py:872:            "reach current_paper."
scripts/promote.py:876:        "--promoted-by",
scripts/promote.py:877:        dest="promoted_by",
scripts/promote.py:879:        help="Provenance reference recorded in the registry entry (e.g. an auto-promotion record id).",
scripts/promote.py:884:def main(argv: list[str] | None = None) -> int:
scripts/promote.py:1013:            promote(
scripts/promote.py:1023:                promoted_by=args.promoted_by,

## Paper/L1-L6 broker ladder
src/optionsr/agents/broker/__init__.py:4:``TastytradeAdapter`` (cert sandbox; LOCK-028) and ``AlpacaAdapter`` (paper
src/optionsr/agents/broker/__init__.py:10:* L1 ``IntentNode`` -- the deterministic entry of the ladder (§A3/§A5/§A7):
src/optionsr/agents/broker/__init__.py:11:  drains HARD-tier exits and live-allowlisted strategy intents into ordered
src/optionsr/agents/broker/__init__.py:12:  ``IntentBatch`` shapes for downstream L2/L3/L4.
src/optionsr/agents/broker/__init__.py:13:* L2 ``SizingNode`` -- takes an unsized ``OrderSpec`` and returns a sized one via
src/optionsr/agents/broker/__init__.py:15:  which wraps L5's reader into L2's richer ``AccountSnapshot`` (with a YAML-fixture
src/optionsr/agents/broker/__init__.py:17:* L3 ``RiskNode`` -- approve-or-reject over the sized ``OrderSpec`` (§A3, D17):
src/optionsr/agents/broker/__init__.py:18:  evaluates the operator-configured pre-trade checks against the read-only L5
src/optionsr/agents/broker/__init__.py:20:* L5 reconciliation ledger ``state.db`` -- ``ReconciliationWriter`` is the sole
src/optionsr/agents/broker/__init__.py:22:  other consumer (L1/L2/L3/L6/Reporting) uses.
src/optionsr/agents/broker/__init__.py:23:* L6 ``HardMonitor`` -- the post-trade kill arm (§A7, D19): deterministic drift
src/optionsr/agents/broker/__init__.py:25:  HARD-tier exit ``OrderSpec`` files into ``exit_queue/`` for L1 to drain.
src/optionsr/agents/broker/__init__.py:35:from optionsr.agents.broker.alpaca_adapter import AlpacaAdapter
src/optionsr/agents/broker/__init__.py:39:    resolve_alpaca_credentials,
src/optionsr/agents/broker/__init__.py:70:from optionsr.agents.broker.tastytrade_adapter import TastytradeAdapter
src/optionsr/agents/broker/__init__.py:106:    "resolve_alpaca_credentials",
src/optionsr/agents/broker/account_state.py:1:"""Read-only account-state snapshot for the L2 Sizing node (LOCK-029 §A6).
src/optionsr/agents/broker/account_state.py:3:L2 needs current equity / cash / positions to size notional- and Kelly-based
src/optionsr/agents/broker/account_state.py:4:orders. Those live in L5's reconciliation ledger ``state.db``. **L2 never
src/optionsr/agents/broker/account_state.py:5:writes** -- L5's sole-writer process owns every read-write open of the db (§A6);
src/optionsr/agents/broker/account_state.py:8:L5 ships the canonical read surface
src/optionsr/agents/broker/account_state.py:12:bound to one ``account_id``, and maps L5's ``AccountState`` into L2's richer
src/optionsr/agents/broker/account_state.py:13:frozen :class:`AccountSnapshot` -- exactly the seam L5 reserved ("L2's richer
src/optionsr/agents/broker/account_state.py:16:Because L1/L2/L5 were parallel-eligible (§A11), ``state.db`` may be absent when
src/optionsr/agents/broker/account_state.py:17:L2 runs (the file is git-ignored and built by ``scripts/init_state_db.py``); in
src/optionsr/agents/broker/account_state.py:19:(``config/runtime/account_state_fixture.yaml``) so L2 stays self-contained and
src/optionsr/agents/broker/account_state.py:51:# state.db is co-located with the broker modules (matches L5's canonical path).
src/optionsr/agents/broker/account_state.py:55:class AccountSnapshot(BaseModel):
src/optionsr/agents/broker/account_state.py:67:class AccountStateReader(Protocol):
src/optionsr/agents/broker/account_state.py:68:    """The read-only seam L2 depends on; any reader implementing it is injectable."""
src/optionsr/agents/broker/account_state.py:70:    def snapshot(self) -> AccountSnapshot: ...
src/optionsr/agents/broker/account_state.py:73:class ReconciliationAccountReader:
src/optionsr/agents/broker/account_state.py:74:    """Wrap L5's read-only ``ReconciliationReader`` into an :class:`AccountSnapshot`.
src/optionsr/agents/broker/account_state.py:77:    ``state.db`` is absent (pre-L5 / fresh checkout), logging the substitution.
src/optionsr/agents/broker/account_state.py:79:    L5's reader.
src/optionsr/agents/broker/account_state.py:82:    def __init__(
src/optionsr/agents/broker/account_state.py:95:        # committed state each cycle, like L1/L3. immutable=True is for frozen
src/optionsr/agents/broker/account_state.py:100:    def snapshot(self) -> AccountSnapshot:
src/optionsr/agents/broker/account_state.py:106:    def _read_db(self) -> AccountSnapshot:
src/optionsr/agents/broker/account_state.py:111:            # L5 raises KeyError when the account has no balance row; surface it
src/optionsr/agents/broker/account_state.py:123:    def _read_fixture(self) -> AccountSnapshot:
src/optionsr/agents/broker/alpaca_adapter.py:1:"""Alpaca paper-trading broker adapter (LOCK-029 amendment-1 §A1/§A3/§A4/§A11).
src/optionsr/agents/broker/alpaca_adapter.py:3:Sibling to :mod:`optionsr.agents.broker.tastytrade_adapter`. Implements the same
src/optionsr/agents/broker/alpaca_adapter.py:4:``BrokerAdapter`` contract (``optionsr.contracts``) over Alpaca's **paper** venue
src/optionsr/agents/broker/alpaca_adapter.py:6:NO ``alpaca-py`` dependency: the REST/WS surface is written directly behind an
src/optionsr/agents/broker/alpaca_adapter.py:12:Load-bearing safety (mirrors LOCK-028's cert boundary): ``place_order`` and
src/optionsr/agents/broker/alpaca_adapter.py:13:``cancel_order`` hard-assert ``env == "paper"`` and raise ``LiveTradingNotEnabled``
src/optionsr/agents/broker/alpaca_adapter.py:16:module. The only Alpaca venue this adapter speaks to is the paper venue.
src/optionsr/agents/broker/alpaca_adapter.py:18:Asset classes (§A4): equities + multi-leg options (Alpaca paper accepts up to
src/optionsr/agents/broker/alpaca_adapter.py:22:those contracts remain on the tastytrade venue.
src/optionsr/agents/broker/alpaca_adapter.py:40:    resolve_alpaca_credentials,
src/optionsr/agents/broker/alpaca_adapter.py:43:from optionsr.agents.broker.symbology import is_occ21, occ21_to_alpaca
src/optionsr/agents/broker/alpaca_adapter.py:49:_ACTOR = "alpaca_adapter"
src/optionsr/agents/broker/alpaca_adapter.py:52:# --- paper-venue endpoints (hardcoded; NO live endpoints anywhere) ----------
src/optionsr/agents/broker/alpaca_adapter.py:53:# Only paper-/data-/stream-prefixed Alpaca hosts are referenced below; the live
src/optionsr/agents/broker/alpaca_adapter.py:56:_REST_BASE = "https://paper-api.alpaca.markets/v2"
src/optionsr/agents/broker/alpaca_adapter.py:57:_DATA_BASE = "https://data.alpaca.markets/v2"
src/optionsr/agents/broker/alpaca_adapter.py:58:_OPTIONS_DATA_BASE = "https://data.alpaca.markets/v1beta1"
src/optionsr/agents/broker/alpaca_adapter.py:59:_WS_EQUITY_QUOTES = "wss://stream.data.alpaca.markets/v2/{feed}"
src/optionsr/agents/broker/alpaca_adapter.py:60:_WS_OPTIONS_INDICATIVE = "wss://stream.data.alpaca.markets/v1beta1/indicative"
src/optionsr/agents/broker/alpaca_adapter.py:61:_WS_TRADE_UPDATES = "wss://paper-api.alpaca.markets/stream"
src/optionsr/agents/broker/alpaca_adapter.py:63:# Cash-settled index option roots that Alpaca paper does not list. Detected by
src/optionsr/agents/broker/alpaca_adapter.py:64:# OCC root so we can reject before touching the network (they route to tastytrade).
src/optionsr/agents/broker/alpaca_adapter.py:67:_ROUTE_REJECT_MSG = "Cash-settled index options route to tastytrade; Alpaca paper rejects."
src/optionsr/agents/broker/alpaca_adapter.py:114:class _BrokerGateway(Protocol):
src/optionsr/agents/broker/alpaca_adapter.py:117:    Mirrors the tastytrade adapter's ``_BrokerGateway`` so the same hermetic
src/optionsr/agents/broker/alpaca_adapter.py:121:    async def get_account_numbers(self) -> list[str]: ...
src/optionsr/agents/broker/alpaca_adapter.py:122:    async def get_balances(self, account: str) -> dict[str, Any]: ...
src/optionsr/agents/broker/alpaca_adapter.py:123:    async def get_positions(self, account: str) -> list[dict[str, Any]]: ...
src/optionsr/agents/broker/alpaca_adapter.py:124:    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]: ...
src/optionsr/agents/broker/alpaca_adapter.py:125:    async def submit_order(
src/optionsr/agents/broker/alpaca_adapter.py:128:    async def cancel_order(self, account: str, order_id: str) -> None: ...
src/optionsr/agents/broker/alpaca_adapter.py:129:    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
src/optionsr/agents/broker/alpaca_adapter.py:130:    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]: ...
src/optionsr/agents/broker/alpaca_adapter.py:136:def _occ_root(occ_symbol: str) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:143:def _assert_routable(order: OrderSpec) -> None:
src/optionsr/agents/broker/alpaca_adapter.py:144:    """Reject orders Alpaca paper cannot route (cash-settled index options)."""
src/optionsr/agents/broker/alpaca_adapter.py:150:def _alpaca_symbol(occ_symbol: str) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:152:    return occ21_to_alpaca(occ_symbol) if is_occ21(occ_symbol) else occ_symbol
src/optionsr/agents/broker/alpaca_adapter.py:155:def _build_order_payload(order: OrderSpec) -> dict[str, Any]:
src/optionsr/agents/broker/alpaca_adapter.py:159:    follows the tastytrade convention -- **negative = debit (you pay), positive =
src/optionsr/agents/broker/alpaca_adapter.py:177:            "symbol": _alpaca_symbol(leg.occ_symbol),
src/optionsr/agents/broker/alpaca_adapter.py:189:            "symbol": _alpaca_symbol(leg.occ_symbol),
src/optionsr/agents/broker/alpaca_adapter.py:206:def _map_alpaca_status(raw: Any) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:215:def _parse_rfc3339(ts: str) -> datetime:
src/optionsr/agents/broker/alpaca_adapter.py:224:def _quote_from_msg(msg: dict[str, Any]) -> Quote:
src/optionsr/agents/broker/alpaca_adapter.py:240:def _type_from_event(event: str) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:245:def _account_event_from_msg(
src/optionsr/agents/broker/alpaca_adapter.py:274:def _new_cid(prefix: str) -> str:
src/optionsr/agents/broker/alpaca_adapter.py:279:class AlpacaAdapter:
src/optionsr/agents/broker/alpaca_adapter.py:280:    """``BrokerAdapter`` implementation for the Alpaca paper venue.
src/optionsr/agents/broker/alpaca_adapter.py:282:    ``env`` is fixed at construction and must be ``"paper"``. ``data_feed``
src/optionsr/agents/broker/alpaca_adapter.py:283:    selects the market-data feed (``"iex"`` is free / paper-default; ``"sip"``
src/optionsr/agents/broker/alpaca_adapter.py:287:    def __init__(
src/optionsr/agents/broker/alpaca_adapter.py:297:        if env != "paper":
src/optionsr/agents/broker/alpaca_adapter.py:298:            raise ValueError(f"AlpacaAdapter env must be 'paper', got {env!r}")
src/optionsr/agents/broker/alpaca_adapter.py:299:        # Cross-validate the paper gate (self._env) against the credential venue
src/optionsr/agents/broker/alpaca_adapter.py:316:    def from_env(
src/optionsr/agents/broker/alpaca_adapter.py:318:        env: Literal["paper"] = "paper",
src/optionsr/agents/broker/alpaca_adapter.py:325:        """Build an adapter resolving Alpaca paper credentials from env / ``.env``."""
src/optionsr/agents/broker/alpaca_adapter.py:326:        creds = resolve_alpaca_credentials(env, environ=environ, dotfile=dotfile)
src/optionsr/agents/broker/alpaca_adapter.py:336:    def _gw(self) -> _BrokerGateway:
src/optionsr/agents/broker/alpaca_adapter.py:346:    def _log(self, event: str, *, correlation_id: str, **fields: Any) -> None:
src/optionsr/agents/broker/alpaca_adapter.py:357:    def _assert_paper(self, operation: str, *, correlation_id: str) -> None:
src/optionsr/agents/broker/alpaca_adapter.py:358:        """The paper boundary. No bypass: reads the construction-time env only."""
src/optionsr/agents/broker/alpaca_adapter.py:359:        if self._env != "paper":
src/optionsr/agents/broker/alpaca_adapter.py:364:                reason="env is not 'paper'; no live-order path exists (LOCK-029 amendment-1)",
src/optionsr/agents/broker/alpaca_adapter.py:367:                f"{operation} blocked: env={self._env!r} is not 'paper'. The Alpaca "
src/optionsr/agents/broker/alpaca_adapter.py:368:                "adapter trades the paper venue only (LOCK-029 amendment-1); there is "
src/optionsr/agents/broker/alpaca_adapter.py:374:    async def get_accounts(self) -> list[str]:
src/optionsr/agents/broker/alpaca_adapter.py:380:    async def get_balances(self, account: str) -> dict[str, Any]:
src/optionsr/agents/broker/alpaca_adapter.py:385:    async def get_positions(self, account: str) -> list[dict[str, Any]]:
src/optionsr/agents/broker/alpaca_adapter.py:391:    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]:
src/optionsr/agents/broker/alpaca_adapter.py:401:    # -- order surface (paper-only; LiveTradingNotEnabled otherwise) ----------
src/optionsr/agents/broker/alpaca_adapter.py:403:    async def place_order(self, account: str, order: OrderSpec) -> OrderResult:
src/optionsr/agents/broker/alpaca_adapter.py:405:        # Enforce the paper boundary BEFORE any gateway/network interaction.
src/optionsr/agents/broker/alpaca_adapter.py:406:        self._assert_paper("place_order", correlation_id=cid)
src/optionsr/agents/broker/alpaca_adapter.py:441:    async def cancel_order(self, account: str, order_id: str) -> None:
src/optionsr/agents/broker/alpaca_adapter.py:443:        self._assert_paper("cancel_order", correlation_id=cid)
src/optionsr/agents/broker/alpaca_adapter.py:456:    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
src/optionsr/agents/broker/alpaca_adapter.py:461:    async def _iter_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
src/optionsr/agents/broker/alpaca_adapter.py:465:    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
src/optionsr/agents/broker/alpaca_adapter.py:470:    async def _iter_account(self, account: str) -> AsyncIterator[AccountEvent]:
src/optionsr/agents/broker/alpaca_adapter.py:481:class _AlpacaHttpxGateway:
src/optionsr/agents/broker/alpaca_adapter.py:482:    """Translates the contract surface to direct Alpaca paper REST/WS calls."""
src/optionsr/agents/broker/alpaca_adapter.py:484:    def __init__(
src/optionsr/agents/broker/alpaca_adapter.py:491:    def _headers(self) -> dict[str, str]:  # pragma: no cover - network path
src/optionsr/agents/broker/alpaca_adapter.py:497:    async def get_account_numbers(self) -> list[str]:  # pragma: no cover - network path
src/optionsr/agents/broker/alpaca_adapter.py:506:    async def get_balances(self, account: str) -> dict[str, Any]:  # pragma: no cover
src/optionsr/agents/broker/alpaca_adapter.py:515:    async def get_positions(self, account: str) -> list[dict[str, Any]]:  # pragma: no cover
src/optionsr/agents/broker/alpaca_adapter.py:524:    async def get_option_chain(
src/optionsr/agents/broker/alpaca_adapter.py:541:    async def submit_order(
src/optionsr/agents/broker/alpaca_adapter.py:546:        # dry_run is a no-op on the paper venue (the whole venue is a sandbox);
src/optionsr/agents/broker/alpaca_adapter.py:555:            status=_map_alpaca_status(body["status"]),  # type: ignore[arg-type]
src/optionsr/agents/broker/alpaca_adapter.py:560:    async def cancel_order(self, account: str, order_id: str) -> None:  # pragma: no cover
src/optionsr/agents/broker/alpaca_adapter.py:567:    async def stream_quotes(
src/optionsr/agents/broker/alpaca_adapter.py:587:    async def stream_account(
src/optionsr/agents/broker/config.py:10:    tastytrade prod   TT_ENV, TT_CLIENT_ID, TT_CLIENT_SECRET, TT_REFRESH_TOKEN
src/optionsr/agents/broker/config.py:11:    tastytrade cert   TT_CERT_CLIENT_ID, TT_CERT_CLIENT_SECRET, TT_CERT_REFRESH_TOKEN
src/optionsr/agents/broker/config.py:12:    alpaca paper      ALPACA_PAPER_API_KEY, ALPACA_PAPER_API_SECRET
src/optionsr/agents/broker/config.py:16:``BrokerEnv`` spans both venues: ``"cert"``/``"prod"`` are the tastytrade
src/optionsr/agents/broker/config.py:17:environments (LOCK-028); ``"paper"`` is the Alpaca paper venue (LOCK-029
src/optionsr/agents/broker/config.py:34:    "resolve_alpaca_credentials",
src/optionsr/agents/broker/config.py:38:BrokerEnv = Literal["cert", "paper", "prod"]
src/optionsr/agents/broker/config.py:54:# Alpaca paper venue (LOCK-029 amendment-1 §A4). One API key/secret pair; the
src/optionsr/agents/broker/config.py:55:# venue is hardcoded to paper in the adapter (no live Alpaca path exists).
src/optionsr/agents/broker/config.py:63:class TastytradeCredentials:
src/optionsr/agents/broker/config.py:71:    def __repr__(self) -> str:  # never leak token material
src/optionsr/agents/broker/config.py:78:class AlpacaCredentials:
src/optionsr/agents/broker/config.py:79:    """Resolved Alpaca paper API key/secret. Redacts on repr/str.
src/optionsr/agents/broker/config.py:81:    ``env`` is ``"paper"`` only -- there is no live Alpaca path. A wider env
src/optionsr/agents/broker/config.py:85:    env: Literal["paper"]
src/optionsr/agents/broker/config.py:89:    def __repr__(self) -> str:  # never leak token material
src/optionsr/agents/broker/config.py:95:def load_dotenv_value(path: Path, key: str) -> str | None:
src/optionsr/agents/broker/config.py:124:def _resolve_value(
src/optionsr/agents/broker/config.py:139:def resolve_credentials(
src/optionsr/agents/broker/config.py:152:    if env not in ("cert", "prod"):
src/optionsr/agents/broker/config.py:153:        raise ValueError(f"env must be 'cert' or 'prod', got {env!r}")
src/optionsr/agents/broker/config.py:159:    var_map = _CERT_VARS if env == "cert" else _PROD_VARS
src/optionsr/agents/broker/config.py:171:            f"Missing tastytrade {env} credentials: {', '.join(sorted(missing))}. "
src/optionsr/agents/broker/config.py:184:def resolve_alpaca_credentials(
src/optionsr/agents/broker/config.py:185:    env: Literal["paper"] = "paper",
src/optionsr/agents/broker/config.py:190:    """Resolve the Alpaca paper key/secret from process env then a ``.env``.
src/optionsr/agents/broker/config.py:195:    field -- never proceeds with partial credentials. Only ``env="paper"`` is
src/optionsr/agents/broker/config.py:198:    if env != "paper":
src/optionsr/agents/broker/config.py:199:        raise ValueError(f"Alpaca env must be 'paper', got {env!r}")
src/optionsr/agents/broker/config.py:216:            f"Missing Alpaca paper credentials: {', '.join(sorted(missing))}. "
src/optionsr/agents/broker/config.py:222:        env="paper",
src/optionsr/agents/broker/errors.py:4:``cancel_order`` raise it whenever the adapter env is not ``"cert"``. There is no
src/optionsr/agents/broker/errors.py:20:class BrokerError(RuntimeError):
src/optionsr/agents/broker/errors.py:21:    """Base class for broker adapter errors."""
src/optionsr/agents/broker/errors.py:24:class BrokerAuthError(BrokerError):
src/optionsr/agents/broker/errors.py:28:class LiveTradingNotEnabled(BrokerError):
src/optionsr/agents/broker/errors.py:29:    """Raised when an order op is attempted outside the cert sandbox (LOCK-028).
src/optionsr/agents/broker/errors.py:32:    hard-assert ``env == "cert"`` and raise this otherwise; enabling live order
src/optionsr/agents/broker/errors.py:37:class SizingError(BrokerError):
src/optionsr/agents/broker/errors.py:38:    """Raised by the L2 Sizing node when an order cannot be sized (LOCK-040 D2).
src/optionsr/agents/broker/errors.py:48:class AccountStateError(BrokerError):
src/optionsr/agents/broker/errors.py:51:    The read-only ``SqliteAccountStateReader`` raises this when neither L5's
src/optionsr/agents/broker/errors.py:54:    L2 is a pure reader.
src/optionsr/agents/broker/intent.py:1:"""L1 Intent node — deterministic entry of the broker ladder (LOCK-029 amd-1).
src/optionsr/agents/broker/intent.py:3:L1 is the entry node of the execution ladder. Each ``emit()`` cycle it produces
src/optionsr/agents/broker/intent.py:4:one :class:`IntentBatch` of broker-agnostic ``OrderSpec`` shapes, ready for L2
src/optionsr/agents/broker/intent.py:5:sizing -> L3 risk -> L4 broker. It reads two on-disk inputs and nothing else:
src/optionsr/agents/broker/intent.py:10:2. **Live-allowlisted strategy intents**, sourced through a
src/optionsr/agents/broker/intent.py:12:   every strategy id in ``config/runtime/strategy_allowlist.yaml``. L1 only
src/optionsr/agents/broker/intent.py:13:   *reads* that allowlist; ``scripts/promote.py`` is its sole writer (§A5).
src/optionsr/agents/broker/intent.py:20:L1 opens no live-order path: it materialises ``OrderSpec`` instances and never
src/optionsr/agents/broker/intent.py:21:talks to a broker. Sizing, risk and routing live downstream (L2/L3/L4).
src/optionsr/agents/broker/intent.py:62:# L1 is venue-agnostic: it is pre-routing, so it has no cert/prod/paper env.
src/optionsr/agents/broker/intent.py:70:class IntentError(BrokerError):
src/optionsr/agents/broker/intent.py:71:    """Raised when L1 cannot start: a missing or malformed strategy allowlist."""
src/optionsr/agents/broker/intent.py:74:class IntentBatch(BaseModel):
src/optionsr/agents/broker/intent.py:75:    """One L1 emission: ordered ``OrderSpec`` shapes, exits before new intents."""
src/optionsr/agents/broker/intent.py:84:    def all_orders(self) -> list[OrderSpec]:
src/optionsr/agents/broker/intent.py:89:class IntentNode:
src/optionsr/agents/broker/intent.py:90:    """Deterministic L1 ladder entry. Reads on-disk inputs, emits an IntentBatch."""
src/optionsr/agents/broker/intent.py:92:    def __init__(
src/optionsr/agents/broker/intent.py:96:        allowlist_path: Path,
src/optionsr/agents/broker/intent.py:102:        self._allowlist_path = allowlist_path
src/optionsr/agents/broker/intent.py:109:    def emit(self) -> IntentBatch:
src/optionsr/agents/broker/intent.py:110:        """Drain exits, load allowlisted intents, emit one ordered batch.
src/optionsr/agents/broker/intent.py:135:        # Phase 2: load allowlisted strategy intents. A raise here (bad allowlist
src/optionsr/agents/broker/intent.py:137:        paper_ids, live_ids = self._load_allowlist()
src/optionsr/agents/broker/intent.py:139:        tier_counts: dict[str, int] = {"paper": 0, "live": 0}
src/optionsr/agents/broker/intent.py:142:            *((sid, "paper") for sid in paper_ids),
src/optionsr/agents/broker/intent.py:197:    def _load_allowlist(self) -> tuple[list[str], list[str]]:
src/optionsr/agents/broker/intent.py:198:        """Parse + validate the live allowlist into (paper_ids, live_ids).
src/optionsr/agents/broker/intent.py:200:        ``scripts/promote.py`` is the sole writer (§A5); L1 only reads. A
src/optionsr/agents/broker/intent.py:201:        malformed allowlist fails loud rather than silently degrading.
src/optionsr/agents/broker/intent.py:203:        path = self._allowlist_path
src/optionsr/agents/broker/intent.py:205:            raise IntentError(f"strategy_allowlist.yaml not found at {path}")
src/optionsr/agents/broker/intent.py:208:            raise IntentError(f"strategy_allowlist.yaml at {path} is not a mapping")
src/optionsr/agents/broker/intent.py:214:        for key in ("paper", "live"):
src/optionsr/agents/broker/intent.py:216:                raise IntentError(f"strategy_allowlist.yaml missing required '{key}:' key")
src/optionsr/agents/broker/intent.py:217:        paper = _coerce_id_list(raw["paper"], "paper")
src/optionsr/agents/broker/intent.py:219:        _assert_no_duplicates(paper, "paper")
src/optionsr/agents/broker/intent.py:221:        both = set(paper) & set(live)
src/optionsr/agents/broker/intent.py:225:                f"strategy {sid} in both paper: and live: "
src/optionsr/agents/broker/intent.py:228:        return paper, live
src/optionsr/agents/broker/intent.py:230:    def _write_error_sibling(self, path: Path, header: str, exc: BaseException) -> None:
src/optionsr/agents/broker/intent.py:236:    def _log_exit_error(self, path: Path, reason: str, correlation_id: str) -> None:
src/optionsr/agents/broker/intent.py:244:    def _log(self, event: str, *, correlation_id: str, **fields: Any) -> None:
src/optionsr/agents/broker/intent.py:256:def _coerce_id_list(value: Any, key: str) -> list[str]:
src/optionsr/agents/broker/intent.py:257:    """A present-but-empty tier (``paper:`` with no value) reads as an empty list."""
src/optionsr/agents/broker/intent.py:270:def _assert_no_duplicates(ids: list[str], key: str) -> None:
src/optionsr/agents/broker/intent_strategy_loader.py:1:"""Strategy-spec loaders for the L1 Intent node (LOCK-029 amendment-1 §A3).
src/optionsr/agents/broker/intent_strategy_loader.py:3:The Intent node (``optionsr.agents.broker.intent``) reads live-allowlisted
src/optionsr/agents/broker/intent_strategy_loader.py:23:# A strategy lives in exactly one allowlist tier. The tier drives routing
src/optionsr/agents/broker/intent_strategy_loader.py:24:# downstream (L4); it is never carried on the OrderSpec itself.
src/optionsr/agents/broker/intent_strategy_loader.py:25:Tier = Literal["paper", "live"]
src/optionsr/agents/broker/intent_strategy_loader.py:29:class StrategyLoader(Protocol):
src/optionsr/agents/broker/intent_strategy_loader.py:32:    Mirrors the ``_BrokerGateway`` Protocol used by the tastytrade / Alpaca
src/optionsr/agents/broker/intent_strategy_loader.py:38:    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]: ...
src/optionsr/agents/broker/intent_strategy_loader.py:41:class FileStrategyLoader:
src/optionsr/agents/broker/intent_strategy_loader.py:49:    passes each strategy's allowlist tier) but does not affect the on-disk path:
src/optionsr/agents/broker/intent_strategy_loader.py:51:    is L4's decision.
src/optionsr/agents/broker/intent_strategy_loader.py:54:    def __init__(self, *, strategies_root: Path) -> None:
src/optionsr/agents/broker/intent_strategy_loader.py:57:    def load_intents(self, strategy_id: str, as_of: datetime, tier: Tier) -> list[OrderSpec]:
src/optionsr/agents/broker/monitor.py:1:"""L6 HARD-tier Monitor -- drift / mismatch -> exit ``OrderSpec`` files (D19; §A7).
src/optionsr/agents/broker/monitor.py:3:L6 is the post-trade kill arm of the runtime trading ladder (LOCK-029 amd-1
src/optionsr/agents/broker/monitor.py:6:against the read-only L5 ledger. Its ONLY ladder-facing output is the §A7
src/optionsr/agents/broker/monitor.py:9:``<timestamp>_<strategy>_<uuid>.json``. L1 drains the queue FIRST each cycle
src/optionsr/agents/broker/monitor.py:10:and the exit flows L1 -> L2 -> L3 -> L4 like any other order. L6 never submits
src/optionsr/agents/broker/monitor.py:11:to L4 directly and never bypasses L3.
src/optionsr/agents/broker/monitor.py:71:# which have no single owning strategy (L5 positions carry no strategy column).
src/optionsr/agents/broker/monitor.py:80:class MonitorError(BrokerError):
src/optionsr/agents/broker/monitor.py:81:    """Raised when L6 cannot arm or cannot safely emit (fail closed, D19).
src/optionsr/agents/broker/monitor.py:84:    observing while disarmed, an unreadable L5 ledger, a fractional position or
src/optionsr/agents/broker/monitor.py:86:    reconciliation sweep missing a quote for an affected symbol. L6 never
src/optionsr/agents/broker/monitor.py:95:class DriftDetector(Protocol):
src/optionsr/agents/broker/monitor.py:99:    def update(self, value: float) -> bool: ...
src/optionsr/agents/broker/monitor.py:102:class CusumDetector:
src/optionsr/agents/broker/monitor.py:111:    def __init__(self, *, threshold: float, drift: float) -> None:
src/optionsr/agents/broker/monitor.py:121:    def update(self, value: float) -> bool:
src/optionsr/agents/broker/monitor.py:127:class PageHinkleyDetector:
src/optionsr/agents/broker/monitor.py:135:    def __init__(self, *, threshold: float, delta: float) -> None:
src/optionsr/agents/broker/monitor.py:149:    def update(self, value: float) -> bool:
src/optionsr/agents/broker/monitor.py:162:class SprtDetector:
src/optionsr/agents/broker/monitor.py:170:    def __init__(self, *, mu0: float, mu1: float, sigma: float, alpha: float, beta: float) -> None:
src/optionsr/agents/broker/monitor.py:188:    def update(self, value: float) -> bool:
src/optionsr/agents/broker/monitor.py:203:class PositionsReader(Protocol):
src/optionsr/agents/broker/monitor.py:204:    """The read-only slice of L5's ``ReconciliationReader`` L6 depends on (§A6)."""
src/optionsr/agents/broker/monitor.py:206:    def positions(self, account_id: str) -> dict[str, Decimal]: ...
src/optionsr/agents/broker/monitor.py:209:class HardMonitor:
src/optionsr/agents/broker/monitor.py:210:    """Deterministic L6 kill arm: drift or mismatch -> §A7 exit-queue files.
src/optionsr/agents/broker/monitor.py:219:    def __init__(
src/optionsr/agents/broker/monitor.py:243:        # Symbols with an exit already queued this session. L5 positions are
src/optionsr/agents/broker/monitor.py:248:        # limit: per-instance only -- §A7's single-L6-writer design is what
src/optionsr/agents/broker/monitor.py:254:    def armed(self) -> bool:
src/optionsr/agents/broker/monitor.py:257:    def arm(self) -> None:
src/optionsr/agents/broker/monitor.py:260:        L6 only READS the kill/halt flags; clearing them is operator-only.
src/optionsr/agents/broker/monitor.py:274:            raise MonitorError(f"refusing to arm: L5 ledger unreadable: {exc}") from exc
src/optionsr/agents/broker/monitor.py:282:    def disarm(self) -> None:
src/optionsr/agents/broker/monitor.py:286:    def _halt_reason(self) -> str | None:
src/optionsr/agents/broker/monitor.py:293:    def _preflight(self) -> None:
src/optionsr/agents/broker/monitor.py:304:    def observe(
src/optionsr/agents/broker/monitor.py:369:    def check_reconciliation(
src/optionsr/agents/broker/monitor.py:375:        """Diff broker-reported positions against the L5 ledger; exit mismatches.
src/optionsr/agents/broker/monitor.py:387:        prefix -- those files are valid exits L1 will drain; the raise is loud
src/optionsr/agents/broker/monitor.py:445:    def _prepare_exit(
src/optionsr/agents/broker/monitor.py:486:    def _land_exit(self, *, strategy_label: str, spec: OrderSpec) -> Path:
src/optionsr/agents/broker/monitor.py:489:        Temp name ends in ``.tmp`` (never ``.json``) so L1's ``*.json`` glob can
src/optionsr/agents/broker/monitor.py:492:        L1's drain order. A duplicate final name (a frozen clock plus a
src/optionsr/agents/broker/monitor.py:518:    def _read_positions(self) -> dict[str, Decimal]:
src/optionsr/agents/broker/monitor.py:522:            raise MonitorError(f"L5 ledger read failed: {exc}") from exc
src/optionsr/agents/broker/monitor.py:524:    def _clear_filled_pending(self, positions: Mapping[str, Decimal]) -> None:
src/optionsr/agents/broker/monitor.py:528:    def _log(self, event: str, **fields: Any) -> None:
src/optionsr/agents/broker/reconciliation.py:4:(§A6). Every other consumer (L1 intent, L3 risk, L6 monitor, Reporting,
src/optionsr/agents/broker/reconciliation.py:26:methods -- is a follow-up once L4 paper traffic exists.
src/optionsr/agents/broker/reconciliation.py:74:class ReconciliationError(BrokerError):
src/optionsr/agents/broker/reconciliation.py:78:def register_migration(from_version: int, to_version: int, fn: MigrationFn) -> None:
src/optionsr/agents/broker/reconciliation.py:83:def _connect_rw(db_path: Path) -> sqlite3.Connection:
src/optionsr/agents/broker/reconciliation.py:102:class ReconciliationWriter:
src/optionsr/agents/broker/reconciliation.py:110:    def __init__(
src/optionsr/agents/broker/reconciliation.py:128:    def _c(self) -> sqlite3.Connection:
src/optionsr/agents/broker/reconciliation.py:137:    def close(self) -> None:
src/optionsr/agents/broker/reconciliation.py:144:    def __enter__(self) -> ReconciliationWriter:
src/optionsr/agents/broker/reconciliation.py:149:    def __exit__(
src/optionsr/agents/broker/reconciliation.py:159:    def init_schema(self) -> None:
src/optionsr/agents/broker/reconciliation.py:175:    def current_version(self) -> int:
src/optionsr/agents/broker/reconciliation.py:184:    def migrate(self, from_version: int, to_version: int) -> None:
src/optionsr/agents/broker/reconciliation.py:224:    def upsert_account(
src/optionsr/agents/broker/reconciliation.py:247:    def record_balance(self, snap: BalanceSnapshot) -> None:
src/optionsr/agents/broker/reconciliation.py:269:    def upsert_position(
src/optionsr/agents/broker/reconciliation.py:299:    def record_order(
src/optionsr/agents/broker/reconciliation.py:349:    def record_fill(
src/optionsr/agents/broker/reconciliation.py:389:    def _require_nonempty(value: Any, field: str) -> None:
src/optionsr/agents/broker/reconciliation.py:394:def init_state_db(db_path: Path = _CANONICAL_PATH) -> int:
src/optionsr/agents/broker/reconciliation_reader.py:4:this module: L1 intent, L3 risk, L6 monitor, Reporting, and the advancement-gate
src/optionsr/agents/broker/reconciliation_reader.py:11:``-shm`` file. Leave it ``False`` (the default) for L1/L3, which reopen each cycle
src/optionsr/agents/broker/reconciliation_reader.py:36:# Working (non-terminal) order statuses -- what "open orders" means to L1/L3.
src/optionsr/agents/broker/reconciliation_reader.py:41:class AccountState:
src/optionsr/agents/broker/reconciliation_reader.py:44:    L5-local return shape; L2's ``AccountSnapshot`` wraps it once that PR lands
src/optionsr/agents/broker/reconciliation_reader.py:45:    (Wave alpha forbids L5 importing from L2).
src/optionsr/agents/broker/reconciliation_reader.py:56:class ReconciliationReader:
src/optionsr/agents/broker/reconciliation_reader.py:59:    def __init__(self, db_path: Path = _CANONICAL_PATH, *, immutable: bool = False) -> None:
src/optionsr/agents/broker/reconciliation_reader.py:63:    def _uri(self) -> str:
src/optionsr/agents/broker/reconciliation_reader.py:70:    def _connect(self) -> Iterator[sqlite3.Connection]:
src/optionsr/agents/broker/reconciliation_reader.py:80:    def positions(self, account_id: str) -> dict[str, Decimal]:
src/optionsr/agents/broker/reconciliation_reader.py:98:    def snapshot(self, account_id: str) -> AccountState:
src/optionsr/agents/broker/reconciliation_reader.py:126:    def open_orders(self, account_id: str, strategy_id: str | None = None) -> list[dict[str, Any]]:
src/optionsr/agents/broker/reconciliation_reader.py:147:    def paper_evidence(self, strategy_id: str, since: datetime) -> dict[str, Any]:
src/optionsr/agents/broker/reconciliation_schema.py:40:# The two venues the ladder knows about (LOCK-029 amendment-1): Alpaca paper and
src/optionsr/agents/broker/reconciliation_schema.py:41:# the tastytrade cert sandbox. Kept in sync with the ``accounts.venue`` CHECK.
src/optionsr/agents/broker/reconciliation_schema.py:42:BALANCE_VENUES: tuple[str, ...] = ("alpaca_paper", "tastytrade_cert")
src/optionsr/agents/broker/reconciliation_schema.py:60:def decimal_to_text(value: Decimal) -> str:
src/optionsr/agents/broker/reconciliation_schema.py:72:def text_to_decimal(text: str) -> Decimal:
src/optionsr/agents/broker/reconciliation_schema.py:77:def iso_utc(moment: datetime) -> str:
src/optionsr/agents/broker/reconciliation_schema.py:91:# Value objects exchanged with the writer/reader. These are L5-local (the
src/optionsr/agents/broker/reconciliation_schema.py:92:# Wave-alpha charter forbids an upstream dependency on L1/L2); L2's richer
src/optionsr/agents/broker/reconciliation_schema.py:94:# once it lands, rather than L5 importing from L2.
src/optionsr/agents/broker/reconciliation_schema.py:97:class BalanceSnapshot:
src/optionsr/agents/broker/reconciliation_schema.py:123:    venue TEXT NOT NULL CHECK (venue IN ('alpaca_paper','tastytrade_cert')),
src/optionsr/agents/broker/reconciliation_schema.py:199:VenueLiteral = Literal["alpaca_paper", "tastytrade_cert"]
src/optionsr/agents/broker/risk.py:1:"""L3 Risk node -- sized ``OrderSpec`` -> approve-or-reject, never rewrite (D17).
src/optionsr/agents/broker/risk.py:3:L3 is the third node of the runtime trading ladder (LOCK-029 amd-1 §A3). It
src/optionsr/agents/broker/risk.py:4:takes the sized ``OrderSpec`` produced by L2, evaluates the operator-configured
src/optionsr/agents/broker/risk.py:5:pre-trade checks (MASTER_PLAN_v2 §2 L3 row: position limits, sleeve cap, Greeks
src/optionsr/agents/broker/risk.py:7:the read-only L5 ledger, and either returns a :class:`RiskDecision` wrapping the
src/optionsr/agents/broker/risk.py:18:  portfolio VaR have none in the L5 v1 schema -- no Greeks, marks, or
src/optionsr/agents/broker/risk.py:26:stdlib + pydantic + yaml, on-disk inputs only (the limits yaml + L5
src/optionsr/agents/broker/risk.py:31:Scope guards: L3 READS the operator-supplied kill/halt flag paths and never
src/optionsr/agents/broker/risk.py:34:gating stays at L4 (``LiveTradingNotEnabled``); advancement-gate constants live
src/optionsr/agents/broker/risk.py:71:# The full MASTER_PLAN_v2 §2 L3 check roster, in deterministic evaluation order.
src/optionsr/agents/broker/risk.py:81:# Declared checks with NO data source in the L5 v1 schema (no Greeks, marks, or
src/optionsr/agents/broker/risk.py:87:class RiskError(BrokerError):
src/optionsr/agents/broker/risk.py:88:    """Raised when L3 cannot evaluate an order -- fail closed (LOCK-029 amd-1 §A3).
src/optionsr/agents/broker/risk.py:92:    unreadable L5 ledger, and a check enabled without a data source. A check
src/optionsr/agents/broker/risk.py:93:    that cannot run does not pass -- an order L3 cannot positively approve
src/optionsr/agents/broker/risk.py:98:class RiskRejected(RiskError):  # noqa: N818 -- a verdict, not a malfunction (cf. LiveTradingNotEnabled)
src/optionsr/agents/broker/risk.py:105:    def __init__(self, *, check: str, reason: str, observed: str, limit: str) -> None:
src/optionsr/agents/broker/risk.py:114:class LedgerReader(Protocol):
src/optionsr/agents/broker/risk.py:115:    """The read-only L5 seam L3 depends on (LOCK-029 amd-1 §A6).
src/optionsr/agents/broker/risk.py:118:    injectable. L3 never opens the ledger read-write.
src/optionsr/agents/broker/risk.py:121:    def positions(self, account_id: str) -> dict[str, Decimal]: ...
src/optionsr/agents/broker/risk.py:123:    def open_orders(
src/optionsr/agents/broker/risk.py:128:class RiskDecision(BaseModel):
src/optionsr/agents/broker/risk.py:147:class RiskNode:
src/optionsr/agents/broker/risk.py:150:    def __init__(
src/optionsr/agents/broker/risk.py:166:    def review(self, sized: OrderSpec, *, strategy_id: str) -> RiskDecision:
src/optionsr/agents/broker/risk.py:194:                        f"{name} is enabled but has no data source in the L5 v1 "
src/optionsr/agents/broker/risk.py:227:    def _check_flag_file(self, limits: dict[str, Any], key: str) -> None:
src/optionsr/agents/broker/risk.py:271:    def _check_position_limits(
src/optionsr/agents/broker/risk.py:304:    def _check_sleeve_cap(
src/optionsr/agents/broker/risk.py:338:    def _check_regulatory_limits(
src/optionsr/agents/broker/risk.py:372:    def _load_limits(self) -> dict[str, Any]:
src/optionsr/agents/broker/risk.py:412:    def _require_int(cfg: dict[str, Any], check: str, key: str) -> int:
src/optionsr/agents/broker/risk.py:424:    def _require_decimal(cfg: dict[str, Any], check: str, key: str) -> Decimal:
src/optionsr/agents/broker/risk.py:444:    def _parse_working_spec(row: dict[str, Any]) -> OrderSpec:
src/optionsr/agents/broker/risk.py:449:                "L5 working-order row is missing spec_json; cannot bound pending "
src/optionsr/agents/broker/risk.py:455:            raise RiskError(f"L5 working-order spec_json failed to parse: {exc}") from exc
src/optionsr/agents/broker/risk.py:457:    def _read_ledger(self, what: str, read: Callable[[], Any]) -> Any:
src/optionsr/agents/broker/risk.py:462:            raise RiskError(f"L5 ledger read failed ({what}): {exc}") from exc
src/optionsr/agents/broker/risk.py:465:    def _log(self, event: str, *, strategy_id: str, **fields: Any) -> None:
src/optionsr/agents/broker/risk_rules.py:1:"""Pure pre-trade risk-check math for the L3 Risk node (LOCK-029 amd-1 §A3, D17).
src/optionsr/agents/broker/risk_rules.py:21:symbol. No mark, Greek, or portfolio data exists in the L5 v1 schema; checks
src/optionsr/agents/broker/risk_rules.py:47:class Breach:
src/optionsr/agents/broker/risk_rules.py:55:def order_deltas(legs: Iterable[OrderLeg]) -> dict[str, Decimal]:
src/optionsr/agents/broker/risk_rules.py:59:    the L5 ledger's signed-quantity convention. Legs of one order net together
src/optionsr/agents/broker/risk_rules.py:71:def resulting_positions(
src/optionsr/agents/broker/risk_rules.py:84:def pending_exposure(
src/optionsr/agents/broker/risk_rules.py:108:def position_limit_breaches(
src/optionsr/agents/broker/risk_rules.py:140:def order_package_count(legs: Iterable[OrderLeg]) -> int:
src/optionsr/agents/broker/risk_rules.py:145:def order_notional_estimate(
src/optionsr/agents/broker/sizing.py:1:"""L2 Sizing node -- unsized ``OrderSpec`` -> sized ``OrderSpec`` (LOCK-029 §A3).
src/optionsr/agents/broker/sizing.py:3:L2 is the second node of the runtime trading ladder. It takes the unsized
src/optionsr/agents/broker/sizing.py:4:``OrderSpec`` produced by L1 (legs present, ``OrderLeg.quantity`` a placeholder),
src/optionsr/agents/broker/sizing.py:7:field is each ``OrderLeg.quantity``. Its output is the input to L3 Risk.
src/optionsr/agents/broker/sizing.py:81:class SizingResult(BaseModel):
src/optionsr/agents/broker/sizing.py:98:class SizingNode:
src/optionsr/agents/broker/sizing.py:101:    def __init__(
src/optionsr/agents/broker/sizing.py:117:    def size(
src/optionsr/agents/broker/sizing.py:167:    def _fixed_contracts(
src/optionsr/agents/broker/sizing.py:174:    def _fixed_notional(
src/optionsr/agents/broker/sizing.py:197:    def _kelly_capped(
src/optionsr/agents/broker/sizing.py:239:    def _load_edge_stats(self, strategy_id: str) -> tuple[float, float]:
src/optionsr/agents/broker/sizing.py:254:    def _kelly_cap(self) -> Decimal:
src/optionsr/agents/broker/sizing.py:272:    def _rebuild(unsized: OrderSpec, quantities: tuple[int, ...]) -> OrderSpec:
src/optionsr/agents/broker/sizing.py:287:    def _log_applied(
src/optionsr/agents/broker/sizing.py:306:def _require_decimal(params: dict[str, Any], key: str) -> Decimal:
src/optionsr/agents/broker/sizing.py:312:def _optional_decimal(params: dict[str, Any], key: str) -> Decimal | None:
src/optionsr/agents/broker/sizing.py:318:def _to_decimal(value: Any, key: str) -> Decimal:
src/optionsr/agents/broker/sizing.py:334:def _to_int(params: dict[str, Any], key: str, *, requirer: str) -> int:
src/optionsr/agents/broker/sizing_rules.py:1:"""Pure sizing-rule math for the L2 Sizing node (LOCK-029 amendment-1 §A3).
src/optionsr/agents/broker/sizing_rules.py:46:class SizingOutcome:
src/optionsr/agents/broker/sizing_rules.py:61:def _ratios_or_raise(ratios: Sequence[int]) -> tuple[int, ...]:
src/optionsr/agents/broker/sizing_rules.py:76:def size_fixed_contracts(ratios: Sequence[int], *, contracts: int) -> SizingOutcome:
src/optionsr/agents/broker/sizing_rules.py:89:def size_fixed_notional(
src/optionsr/agents/broker/sizing_rules.py:139:def kelly_fraction(mean: float, var: float) -> float:
src/optionsr/agents/broker/sizing_rules.py:151:def apply_kelly_cap(fraction: float, cap: float) -> float:
src/optionsr/agents/broker/symbology.py:41:    "occ21_to_alpaca",
src/optionsr/agents/broker/symbology.py:53:class OptionParts:
src/optionsr/agents/broker/symbology.py:62:def _norm_right(right: str) -> str:
src/optionsr/agents/broker/symbology.py:71:def _as_decimal(strike: Decimal | int | float | str) -> Decimal:
src/optionsr/agents/broker/symbology.py:76:def occ_strike(strike: Decimal | int | float | str) -> str:
src/optionsr/agents/broker/symbology.py:91:def dxlink_strike(strike: Decimal | int | float | str) -> str:
src/optionsr/agents/broker/symbology.py:104:def occ_symbol(
src/optionsr/agents/broker/symbology.py:120:def parse_occ(occ: str) -> OptionParts:
src/optionsr/agents/broker/symbology.py:137:def dxlink_symbol(
src/optionsr/agents/broker/symbology.py:148:def is_occ21(symbol: str) -> bool:
src/optionsr/agents/broker/symbology.py:161:def occ21_to_alpaca(occ: str) -> str:
src/optionsr/agents/broker/symbology.py:166:    field used in orders): ``"AAPL  250117C00150000"`` -> ``"AAPL250117C00150000"``.
src/optionsr/agents/broker/symbology.py:175:def is_third_friday(d: date) -> bool:
src/optionsr/agents/broker/symbology.py:180:def spx_root(expiration: date) -> str:
src/optionsr/agents/broker/symbology.py:190:def resolve_symbols(
src/optionsr/agents/broker/tastytrade_adapter.py:1:"""tastytrade broker adapter (LOCK-028).
src/optionsr/agents/broker/tastytrade_adapter.py:4:``tastytrade`` SDK. The SDK is NOT a resolved project dependency (it requires
src/optionsr/agents/broker/tastytrade_adapter.py:9:``env == "cert"`` and raise ``LiveTradingNotEnabled`` otherwise. There is NO flag,
src/optionsr/agents/broker/tastytrade_adapter.py:16:``tastytrade``.
src/optionsr/agents/broker/tastytrade_adapter.py:34:_ACTOR = "tastytrade_adapter"
src/optionsr/agents/broker/tastytrade_adapter.py:37:# Contract leg action -> tastytrade OrderAction StrEnum value.
src/optionsr/agents/broker/tastytrade_adapter.py:46:class _BrokerGateway(Protocol):
src/optionsr/agents/broker/tastytrade_adapter.py:49:    async def get_account_numbers(self) -> list[str]: ...
src/optionsr/agents/broker/tastytrade_adapter.py:50:    async def get_balances(self, account: str) -> dict[str, Any]: ...
src/optionsr/agents/broker/tastytrade_adapter.py:51:    async def get_positions(self, account: str) -> list[dict[str, Any]]: ...
src/optionsr/agents/broker/tastytrade_adapter.py:52:    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]: ...
src/optionsr/agents/broker/tastytrade_adapter.py:53:    async def submit_order(
src/optionsr/agents/broker/tastytrade_adapter.py:56:    async def cancel_order(self, account: str, order_id: str) -> None: ...
src/optionsr/agents/broker/tastytrade_adapter.py:57:    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]: ...
src/optionsr/agents/broker/tastytrade_adapter.py:58:    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]: ...
src/optionsr/agents/broker/tastytrade_adapter.py:61:def _new_cid(prefix: str) -> str:
src/optionsr/agents/broker/tastytrade_adapter.py:66:class TastytradeAdapter:
src/optionsr/agents/broker/tastytrade_adapter.py:69:    def __init__(
src/optionsr/agents/broker/tastytrade_adapter.py:78:        if env not in ("cert", "prod"):
src/optionsr/agents/broker/tastytrade_adapter.py:79:            raise ValueError(f"env must be 'cert' or 'prod', got {env!r}")
src/optionsr/agents/broker/tastytrade_adapter.py:80:        # Cross-validate the cert gate (self._env) against the SDK live/test
src/optionsr/agents/broker/tastytrade_adapter.py:81:        # switch (credentials.env) so the two can never disagree: an env=="cert"
src/optionsr/agents/broker/tastytrade_adapter.py:97:    def from_env(
src/optionsr/agents/broker/tastytrade_adapter.py:107:        ``env`` defaults to ``$TT_ENV`` and then to ``"cert"`` (the safe default).
src/optionsr/agents/broker/tastytrade_adapter.py:112:        resolved_env: BrokerEnv = env or _coerce_env(src.get("TT_ENV", "cert"))
src/optionsr/agents/broker/tastytrade_adapter.py:118:    def _gw(self) -> _BrokerGateway:
src/optionsr/agents/broker/tastytrade_adapter.py:128:    def _log(self, event: str, *, correlation_id: str, **fields: Any) -> None:
src/optionsr/agents/broker/tastytrade_adapter.py:139:    def _assert_cert(self, operation: str, *, correlation_id: str) -> None:
src/optionsr/agents/broker/tastytrade_adapter.py:141:        if self._env != "cert":
src/optionsr/agents/broker/tastytrade_adapter.py:146:                reason="env is not 'cert'; no live-order path exists (LOCK-028)",
src/optionsr/agents/broker/tastytrade_adapter.py:149:                f"{operation} blocked: env={self._env!r} is not 'cert'. There is no "
src/optionsr/agents/broker/tastytrade_adapter.py:154:    # -- read surface (allowed in cert and prod) ------------------------------
src/optionsr/agents/broker/tastytrade_adapter.py:156:    async def get_accounts(self) -> list[str]:
src/optionsr/agents/broker/tastytrade_adapter.py:162:    async def get_balances(self, account: str) -> dict[str, Any]:
src/optionsr/agents/broker/tastytrade_adapter.py:167:    async def get_positions(self, account: str) -> list[dict[str, Any]]:
src/optionsr/agents/broker/tastytrade_adapter.py:173:    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]:
src/optionsr/agents/broker/tastytrade_adapter.py:183:    # -- order surface (cert-only; LiveTradingNotEnabled otherwise) -----------
src/optionsr/agents/broker/tastytrade_adapter.py:185:    async def place_order(self, account: str, order: OrderSpec) -> OrderResult:
src/optionsr/agents/broker/tastytrade_adapter.py:188:        self._assert_cert("place_order", correlation_id=cid)
src/optionsr/agents/broker/tastytrade_adapter.py:212:    async def cancel_order(self, account: str, order_id: str) -> None:
src/optionsr/agents/broker/tastytrade_adapter.py:214:        self._assert_cert("cancel_order", correlation_id=cid)
src/optionsr/agents/broker/tastytrade_adapter.py:223:    # -- streaming surface (allowed in cert and prod) -------------------------
src/optionsr/agents/broker/tastytrade_adapter.py:227:    def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
src/optionsr/agents/broker/tastytrade_adapter.py:232:    async def _iter_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
src/optionsr/agents/broker/tastytrade_adapter.py:236:    def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
src/optionsr/agents/broker/tastytrade_adapter.py:241:    async def _iter_account(self, account: str) -> AsyncIterator[AccountEvent]:
src/optionsr/agents/broker/tastytrade_adapter.py:246:def _coerce_env(value: str) -> BrokerEnv:
src/optionsr/agents/broker/tastytrade_adapter.py:248:    if v in ("cert", "prod"):
src/optionsr/agents/broker/tastytrade_adapter.py:250:    raise ValueError(f"TT_ENV must be 'cert' or 'prod', got {value!r}")
src/optionsr/agents/broker/tastytrade_adapter.py:254:# Production gateway. Lazy-imports tastytrade; never imported by hermetic tests.
src/optionsr/agents/broker/tastytrade_adapter.py:257:class _SdkGateway:
src/optionsr/agents/broker/tastytrade_adapter.py:258:    """Translates the contract surface to the real tastytrade SDK calls."""
src/optionsr/agents/broker/tastytrade_adapter.py:260:    def __init__(self, credentials: TastytradeCredentials) -> None:
src/optionsr/agents/broker/tastytrade_adapter.py:262:            import tastytrade  # noqa: F401
src/optionsr/agents/broker/tastytrade_adapter.py:265:                "The 'tastytrade' SDK is not installed. It is pinned tastytrade>=12.4,<13 "
src/optionsr/agents/broker/tastytrade_adapter.py:268:                "Install it (e.g. `pip install 'tastytrade>=12.4,<13'`) before running "
src/optionsr/agents/broker/tastytrade_adapter.py:274:    def _ensure_session(self) -> Any:  # pragma: no cover - network path
src/optionsr/agents/broker/tastytrade_adapter.py:276:            from tastytrade import Session
src/optionsr/agents/broker/tastytrade_adapter.py:281:                is_test=(self._creds.env == "cert"),
src/optionsr/agents/broker/tastytrade_adapter.py:285:    async def get_account_numbers(self) -> list[str]:  # pragma: no cover - network path
src/optionsr/agents/broker/tastytrade_adapter.py:286:        from tastytrade import Account
src/optionsr/agents/broker/tastytrade_adapter.py:291:    async def _account(self, account: str) -> Any:  # pragma: no cover - network path
src/optionsr/agents/broker/tastytrade_adapter.py:292:        from tastytrade import Account
src/optionsr/agents/broker/tastytrade_adapter.py:296:    async def get_balances(self, account: str) -> dict[str, Any]:  # pragma: no cover
src/optionsr/agents/broker/tastytrade_adapter.py:301:    async def get_positions(self, account: str) -> list[dict[str, Any]]:  # pragma: no cover
src/optionsr/agents/broker/tastytrade_adapter.py:306:    async def get_option_chain(
src/optionsr/agents/broker/tastytrade_adapter.py:309:        from tastytrade.instruments import NestedOptionChain
src/optionsr/agents/broker/tastytrade_adapter.py:327:    async def submit_order(
src/optionsr/agents/broker/tastytrade_adapter.py:332:        from tastytrade.instruments import Option
src/optionsr/agents/broker/tastytrade_adapter.py:333:        from tastytrade.order import NewOrder, OrderAction, OrderTimeInForce, OrderType
src/optionsr/agents/broker/tastytrade_adapter.py:358:    async def cancel_order(self, account: str, order_id: str) -> None:  # pragma: no cover
src/optionsr/agents/broker/tastytrade_adapter.py:362:    async def stream_quotes(
src/optionsr/agents/broker/tastytrade_adapter.py:368:        from tastytrade import DXLinkStreamer
src/optionsr/agents/broker/tastytrade_adapter.py:369:        from tastytrade.dxfeed import Quote as DxQuote
src/optionsr/agents/broker/tastytrade_adapter.py:383:    async def stream_account(
src/optionsr/agents/broker/tastytrade_adapter.py:388:        from tastytrade import Account, AlertStreamer
src/optionsr/agents/broker/tastytrade_adapter.py:389:        from tastytrade.order import PlacedOrder
src/optionsr/agents/broker/tastytrade_adapter.py:403:def _map_status(raw: Any) -> str:  # pragma: no cover - network path
src/optionsr/agents/monitor.py:6:On every paper-trade bar, ``on_paper_trade_bar`` reads the live regime
src/optionsr/agents/monitor.py:14:implemented in this PR; the ``on_paper_trade_bar`` hook carries only the
src/optionsr/agents/monitor.py:55:# TODO(regime_v0_2_0): when a second regime artifact ships, glob regime_v* and
src/optionsr/agents/monitor.py:62:class BarEvent(Protocol):
src/optionsr/agents/monitor.py:63:    """Per-bar event from the paper-trade runtime.
src/optionsr/agents/monitor.py:72:    def timestamp(self) -> datetime: ...
src/optionsr/agents/monitor.py:76:class _MinimalBar:
src/optionsr/agents/monitor.py:87:class MonitorAgent:
src/optionsr/agents/monitor.py:90:    Per-bar entry point: ``on_paper_trade_bar(bar)``.  On every bar, the
src/optionsr/agents/monitor.py:96:    registry slot is read (default ``"current_paper"``).  This makes it
src/optionsr/agents/monitor.py:100:    Subclasses may override ``on_paper_trade_bar`` to inject additional
src/optionsr/agents/monitor.py:104:    def __init__(self, *, slot: str = "current_paper") -> None:
src/optionsr/agents/monitor.py:112:    def _get_live_regime_last_fold_agreement(
src/optionsr/agents/monitor.py:146:    def on_paper_trade_bar(self, bar: BarEvent) -> None:
src/optionsr/agents/monitor.py:147:        """Per-bar hook called by the paper-trade runtime.  Emits the
src/optionsr/agents/monitor.py:165:           to ``regime_v0_1_0`` with a ``TODO(regime_v0_2_0)`` comment above.
config/runtime/strategy_allowlist.yaml:1:# Live strategy allowlist for the L1 Intent node (LOCK-029 amendment-1 §A5).
config/runtime/strategy_allowlist.yaml:4:# The L1 Intent node (src/optionsr/agents/broker/intent.py) READS this file once
config/runtime/strategy_allowlist.yaml:8:# routing (L4): paper -> Alpaca paper venue, live -> tastytrade (human-gated
config/runtime/strategy_allowlist.yaml:9:# behind LOCK-029). L1 records the tier per emitted intent but never carries it
config/runtime/strategy_allowlist.yaml:12:paper: []
config/runtime/risk_limits.yaml:1:# L3 Risk node — operator-supplied pre-trade limits (LOCK-029 amendment-1 §A3; D17).
config/runtime/risk_limits.yaml:3:# NULL SCAFFOLD — FAIL CLOSED. Every value below ships null. The L3 RiskNode
config/runtime/risk_limits.yaml:14:# File PRESENT -> L3 rejects every order (RiskRejected); a path that cannot be
config/runtime/risk_limits.yaml:20:# greeks_budget / portfolio_var ship DISABLED: the L5 v1 ledger schema carries
config/runtime/risk_limits.yaml:39:    enabled: false # NO L5 v1 data source; enabling fails closed (RiskError)
config/runtime/risk_limits.yaml:41:    enabled: false # NO L5 v1 data source; enabling fails closed (RiskError)
scripts/broker/verify_quotes.py:5:stats. This is also the Phase-3 paper-fill quote-source smoke test. It NEVER
scripts/broker/verify_quotes.py:7:reads). Requires the tastytrade SDK installed and prod credentials in the
scripts/broker/verify_quotes.py:28:async def _run(seconds: int) -> int:
scripts/broker/verify_quotes.py:72:def main(argv: list[str] | None = None) -> int:
scripts/broker/verify_sandbox.py:4:Exercises the full order lifecycle against the tastytrade CERT sandbox
scripts/broker/verify_sandbox.py:5:(api.cert.tastyworks.com): accounts, balances, fetch a chain, place a 1-lot
scripts/broker/verify_sandbox.py:12:plumbing only; it is NEVER a paper-protocol record (LOCK-028). Requires the
scripts/broker/verify_sandbox.py:13:tastytrade SDK installed and CERT credentials in the environment / git-ignored .env.
scripts/broker/verify_sandbox.py:36:def _checklist_line(ok: bool, label: str, detail: str = "") -> bool:
scripts/broker/verify_sandbox.py:41:def _next_friday(start: date) -> date:
scripts/broker/verify_sandbox.py:46:async def _run(symbol: str, seconds: int) -> int:
scripts/broker/verify_sandbox.py:47:    adapter = TastytradeAdapter.from_env("cert")
scripts/broker/verify_sandbox.py:51:        env="cert",
scripts/broker/verify_sandbox.py:126:        env="cert",
scripts/broker/verify_sandbox.py:135:def main(argv: list[str] | None = None) -> int:
scripts/broker/verify_sandbox.py:138:        "--symbol", default="SPY", help="Underlying (SPX, or SPY if cert lacks SPX)."

## State hygiene: cemetery/retest/backlog paths
src/optionsr/agents/research/cemetery.py:23:# All 14 v1 cemetery columns (cemetery_entry.v1.json). The 4 optional outcome
src/optionsr/agents/research/cemetery.py:34:def dead_signal_ids(
src/optionsr/agents/research/cemetery.py:35:    cemetery_path: Path,
src/optionsr/agents/research/cemetery.py:40:    retest_queue_path: Path | None = None,
src/optionsr/agents/research/cemetery.py:53:    1. an operator-merged entry for it exists in ``data/cemetery_lifts.yaml``
src/optionsr/agents/research/cemetery.py:55:    2. the entry's ``retest_condition`` evaluates covered against the CURRENT
src/optionsr/agents/research/cemetery.py:58:    3. the signal has a retest-queue entry (``retest_queue_path``) — a lifted
src/optionsr/agents/research/cemetery.py:59:       edge re-arms THROUGH the queue, never straight to runnable; and
src/optionsr/agents/research/cemetery.py:67:    if not cemetery_path.is_file():
src/optionsr/agents/research/cemetery.py:71:    df = pd.read_parquet(cemetery_path)
src/optionsr/agents/research/cemetery.py:104:            retest_queue_path=retest_queue_path,
src/optionsr/agents/research/cemetery.py:110:def _lifted_ids(
src/optionsr/agents/research/cemetery.py:115:    retest_queue_path: Path | None,
src/optionsr/agents/research/cemetery.py:123:    from optionsr.agents.research.retest_queue import load_retest_entries
src/optionsr/agents/research/cemetery.py:131:    queued_ids = (
src/optionsr/agents/research/cemetery.py:132:        {e.get("edge_id") for e in load_retest_entries(retest_queue_path)}
src/optionsr/agents/research/cemetery.py:133:        if retest_queue_path is not None
src/optionsr/agents/research/cemetery.py:146:        if sig not in queued_ids:
src/optionsr/agents/research/cemetery.py:147:            continue  # never straight to runnable: the lift requires a queue entry
src/optionsr/agents/research/cemetery.py:152:        cond = entry.get("retest_condition")
src/optionsr/agents/research/cemetery.py:178:def write_failed_cells(
src/optionsr/agents/research/cemetery.py:179:    cemetery_path: Path,
src/optionsr/agents/research/cemetery.py:185:    """Append one cemetery row per FAIL cell, preserving the existing schema.
src/optionsr/agents/research/cemetery.py:208:            "s3_certificate_path": f"s3://optionsr-cemetery/{cell.signal_id}/death_certificate.json",
src/optionsr/agents/research/cemetery.py:214:    if cemetery_path.is_file():
src/optionsr/agents/research/cemetery.py:215:        existing = pd.read_parquet(cemetery_path)
src/optionsr/agents/research/cemetery.py:226:    cemetery_path.parent.mkdir(parents=True, exist_ok=True)
src/optionsr/agents/research/cemetery.py:227:    out.to_parquet(cemetery_path, index=False)
src/optionsr/agents/research/cemetery.py:231:def _reason(cell: CampaignCell) -> str:
src/optionsr/agents/research/cemetery.py:236:def _parse_date(raw: object) -> date | None:
src/optionsr/agents/research/cemetery.py:248:def _add_trading_days(start: date, n: int) -> date:
src/optionsr/agents/research/retest_queue.py:1:"""The retest queue — FAIL-PROVISIONAL (data coverage) parking (PR-DATA-TRUST-048).
src/optionsr/agents/research/retest_queue.py:6:is an artifact pending retest, not a falsification. The queue is append-only
src/optionsr/agents/research/retest_queue.py:7:markdown (``optionsr_logs/research/retest_queue.md``) with one fenced YAML block
src/optionsr/agents/research/retest_queue.py:10:Provisional is NOT free-to-re-propose: :func:`pending_retest_edge_ids` returns
src/optionsr/agents/research/retest_queue.py:11:every entry whose retest condition is NOT yet met against the CURRENT coverage
src/optionsr/agents/research/retest_queue.py:13:same mechanism as the cemetery skip). When a harvest PR closes the recorded
src/optionsr/agents/research/retest_queue.py:32:    "append_retest_entry",
src/optionsr/agents/research/retest_queue.py:33:    "load_retest_entries",
src/optionsr/agents/research/retest_queue.py:34:    "pending_retest_edge_ids",
src/optionsr/agents/research/retest_queue.py:37:_HEADER = """# Retest queue — FAIL-PROVISIONAL (data coverage)
src/optionsr/agents/research/retest_queue.py:41:cemeteried; NOT re-proposable until each entry's retest condition is met
src/optionsr/agents/research/retest_queue.py:43:re-arms queued edges automatically on the next cycle). The gate verdicts
src/optionsr/agents/research/retest_queue.py:44:recorded here STAND as measured — this queue changes their DISPOSITION only.
src/optionsr/agents/research/retest_queue.py:51:def append_retest_entry(
src/optionsr/agents/research/retest_queue.py:52:    queue_path: Path,
src/optionsr/agents/research/retest_queue.py:63:    queued_by: str,
src/optionsr/agents/research/retest_queue.py:66:    """Append one FAIL-PROVISIONAL entry (creates the queue with its header)."""
src/optionsr/agents/research/retest_queue.py:69:    queue_path.parent.mkdir(parents=True, exist_ok=True)
src/optionsr/agents/research/retest_queue.py:70:    if not queue_path.exists():
src/optionsr/agents/research/retest_queue.py:71:        queue_path.write_text(_HEADER, encoding="utf-8")
src/optionsr/agents/research/retest_queue.py:78:        "queued_at": now.date().isoformat(),
src/optionsr/agents/research/retest_queue.py:79:        "queued_by": queued_by,
src/optionsr/agents/research/retest_queue.py:81:        "retest_condition": {
src/optionsr/agents/research/retest_queue.py:90:        f"\n## {edge_id} — {correlation_id} — queued {now.date().isoformat()}\n\n"
src/optionsr/agents/research/retest_queue.py:93:    with queue_path.open("a", encoding="utf-8") as fh:
src/optionsr/agents/research/retest_queue.py:95:    return queue_path
src/optionsr/agents/research/retest_queue.py:98:def load_retest_entries(queue_path: Path) -> list[dict[str, object]]:
src/optionsr/agents/research/retest_queue.py:102:    fail-safe skip (:func:`pending_retest_edge_ids`) survives a corrupted
src/optionsr/agents/research/retest_queue.py:104:    if not Path(queue_path).is_file():
src/optionsr/agents/research/retest_queue.py:108:    text = Path(queue_path).read_text(encoding="utf-8")
src/optionsr/agents/research/retest_queue.py:124:def _preceding_heading_id(text: str, block_start: int) -> str | None:
src/optionsr/agents/research/retest_queue.py:133:def pending_retest_edge_ids(
src/optionsr/agents/research/retest_queue.py:134:    queue_path: Path,
src/optionsr/agents/research/retest_queue.py:139:    """Edge ids whose retest condition is NOT yet met (the loop SKIPS these).
src/optionsr/agents/research/retest_queue.py:142:    entry's recorded ``retest_condition`` (datasets x universe x window) against
src/optionsr/agents/research/retest_queue.py:149:    for entry in load_retest_entries(queue_path):
src/optionsr/agents/research/retest_queue.py:151:        cond = entry.get("retest_condition")
src/optionsr/agents/research/edge_backlog.py:1:"""The options EDGE-DESIGN backlog (PR-Autonomous-Team-Wiring).
src/optionsr/agents/research/edge_backlog.py:62:# continuous system_score. The system PRs add their own backlog entries; this
src/optionsr/agents/research/edge_backlog.py:92:# orats_lake.CHAIN_UNIVERSE by tests/agents/research/test_edge_backlog.py —
src/optionsr/agents/research/edge_backlog.py:110:class EdgeSpec:
src/optionsr/agents/research/edge_backlog.py:182:    def __post_init__(self) -> None:
src/optionsr/agents/research/edge_backlog.py:215:    def trigger_display(self) -> str:
src/optionsr/agents/research/edge_backlog.py:227:    def blocked(self) -> bool:
src/optionsr/agents/research/edge_backlog.py:231:    def blocked_reason(self) -> str:
src/optionsr/agents/research/edge_backlog.py:249:# The 12 framework edges (seed backlog). Mechanisms are one-sentence stand-ins;
src/optionsr/agents/research/edge_backlog.py:287:        # committed EDGE_BACKLOG.md header order by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:340:        # by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:394:        # header order by test_edge_backlog.py.
src/optionsr/agents/research/edge_backlog.py:652:def seed_edge_ids() -> list[str]:
src/optionsr/agents/research/edge_backlog.py:653:    """The canonical seed-backlog edge ids, in proposal order."""
src/optionsr/agents/research/edge_backlog.py:657:def spec_for(edge_id: str) -> EdgeSpec | None:
src/optionsr/agents/research/edge_backlog.py:662:def effective_readiness(spec: EdgeSpec) -> str:
src/optionsr/agents/research/edge_backlog.py:690:def load_edge_ids(path: Path | str, *, fallback: Sequence[str] | None = None) -> list[str]:
src/optionsr/agents/research/edge_backlog.py:694:    machine list the loop passes as ``backlog``. Falls back to the in-code
src/optionsr/agents/research/edge_backlog.py:697:    backlog.
scripts/research/run_loop_cycle.py:65:_CEMETERY_PATH = _REPO_ROOT / "data" / "cemetery.parquet"
scripts/research/run_loop_cycle.py:69:# the retest queue is the loop's append-only FAIL-PROVISIONAL parking.
scripts/research/run_loop_cycle.py:70:_CEMETERY_LIFTS_PATH = _REPO_ROOT / "data" / "cemetery_lifts.yaml"
scripts/research/run_loop_cycle.py:72:_RETEST_QUEUE_PATH = _RESEARCH_DIR / "retest_queue.md"
scripts/research/run_loop_cycle.py:98:def _date_env(name: str, default: dt.date) -> dt.date:
scripts/research/run_loop_cycle.py:117:def _is_armed() -> bool:
scripts/research/run_loop_cycle.py:124:def _load_script_module(path: Path, name: str) -> Any:
scripts/research/run_loop_cycle.py:134:def _artifact_sha256(artifact_uri: str) -> dict[str, str]:
scripts/research/run_loop_cycle.py:150:def _make_promote_fn() -> Callable[..., None]:
scripts/research/run_loop_cycle.py:160:    def _promote(
scripts/research/run_loop_cycle.py:185:def _make_trial_increment_fn(cid_holder: list[str] | None = None) -> Callable[[], int]:
scripts/research/run_loop_cycle.py:200:    def _increment() -> int:
scripts/research/run_loop_cycle.py:220:def _make_generated_family_seams() -> tuple[Callable[[int], int], Callable[..., int]]:
scripts/research/run_loop_cycle.py:245:    def _count(local_grid_size: int) -> int:
scripts/research/run_loop_cycle.py:253:    def _increment(*, grid_size: int, edge_id: str = "", correlation_id: str = "") -> int:
scripts/research/run_loop_cycle.py:276:def _generative_armed() -> bool:
scripts/research/run_loop_cycle.py:286:def _read_global_trial_count() -> int:
scripts/research/run_loop_cycle.py:297:def _make_inventory_fn() -> Callable[[], Any]:
scripts/research/run_loop_cycle.py:306:    def _column_stats(series: Any) -> Any:
scripts/research/run_loop_cycle.py:319:    def _lake_stats() -> dict[str, dict[str, Any]]:
scripts/research/run_loop_cycle.py:344:    def _system_stats() -> dict[str, dict[str, Any]]:
scripts/research/run_loop_cycle.py:370:    def _inventory() -> Any:
scripts/research/run_loop_cycle.py:387:def _push_evidence_ref(*, correlation_id: str = "prereg-push") -> None:
scripts/research/run_loop_cycle.py:410:def _make_prereg_commit_fn() -> Callable[[Path, str], None]:
scripts/research/run_loop_cycle.py:413:    def _commit(path: Path, message: str) -> None:
scripts/research/run_loop_cycle.py:436:def build_loop_config(*, enabled: bool) -> LoopConfig:
scripts/research/run_loop_cycle.py:459:    from optionsr.agents.research.edge_backlog import load_edge_ids
scripts/research/run_loop_cycle.py:468:    def _cid_factory() -> str:
scripts/research/run_loop_cycle.py:492:            backlog_path=_BACKLOG_PATH,
scripts/research/run_loop_cycle.py:500:            backlog_append_path=_BACKLOG_PATH,
scripts/research/run_loop_cycle.py:516:        backlog=load_edge_ids(_BACKLOG_PATH),
scripts/research/run_loop_cycle.py:518:        cemetery_path=_CEMETERY_PATH,
scripts/research/run_loop_cycle.py:519:        cemetery_lifts_path=_CEMETERY_LIFTS_PATH,
scripts/research/run_loop_cycle.py:521:        retest_queue_path=_RETEST_QUEUE_PATH,
scripts/research/run_loop_cycle.py:541:def _mirror_after_cycle(correlation_id: str) -> None:
scripts/research/run_loop_cycle.py:542:    """Best-effort S3 mirror of research artifacts after a cycle completes.
scripts/research/run_loop_cycle.py:575:def main() -> int:
scripts/research/run_loop_cycle.py:607:    def _capturing_factory() -> str:
scripts/research/run_loop_cycle.py:639:    # Mirror evidence artifacts to S3 (best-effort; failure never changes return value).
docs/architecture/autonomous_loop.md:14:   `EDGE_RESEARCH_CHARTER` backlog. **A proposal with no mechanism statement is dropped**
docs/architecture/autonomous_loop.md:16:3. **Cemetery check** — skip dead cells (`data/cemetery.parquet`).
docs/architecture/autonomous_loop.md:26:8. **Dispositions:** FAIL → cemetery-write the failures; UNDERPOWERED → no FAIL, no
docs/architecture/autonomous_loop.md:27:   cemetery; ADVANCE → the Board.
docs/architecture/autonomous_loop.md:82:### The retest queue — part of the ORATS-resume checklist (PR-DATA-TRUST-048)
docs/architecture/autonomous_loop.md:85:`optionsr_logs/research/retest_queue.md` (`FAIL-PROVISIONAL (data coverage)`, ledger
docs/architecture/autonomous_loop.md:86:event `research.fail_provisional_data`) instead of the cemetery — the deterministic
docs/architecture/autonomous_loop.md:89:cemetery-skip mechanism) until their recorded gaps close. UNKNOWN coverage buries
docs/architecture/autonomous_loop.md:93:**On ORATS resumption, the retest queue re-arms itself — the checklist is:**
docs/architecture/autonomous_loop.md:99:3. **Conditions met → queued edges re-arm automatically next cycle** — no further
docs/architecture/autonomous_loop.md:100:   operator action: `pending_retest_edge_ids` drops every entry whose recorded
docs/architecture/autonomous_loop.md:102:   completed data. Sanctioned cemetery lifts (`data/cemetery_lifts.yaml`,
docs/architecture/autonomous_loop.md:104:   THROUGH the queue, never straight to runnable.
docs/architecture/autonomous_loop.md:128:`agents/research/edge_backlog.py`). `EdgeCampaignRunner` builds the exact trigger event series
docs/architecture/autonomous_loop.md:152:`research.auto_promotion_record_written`, `research.cemetery_write`, `research.promotion`),
docs/architecture/autonomous_loop.md:197:| `RESEARCH_MIRROR_DISABLED` | unset | Set `1`/`true`/`yes` (case-insensitive) to skip S3 mirror. See `docs/architecture/persistence.md`. |
docs/architecture/autonomous_loop.md:219:- **`RESEARCH_MIRROR_DISABLED`** — disables the post-cycle S3 mirror in
docs/architecture/autonomous_loop.md:221:  See `docs/architecture/persistence.md` for full details, S3 layout, and the
```

## Stage 4 folder evidence

```text
# Stage 4 exact grep evidence

## Quant registry / hermes physical absence probes
quants/_registry.yaml:2:quants:
quants/_registry.yaml:3:  - id: hermes
quants/_registry.yaml:4:    authority_class: llm_advisory
quants/_template/README.md.template:7:See `charter.yaml`. Authority class governs what this quant may write to.
quants/_template/README.md.template:16:~/Documents/Projects/optionsrr-quants/<ID>/
quants/_template/README.md.template:25:`write_scope` declared in `charter.yaml`. Default scope:
quants/_template/README.md.template:27:- `quants/<ID>/**`
quants/_template/README.md.template:31:Anything else needs an operator PR + LOCK amending your charter.
quants/_template/README.md.template:53:- `strategies/` — only for `hybrid` and `deterministic` quants; LLM-advisory
quants/_template/README.md.template:54:  quants do not commit strategy code.
quants/_template/charter.yaml.template:1:# quants/<ID>/charter.yaml — per-quant charter (LOCK-040 §D2 schema)
quants/_template/charter.yaml.template:9:# charter unless you also bump LOCK_REF to a new LOCK record. The lint
quants/_template/charter.yaml.template:10:# enforces immutability of {quant_id, authority_class, created_at, lock_ref}.
quants/_template/charter.yaml.template:14:authority_class: llm_advisory  # one of: llm_advisory | hybrid | deterministic
quants/_template/charter.yaml.template:17:charter_version: "1.1"
quants/_template/charter.yaml.template:20:  - "quants/<ID>/**"
# find quants files
quants/.DS_Store
quants/_registry.yaml
quants/_template/README.md.template
quants/_template/charter.yaml.template
quants/_template/memos/.gitkeep
quants/_template/soft_signals/.gitkeep
quants/_template/strategies/.gitkeep

## MP v2 current doctrine lines for done/bucket/retirements
docs/master_plan/MASTER_PLAN_v2.md:6:> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.
docs/master_plan/MASTER_PLAN_v2.md:144:paper trading, drift monitoring, regime tagging — runs on its own.
docs/master_plan/MASTER_PLAN_v2.md:164:  operator's squash-merge that authorizes paper trading. Constitutional inputs
docs/master_plan/MASTER_PLAN_v2.md:165:  to the army are the Charter system (5 files — SHARED + H0/H1/H2/H3) and
docs/master_plan/MASTER_PLAN_v2.md:243:   (`s3://optionsrr-703-research-569016464204` per LOCK-045 am-003; single
docs/master_plan/MASTER_PLAN_v2.md:345:   immutability, + 4 amendments). The four holding-period books (H0 0DTE,
docs/master_plan/MASTER_PLAN_v2.md:346:   H1 2–4 day, H2 weekly, H3 position) are `book:` field values carried on
docs/master_plan/MASTER_PLAN_v2.md:397:- A **book assignment** (round-robin across H1, H2, H3 — H0 remains data-blocked under LOCK-034 D1)
docs/master_plan/MASTER_PLAN_v2.md:420:0DTE charter — the codebase is not broken in the interim.
docs/master_plan/MASTER_PLAN_v2.md:429:1. **Scope mismatch.** The charter is 0DTE-specific (capacity bound "≥10 SPX
docs/master_plan/MASTER_PLAN_v2.md:431:   research books are H1/H2/H3 (LOCK-034 D1), because H0 is data-blocked.
docs/master_plan/MASTER_PLAN_v2.md:432:   A quant assigned to H1/H2/H3 is therefore reading H0 guidance while proposing
docs/master_plan/MASTER_PLAN_v2.md:433:   non-H0 edges.
docs/master_plan/MASTER_PLAN_v2.md:434:2. **Missing per-book charters.** No charter exists for H1 (2–4 day),
docs/master_plan/MASTER_PLAN_v2.md:435:   H2 (weekly), or H3 (position 2–8 weeks). These books each have different
docs/master_plan/MASTER_PLAN_v2.md:454:| `docs/charters/EDGE_CHARTER_H0_0DTE.md` | Renamed from existing zero_dte file; remains data-blocked until H0 substrate exists | EXISTS (needs rename + scope-trim) |
docs/master_plan/MASTER_PLAN_v2.md:455:| `docs/charters/EDGE_CHARTER_H1_2_4day.md` | H1-specific mechanism backlog, counterparties, capacity bound, structures | UNBUILT |
docs/master_plan/MASTER_PLAN_v2.md:456:| `docs/charters/EDGE_CHARTER_H2_weekly.md` | H2-specific | UNBUILT |
docs/master_plan/MASTER_PLAN_v2.md:457:| `docs/charters/EDGE_CHARTER_H3_position.md` | H3-specific | UNBUILT |
docs/master_plan/MASTER_PLAN_v2.md:463:This rework is the **LOCK-040** workstream. Authoring the H1/H2/H3 charters
docs/master_plan/MASTER_PLAN_v2.md:548:Even a unanimous Board approve does not authorize paper trading; the operator
docs/master_plan/MASTER_PLAN_v2.md:621:This is paper trading. The strategy now runs daily without operator
docs/master_plan/MASTER_PLAN_v2.md:720:- **Build-time population** — the **Guild**. Acts during PR work. Does not
docs/master_plan/MASTER_PLAN_v2.md:737:### 4.1 — Build-time: the Guild
docs/master_plan/MASTER_PLAN_v2.md:750:| Guild | Scope | Examples of files |
docs/master_plan/MASTER_PLAN_v2.md:810:existing 0DTE charter; it is the placeholder, not the design.
docs/master_plan/MASTER_PLAN_v2.md:889:| Guild | Operator + Claude-in-IDE under allowlists | PR work only | Operator-ratified per PR | LOCK-038, guild_allowlists.yaml |
docs/master_plan/MASTER_PLAN_v2.md:905:| Guild | Operator + Claude-in-IDE workflow operational; allowlists enforced | — | — |
docs/master_plan/MASTER_PLAN_v2.md:1013:post-promotion check that fires when a paper-traded strategy's live hit-rate
docs/master_plan/MASTER_PLAN_v2.md:1279:  against the existing Massive bars lake. Reaches paper trading on the same
docs/master_plan/MASTER_PLAN_v2.md:1327:reaching paper trading, since they govern how memos are authored.
docs/master_plan/MASTER_PLAN_v2.md:1405:written and ratified, no strategy may reach paper trading, regardless of
docs/master_plan/MASTER_PLAN_v2.md:1652:paper trading.
docs/master_plan/MASTER_PLAN_v2.md:1940:**There are no live strategies.** No strategy has cleared the §5 advancement gate, and none is wired into a (non-existent) L1–L6 ladder. The only strategy directory that ever held code, `strategy_005_vrp_ic_index`, was deprecated under LOCK-026 — it did not work, and the data underneath it was incomplete; it is treated as archaeology and not as a live or pending strategy.
docs/master_plan/MASTER_PLAN_v2.md:1982:| Guild-authored research retirement | queued as LOCK-042 |
docs/master_plan/MASTER_PLAN_v2.md:2135:| Guild allow/deny enforced on every PR | `.claude/hooks/guild-check.sh` | `.claude/hooks/` |
docs/master_plan/MASTER_PLAN_v2.md:2498:| D49 | M1.0 ORATS bulk operator data upload complete | ORATS bulk raw upload ratified complete: 4,903 raw zips, 181,467,844,379 bytes / 169.0 GiB, 2007-01-03 → 2026-06-24, `scripts/upload_orats_bulk.py` reference run ~5h / ~85 Mbps, L21/L22 banked. Active substrate bucket is `s3://optionsrr-703-research-569016464204/`, superseding stale `optionsrr-research-lake` wording. Citations: optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md:326; docs/lessons.md:31; docs/lessons.md:33; optionsr_logs/archaeology/doctrine_memos/OptionsRR_ProjectLedger_2026-06-30.md:141; docs/master_plan/MASTER_PLAN_v2.md:3-6; src/optionsr/lib/buckets.py:13 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2505:| D56 | Intrinio permanently retired; substrate locked to ORATS + Massive-stocks + Massive-indices in `optionsrr-703-research-569016464204` | Intrinio permanently retired per operator ruling 2026-07-08 (no revival path). LOCK-043 header status → RETIRED from current `DRAFT v2`; LOCK-043 Amendment 001 → VOIDED from ACTIVE; §6 ledger currently records LOCK-043 PAUSED. The six named Intrinio artifacts — `scripts/backfill_intrinio_security_master.py`, `scripts/backfill_intrinio_indices.py`, `scripts/backfill_intrinio_fundamentals.py`, `scripts/backfill_intrinio_stocks.py`, `scripts/backfill_intrinio_options.py`, `scripts/query_intrinio.py` — plus `compute_regime_state.py` are doctrine-only references that were **never implemented in git history**; nothing needs archive beyond existing doctrine history. The only real Intrinio artifact found in history is `data/static/intrinio_sector_allowlist.yml`, not the dead `config/` path. `src/optionsr/data/query_lake.py` (21,580 B) is reaffirmed sole substrate facade for ORATS Strikes + Massive stocks + Massive indices from `s3://optionsrr-703-research-569016464204/`; affirms D38/D44, no bypass. No live market-data feed and no live-order path exist; validation is historical backtest + tastytrade cert-sandbox / Alpaca paper until MP v3. Citations: optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8; optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:3; docs/master_plan/MASTER_PLAN_v2.md:1333; optionsr_logs/memos/fugu_audit_RESCOPE_ORATS.md:14; optionsr_logs/memos/OptionsRR_BuildCampaign_RESCOPE_v2.md:56; docs/master_plan/MASTER_PLAN_v2.md:1620; src/optionsr/lib/buckets.py:13; src/optionsr/data/query_lake.py:2; docs/master_plan/MASTER_PLAN_v2.md:2469; docs/master_plan/MASTER_PLAN_v2.md:2471 | RATIFIED |
docs/master_plan/MASTER_PLAN_v2.md:2610:| 2026-07-03 | **Δ18.2b applied — §2.3 clusters 7/3/8 truth-up.** Regime EOD feature surface recorded ACTIVE per LOCK-046 (PR #177 · `8eecc31`, manifest entry 152), advisory-only until L1–L6 complete; "hybrid LLM layers deferred" retained for Monitor only. src-layout paths corrected (`agents/…` → `src/optionsr/agents/…`) in clusters 7 and 3. Charter system recorded LOCK-tier (LOCK-040 + am-001 + LOCK-034 + LOCK-023 + 4 amendments); H0–H3 are `book:` field values on hypotheses, not `docs/charters/` files. | Δ Patch 2026-07-03 Δ18.2b (this commit); audit checkpoint §2.3 Drifts 1–3 + §2.4 Ahead-3. |
docs/master_plan/MASTER_PLAN_v2.md:2614:| 2026-07-05 | **LOCK-045 amendment-003 ratified (Bucket Successor Rename) — PR #188 merged.** Active substrate renamed to `s3://optionsrr-703-research-569016464204`; all code refs routed through `OPTIONSRR_RESEARCH_BUCKET` (`00960c4`, `94464a5`); successor notes added to legacy bucket references doc-wide (`e54c96b`); ceremony-guarded files reverted to pinned bytes (`cbec246`, `214b95d`); am-002 factual inconsistency registered (`09977a3`); L42 banked (`b6e3abf`). | PR #188 merge `534f63a` on `main`; manifest entry. |

## Architecture 2a/2b verdict lines
docs/architecture/optionsrr_arch_2a_research.dot:3:  label=<<B>Diagram 2a — Research &amp; Approve side (Quant Army)</B><BR/><FONT POINT-SIZE="12">lake → N parallel Fable 5 quants → memos → gate → Fable 5 board → A1 → operator squash-merge via Cursor</FONT><BR/><FONT POINT-SIZE="10" COLOR="#5f3dc4">v2 · 2026-07-03 · reflects audit checkpoint OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md</FONT>>;
docs/architecture/optionsrr_arch_2a_research.dot:14:    massive_bars  [label=<Massive bars<BR/>24,897 tickers · 2016-2026<BR/>OHLCV + transactions<BR/><FONT COLOR="#0b7a0b">BUILT · survivorship-clean</FONT>>, shape=cylinder, style=filled, fillcolor="#dbe4ff"];
docs/architecture/optionsrr_arch_2a_research.dot:25:    cemetery    [label=<cemetery.py<BR/>dead hypotheses<BR/><FONT COLOR="#0b7a0b">BUILT</FONT>>, shape=note, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2a_research.dot:26:    retest_q    [label=<retest_queue.py<BR/>excluded retests<BR/><FONT COLOR="#0b7a0b">BUILT</FONT>>, shape=note, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2a_research.dot:27:    backlog     [label=<edge_backlog.py<BR/>curated seeds<BR/><FONT COLOR="#0b7a0b">BUILT</FONT>>, shape=note, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2a_research.dot:35:    mining [label=<Mining engine<BR/>flow · dark pool<BR/>gamma · vol surface · scanners<BR/><FONT COLOR="#a03a02">UNBUILT</FONT>>, shape=box, style="filled,dashed", fillcolor="#ffd8a8"];
docs/architecture/optionsrr_arch_2a_research.dot:42:    lock040     [label=<LOCK-040<BR/>per_quant_charter<BR/>+ am-001 research_governance<BR/><FONT COLOR="#0b7a0b">BUILT · CONSTITUTIONAL</FONT>>, shape=note, style=filled, fillcolor="#fcc2d7"];
docs/architecture/optionsrr_arch_2a_research.dot:50:    label=<<FONT COLOR="#3b1d8f">③ QUANT ARMY (LOCK-041 quant_worktree_infra · research/ BUILT)</FONT>>;
docs/architecture/optionsrr_arch_2a_research.dot:53:    runner [label=<Quant Runner (loop.py)<BR/>det · spawns N Fable 5 quants/cycle<BR/>N=3 starting · concurrency-capped<BR/><FONT COLOR="#0b7a0b">BUILT · LOCK-030 D1-D3</FONT>>, shape=box, style="filled,bold", fillcolor="#d0bfff", penwidth=2];
docs/architecture/optionsrr_arch_2a_research.dot:58:      q1 [label=<Quant #1 (Fable 5)<BR/>book: H1/H2/H3<BR/>mode: M1/M2/M3/M4>, shape=box, style=filled, fillcolor="#e5dbff"];
docs/architecture/optionsrr_arch_2a_research.dot:59:      q2 [label=<Quant #2<BR/>(Fable 5)>, shape=box, style=filled, fillcolor="#e5dbff"];
docs/architecture/optionsrr_arch_2a_research.dot:60:      qn [label=<Quant #N<BR/>(Fable 5)<BR/>…>, shape=box, style=filled, fillcolor="#e5dbff"];
docs/architecture/optionsrr_arch_2a_research.dot:73:    memos     [label=<N memos<BR/>(pre-registered<BR/>test plans)<BR/><FONT COLOR="#0b7a0b">memo/ BUILT</FONT>>, shape=note, style=filled, fillcolor="#d0bfff"];
docs/architecture/optionsrr_arch_2a_research.dot:74:    campaign  [label=<Campaign Runner<BR/>det · runs each memo's<BR/>pre-reg plan<BR/><FONT COLOR="#0b7a0b">campaign_runner.py BUILT</FONT>>, shape=box, style=filled, fillcolor="#d0bfff"];
docs/architecture/optionsrr_arch_2a_research.dot:75:    gate      [label=<GATE<BR/>4-metric + Wilson<BR/>+ Disjoint-OOS Council<BR/>det forever · per memo<BR/><FONT COLOR="#0b7a0b">gate.py BUILT · LOCK-030 D3</FONT>>, shape=box, style="filled,bold", fillcolor="#b197fc", penwidth=2];
docs/architecture/optionsrr_arch_2a_research.dot:76:    board     [label=<3-Fable-5 Board<BR/>Auditor · Tester · Risk<BR/>unanimity · veto-only<BR/><FONT COLOR="#0b7a0b">board.py BUILT · LOCK-030 D2</FONT>>, shape=box, style=filled, fillcolor="#e5dbff"];
docs/architecture/optionsrr_arch_2a_research.dot:77:    a1        [label=<A1<BR/>pre-paper<BR/>report<BR/>per memo<BR/><FONT COLOR="#a37200">reports.py present<BR/>A1 template TBD</FONT>>, shape=note, style="filled,bold", fillcolor="#c3fae8", color="#0ca678", penwidth=2];
docs/architecture/optionsrr_arch_2a_research.dot:85:    op_read   [label=<Charles reads A1<BR/>from optionsr_logs/reports/>, shape=ellipse, style=filled, fillcolor="#ffe3e3"];
docs/architecture/optionsrr_arch_2a_research.dot:96:    op_ratify [label=<Squash-merge<BR/>→ paper auth<BR/>FINAL COMMIT<BR/><FONT COLOR="#0b7a0b">via Cursor (D55)</FONT>>, shape=ellipse, style="filled,bold", fillcolor="#ffc9c9", penwidth=2];
docs/architecture/optionsrr_arch_2a_research.dot:132:  // Quants use tools
docs/architecture/optionsrr_arch_2a_research.dot:138:  // Quants → memo.submit
docs/architecture/optionsrr_arch_2a_research.dot:154:  op_ratify -> exit_to_2b [color="#c92a2a", penwidth=2, label="paper auth\n(continues in 2b)"];
docs/architecture/optionsrr_arch_2b_live.dot:3:  label=<<B>Diagram 2b — Commit &amp; Run side</B><BR/><FONT POINT-SIZE="12">Institutional L1–L6 stack (broker BUILT · risk.py MISSING · L1/L2/L4/L6 UNBUILT)</FONT><BR/><FONT POINT-SIZE="12">Operator squash-merge (via Cursor) → promote → L1..L6 → brokers; A2/B1/B2 reports loop back to operator</FONT><BR/><FONT POINT-SIZE="10" COLOR="#5f3dc4">v2 · 2026-07-03 · reflects audit checkpoint OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md</FONT>>;
docs/architecture/optionsrr_arch_2b_live.dot:13:  promote [label=<scripts/promote.py<BR/>(1032 lines · BUILT)<BR/>fail-closed counter<BR/>LOCK-036 · X-Promoted-By trailer<BR/><FONT COLOR="#0b7a0b">det forever · LOCK-002 sole writer</FONT>>, shape=box, style="filled,bold", fillcolor="#ffe066", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:17:    label=<<FONT COLOR="#7a3a02">⑥ LIVE TRACK — Institutional L1..L6 (src/optionsr/agents/ · mixed state)</FONT>>;
docs/architecture/optionsrr_arch_2b_live.dot:20:    L1 [label=<L1 · Signal generation<BR/>per-strategy live scan<BR/><FONT COLOR="#a03a02">UNBUILT · orchestrator missing<BR/>signals/S_*/ substrate present</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:21:    L2 [label=<L2 · Portfolio construction<BR/>sizing · vol-target · sleeve caps<BR/><FONT COLOR="#a37200">PARTIAL · sizing.py + sizing_rules.py BUILT<BR/>sleeve caps + vol-target UNBUILT</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:22:    L3 [label=<L3 · Pre-trade risk<BR/>limits · NBBO · margin<BR/><FONT COLOR="#a03a02">UNBUILT · risk.py DOES NOT EXIST<BR/>PR-L3-Risk-001 pending (D17)</FONT>>, shape=box, style="filled,bold", fillcolor="#ffec99", color="#c92a2a", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:23:    L4 [label=<L4 · Execution<BR/>routing · fill mgmt<BR/><FONT COLOR="#0b7a0b">BUILT · alpaca_adapter (24KB)<BR/>tastytrade_adapter (17KB)<BR/>intent.py · symbology · exit_queue</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:24:    L5 [label=<L5 · Position-keeping<BR/>+ reconciliation<BR/><FONT COLOR="#0b7a0b">BUILT · reconciliation.py (16KB)<BR/>reader + schema + account_state</FONT>>, shape=box, style=filled, fillcolor="#ffec99"];
docs/architecture/optionsrr_arch_2b_live.dot:25:    L6 [label=<L6 · HARD-tier Monitor<BR/>halts · kill switch<BR/><FONT COLOR="#a37200">PARTIAL · monitor.py (188 lines)<BR/>SOFT-tier only · HARD-tier D19 pending</FONT>>, shape=box, style="filled,bold", fillcolor="#ffec99", color="#c92a2a", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:29:  alpaca [label=<Alpaca<BR/>paper<BR/><FONT COLOR="#0b7a0b">wired via alpaca_adapter.py</FONT>>, shape=cylinder, style=filled, fillcolor="#fff3bf"];
docs/architecture/optionsrr_arch_2b_live.dot:71:  from_2a -> promote [color="#c92a2a", penwidth=2, label="paper auth"];
docs/architecture/optionsrr_arch_2b_live.dot:72:  promote -> L1 [color="#7a3a02", penwidth=2];
docs/architecture/optionsrr_arch_2b_live.dot:73:  L1 -> L2;
docs/architecture/optionsrr_arch_2b_live.dot:74:  L2 -> L3;
docs/architecture/optionsrr_arch_2b_live.dot:75:  L3 -> L4;
docs/architecture/optionsrr_arch_2b_live.dot:76:  L4 -> L5;
docs/architecture/optionsrr_arch_2b_live.dot:77:  L5 -> L6 [style=dotted, label="state"];
docs/architecture/optionsrr_arch_2b_live.dot:78:  L6 -> L4 [color="#c92a2a", style=dashed, label="halt"];
docs/architecture/optionsrr_arch_2b_live.dot:81:  L4 -> alpaca [label="paper orders"];
docs/architecture/optionsrr_arch_2b_live.dot:82:  L4 -> tt [style=dashed, label="live orders\n(post-A2)"];
docs/architecture/optionsrr_arch_2b_live.dot:83:  alpaca -> L5 [style=dotted, label="fills"];
docs/architecture/optionsrr_arch_2b_live.dot:84:  tt -> L5 [style=dotted, label="fills"];
docs/architecture/optionsrr_arch_2b_live.dot:87:  L5 -> regime [color="#495057", style=dotted, label="state"];
docs/architecture/optionsrr_arch_2b_live.dot:90:  // Reports (from L5/L6 → operator)
docs/architecture/optionsrr_arch_2b_live.dot:91:  L5 -> r_a2 [color="#0ca678", style=dashed, label="paper evidence\nsufficient"];
docs/architecture/optionsrr_arch_2b_live.dot:92:  L5 -> r_b1 [color="#0ca678", style=dotted, label="positions, P&amp;L"];
docs/architecture/optionsrr_arch_2b_live.dot:93:  L5 -> r_b2 [color="#0ca678", style=dotted, label="weekly rollup"];
docs/architecture/optionsrr_arch_2b_live.dot:94:  L6 -> r_b1 [color="#495057", style=dotted, label="drift events"];
docs/architecture/optionsrr_arch_2b_live.dot:109:  L6 -> op_halt [color="#c92a2a", style=dashed, label="KILL"];
docs/architecture/optionsrr_arch_2b_live.dot:110:  op_halt -> L4 [color="#c92a2a", style=dashed, label="manual clear"];

## Config bucket references
src/optionsr/pipeline/backfill.py:61:      * ``S3UWReplayClient`` — reads
src/optionsr/pipeline/backfill.py:62:        ``s3://optionsr-uw/snapshots/...``.
src/optionsr/pipeline/backfill.py:69:    Synthetic and S3 implementations satisfy it without importing
src/optionsr/indicators/tsp/flow_panel.py:49:  buckets keyed by :func:`_dte_bucket`, and ``byStrike`` with a per-strike
src/optionsr/indicators/tsp/flow_panel.py:70:    - ``top_expiries`` (DataFrame: bucket, vol, calls, puts, pc, prem);
src/optionsr/indicators/tsp/flow_panel.py:138:def _dte_bucket(d: float) -> str:
src/optionsr/indicators/tsp/flow_panel.py:139:    """Map a DTE to its expiry bucket (ground truth ``dteBucket``, lines 191-198).
src/optionsr/indicators/tsp/flow_panel.py:351:        out["bucket"] = out["dte"].map(_dte_bucket)
src/optionsr/indicators/tsp/flow_panel.py:358:        """``byExpiry`` buckets (script lines 296-301, 322-334).
src/optionsr/indicators/tsp/flow_panel.py:360:        One row per DTE bucket with vol (size), call/put size split, premium, and
src/optionsr/indicators/tsp/flow_panel.py:361:        the per-bucket PUT/CALL ratio.
src/optionsr/indicators/tsp/flow_panel.py:366:        grp = work.groupby("bucket", sort=False)
src/optionsr/indicators/tsp/flow_panel.py:383:        ITM/OTM status string, and the dominant expiry bucket — the bucket with
src/optionsr/indicators/tsp/flow_panel.py:399:        # Dominant expiry bucket per strike: max premium, first-wins on ties.
src/optionsr/indicators/tsp/flow_panel.py:400:        dom_prem = work.groupby(["strike", "bucket"], sort=False)["premium"].sum().reset_index()
src/optionsr/indicators/tsp/flow_panel.py:402:        dom_map = dom_prem.loc[dom_idx].set_index("strike")["bucket"].to_dict()
src/optionsr/indicators/tsp/flow_panel.py:458:        empty_exp = pd.DataFrame(columns=["bucket", "vol", "calls", "puts", "prem", "pc"])
src/optionsr/indicators/tsp/_common.py:189:    ``R3 = H + 2(P - L)``  ``S3 = L - 2(H - P)``
src/optionsr/indicators/tsp/_common.py:206:        "S3": lo - 2.0 * (h - p),
src/optionsr/indicators/tsp/daily_pivots.py:22:  emit only the canonical, deterministic **levels** (P, R1-R3, S1-S3). The
src/optionsr/indicators/tsp/daily_pivots.py:33:    R3 = H + 2(P - L)    S3 = L - 2(H - P)
src/optionsr/indicators/tsp/daily_pivots.py:144:        s3 = _s("s3", piv["S3"])
src/optionsr/indicators/tos/true_momentum_score.py:12:  higher-timeframe (WEEK) momentum oscillator scored into discrete buckets.
src/optionsr/indicators/tos/hilo_elite.py:97:        72.36,  # OS3
src/optionsr/ingest/massive/paths.py:1:"""S3 + filesystem path helpers for the Massive v2 backfill (LOCK-014).
src/optionsr/ingest/massive/paths.py:5:    s3://optionsrr-data-569016464204/historical/massive/
src/optionsr/ingest/massive/paths.py:9:The ``^`` prefix is preserved literally for index tickers — S3 accepts
src/optionsr/ingest/massive/paths.py:21:from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
src/optionsr/ingest/massive/paths.py:24:CANONICAL_OUT = f"s3://{CANONICAL_BUCKET}/historical/massive/"
src/optionsr/ingest/massive/paths.py:50:        """Full S3 key under ``{prefix_base}/<relative_dir>/<filename>``."""
src/optionsr/ingest/massive/paths.py:89:    """Parse ``s3://bucket/prefix/`` or ``file:///abs/path/`` into parts."""
src/optionsr/ingest/massive/paths.py:90:    if out_uri.startswith("s3://"):
src/optionsr/ingest/massive/paths.py:91:        without_scheme = out_uri[len("s3://") :]
src/optionsr/ingest/massive/paths.py:92:        bucket, _, prefix = without_scheme.partition("/")
src/optionsr/ingest/massive/paths.py:93:        return True, bucket, prefix.rstrip("/"), None
src/optionsr/ingest/massive/pullers.py:1:"""Massive S3 flat-file pullers — daily OHLCV aggregates (LOCK-014 v2).
src/optionsr/ingest/massive/pullers.py:3:Pivot from REST API to S3 flat-file mode (PR-Q.2.1).  Charles's creds are
src/optionsr/ingest/massive/pullers.py:4:S3 Access Key + Secret for the Massive flat-files bucket, not a REST bearer
src/optionsr/ingest/massive/pullers.py:11:    s3://flatfiles/us_indices/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz
src/optionsr/ingest/massive/pullers.py:12:    s3://flatfiles/us_stocks_sip/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz
src/optionsr/ingest/massive/pullers.py:25:``resolve_vendor_ticker`` handles the mapping; S3 keys contain plain universe
src/optionsr/ingest/massive/pullers.py:31:  2. Env vars: ``MASSIVE_S3_ACCESS_KEY`` + ``MASSIVE_S3_SECRET_KEY``.
src/optionsr/ingest/massive/pullers.py:58:MASSIVE_S3_ENDPOINT = "https://files.massive.com"
src/optionsr/ingest/massive/pullers.py:59:MASSIVE_S3_BUCKET = "flatfiles"
src/optionsr/ingest/massive/pullers.py:61:# S3 prefix for each asset class (day aggregates v1, discovered 2026-05-21)
src/optionsr/ingest/massive/pullers.py:62:MASSIVE_S3_PREFIX_INDICES = "us_indices/day_aggs_v1"
src/optionsr/ingest/massive/pullers.py:63:MASSIVE_S3_PREFIX_EQUITIES = "us_stocks_sip/day_aggs_v1"
src/optionsr/ingest/massive/pullers.py:68:    "indices": MASSIVE_S3_PREFIX_INDICES,
src/optionsr/ingest/massive/pullers.py:69:    "equities": MASSIVE_S3_PREFIX_EQUITIES,
src/optionsr/ingest/massive/pullers.py:83:    2. Env vars: ``MASSIVE_S3_ACCESS_KEY`` + ``MASSIVE_S3_SECRET_KEY``
src/optionsr/ingest/massive/pullers.py:112:        logger.debug("AWS SM lookup failed for Massive S3 creds: %s", exc)
src/optionsr/ingest/massive/pullers.py:115:    env_ak = os.environ.get("MASSIVE_S3_ACCESS_KEY", "").strip()
src/optionsr/ingest/massive/pullers.py:116:    env_sk = os.environ.get("MASSIVE_S3_SECRET_KEY", "").strip()
src/optionsr/ingest/massive/pullers.py:130:        file_ak = kv.get("MASSIVE_S3_ACCESS_KEY", "").strip()
src/optionsr/ingest/massive/pullers.py:131:        file_sk = kv.get("MASSIVE_S3_SECRET_KEY", "").strip()
src/optionsr/ingest/massive/pullers.py:136:        "No Massive S3 credentials found. Tried:\n"
src/optionsr/ingest/massive/pullers.py:139:        "  2. Env vars MASSIVE_S3_ACCESS_KEY + MASSIVE_S3_SECRET_KEY\n"
src/optionsr/ingest/massive/pullers.py:140:        f"  3. {env_file} (keys: MASSIVE_S3_ACCESS_KEY, MASSIVE_S3_SECRET_KEY)"
src/optionsr/ingest/massive/pullers.py:145:# S3 client factory
src/optionsr/ingest/massive/pullers.py:150:    """Return a boto3 S3 client for path-style addressing against MASSIVE_S3_ENDPOINT.
src/optionsr/ingest/massive/pullers.py:153:    AWS bucket; virtual-hosted-style would route to ``flatfiles.files.massive.com``
src/optionsr/ingest/massive/pullers.py:161:        endpoint_url=MASSIVE_S3_ENDPOINT,
src/optionsr/ingest/massive/pullers.py:175:    """Return the S3 key for the flat-file CSV for ``asset_class`` on date ``d``.
src/optionsr/ingest/massive/pullers.py:285:    """Download and parse one day's flat-file from the Massive S3 bucket.
src/optionsr/ingest/massive/pullers.py:287:    Downloads ``s3://flatfiles/{prefix}/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz``,
src/optionsr/ingest/massive/pullers.py:292:        client: A boto3 S3 client configured via ``make_massive_s3_client``.
src/optionsr/ingest/massive/pullers.py:315:    logger.debug("pulling Massive flat file s3://%s/%s", MASSIVE_S3_BUCKET, key)
src/optionsr/ingest/massive/pullers.py:318:        resp = client.get_object(Bucket=MASSIVE_S3_BUCKET, Key=key)  # type: ignore[union-attr]
src/optionsr/ingest/massive/pullers.py:325:                f"s3://{MASSIVE_S3_BUCKET}/{key}"
src/optionsr/ingest/massive/pullers.py:378:    "MASSIVE_S3_ENDPOINT",
src/optionsr/ingest/massive/pullers.py:379:    "MASSIVE_S3_BUCKET",
src/optionsr/ingest/massive/pullers.py:380:    "MASSIVE_S3_PREFIX_INDICES",
src/optionsr/ingest/massive/pullers.py:381:    "MASSIVE_S3_PREFIX_EQUITIES",
src/optionsr/ingest/massive/__init__.py:7:Sole writer: ``scripts/backfill_massive.py``. Target bucket carve-out:
src/optionsr/ingest/massive/__init__.py:9:    s3://optionsrr-data-569016464204/historical/massive/indices/...
src/optionsr/ingest/massive/__init__.py:10:    s3://optionsrr-data-569016464204/historical/massive/equities/...
src/optionsr/ingest/massive/__init__.py:13:LOCK-012); ORATS bucket (``optionsrr-orats-...``) is unaffected.
src/optionsr/ingest/massive/schemas.py:7:  - the S3 prefix carve-out (``historical/massive/{asset_class}/...``)
src/optionsr/ingest/massive/schemas.py:8:  - the flat-file S3 prefix within the Massive ``flatfiles`` bucket
src/optionsr/ingest/massive/schemas.py:20:``s3_prefix`` reflecting the pivot from REST to S3 flat-file mode.
src/optionsr/ingest/massive/schemas.py:37:    s3_prefix: str  # flat-file prefix within the Massive ``flatfiles`` bucket
src/optionsr/ingest/__init__.py:3:Sole-writer modules under this package target the canonical S3 buckets
src/optionsr/ingest/__init__.py:5:signal, indicator, agent, or runtime code may write to those buckets;
src/optionsr/ingest/massive_bars/ingest.py:91:    """Write one lake object. On S3, set ``StorageClass`` at PutObject time.
src/optionsr/ingest/massive_bars/ingest.py:98:    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_bars/ingest.py:101:            raise RuntimeError("S3 lake_uri requires a dest_client")
src/optionsr/ingest/massive_bars/ingest.py:104:                dest_client, bucket=bucket, key=key, body=data, storage_class=storage_class
src/optionsr/ingest/massive_bars/ingest.py:107:            dest_client.put_object(Bucket=bucket, Key=key, Body=data)
src/optionsr/ingest/massive_bars/ingest.py:116:    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_bars/ingest.py:121:            dest_client.head_object(Bucket=bucket, Key=key)
src/optionsr/ingest/massive_bars/ingest.py:133:    Classifies "missing" strictly by the structured S3 ``Error.Code`` (never a
src/optionsr/ingest/massive_bars/ingest.py:134:    free-text substring) so a throttle / permission / wrong-bucket error
src/optionsr/ingest/massive_bars/ingest.py:137:    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_bars/ingest.py:142:            resp = dest_client.get_object(Bucket=bucket, Key=key)
src/optionsr/ingest/massive_bars/ingest.py:247:                source_client, cfg.source_bucket, cfg.day_aggs_prefix, year, month
src/optionsr/ingest/massive_bars/ingest.py:256:                    day = src.download_day_frame(source_client, cfg.source_bucket, key)
src/optionsr/ingest/massive_bars/ingest.py:433:    is_s3, bucket, prefix_base, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_bars/ingest.py:439:            raise RuntimeError("S3 lake_uri requires a dest_client")
src/optionsr/ingest/massive_bars/ingest.py:443:            for page in paginator.paginate(Bucket=bucket, Prefix=full_pref):
src/optionsr/ingest/massive_bars/ingest.py:509:    M1.0 ORATS pattern). Writes/verifies via read-back on S3.
src/optionsr/ingest/massive_bars/config.py:3:Single source of truth for the destination bucket/region, the lake prefixes, the
src/optionsr/ingest/massive_bars/config.py:5:The reader and the ingest job both read this so the bucket name lives in exactly
src/optionsr/ingest/massive_bars/config.py:18:from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
src/optionsr/ingest/massive_bars/config.py:29:    bucket: str
src/optionsr/ingest/massive_bars/config.py:35:    source_bucket: str
src/optionsr/ingest/massive_bars/config.py:44:        """Canonical destination lake root (``s3://<bucket>``)."""
src/optionsr/ingest/massive_bars/config.py:45:        return f"s3://{self.bucket}"
src/optionsr/ingest/massive_bars/config.py:66:        bucket=str(lake.get("bucket", OPTIONSRR_RESEARCH_BUCKET)),
src/optionsr/ingest/massive_bars/config.py:72:        source_bucket=str(source.get("bucket", "flatfiles")),
src/optionsr/ingest/massive_bars/paths.py:1:"""S3 + filesystem path helpers for the Massive bars-only lake.
src/optionsr/ingest/massive_bars/paths.py:5:    s3://optionsrr-research-lake/
src/optionsr/ingest/massive_bars/paths.py:31:#: Top-level prefixes under the lake bucket (LOCK-045 §4.1). These constants are
src/optionsr/ingest/massive_bars/paths.py:55:    SIP symbols use ``.`` (class shares, ``BRK.B``) which is valid in both S3
src/optionsr/ingest/massive_bars/paths.py:82:        """Full S3 key — ``massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet``.
src/optionsr/ingest/massive_bars/paths.py:85:        relative dir); a non-empty base is honoured for nested buckets /
src/optionsr/ingest/massive_bars/paths.py:109:    bucket / ``file://`` root lands the manifest at the same relative position
src/optionsr/ingest/massive_bars/paths.py:124:    """Parse ``s3://bucket/prefix`` or ``file:///abs/root`` into parts.
src/optionsr/ingest/massive_bars/paths.py:126:    Returns ``(is_s3, bucket, prefix_base, local_base)`` — only one of
src/optionsr/ingest/massive_bars/paths.py:127:    ``bucket`` / ``local_base`` is meaningful per the ``is_s3`` flag.
src/optionsr/ingest/massive_bars/paths.py:129:    if lake_uri.startswith("s3://"):
src/optionsr/ingest/massive_bars/paths.py:130:        without_scheme = lake_uri[len("s3://") :]
src/optionsr/ingest/massive_bars/paths.py:131:        bucket, _, prefix = without_scheme.partition("/")
src/optionsr/ingest/massive_bars/paths.py:132:        return True, bucket, prefix.rstrip("/"), None
src/optionsr/ingest/massive_bars/__init__.py:5:dedicated S3 bucket, plus a corporate-actions reference (splits + dividends)
src/optionsr/ingest/massive_bars/__init__.py:11:bucket): different bucket, different partition granularity, different universe
src/optionsr/ingest/massive_bars/source.py:1:"""Vendor-side I/O for the Massive bars lake: flat-files (S3) + corp actions (REST).
src/optionsr/ingest/massive_bars/source.py:6:* **Source flat-files** — Massive's own S3 (``files.massive.com``) with the
src/optionsr/ingest/massive_bars/source.py:7:  ``MASSIVE_S3_*`` keys (read-only vendor creds).
src/optionsr/ingest/massive_bars/source.py:11:The **destination** bars bucket lives in the OptionsRR AWS account and uses the
src/optionsr/ingest/massive_bars/source.py:55:    """boto3 client for the Massive vendor flat-file bucket (read-only)."""
src/optionsr/ingest/massive_bars/source.py:60:    ak = env.get("MASSIVE_S3_ACCESS_KEY")
src/optionsr/ingest/massive_bars/source.py:61:    sk = env.get("MASSIVE_S3_SECRET_KEY")
src/optionsr/ingest/massive_bars/source.py:63:        raise RuntimeError("MASSIVE_S3_ACCESS_KEY / MASSIVE_S3_SECRET_KEY missing from env")
src/optionsr/ingest/massive_bars/source.py:67:        endpoint_url=env.get("MASSIVE_S3_ENDPOINT", endpoint),
src/optionsr/ingest/massive_bars/source.py:77:    """boto3 client for the OptionsRR-owned destination bars bucket."""
src/optionsr/ingest/massive_bars/source.py:93:    bucket: str,
src/optionsr/ingest/massive_bars/source.py:110:    dest_client.put_object(Bucket=bucket, Key=key, Body=body, StorageClass=storage_class, **extra)
src/optionsr/ingest/massive_bars/source.py:114:    client: Any, bucket: str, day_aggs_prefix: str, year: int, month: int
src/optionsr/ingest/massive_bars/source.py:120:    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
src/optionsr/ingest/massive_bars/source.py:138:def download_day_frame(client: Any, bucket: str, key: str) -> pd.DataFrame:
src/optionsr/ingest/massive_bars/source.py:145:    obj = client.get_object(Bucket=bucket, Key=key)
src/optionsr/ingest/orats/paths.py:1:"""S3 + filesystem path helpers for the v2 ORATS backfill (LOCK-009 v2).
src/optionsr/ingest/orats/paths.py:3:Partition layout (canonical, LOCK-012 bucket)::
src/optionsr/ingest/orats/paths.py:5:    s3://optionsrr-orats-569016464204/historical/
src/optionsr/ingest/orats/paths.py:21:from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
src/optionsr/ingest/orats/paths.py:24:CANONICAL_OUT = f"s3://{CANONICAL_BUCKET}/historical/"
src/optionsr/ingest/orats/paths.py:43:        """Path segment under the bucket prefix root (no leading slash)."""
src/optionsr/ingest/orats/paths.py:47:        """Full S3 key under ``{prefix_base}/<relative_dir>/<filename>``."""
src/optionsr/ingest/orats/paths.py:80:    """Top-level S3 prefix for a (ticker, source) pair, no month partition.
src/optionsr/ingest/orats/paths.py:89:    """Parse ``s3://bucket/prefix/`` or ``file:///abs/path/`` into parts.
src/optionsr/ingest/orats/paths.py:92:        (is_s3, bucket, prefix_base, local_base) — only one of
src/optionsr/ingest/orats/paths.py:93:        ``bucket`` / ``local_base`` is meaningful per the ``is_s3`` flag.
src/optionsr/ingest/orats/paths.py:95:    if out_uri.startswith("s3://"):
src/optionsr/ingest/orats/paths.py:96:        without_scheme = out_uri[len("s3://") :]
src/optionsr/ingest/orats/paths.py:97:        bucket, _, prefix = without_scheme.partition("/")
src/optionsr/ingest/orats/paths.py:98:        return True, bucket, prefix.rstrip("/"), None
src/optionsr/ingest/orats/pullers.py:7:Pullers do NOT write to S3 — that responsibility lives in the backfill
src/optionsr/ingest/orats/pullers.py:628:    ``strikes`` (``per_day``) redirects to a presigned S3 URL; the
src/optionsr/ingest/orats/pullers.py:700:            # Cached at (ticker, source) level via S3 skip-if-exists — writing
src/optionsr/ingest/orats/manifest.py:4:co-located in the same S3 prefix. The manifest records:
src/optionsr/ingest/orats/__init__.py:8:                          script reserves their S3 prefixes in dry-run
src/optionsr/ingest/orats/__init__.py:12:may produce objects under ``s3://optionsrr-orats-569016464204/historical/``.
src/optionsr/ingest/orats/schemas.py:20:same bucket via a separate, post-Q.3 PR.
src/optionsr/ingest/orats/schemas.py:196:        # in the parquet on S3. Declared here only so a dtype check is honest if they
src/optionsr/ingest/massive_indices/ingest.py:72:    S3 Parquet writes route through :func:`source.put_lake_object` so Path A
src/optionsr/ingest/massive_indices/ingest.py:76:    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_indices/ingest.py:79:            raise RuntimeError("S3 lake_uri requires a dest_client")
src/optionsr/ingest/massive_indices/ingest.py:83:                bucket=bucket,
src/optionsr/ingest/massive_indices/ingest.py:89:            dest_client.put_object(Bucket=bucket, Key=key, Body=data)
src/optionsr/ingest/massive_indices/ingest.py:99:    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_indices/ingest.py:104:            resp = dest_client.get_object(Bucket=bucket, Key=key)
src/optionsr/ingest/massive_indices/ingest.py:266:    is_s3, bucket, prefix_base, local_base = parse_lake_uri(lake_uri)
src/optionsr/ingest/massive_indices/ingest.py:271:            raise RuntimeError("S3 lake_uri requires a dest_client")
src/optionsr/ingest/massive_indices/ingest.py:274:        for page in paginator.paginate(Bucket=bucket, Prefix=full_pref):
src/optionsr/ingest/massive_indices/config.py:17:from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
src/optionsr/ingest/massive_indices/config.py:29:    bucket: str
src/optionsr/ingest/massive_indices/config.py:36:    source_bucket: str
src/optionsr/ingest/massive_indices/config.py:44:        """Canonical destination lake root (``s3://<bucket>``)."""
src/optionsr/ingest/massive_indices/config.py:45:        return f"s3://{self.bucket}"
src/optionsr/ingest/massive_indices/config.py:73:        bucket=str(lake.get("bucket", OPTIONSRR_RESEARCH_BUCKET)),
src/optionsr/ingest/massive_indices/config.py:80:        source_bucket=str(source.get("bucket", "flatfiles")),
src/optionsr/ingest/massive_indices/paths.py:1:"""S3 + filesystem path helpers for the Massive indices lake.
src/optionsr/ingest/massive_indices/paths.py:5:    s3://optionsrr-research-lake/
src/optionsr/ingest/massive_indices/paths.py:13:literally in S3 keys (for example ``^VIX``).
src/optionsr/ingest/massive_indices/paths.py:22:#: Top-level prefix under the lake bucket (LOCK-045 §4.1). The YAML
src/optionsr/ingest/massive_indices/paths.py:58:        """Full S3 key: ``massive-indices/by-symbol/{SYM}/{YYYY}.parquet``."""
src/optionsr/ingest/massive_indices/paths.py:88:    """Parse ``s3://bucket/prefix`` or ``file:///abs/root`` into parts.
src/optionsr/ingest/massive_indices/paths.py:90:    Returns ``(is_s3, bucket, prefix_base, local_base)``. Only one of ``bucket``
src/optionsr/ingest/massive_indices/paths.py:93:    if lake_uri.startswith("s3://"):
src/optionsr/ingest/massive_indices/paths.py:94:        without_scheme = lake_uri[len("s3://") :]
src/optionsr/ingest/massive_indices/paths.py:95:        bucket, _, prefix = without_scheme.partition("/")
src/optionsr/ingest/massive_indices/paths.py:96:        return True, bucket, prefix.rstrip("/"), None
src/optionsr/ingest/massive_indices/source.py:15:    """Return a Massive flat-file S3 client using the legacy credential resolver."""
src/optionsr/ingest/massive_indices/source.py:23:    """boto3 S3 client for the OptionsRR-owned destination research lake."""
src/optionsr/ingest/massive_indices/source.py:39:    bucket: str,
src/optionsr/ingest/massive_indices/source.py:56:    client.put_object(Bucket=bucket, Key=key, Body=body, StorageClass=storage_class, **extra)
src/optionsr/signals/S_DP/spec.yaml:40:  bucket: optionsr-uw
src/optionsr/signals/S_IV/spec.yaml:9:#     Redis 15-min TTL; S3 snapshot bucket optionsrr-orats.
src/optionsr/signals/S_IV/spec.yaml:38:    snapshot: true                     # S3 parquet every 15 min
src/optionsr/signals/S_IV/spec.yaml:68:  bucket: "optionsrr-orats"
src/optionsr/signals/S_IV/client.py:48:    persisted to ``s3://optionsrr-orats/snapshots/{ticker}/{tradeDate}/{HH}{MM}.parquet``
src/optionsr/signals/S_IV/client.py:50:    fire-and-forget; an S3 outage does NOT fail the live fetch path.
src/optionsr/signals/S_IV/client.py:58:          Redis + S3 entirely.
src/optionsr/signals/S_IV/client.py:65:    * §10 Phase 7 (one PR per signal sleeve; Redis + S3 in the sleeve PR)
src/optionsr/signals/S_IV/client.py:97:S3_SNAPSHOT_BUCKET = "optionsrr-orats"  # §15
src/optionsr/signals/S_IV/client.py:253:    """Minimal snapshot interface — S3-compatible subset.
src/optionsr/signals/S_IV/client.py:255:    Production injects an S3-backed snapshotter that writes parquet to
src/optionsr/signals/S_IV/client.py:256:    ``s3://optionsrr-orats/...``.  Tests inject a no-op or filesystem stub.
src/optionsr/signals/S_IV/client.py:291:    """No-op snapshotter — used when S3 is unavailable or disabled."""
src/optionsr/signals/S_IV/client.py:304:class S3Snapshotter:
src/optionsr/signals/S_IV/client.py:306:    ``s3://optionsrr-orats/snapshots/{ticker}/{trade_date}/{HH}{MM}.parquet``.
src/optionsr/signals/S_IV/client.py:312:    def __init__(self, bucket: str = S3_SNAPSHOT_BUCKET) -> None:
src/optionsr/signals/S_IV/client.py:313:        self.bucket = bucket
src/optionsr/signals/S_IV/client.py:327:            logger.warning("S3 client init failed: %s", exc)
src/optionsr/signals/S_IV/client.py:353:            client.put_object(Bucket=self.bucket, Key=key, Body=buf.getvalue())
src/optionsr/signals/S_IV/client.py:355:            logger.warning("S3 snapshot failed (%s/%s): %s", ticker, endpoint, exc)
src/optionsr/signals/S_IV/__init__.py:25:    S3Snapshotter,
src/optionsr/signals/S_IV/__init__.py:37:    "S3Snapshotter",
src/optionsr/signals/S_FLOW/spec.yaml:7:  volume-weighted Kyle's-lambda slope - the same alerts are bucketed
src/optionsr/signals/S_FLOW/spec.yaml:54:  bucket: optionsr-uw
src/optionsr/signals/S_FLOW/spec.yaml:84:      flow).  NaN when fewer than 5 1-min buckets have both spot[b] and
src/optionsr/signals/S_FLOW/spec.yaml:89:#   * Alert bucketed to  floor(created_at, '1min')  UTC
src/optionsr/signals/S_FLOW/spec.yaml:91:#     buckets missing either spot are SKIPPED (not zero-filled, not
src/optionsr/signals/S_FLOW/_common.py:38:  * Alert is bucketed to ``floor(created_at, '1min')`` UTC.
src/optionsr/signals/S_FLOW/_common.py:39:  * For f9 a bucket needs BOTH ``spot[b]`` and ``spot[b + 1min]``
src/optionsr/signals/S_FLOW/_common.py:40:    present; buckets missing either spot are SKIPPED (not zero-filled,
src/optionsr/signals/S_FLOW/_common.py:53:    a bogus 1-min bucket to f9.
src/optionsr/signals/S_FLOW/_common.py:80:    "aggregate_buckets",
src/optionsr/signals/S_FLOW/_common.py:214:def aggregate_buckets(
src/optionsr/signals/S_FLOW/_common.py:217:    """Sum (signed_imbalance, total_premium) into 1-min buckets.
src/optionsr/signals/S_FLOW/_common.py:219:    Returns ``{bucket_start_dt -> (signed_flow_sum, total_premium_sum)}``
src/optionsr/signals/S_FLOW/_common.py:222:    buckets: dict[dt.datetime, tuple[float, float]] = {}
src/optionsr/signals/S_FLOW/_common.py:225:        sf, tp = buckets.get(key, (0.0, 0.0))
src/optionsr/signals/S_FLOW/_common.py:226:        buckets[key] = (
src/optionsr/signals/S_FLOW/_common.py:230:    return buckets
src/optionsr/signals/S_FLOW/__init__.py:13:                                premium, regressed on 1-min buckets)
src/optionsr/signals/S_FLOW/f9.py:1:"""f9 - ``vwks`` - volume-weighted Kyle's-lambda slope on 1-min buckets.
src/optionsr/signals/S_FLOW/f9.py:20:buckets by flooring ``created_at`` to the minute.  For each bucket
src/optionsr/signals/S_FLOW/f9.py:39:  * fewer than 5 buckets survive the spot-availability filter, OR
src/optionsr/signals/S_FLOW/f9.py:59:    aggregate_buckets,
src/optionsr/signals/S_FLOW/f9.py:67:# Minimum bucket count to evaluate a slope (handoff PR-E spec).
src/optionsr/signals/S_FLOW/f9.py:94:    buckets = aggregate_buckets(alerts)
src/optionsr/signals/S_FLOW/f9.py:99:    for bucket_start, (sf, _tp) in sorted(buckets.items()):
src/optionsr/signals/S_FLOW/f9.py:100:        bucket_end = bucket_start + BUCKET_SIZE
src/optionsr/signals/S_FLOW/f9.py:101:        s_start = spot.get(bucket_start)
src/optionsr/signals/S_FLOW/f9.py:102:        s_end = spot.get(bucket_end)
src/optionsr/signals/S_NETP/spec.yaml:37:  bucket: optionsr-uw
src/optionsr/signals/S_GEX/spec.yaml:49:  bucket: optionsr-uw
src/optionsr/signals/S_SM/spec.yaml:42:  bucket: optionsr-uw
src/optionsr/agents/research/cemetery.py:208:            "s3_certificate_path": f"s3://optionsr-cemetery/{cell.signal_id}/death_certificate.json",
src/optionsr/agents/research/campaign_runner.py:690:        rows per day (e.g. ``monies_forecast`` ~725 (expiry, delta-bucket) rows),
src/optionsr/agents/research/campaign_runner.py:901:    def _default_iv_loader(self) -> Callable[..., Any]:  # pragma: no cover - network/S3
src/optionsr/agents/research/campaign_runner.py:1014:    (``monies_forecast`` has ~725 (expiry, delta-bucket) rows per ticker-date) emit
src/optionsr/agents/research/memo/composer.py:296:            "portfolio bucket, not a fabricated per-name split._",
src/optionsr/agents/research/memo/empirics.py:16:  portfolio bucket keyed by the sleeve id -- not a fabricated per-name split.
src/optionsr/agents/research/memo/empirics.py:63:    ``per_ticker`` is a single portfolio bucket unless the caller passes
src/optionsr/agents/research/memo/empirics.py:90:    absent it, a single portfolio bucket keyed by the sleeve id is reported.
src/optionsr/agents/research/memo/empirics.py:131:    portfolio bucket keyed by the sleeve id (CampaignResult has no per-event
src/optionsr/agents/research/memo/critique.py:6:hint from the outcome bucket, builds a context that carries the gate verdict +
src/optionsr/agents/research/memo/critique.py:56:    """Map the outcome bucket to a framing hint."""
src/optionsr/agents/regime.py:3:Loads the v0.1.0 HMM + LightGBM + standardiser artifacts from S3 via the
src/optionsr/agents/regime.py:32:re-fit.  The S3 ``model_card.md`` artifact is sha256-pinned in the registry and
src/optionsr/agents/regime.py:156:    """Split ``s3://bucket/prefix/hmm.pkl`` → (bucket, 'prefix/')."""
src/optionsr/agents/regime.py:157:    assert artifact_uri.startswith("s3://"), f"Unexpected URI scheme: {artifact_uri}"
src/optionsr/agents/regime.py:158:    without_scheme = artifact_uri[len("s3://") :]
src/optionsr/agents/regime.py:159:    bucket, key = without_scheme.split("/", 1)
src/optionsr/agents/regime.py:162:    return bucket, prefix
src/optionsr/agents/regime.py:196:            "The S3 artifact bundle may be corrupted or tampered with."
src/optionsr/agents/regime.py:204:    s3_client: Any, bucket: str, prefix: str, name: str, sha_map: dict[str, str]
src/optionsr/agents/regime.py:206:    """Download one artifact from S3, verify sha256 against registry, return raw bytes."""
src/optionsr/agents/regime.py:208:    resp = s3_client.get_object(Bucket=bucket, Key=key)
src/optionsr/agents/regime.py:215:    """Download all 6 artifacts from S3, verify sha256s, return bundle.
src/optionsr/agents/regime.py:227:    bucket, prefix = _s3_base_prefix(artifact_uri)
src/optionsr/agents/regime.py:231:    logger.info("Loading regime v0.1.0 artifacts from s3://%s/%s", bucket, prefix)
src/optionsr/agents/regime.py:234:    hmm_bytes = _download_artifact(s3, bucket, prefix, "hmm.pkl", sha_map)
src/optionsr/agents/regime.py:235:    lgb_txt = _download_artifact(s3, bucket, prefix, "lightgbm.txt", sha_map)
src/optionsr/agents/regime.py:236:    scaler_bytes = _download_artifact(s3, bucket, prefix, "standardizer.pkl", sha_map)
src/optionsr/agents/regime.py:237:    spec_bytes = _download_artifact(s3, bucket, prefix, "spec.yaml", sha_map)
src/optionsr/agents/regime.py:238:    _ = _download_artifact(s3, bucket, prefix, "model_card.md", sha_map)
src/optionsr/agents/regime.py:239:    _ = _download_artifact(s3, bucket, prefix, "cpcv_results.parquet", sha_map)
src/optionsr/agents/regime.py:553:    Loads the artifact bundle from S3 on first call (cached for process
src/optionsr/agents/REGIME_SERVE_DECODE_NOTES.md:72:## Model card (S3 artifact) — deferred
src/optionsr/agents/REGIME_SERVE_DECODE_NOTES.md:74:The deployed `model_card.md` is an S3 artifact whose sha256 is pinned in
src/optionsr/agents/REGIME_SERVE_DECODE_NOTES.md:77:re-fit). These runtime notes therefore live in-lane; **fold them into the S3 model card's
src/optionsr/agents/regime_features.py:18:with no S3/network dependency. The classifier is likewise an optional injected
src/optionsr/sleeves/_regime/spec.yaml:9:# This file is uploaded verbatim into the S3 artifact bundle alongside the
src/optionsr/sleeves/_regime/spec.yaml:86:# canonical bucket — see src/optionsr/lib/buckets.py + LOCK-045 am-003
src/optionsr/sleeves/_regime/spec.yaml:89:artifacts_uri: s3://optionsrr-703-research-569016464204/_regime/v0.1.0/
src/optionsr/sleeves/_regime/__init__.py:18:Stage 2 / Step 8.4) loads artifacts from S3 via the registry; this module
src/optionsr/sleeves/_regime/features.py:9:``s3://optionsrr-data-569016464204/historical/`` on 2026-05-19 post
src/optionsr/sleeves/_regime/features.py:83:from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
src/optionsr/sleeves/_regime/features.py:85:# Default S3 URIs (account 569016464204, region us-east-1; canonical bucket
src/optionsr/sleeves/_regime/features.py:132:    """Read a single parquet from S3 (or local file) into a DataFrame.
src/optionsr/sleeves/_regime/features.py:135:    fixtures (``file://`` or plain local paths) and production S3.
src/optionsr/sleeves/_regime/features.py:144:    bucket: str,
src/optionsr/sleeves/_regime/features.py:148:    """Build the six canonical S3 URIs for the LOCK-006 7-vector inputs."""
src/optionsr/sleeves/_regime/features.py:149:    base = f"s3://{bucket}/{prefix}"
src/optionsr/sleeves/_regime/features.py:284:    bucket: str = DEFAULT_BUCKET,
src/optionsr/sleeves/_regime/features.py:294:    bucket / prefix / window:
src/optionsr/sleeves/_regime/features.py:295:        Compose the default S3 URIs.  Ignored if ``uris`` is provided.

## Live-only UW indicators and signals evidence
src/optionsr/indicators/tsp/flow_panel.py:82:spot/chain/gex/tide). The UW adapter therefore pulls live and **fails loud**
src/optionsr/indicators/tsp/flow_panel.py:98:    from optionsr.data.uw import UwClient
src/optionsr/indicators/tsp/flow_panel.py:520:# there is nothing local to read — the adapter pulls live from Unusual Whales.
src/optionsr/indicators/tsp/flow_panel.py:653:    client: UwClient | None = None,
src/optionsr/indicators/tsp/flow_panel.py:661:    missing data raises (via :class:`~optionsr.data.uw.UwClient`); it never
src/optionsr/indicators/tsp/flow_panel.py:663:    test that needs a live token.
src/optionsr/indicators/tsp/flow_panel.py:668:        client: an injected :class:`UwClient` (tests pass a fake/None). When
src/optionsr/indicators/tsp/flow_panel.py:679:    from optionsr.data.uw import UwClient as _UwClient
src/optionsr/indicators/tsp/flow_panel.py:687:        else _UwClient(
src/optionsr/indicators/tsp/dark_pool_levels.py:50:integration (it may attempt a live UW pull and compare against this golden within
src/optionsr/indicators/tsp/dark_pool_levels.py:99:    from optionsr.data.uw import UwClient
src/optionsr/indicators/tsp/dark_pool_levels.py:299:    UW field names (verified live; see :mod:`optionsr.signals.S_DP._common`):
src/optionsr/indicators/tsp/dark_pool_levels.py:342:    client: UwClient | None = None,
src/optionsr/indicators/tsp/dark_pool_levels.py:345:    """Pull live dark-pool prints from UW and rank them as MobyTick levels.
src/optionsr/indicators/tsp/dark_pool_levels.py:376:    from optionsr.data.uw import UwClient as _UwClient
src/optionsr/indicators/tsp/dark_pool_levels.py:382:    uw = client if client is not None else _UwClient(allowed_endpoints=[endpoint], sleeve="tsp_dp")
src/optionsr/signals/S_FLOW/client.py:33:from optionsr.data.uw import (
src/optionsr/signals/S_FLOW/client.py:37:    UwClient,
src/optionsr/signals/S_FLOW/client.py:72:        self._client = UwClient(**kwargs)
src/optionsr/signals/S_DP/client.py:25:from optionsr.data.uw import (
src/optionsr/signals/S_DP/client.py:29:    UwClient,
src/optionsr/signals/S_DP/client.py:65:        self._client = UwClient(**kwargs)
src/optionsr/signals/S_GEX/client.py:25:from optionsr.data.uw import (
src/optionsr/signals/S_GEX/client.py:29:    UwClient,
src/optionsr/signals/S_GEX/client.py:65:        self._client = UwClient(**kwargs)
src/optionsr/signals/S_NETP/client.py:22:from optionsr.data.uw import (
src/optionsr/signals/S_NETP/client.py:26:    UwClient,
src/optionsr/signals/S_NETP/client.py:62:        self._client = UwClient(**kwargs)
src/optionsr/signals/S_SM/client.py:24:from optionsr.data.uw import (
src/optionsr/signals/S_SM/client.py:28:    UwClient,
src/optionsr/signals/S_SM/client.py:64:        self._client = UwClient(**kwargs)

## Retired sleeves exact directories/imports
src/optionsr/pipeline/backfill.py:57:        ``tests/sleeves/S_FLOW_meta/conftest.py`` — in-memory
src/optionsr/indicators/quant_pivots.py:14:    upSD         = StDev(up, calculationPeriod) * H2L2_SD
src/optionsr/indicators/quant_pivots.py:16:    H1 = periodOpen + (aveUp / 100) * periodOpen
src/optionsr/indicators/quant_pivots.py:17:    H2 = periodOpen + ((aveUp + upSD) / 100) * periodOpen
src/optionsr/indicators/quant_pivots.py:41:    H2/L2 sit at +/-1 SD beyond the average move). Per the source:
src/optionsr/indicators/quant_pivots.py:42:    "H2 break = >1 SD beyond average up move = trend extension regime".
src/optionsr/indicators/quant_pivots.py:73:            constructing H2/L2 levels. Default 1.0 per TOS source.
src/optionsr/indicators/quant_pivots.py:86:        the actual H1/H2/L1/L2 levels.
src/optionsr/indicators/quant_pivots.py:149:        # Primary "values" output: just the period_open. The H1/H2/L1/L2
src/optionsr/indicators/tos/quant_pivots.py:30:    upSD    = StDev(up,     calculationPeriod) * k     # k = H2L2_StandardDeviations
src/optionsr/indicators/tos/quant_pivots.py:34:    H1 = O + (aveUp           / 100) * O
src/optionsr/indicators/tos/quant_pivots.py:35:    H2 = O + ((aveUp + upSD)   / 100) * O
src/optionsr/indicators/tos/quant_pivots.py:63:above_h2    : 1.0 where the daily close > H2 (TOS ``ScanH2``), else 0.0.
src/optionsr/indicators/tos/quant_pivots.py:67:above_h1, below_l1 : 1.0 where daily close >, < H1 / L1 (TOS ``ScanH1``/``ScanL1``).
src/optionsr/indicators/tos/quant_pivots.py:72:band: ``+2`` close>H2, ``+1`` close>H1, ``-1`` close<L1, ``-2`` close<L2,
src/optionsr/indicators/tos/quant_pivots.py:102:            H2 / L2 outer bands. TOS ``H2L2_StandardDeviations`` = 1.0.
src/optionsr/agents/research/autoroute.py:95:_REVIEWER_H1_RE = re.compile(r"(?i)board review[^\n]*?\b(auditor|tester|risk)\b")
src/optionsr/agents/research/autoroute.py:209:    m = _REVIEWER_H1_RE.search(text)
src/optionsr/agents/research/campaign_runner.py:9:- ``optionsr.sleeves.A.debit_vertical_sim`` (long premium) + its ``CostModel``
src/optionsr/agents/research/campaign_runner.py:973:        from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:978:        from optionsr.sleeves.A.long_call_sim import simulate_long_call_pnl
src/optionsr/agents/research/campaign_runner.py:983:        from optionsr.sleeves.A.long_put_sim import simulate_long_put_pnl
src/optionsr/agents/research/campaign_runner.py:988:        from optionsr.sleeves.A.put_debit_vertical_sim import simulate_put_debit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:993:        from optionsr.sleeves.A.call_credit_vertical_sim import simulate_call_credit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:998:        from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl
src/optionsr/agents/research/campaign_runner.py:1003:        from optionsr.sleeves.A.debit_vertical_sim import CostModel
src/optionsr/agents/research/memo/composer.py:5:rendered. Emits the nine required H2 sections in order; every layer degrades to an
src/optionsr/agents/research/edge_backlog.py:290:            title="Squeeze-Ultra system primary (H3 position book)",
src/optionsr/agents/research/edge_backlog.py:299:                "sleeves/H3/squeeze_ultra/spec.yaml (etched, hash-pinned)."
src/optionsr/agents/research/edge_backlog.py:338:        # system-campaign priority block): the H2 RAF-full system campaign.
src/optionsr/agents/research/edge_backlog.py:343:            title="RAF-full exhaustion system primary (H2 weekly book)",
src/optionsr/agents/research/edge_backlog.py:353:                "sleeves/H2/raf_full/spec.yaml (etched, hash-pinned)."
src/optionsr/agents/research/edge_backlog.py:392:        # campaign (H2 weekly book). Position in this dict is the md-fallback
src/optionsr/agents/research/edge_backlog.py:397:            title="Weekly-Wires-L1L2 system primary (H2 weekly book)",
src/optionsr/agents/research/edge_backlog.py:407:                "sleeves/H2/weekly_wires/spec.yaml (etched, hash-pinned)."
src/optionsr/agents/broker/monitor.py:165:    Accumulates the log-likelihood ratio; trips (accepts H1 = drift) when it
src/optionsr/agents/broker/monitor.py:166:    crosses ``log((1 - beta) / alpha)`` and restarts the test (accepts H0) at
src/optionsr/agents/broker/monitor.py:195:            self._llr = 0.0  # accept H0; restart the sequential test
src/optionsr/sleeves/H2/weekly_wires/spec.yaml:1:# Weekly-Wires-L1L2 system spec — H2 weekly book (PR-SYS-WIRES-046).
src/optionsr/sleeves/H2/weekly_wires/spec.yaml:9:# tests/sleeves/H2/test_weekly_wires_components.py). Validated by
src/optionsr/sleeves/H2/weekly_wires/spec.yaml:11:# feature_registry/strategy_charter_v2/H2/weekly_wires.yaml
src/optionsr/sleeves/H2/weekly_wires/spec.yaml:19:book: H2
src/optionsr/sleeves/H2/weekly_wires/spec.yaml:26:# .CHAIN_UNIVERSE by tests/sleeves/H2/test_weekly_wires_spec.py (single
src/optionsr/sleeves/H2/weekly_wires/__init__.py:1:"""Weekly-Wires-L1L2 system sleeve — H2 weekly book (PR-SYS-WIRES-046).
src/optionsr/sleeves/H2/weekly_wires/__init__.py:14:  ``feature_registry/strategy_charter_v2/H2/weekly_wires.yaml``, hash-pinned
src/optionsr/sleeves/H2/weekly_wires/__init__.py:21:Tests live under ``tests/sleeves/H2/`` (the repo-wide ``testpaths`` root, so
src/optionsr/sleeves/H2/weekly_wires/features.py:17:   deck params: averaging 30, ``H2L2_SD = 1.0``):
src/optionsr/sleeves/H2/weekly_wires/features.py:36:Both properties are pinned by ``tests/sleeves/H2/test_weekly_wires_components.py``.
src/optionsr/sleeves/H2/weekly_wires/features.py:44:``tests/sleeves/H2/test_weekly_wires_truncation.py`` (planted-look-ahead
src/optionsr/sleeves/H2/weekly_wires/primary_model.py:42:from optionsr.sleeves.H2.weekly_wires.features import FEATURE_COLUMNS, compute_features
src/optionsr/sleeves/H2/raf_full/spec.yaml:1:# RAF-full system spec — H2 weekly book (PR-SYS-RAF-047).
src/optionsr/sleeves/H2/raf_full/spec.yaml:9:# (tests/sleeves/H2/test_raf_full_components.py): the deck's own textbook
src/optionsr/sleeves/H2/raf_full/spec.yaml:14:# feature_registry/strategy_charter_v2/H2/raf_full.yaml
src/optionsr/sleeves/H2/raf_full/spec.yaml:22:# RAF-fast (the H1 short-hold variant) is its own later PR.
src/optionsr/sleeves/H2/raf_full/spec.yaml:25:book: H2
src/optionsr/sleeves/H2/raf_full/spec.yaml:32:# .CHAIN_UNIVERSE by tests/sleeves/H2/test_raf_full_spec.py (single
src/optionsr/sleeves/H2/raf_full/__init__.py:1:"""RAF-full exhaustion system sleeve — H2 weekly book (PR-SYS-RAF-047).
src/optionsr/sleeves/H2/raf_full/__init__.py:10:— the deck's sell-side mirror is a future system variant (RAF-fast, the H1
src/optionsr/sleeves/H2/raf_full/__init__.py:17:  ``feature_registry/strategy_charter_v2/H2/raf_full.yaml``, hash-pinned
src/optionsr/sleeves/H2/raf_full/__init__.py:25:Tests live under ``tests/sleeves/H2/`` (the repo-wide ``testpaths`` root, so
src/optionsr/sleeves/H2/raf_full/features.py:30:   (pinned by tests/sleeves/H2/test_raf_full_components.py).
src/optionsr/sleeves/H2/raf_full/features.py:36:truncation-invariance bar by ``tests/sleeves/H2/test_raf_full_truncation.py``
src/optionsr/sleeves/H2/raf_full/primary_model.py:16:is pinned by ``tests/sleeves/H2/test_raf_full_components.py`` (the mandatory
src/optionsr/sleeves/H2/raf_full/primary_model.py:40:from optionsr.sleeves.H2.raf_full.features import FEATURE_COLUMNS, compute_features
src/optionsr/sleeves/H2/__init__.py:1:"""H2 — the weekly book (~1-2 week expected hold). LOCK-034 D1 layout.
src/optionsr/sleeves/H2/__init__.py:6:Each system lives in its own subpackage (e.g. ``H2/weekly_wires/``) added by
src/optionsr/sleeves/H2/__init__.py:10:``feature_registry/strategy_charter_v2/H2/``.
src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml:1:# Squeeze-Ultra system spec — H3 position book (PR-SYS-SQUEEZE-043).
src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml:10:# feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml
src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml:17:book: H3
src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml:24:# .CHAIN_UNIVERSE by tests/sleeves/H3/test_squeeze_ultra_spec.py (single
src/optionsr/sleeves/H3/squeeze_ultra/__init__.py:1:"""Squeeze-Ultra system sleeve — H3 position book (PR-SYS-SQUEEZE-043).
src/optionsr/sleeves/H3/squeeze_ultra/__init__.py:13:  ``feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml``, hash-pinned
src/optionsr/sleeves/H3/squeeze_ultra/__init__.py:20:Tests live under ``tests/sleeves/H3/`` (the repo-wide ``testpaths`` root, so
src/optionsr/sleeves/H3/squeeze_ultra/features.py:28:truncation-invariance bar by ``tests/sleeves/H3/test_squeeze_ultra_truncation.py``
src/optionsr/sleeves/H3/squeeze_ultra/primary_model.py:36:from optionsr.sleeves.H3.squeeze_ultra.features import FEATURE_COLUMNS, compute_features
src/optionsr/sleeves/H3/__init__.py:1:"""H3 — the position book (2-8 week expected hold). LOCK-034 D1 layout.
src/optionsr/sleeves/H3/__init__.py:8:Each system lives in its own subpackage (e.g. ``H3/squeeze_ultra/``) added by
src/optionsr/sleeves/H3/__init__.py:12:``feature_registry/strategy_charter_v2/H3/``.
src/optionsr/sleeves/registry.py:17:function under the system's H-book package (``sleeves/H0..H3/<system>/``).
src/optionsr/sleeves/registry.py:51:    """Lazy shim for the H3 Squeeze-Ultra score (PR-SYS-SQUEEZE-043).
src/optionsr/sleeves/registry.py:57:    from optionsr.sleeves.H3.squeeze_ultra.primary_model import score_frame
src/optionsr/sleeves/registry.py:63:    """Lazy shim for the H2 RAF-full score (PR-SYS-RAF-047).
src/optionsr/sleeves/registry.py:69:    from optionsr.sleeves.H2.raf_full.primary_model import score_frame
src/optionsr/sleeves/registry.py:75:    """Lazy shim for the H2 Weekly-Wires score (PR-SYS-WIRES-046).
src/optionsr/sleeves/registry.py:81:    from optionsr.sleeves.H2.weekly_wires.primary_model import score_frame
src/optionsr/sleeves/registry.py:89:    "squeeze_ultra": _squeeze_ultra_score_frame,  # H3 (PR-SYS-SQUEEZE-043)
src/optionsr/sleeves/registry.py:90:    "raf_full": _raf_full_score_frame,  # H2 (PR-SYS-RAF-047)
src/optionsr/sleeves/registry.py:91:    "weekly_wires": _weekly_wires_score_frame,  # H2 (PR-SYS-WIRES-046)
src/optionsr/sleeves/S_FLOW_meta/config.yaml:1:# S_FLOW_meta — Phase-8 meta-labeler config (PR-M).
src/optionsr/sleeves/S_FLOW_meta/__init__.py:1:"""S_FLOW_meta sleeve — Phase-8 proof-of-concept meta-labeler (PR-M).
src/optionsr/sleeves/S_FLOW_meta/__init__.py:3:The "meta" in S_FLOW_meta refers to **meta-features** — f8 and f9 are
src/optionsr/sleeves/S_FLOW_meta/__init__.py:17:from optionsr.sleeves.S_FLOW_meta.model import SFlowMetaModel
src/optionsr/sleeves/S_FLOW_meta/__init__.py:18:from optionsr.sleeves.S_FLOW_meta.universe import resolve_all_s_flow_eligible
src/optionsr/sleeves/S_FLOW_meta/model.py:33:    """Read and validate ``S_FLOW_meta/config.yaml``.
src/optionsr/sleeves/S_FLOW_meta/model.py:65:    ``S_FLOW_meta/config.yaml`` via :func:`_load_default_config`).
src/optionsr/sleeves/A/meta_labeler.py:3:Mirrors ``sleeves/S_FLOW_meta/model.py`` (same frozen hyperparameters loaded
src/optionsr/sleeves/A/meta_labeler.py:6:``bull_aligned``-onset side-model — not S_FLOW_meta's 3-class triple-barrier
src/optionsr/sleeves/A/config.yaml:1:# Sleeve-A (Strategy 006) meta-labeler config — mirrors S_FLOW_meta/config.yaml
src/optionsr/sleeves/A/config.yaml:5:# S_FLOW_meta's multi:softprob num_class=3 (which exists because that sleeve's
src/optionsr/sleeves/A/config.yaml:17:n_trials: 2          # H1, H2 — DSR/minBTL deflate against N=2
src/optionsr/sleeves/A/campaign.py:8:* **H0 (control)** — take every bull_aligned-onset event (raw v2 side-model,
src/optionsr/sleeves/A/campaign.py:10:* **H1 / H2 (promotable, N=2)** — XGBoost binary take/pass over the feature
src/optionsr/sleeves/A/campaign.py:43:from optionsr.sleeves.A.meta_labeler import SleeveAMetaLabeler
src/optionsr/sleeves/A/campaign.py:152:    """H0 control: take ALL events (raw v2 side-model, no meta-labeler)."""
src/optionsr/sleeves/A/campaign.py:172:        name="H0_baseline",
src/optionsr/sleeves/A/campaign.py:376:    """Run one meta-labeling hypothesis (H1/H2) through CPCV + the LOCK-025 gate.
src/optionsr/sleeves/_spec.py:4:``spec.yaml`` next to its score function (``sleeves/H0..H3/<system>/``); the
src/optionsr/sleeves/_spec.py:46:_BOOKS = frozenset({"H0", "H1", "H2", "H3"})
src/optionsr/sleeves/H1/__init__.py:1:"""H1 — the 2-4 day book (1-4 day expected hold). LOCK-034 D1 layout.
src/optionsr/sleeves/H1/__init__.py:8:Each system lives in its own subpackage (e.g. ``H1/layups/``) added by its
src/optionsr/sleeves/H1/__init__.py:12:``feature_registry/strategy_charter_v2/H1/``.
src/optionsr/sleeves/H0/__init__.py:1:"""H0 — the 0DTE book (intraday expected hold). LOCK-034 D1 layout.
src/optionsr/sleeves/H0/__init__.py:7:Each system lives in its own subpackage (e.g. ``H0/0dte_dir/``) added by its
src/optionsr/sleeves/H0/__init__.py:11:``feature_registry/strategy_charter_v2/H0/``.
src/optionsr/lib/afml/minbtl.py:4:number of observations needed to reject the null hypothesis ``H0: SR* <= 0``
src/optionsr/lib/afml/minbtl.py:5:in favour of ``H1: SR* > target_sharpe`` given an observed Sharpe and the
scripts/eod_backtester_greenlight.py:95:# S_FLOW_meta/config.yaml (model.seed). No other stochastic component exists in
scripts/sleeve_A/run_underlying_diagnostic.py:4:writes no LOCK, adds 0 promotable trials. Re-runs the EXACT 006 H1 primary +
scripts/sleeve_A/run_underlying_diagnostic.py:12:    `features.py` H1 set (94 indicator sub-parts + 7 S-IV; NO GEX).
scripts/sleeve_A/run_underlying_diagnostic.py:21:    ONLY at trial_count=2 (apples-to-apples with 006 H1) — a "pass" here is NOT
scripts/sleeve_A/run_underlying_diagnostic.py:37:from optionsr.sleeves.A.campaign import (
scripts/sleeve_A/run_underlying_diagnostic.py:42:from optionsr.sleeves.A.events import (
scripts/sleeve_A/run_underlying_diagnostic.py:47:from optionsr.sleeves.A.features import build_feature_matrix
scripts/sleeve_A/run_underlying_diagnostic.py:130:    # 3. H1 feature set (94 indicator sub-parts + 7 S-IV; NO GEX).
scripts/sleeve_A/run_beta_alpha_diagnostic.py:33:from optionsr.sleeves.A.beta_alpha import (
scripts/sleeve_A/run_beta_alpha_diagnostic.py:42:from optionsr.sleeves.A.events import (
scripts/sleeve_A/run_campaign.py:1:"""Run the Sleeve-A (Strategy 006) v2 meta-label campaign: H0, H1 (and H2 if GEX).
scripts/sleeve_A/run_campaign.py:5:-> H0 baseline + H1/H2 CPCV gate runs. Writes artifacts to
scripts/sleeve_A/run_campaign.py:22:from optionsr.sleeves.A.campaign import run_baseline, run_meta_hypothesis
scripts/sleeve_A/run_campaign.py:23:from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
scripts/sleeve_A/run_campaign.py:24:from optionsr.sleeves.A.features import build_feature_matrix
scripts/sleeve_A/run_campaign.py:57:    ap.add_argument("--with-h2", action="store_true", help="also run H2 (needs GEX features)")
scripts/sleeve_A/run_campaign.py:112:    # --- 3. Optional GEX features (H2) --------------------------------------
scripts/sleeve_A/run_campaign.py:135:        f"\nH0: n={h0.n_events} win%={h0.win_rate_all:.3f} sharpe={h0.post_cost_sharpe:.3f} dsr={h0.dsr:.4f}"
scripts/sleeve_A/run_campaign.py:140:        "H1_indicators_siv",
scripts/sleeve_A/run_campaign.py:150:        f"H1: n={h1.n_events} taken={h1.n_taken} auc={h1.auc} sharpe={h1.post_cost_sharpe:.3f} "
scripts/sleeve_A/run_campaign.py:156:            "H2_indicators_siv_gex",
scripts/sleeve_A/run_campaign.py:166:            f"H2: n={h2.n_events} taken={h2.n_taken} auc={h2.auc} sharpe={h2.post_cost_sharpe:.3f} "
scripts/sleeve_A/build_events.py:16:from optionsr.sleeves.A.events import attach_triple_barrier_exits, compute_bull_onset_events
scripts/compute_ship_metrics.py:35:from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel
scripts/compute_ship_metrics.py:42:# — mirrors tests/sleeves/S_FLOW_meta/test_integration.py:243-246.
scripts/compute_ship_metrics.py:44:    "S_FLOW_meta": SFlowMetaModel,
scripts/compute_ship_metrics.py:81:            from optionsr.sleeves.S_FLOW_meta import resolve_all_s_flow_eligible
scripts/compute_ship_metrics.py:124:    parser.add_argument("--sleeve", required=True, help="sleeve name (e.g. S_FLOW_meta)")
scripts/lint_quant_charter.py:191:            "required H1 missing: '# Quant Charter — <quant_id>'"
tests/pipeline/test_ship_metrics.py:293:        sleeve="S_FLOW_meta",
tests/pipeline/test_ship_metrics.py:311:        sleeve="S_FLOW_meta",
tests/pipeline/test_models.py:207:        sleeve="S_FLOW_meta",
tests/pipeline/test_models.py:271:            sleeve="S_FLOW_meta",
tests/swarm/test_guild_check.py:15:        ("lead-a", "src/optionsr/sleeves/A.py", True),
tests/swarm/test_guild_check.py:18:        ("lead-infra", "src/optionsr/sleeves/A.py", False),  # case 2
tests/strategies/test_strategy_005_meta_labeler.py:7:from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel
tests/strategies/test_strategy_005_meta_labeler.py:15:        "Strategy 005 must mirror the S_FLOW_meta XGBoost template; "
tests/strategies/test_strategy_005_sensitivity_sweep.py:61:    assert v.hypothesis == "H1_regime"
tests/strategies/test_strategy_005_sensitivity_sweep.py:71:    assert v.hypothesis == "H2_calibration"
tests/strategies/test_strategy_005_sensitivity_sweep.py:81:    assert v.hypothesis == "H3_universe"
tests/indicators/tos/test_quant_pivots.py:157:    # H2 >= H1 >= O >= L1 >= L2 (sd term is non-negative)
tests/indicators/tos/test_quant_pivots.py:187:    # position: +2 if >H2, else +1 if >H1, -1 if <L1, -2 if <L2, else 0; NaN warm-up
tests/indicators/test_quant_pivots.py:59:        # H2 >= H1 >= period_open >= L1 >= L2 by construction (positive
tests/indicators/test_quant_pivots.py:84:        # With sd_mult=2.0, H2 should sit further from H1 than at default.
tests/indicators/test_quant_pivots.py:99:        # gap is independent. So with sd=0 we expect H2 == H1.
tests/indicators/test_quant_pivots.py:110:        # Perturbing today's high/low/close MUST NOT change today's H1/H2/L1/L2,
tests/agents/research/test_loop_team_wiring.py:101:        hypothesis_id="H1",
tests/agents/research/test_loop_team_wiring.py:111:        hypothesis_id="H1",
tests/agents/research/test_edge_backlog.py:219:    must match sleeves/H3/squeeze_ultra/spec.yaml (the amended grid
tests/agents/research/test_edge_backlog.py:247:    sleeves/H3/squeeze_ultra/spec.yaml pre-registers buy ~Δ40 / sell ~Δ20 at
tests/agents/research/test_edge_backlog.py:270:    """The H2 RAF-full system_primary backlog entry mirrors its pre-registered spec.
tests/agents/research/test_edge_backlog.py:274:    must match sleeves/H2/raf_full/spec.yaml (grid [50, 55, 60, 65, 70] from
tests/agents/research/test_edge_backlog.py:300:    sleeves/H2/raf_full/spec.yaml pre-registers an OTM call debit spread,
tests/agents/research/test_edge_backlog.py:324:    sleeves/H2/weekly_wires/spec.yaml pre-registers short ~|Δ|0.30 /
tests/agents/research/test_edge_backlog.py:346:    # system-PR order: EDGE-01 (moratorium), EDGE-13 (H3 squeeze), EDGE-14
tests/agents/research/test_edge_backlog.py:347:    # (H2 RAF-full), EDGE-15 (H2 weekly wires), then the generic seeds.
tests/agents/research/test_campaign_runner_dedup.py:150:            hypothesis_id="H1",
tests/agents/research/test_dispatch_table.py:208:    from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl
tests/agents/research/test_dispatch_table.py:268:    from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl
tests/agents/research/test_cemetery_lifts.py:207:        hypothesis_id="H1",
tests/agents/research/test_cemetery_lifts.py:217:                hypothesis_id="H1",
tests/agents/research/test_system_campaign_e2e.py:36:    "book": "H1",
tests/agents/research/test_loop.py:97:        hypothesis_id="H1",
tests/agents/research/test_loop.py:107:        hypothesis_id="H1",
tests/agents/research/test_reports.py:24:        hypothesis_id="H1",
tests/agents/research/test_reports.py:35:        hypothesis_id="H1",
tests/agents/research/test_board.py:86:        hypothesis_id="H1", sleeve_id="A", edge_id="edge-2", mechanism="vrp persists", as_of=_NOW
tests/agents/research/memo/test_charts.py:63:        hypothesis_id="H0",
tests/agents/research/memo/test_empirics.py:104:        hypothesis_id="H0",
tests/agents/research/test_campaign_runner_system_seam.py:46:        hypothesis_id="H1",
tests/agents/research/test_reports_upgrade.py:5:chart_dir. Asserts the report file exists, carries all nine H2 sections, and that
tests/agents/research/test_loop_coverage_routing.py:101:        hypothesis_id="H1",
tests/agents/research/test_loop_coverage_routing.py:111:        hypothesis_id="H1",
tests/agents/research/test_campaign_runner.py:32:        hypothesis_id="H1",
tests/sleeves/H2/test_weekly_wires_e2e.py:3:The REAL pre-registered spec (sleeves/H2/weekly_wires/spec.yaml — a
tests/sleeves/H2/test_weekly_wires_e2e.py:38:from optionsr.sleeves.H2.weekly_wires.primary_model import score_frame
tests/sleeves/H2/test_weekly_wires_e2e.py:41:_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/weekly_wires/spec.yaml"
tests/sleeves/H2/test_raf_full_truncation.py:20:from optionsr.sleeves.H2.raf_full.features import FEATURE_COLUMNS, compute_features
tests/sleeves/H2/test_raf_full_truncation.py:21:from optionsr.sleeves.H2.raf_full.primary_model import compose_score
tests/sleeves/H2/test_raf_full_e2e.py:3:The REAL pre-registered spec (sleeves/H2/raf_full/spec.yaml — a threshold
tests/sleeves/H2/test_raf_full_e2e.py:31:from optionsr.sleeves.H2.raf_full.primary_model import score_frame
tests/sleeves/H2/test_raf_full_e2e.py:34:_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/raf_full/spec.yaml"
tests/sleeves/H2/test_raf_full_components.py:17:from optionsr.sleeves.H2.raf_full.features import (
tests/sleeves/H2/test_raf_full_components.py:23:from optionsr.sleeves.H2.raf_full.primary_model import compose_score
tests/sleeves/H2/test_weekly_wires_spec.py:5:``feature_registry/strategy_charter_v2/H2/``, and a SHA-256 pin in
tests/sleeves/H2/test_weekly_wires_spec.py:22:from optionsr.sleeves.H2.weekly_wires.primary_model import (
tests/sleeves/H2/test_weekly_wires_spec.py:30:_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/weekly_wires/spec.yaml"
tests/sleeves/H2/test_weekly_wires_spec.py:31:_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H2/weekly_wires.yaml"
tests/sleeves/H2/test_weekly_wires_spec.py:38:    assert spec.book == "H2"
tests/sleeves/H2/test_weekly_wires_spec.py:67:    assert _ETCHED.exists(), "etch the spec under feature_registry/strategy_charter_v2/H2/"
tests/sleeves/H2/test_weekly_wires_spec.py:75:        if match and match.group(2).endswith("strategy_charter_v2/H2/weekly_wires.yaml"):
tests/sleeves/H2/test_raf_full_spec.py:4:copy under ``feature_registry/strategy_charter_v2/H2/`` is byte-identical and
tests/sleeves/H2/test_raf_full_spec.py:19:from optionsr.sleeves.H2.raf_full.primary_model import SCORE_COLUMNS, WEIGHTS
tests/sleeves/H2/test_raf_full_spec.py:23:_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/raf_full/spec.yaml"
tests/sleeves/H2/test_raf_full_spec.py:24:_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H2/raf_full.yaml"
tests/sleeves/H2/test_raf_full_spec.py:31:    assert spec.book == "H2"
tests/sleeves/H2/test_raf_full_spec.py:67:        if m and m.group(2).endswith("strategy_charter_v2/H2/raf_full.yaml"):
tests/sleeves/H2/test_raf_full_spec.py:93:    from optionsr.sleeves.H2.raf_full.primary_model import score_frame
tests/sleeves/H2/test_weekly_wires_truncation.py:21:from optionsr.sleeves.H2.weekly_wires.features import FEATURE_COLUMNS, compute_features
tests/sleeves/H2/test_weekly_wires_truncation.py:22:from optionsr.sleeves.H2.weekly_wires.primary_model import compose_score
tests/sleeves/H2/test_weekly_wires_truncation.py:204:    import optionsr.sleeves.H2.weekly_wires.features as feat
tests/sleeves/H2/test_weekly_wires_components.py:19:from optionsr.sleeves.H2.weekly_wires.features import (
tests/sleeves/H2/test_weekly_wires_components.py:27:from optionsr.sleeves.H2.weekly_wires.primary_model import compose_score
tests/sleeves/H3/test_squeeze_ultra_e2e.py:3:The REAL pre-registered spec (sleeves/H3/squeeze_ultra/spec.yaml — since
tests/sleeves/H3/test_squeeze_ultra_e2e.py:31:from optionsr.sleeves.H3.squeeze_ultra.primary_model import score_frame
tests/sleeves/H3/test_squeeze_ultra_e2e.py:34:_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml"
tests/sleeves/H3/test_squeeze_ultra_spec.py:4:copy under ``feature_registry/strategy_charter_v2/H3/`` is byte-identical and
tests/sleeves/H3/test_squeeze_ultra_spec.py:19:from optionsr.sleeves.H3.squeeze_ultra.primary_model import SCORE_COLUMNS, WEIGHTS
tests/sleeves/H3/test_squeeze_ultra_spec.py:23:_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml"
tests/sleeves/H3/test_squeeze_ultra_spec.py:24:_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml"
tests/sleeves/H3/test_squeeze_ultra_spec.py:31:    assert spec.book == "H3"
tests/sleeves/H3/test_squeeze_ultra_spec.py:69:        if m and m.group(2).endswith("strategy_charter_v2/H3/squeeze_ultra.yaml"):
tests/sleeves/H3/test_squeeze_ultra_spec.py:95:    from optionsr.sleeves.H3.squeeze_ultra.primary_model import score_frame
tests/sleeves/H3/test_squeeze_ultra_components.py:15:from optionsr.sleeves.H3.squeeze_ultra.features import (
tests/sleeves/H3/test_squeeze_ultra_components.py:22:from optionsr.sleeves.H3.squeeze_ultra.primary_model import compose_score
tests/sleeves/H3/test_squeeze_ultra_truncation.py:20:from optionsr.sleeves.H3.squeeze_ultra.features import FEATURE_COLUMNS, compute_features
tests/sleeves/H3/test_squeeze_ultra_truncation.py:21:from optionsr.sleeves.H3.squeeze_ultra.primary_model import compose_score
tests/sleeves/test_spec.py:28:    "book": "H1",
tests/sleeves/test_spec.py:51:    assert spec.book == "H1"
tests/sleeves/test_spec.py:59:        spec.book = "H2"  # type: ignore[misc]
tests/sleeves/test_spec.py:200:    for book in ("H0", "H1", "H2", "H3"):
tests/sleeves/S_FLOW_meta/test_model.py:21:from optionsr.sleeves.S_FLOW_meta.model import SFlowMetaModel
tests/sleeves/S_FLOW_meta/conftest.py:1:"""Synthetic fixtures for S_FLOW_meta integration tests (PR-M).
tests/sleeves/S_FLOW_meta/test_integration.py:1:"""End-to-end integration tests for S_FLOW_meta (PR-M).
tests/sleeves/S_FLOW_meta/test_integration.py:30:from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel, resolve_all_s_flow_eligible
tests/sleeves/S_FLOW_meta/test_integration.py:250:        sleeve="S_FLOW_meta",
tests/sleeves/S_FLOW_meta/test_integration.py:258:    assert ship_report.sleeve == "S_FLOW_meta"
tests/sleeves/A/test_debit_vertical_sim.py:16:from optionsr.sleeves.A.debit_vertical_sim import (
tests/sleeves/A/test_beta_alpha.py:8:from optionsr.sleeves.A.beta_alpha import (
tests/sleeves/A/test_new_sims_smoke.py:19:from optionsr.sleeves.A.call_credit_vertical_sim import (
tests/sleeves/A/test_new_sims_smoke.py:23:from optionsr.sleeves.A.long_call_sim import LongCallSimSkip, simulate_long_call_pnl
tests/sleeves/A/test_new_sims_smoke.py:24:from optionsr.sleeves.A.long_put_sim import LongPutSimSkip, simulate_long_put_pnl
tests/sleeves/A/test_new_sims_smoke.py:25:from optionsr.sleeves.A.put_credit_vertical_sim import (
tests/sleeves/A/test_new_sims_smoke.py:29:from optionsr.sleeves.A.put_debit_vertical_sim import (
tests/sleeves/A/test_campaign.py:8:from optionsr.sleeves.A.campaign import (
tests/sleeves/A/test_campaign.py:43:    assert res.name == "H0_baseline"
tests/sleeves/A/test_campaign.py:56:        "H1_test", feats, win, ret, _events(n), trial_count=2, compute_importance=False
tests/sleeves/A/test_campaign.py:58:    assert res.name == "H1_test"
tests/sleeves/A/test_events.py:8:from optionsr.sleeves.A.events import attach_triple_barrier_exits, compute_bull_onset_events
tests/sleeves/A/test_meta_labeler.py:8:from optionsr.sleeves.A.meta_labeler import SleeveAMetaLabeler
tests/scripts/conftest.py:2:chain helpers from tests/sleeves/S_FLOW_meta/conftest.py.
tests/scripts/conftest.py:16:from tests.sleeves.S_FLOW_meta.conftest import (
tests/scripts/test_compute_ship_metrics.py:73:            "S_FLOW_meta",
tests/scripts/test_compute_ship_metrics.py:128:    assert payload["sleeve"] == "S_FLOW_meta"
tests/scripts/test_compute_ship_metrics.py:175:            "S_FLOW_meta",
tests/scripts/test_compute_ship_metrics.py:215:            "S_FLOW_meta",
tests/registry/test_promote.py:436:_H1 = "74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6"
tests/registry/test_promote.py:437:_H2 = "f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4"
tests/registry/test_promote.py:438:_H3 = "67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67"
tests/registry/test_promote.py:557:                f"model.joblib={_H1}",
tests/registry/test_promote.py:558:                f"model.joblib={_H2}",
tests/registry/test_promote.py:570:        promote_mod._validate_artifact_sha256([f"sub/model.joblib={_H1}"])
tests/registry/test_promote.py:582:        "hmm.pkl": _H1,
tests/registry/test_promote.py:583:        "lightgbm.txt": _H2,
tests/registry/test_promote.py:584:        "standardizer.pkl": _H3,
tests/registry/test_promote.py:600:    assert entry["artifact_sha256"]["hmm.pkl"] == _H1
tests/registry/test_promote.py:601:    assert entry["artifact_sha256"]["lightgbm.txt"] == _H2
tests/registry/test_promote.py:602:    assert entry["artifact_sha256"]["standardizer.pkl"] == _H3
tests/registry/test_promote.py:710:        artifact_sha256={"hmm.pkl": _H1, "lightgbm.txt": _H2},
tests/registry/test_promote.py:728:        artifact_sha256={"standardizer.pkl": _H3},
tests/registry/test_promote.py:734:    assert after["artifact_sha256"]["standardizer.pkl"] == _H3
tests/registry/test_promote.py:736:    assert after["artifact_sha256"]["hmm.pkl"] == _H1
tests/registry/test_promote.py:737:    assert after["artifact_sha256"]["lightgbm.txt"] == _H2
tests/registry/test_promote.py:861:        f"      a.pkl: {_H1}\n"
tests/registry/test_promote.py:862:        f"      b.pkl: {_H2}\n"
tests/registry/test_promote.py:889:        artifact_sha256={"a.pkl": _H3, "c.pkl": _H3},
tests/registry/test_promote.py:894:    assert sha["a.pkl"] == _H3  # updated
tests/registry/test_promote.py:895:    assert sha["b.pkl"] == _H2  # preserved (not mentioned)
tests/registry/test_promote.py:896:    assert sha["c.pkl"] == _H3  # new
tests/registry/test_promote.py:1007:        artifact_sha256={"extra.pkl": _H3},
tests/registry/test_promote.py:1017:            f"extra.pkl={_H3}",
tests/registry/test_promote.py:1127:        artifact_sha256={"hmm.pkl": _H1},
tests/registry/test_promote.py:1223:        artifact_sha256={"hmm.pkl": _H1},
tests/data/test_secret_scan.py:23:_FAKE_AKIA = "AKIA" + "ABCDEFGH12345678"
docs/design/phase8.md:84:**Status: PARTIAL.** Directories exist for `A`, `A2`, `A_195`, `B1`, `B3`, `D`, `I39`, `I78`, `M`, `MR`, `QB`, `_0DTE`, `_regime` — but these are **strategy** sleeves (consumers), not signal sleeves. Phase 8 ships the *meta-labeler*, which is a per-signal-sleeve concept, not a per-strategy-sleeve concept. The `ship-rule.yml` "detect which sleeves changed" step currently scans `src/optionsr/sleeves/*/` — Phase 8 must extend this to also scan `src/optionsr/signals/*/`, or pivot the meta-labeler under `src/optionsr/sleeves/`. **Recommended: ship the meta-labeler under `src/optionsr/sleeves/` per signal sleeve (e.g. `sleeves/S_FLOW_meta/`), so `ship-rule.yml`'s existing sleeve discovery works unchanged.**
docs/design/phase8.md:96:| `src/optionsr/sleeves/S_<X>_meta/__init__.py`     | One meta-labeler per signal sleeve (proof-of-concept: `S_FLOW_meta` only in Phase 8) |
docs/design/phase8.md:104:| `tests/sleeves/S_FLOW_meta/test_model.py`         | Meta-labeler fits & scores on a synthetic fixture |
docs/design/phase8.md:170:  "sleeve": "S_FLOW_meta",
docs/design/phase8.md:550:    # _meta suffix because the meta-labeler lives in sleeves/S_FLOW_meta/ even when triggered by signals/S_FLOW/ changes
docs/design/phase8.md:559:## 10. The proof-of-concept meta-labeler — `src/optionsr/sleeves/S_FLOW_meta/`
docs/design/phase8.md:615:| **PR-M** | S_FLOW_meta sleeve | `sleeves/S_FLOW_meta/*`, `tests/sleeves/S_FLOW_meta/*` | Yes — but ship-rule is still a no-op until PR-N lands the CLI |
docs/design/phase8.md:652:optionsr.sleeves.S_FLOW_meta CAN import from:
docs/design/phase8.md:675:3. **Universe scope for PR-M.** ✅ **Full 113-ticker universe**, filtered by `signal_eligibility_defaults` from `config/universe.yaml`. For S_FLOW this is ~99 eligible tickers (excludes optionsrr_macro and optionsrr_index_vol buckets). The `ALL_S_FLOW_ELIGIBLE` resolver in `sleeves/S_FLOW_meta/config.yaml` does this lookup.

## Guild files exact
src/optionsr/agents/swarm/queue.py:12:guild may claim its order.
src/optionsr/agents/swarm/queue.py:21:from optionsr.agents.swarm.work_order import Guild, WorkOrder
src/optionsr/agents/swarm/queue.py:26:    "GuildMismatchError",
src/optionsr/agents/swarm/queue.py:48:class GuildMismatchError(RuntimeError):
src/optionsr/agents/swarm/queue.py:49:    """A guild tried to claim a WorkOrder routed to a different guild."""
src/optionsr/agents/swarm/queue.py:101:    def peek(self, guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:102:        """The oldest still-``queued`` order (optionally for one guild), or None.
src/optionsr/agents/swarm/queue.py:114:            if guild is not None and wo.guild != guild:
src/optionsr/agents/swarm/queue.py:123:        """Atomically claim a queued order for ``owner`` (its guild).
src/optionsr/agents/swarm/queue.py:125:        Raises :class:`GuildMismatchError` if ``owner`` is not the order's guild,
src/optionsr/agents/swarm/queue.py:130:        if owner != wo.guild:
src/optionsr/agents/swarm/queue.py:131:            raise GuildMismatchError(
src/optionsr/agents/swarm/queue.py:132:                f"{owner!r} may not claim WorkOrder {work_order_id} routed to {wo.guild!r}"
src/optionsr/agents/swarm/queue.py:163:        A guild that hits an allow-list wall self-reports here with a
src/optionsr/agents/swarm/queue.py:164:        ``requires_other_guild`` reason rather than touching foreign paths.
src/optionsr/agents/swarm/queue.py:184:def peek(guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:185:    return _DEFAULT.peek(guild)
src/optionsr/agents/swarm/dispatch.py:3:Polls the WorkOrder queue and spawns a Lead for each unclaimed order whose guild
src/optionsr/agents/swarm/dispatch.py:4:is free (≤ 1 Lead per guild). Everything is logged to
src/optionsr/agents/swarm/dispatch.py:25:from optionsr.agents.swarm.launcher import GuildBusyError, LeadInvocation, spawn_lead
src/optionsr/agents/swarm/dispatch.py:27:from optionsr.agents.swarm.work_order import GUILDS
src/optionsr/agents/swarm/dispatch.py:44:# Guild lock TTL: a lock older than this (in hours) is considered stale regardless
src/optionsr/agents/swarm/dispatch.py:77:    """Return True if the guild lock at *lock* is stale.
src/optionsr/agents/swarm/dispatch.py:123:def _guild_busy(
src/optionsr/agents/swarm/dispatch.py:124:    guild: str,
src/optionsr/agents/swarm/dispatch.py:130:    """Return True iff a live guild lock exists for *guild*.
src/optionsr/agents/swarm/dispatch.py:135:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/dispatch.py:153:                correlation_id=guild,
src/optionsr/agents/swarm/dispatch.py:154:                guild=guild,
src/optionsr/agents/swarm/dispatch.py:173:    """One dispatch pass: for each free guild, claim+spawn its oldest queued order.
src/optionsr/agents/swarm/dispatch.py:184:    for guild in GUILDS:
src/optionsr/agents/swarm/dispatch.py:185:        if _guild_busy(guild, lock_dir, log_path=log_path):
src/optionsr/agents/swarm/dispatch.py:187:        wo = q.peek(guild)
src/optionsr/agents/swarm/dispatch.py:191:            result = spawn(guild, wo.id, worktree_root=worktree_root, queue=q, dry_run=dry_run)
src/optionsr/agents/swarm/dispatch.py:192:        except GuildBusyError:
src/optionsr/agents/swarm/dispatch.py:196:            _log(f"{now} DRY dispatch {guild} {wo.id}: {result.command_preview()}", log_path)
src/optionsr/agents/swarm/dispatch.py:198:            _log(f"{now} dispatch {guild} {wo.id}", log_path)
src/optionsr/agents/swarm/__init__.py:5:works inside its own git worktree under a per-guild path allow-list (enforced by
src/optionsr/agents/swarm/__init__.py:6:``.claude/hooks/guild-check.sh``), and opens a PR — **never** self-merging.
src/optionsr/agents/swarm/__init__.py:9:launcher, and the guild-allow-list checker. Wiring the research loop to *emit*
src/optionsr/agents/swarm/__init__.py:24:from optionsr.agents.swarm.work_order import GUILDS, WorkOrder
src/optionsr/agents/swarm/__init__.py:27:    "GUILDS",
src/optionsr/agents/swarm/spawn.py:7:``ACTIVE_GUILD`` in the env, without creating a worktree or spawning anything.
src/optionsr/agents/swarm/spawn.py:42:        wo.guild,
src/optionsr/agents/swarm/spawn.py:57:        print(f"# env ACTIVE_GUILD={result.env.get('ACTIVE_GUILD')}")
src/optionsr/agents/swarm/spawn.py:61:    queue.claim(wo.id, wo.guild)
src/optionsr/agents/swarm/spawn.py:62:    print(f"spawned {wo.guild} Lead for {wo.id} (pid {result.pid})")
src/optionsr/agents/swarm/work_order.py:22:    "GUILDS",
src/optionsr/agents/swarm/work_order.py:23:    "Guild",
src/optionsr/agents/swarm/work_order.py:29:# The six swarm guild identities. lead-a/b/c are the Quants sub-leads (they share
src/optionsr/agents/swarm/work_order.py:31:# are the Devs leads. Mirrored in ``.claude/guild_allowlists.yaml``.
src/optionsr/agents/swarm/work_order.py:32:Guild = Literal["lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime"]
src/optionsr/agents/swarm/work_order.py:33:GUILDS: tuple[Guild, ...] = (
src/optionsr/agents/swarm/work_order.py:66:    """One unit of swarm work, routed to exactly one guild.
src/optionsr/agents/swarm/work_order.py:68:    ``owner_lead`` MUST equal ``guild`` (the lead that owns a guild *is* that
src/optionsr/agents/swarm/work_order.py:69:    guild for routing purposes); a mismatch is a construction error. ``result``
src/optionsr/agents/swarm/work_order.py:79:    guild: Guild
src/optionsr/agents/swarm/work_order.py:89:    def _owner_matches_guild(self) -> WorkOrder:
src/optionsr/agents/swarm/work_order.py:90:        if self.owner_lead != self.guild:
src/optionsr/agents/swarm/work_order.py:92:                f"owner_lead {self.owner_lead!r} must match guild {self.guild!r}"
src/optionsr/agents/swarm/work_order.py:103:        field, wrong type, or owner/guild mismatch."""
src/optionsr/agents/swarm/launcher.py:1:"""Spawn a guild Lead as an autonomous Claude Code subprocess.
src/optionsr/agents/swarm/launcher.py:4:- ``ACTIVE_GUILD`` exported (the guild hook reads it),
src/optionsr/agents/swarm/launcher.py:8:  self-merge", and the requires-other-guild escape hatch.
src/optionsr/agents/swarm/launcher.py:10:Concurrency: ≤ 1 Lead per guild (an ``O_EXCL`` lock under
src/optionsr/agents/swarm/launcher.py:11:``optionsr_logs/work_orders/_locks/<guild>.lock``).
src/optionsr/agents/swarm/launcher.py:28:from optionsr.agents.swarm.guild_check import load_allowlists
src/optionsr/agents/swarm/launcher.py:30:from optionsr.agents.swarm.work_order import GUILDS, WorkOrder
src/optionsr/agents/swarm/launcher.py:33:    "GuildBusyError",
src/optionsr/agents/swarm/launcher.py:41:_GUILD_HOOK = _REPO_ROOT / ".claude" / "hooks" / "guild-check.sh"
src/optionsr/agents/swarm/launcher.py:86:# the per-worktree guild-check.sh hook gates pre-commit/pre-push by allowlist,
src/optionsr/agents/swarm/launcher.py:91:class GuildBusyError(RuntimeError):
src/optionsr/agents/swarm/launcher.py:92:    """A Lead for this guild is already active (the guild lock is held)."""
src/optionsr/agents/swarm/launcher.py:99:    guild: str
src/optionsr/agents/swarm/launcher.py:110:        return f"ACTIVE_GUILD={self.env.get('ACTIVE_GUILD')} " + " ".join(shown)
src/optionsr/agents/swarm/launcher.py:113:def _guild_role(guild: str, allowlists: dict[str, dict[str, object]]) -> str:
src/optionsr/agents/swarm/launcher.py:114:    spec = allowlists.get(guild, {})
src/optionsr/agents/swarm/launcher.py:116:    return str(role) if role else guild
src/optionsr/agents/swarm/launcher.py:120:    guild: str, wo: WorkOrder, allowlists: dict[str, dict[str, object]] | None = None
src/optionsr/agents/swarm/launcher.py:122:    """The guild-pinning system prompt (A1.2 + the A1.4 no-merge clause)."""
src/optionsr/agents/swarm/launcher.py:124:    if guild not in al:
src/optionsr/agents/swarm/launcher.py:125:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:126:    spec = al[guild]
src/optionsr/agents/swarm/launcher.py:129:    role = _guild_role(guild, al)
src/optionsr/agents/swarm/launcher.py:134:            f"You are {guild} ({role}), an autonomous Lead in the OptionsRR build swarm.",
src/optionsr/agents/swarm/launcher.py:149:            f"   optionsr.agents.swarm.queue.fail({wo.id!r}, 'requires_other_guild: <path> -> <guild>')",
src/optionsr/agents/swarm/launcher.py:150:            "   and state which guild must take it.",
src/optionsr/agents/swarm/launcher.py:187:    guild: str,
src/optionsr/agents/swarm/launcher.py:199:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:200:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:201:    system_prompt = build_system_prompt(guild, wo, allowlists)
src/optionsr/agents/swarm/launcher.py:220:    env["ACTIVE_GUILD"] = guild  # the hook reads this
src/optionsr/agents/swarm/launcher.py:230:        guild=guild,
src/optionsr/agents/swarm/launcher.py:244:def _acquire_guild_lock(guild: str, lock_dir: Path, work_order_id: str = "") -> Path:
src/optionsr/agents/swarm/launcher.py:246:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/launcher.py:257:        raise GuildBusyError(f"a {guild} Lead is already active ({lock})") from exc
src/optionsr/agents/swarm/launcher.py:277:def _install_guild_hook(worktree: Path) -> None:
src/optionsr/agents/swarm/launcher.py:278:    """Install the guild hook as the worktree's pre-commit/pre-push (worktree-scoped).
src/optionsr/agents/swarm/launcher.py:289:        hook.write_text(f'#!/usr/bin/env bash\nexec "{_GUILD_HOOK}" {mode}\n', encoding="utf-8")
src/optionsr/agents/swarm/launcher.py:306:    guild: str,
src/optionsr/agents/swarm/launcher.py:320:    spawned); otherwise acquires the guild lock, creates the worktree, installs
src/optionsr/agents/swarm/launcher.py:323:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:324:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:328:    worktree = Path(worktree_root) / f"lead-{guild}-{short}"
src/optionsr/agents/swarm/launcher.py:329:    branch = f"lead/{guild}/{short}"
src/optionsr/agents/swarm/launcher.py:332:        guild,
src/optionsr/agents/swarm/launcher.py:343:    _acquire_guild_lock(guild, q.root / "_locks", wo.id)
src/optionsr/agents/swarm/launcher.py:345:    _install_guild_hook(worktree)
src/optionsr/agents/swarm/guild_check.py:1:"""Per-guild path allow-list enforcement (the swarm firewall).
src/optionsr/agents/swarm/guild_check.py:3:A spawned Lead runs with ``ACTIVE_GUILD`` set; ``.claude/hooks/guild-check.sh``
src/optionsr/agents/swarm/guild_check.py:8:**Closed-by-default:** a missing or unknown ``ACTIVE_GUILD`` is a hard fail. The
src/optionsr/agents/swarm/guild_check.py:14:    python -m optionsr.agents.swarm.guild_check [PATH ...]        # explicit paths
src/optionsr/agents/swarm/guild_check.py:15:    python -m optionsr.agents.swarm.guild_check --staged          # git diff --cached
src/optionsr/agents/swarm/guild_check.py:16:    python -m optionsr.agents.swarm.guild_check --push [BASE]      # vs origin/main
src/optionsr/agents/swarm/guild_check.py:18:Exit 0 = all changed paths allowed; exit 1 = a violation (or no/unknown guild).
src/optionsr/agents/swarm/guild_check.py:35:    "GuildAllowlists",
src/optionsr/agents/swarm/guild_check.py:42:# repo root = .../<repo>/src/optionsr/agents/swarm/guild_check.py -> parents[4]
src/optionsr/agents/swarm/guild_check.py:45:GuildAllowlists = dict[str, dict[str, Any]]
src/optionsr/agents/swarm/guild_check.py:49:    env = os.environ.get("GUILD_ALLOWLISTS")
src/optionsr/agents/swarm/guild_check.py:52:    return _REPO_ROOT / ".claude" / "guild_allowlists.yaml"
src/optionsr/agents/swarm/guild_check.py:56:def _load_cached(path_str: str) -> GuildAllowlists:
src/optionsr/agents/swarm/guild_check.py:58:    guilds = data.get("guilds", {})
src/optionsr/agents/swarm/guild_check.py:59:    if not isinstance(guilds, dict):
src/optionsr/agents/swarm/guild_check.py:60:        raise ValueError(f"{path_str}: top-level 'guilds' mapping missing or malformed")
src/optionsr/agents/swarm/guild_check.py:61:    return guilds
src/optionsr/agents/swarm/guild_check.py:64:def load_allowlists(path: Path | str | None = None) -> GuildAllowlists:
src/optionsr/agents/swarm/guild_check.py:65:    """Load and cache the guild → {allow, deny, carveouts} mapping."""
src/optionsr/agents/swarm/guild_check.py:98:def is_allowed(path: str, guild_spec: dict[str, Any]) -> bool:
src/optionsr/agents/swarm/guild_check.py:100:    allow = list(guild_spec.get("allow", [])) + list(guild_spec.get("carveouts", []))
src/optionsr/agents/swarm/guild_check.py:101:    deny = list(guild_spec.get("deny", []))
src/optionsr/agents/swarm/guild_check.py:108:    guild: str, paths: list[str], allowlists: GuildAllowlists | None = None
src/optionsr/agents/swarm/guild_check.py:110:    """Return the subset of ``paths`` the ``guild`` may NOT write. Raises
src/optionsr/agents/swarm/guild_check.py:111:    ``KeyError`` for an unknown guild (the caller maps that to a hard fail)."""
src/optionsr/agents/swarm/guild_check.py:113:    if guild not in al:
src/optionsr/agents/swarm/guild_check.py:114:        raise KeyError(guild)
src/optionsr/agents/swarm/guild_check.py:115:    spec = al[guild]
src/optionsr/agents/swarm/guild_check.py:129:    parser = argparse.ArgumentParser(prog="guild-check", description=__doc__)
src/optionsr/agents/swarm/guild_check.py:134:    parser.add_argument("--allowlists", default=None, help="override guild_allowlists.yaml path")
src/optionsr/agents/swarm/guild_check.py:137:    guild = os.environ.get("ACTIVE_GUILD", "").strip()
src/optionsr/agents/swarm/guild_check.py:138:    if not guild:
src/optionsr/agents/swarm/guild_check.py:139:        print("BLOCKED: ACTIVE_GUILD not set (closed-by-default)", file=sys.stderr)
src/optionsr/agents/swarm/guild_check.py:143:    if guild not in allowlists:
src/optionsr/agents/swarm/guild_check.py:145:            f"BLOCKED: ACTIVE_GUILD={guild} is not a known guild (closed-by-default)",
src/optionsr/agents/swarm/guild_check.py:155:    bad = violations_for(guild, paths, allowlists)
src/optionsr/agents/swarm/guild_check.py:158:            print(f"BLOCKED: guild={guild} attempted to write {p}", file=sys.stderr)
src/optionsr/agents/swarm/queue.py:12:guild may claim its order.
src/optionsr/agents/swarm/queue.py:21:from optionsr.agents.swarm.work_order import Guild, WorkOrder
src/optionsr/agents/swarm/queue.py:26:    "GuildMismatchError",
src/optionsr/agents/swarm/queue.py:48:class GuildMismatchError(RuntimeError):
src/optionsr/agents/swarm/queue.py:49:    """A guild tried to claim a WorkOrder routed to a different guild."""
src/optionsr/agents/swarm/queue.py:101:    def peek(self, guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:102:        """The oldest still-``queued`` order (optionally for one guild), or None.
src/optionsr/agents/swarm/queue.py:114:            if guild is not None and wo.guild != guild:
src/optionsr/agents/swarm/queue.py:123:        """Atomically claim a queued order for ``owner`` (its guild).
src/optionsr/agents/swarm/queue.py:125:        Raises :class:`GuildMismatchError` if ``owner`` is not the order's guild,
src/optionsr/agents/swarm/queue.py:130:        if owner != wo.guild:
src/optionsr/agents/swarm/queue.py:131:            raise GuildMismatchError(
src/optionsr/agents/swarm/queue.py:132:                f"{owner!r} may not claim WorkOrder {work_order_id} routed to {wo.guild!r}"
src/optionsr/agents/swarm/queue.py:163:        A guild that hits an allow-list wall self-reports here with a
src/optionsr/agents/swarm/queue.py:164:        ``requires_other_guild`` reason rather than touching foreign paths.
src/optionsr/agents/swarm/queue.py:184:def peek(guild: Guild | None = None) -> WorkOrder | None:
src/optionsr/agents/swarm/queue.py:185:    return _DEFAULT.peek(guild)
src/optionsr/agents/swarm/dispatch.py:3:Polls the WorkOrder queue and spawns a Lead for each unclaimed order whose guild
src/optionsr/agents/swarm/dispatch.py:4:is free (≤ 1 Lead per guild). Everything is logged to
src/optionsr/agents/swarm/dispatch.py:25:from optionsr.agents.swarm.launcher import GuildBusyError, LeadInvocation, spawn_lead
src/optionsr/agents/swarm/dispatch.py:27:from optionsr.agents.swarm.work_order import GUILDS
src/optionsr/agents/swarm/dispatch.py:44:# Guild lock TTL: a lock older than this (in hours) is considered stale regardless
src/optionsr/agents/swarm/dispatch.py:77:    """Return True if the guild lock at *lock* is stale.
src/optionsr/agents/swarm/dispatch.py:123:def _guild_busy(
src/optionsr/agents/swarm/dispatch.py:124:    guild: str,
src/optionsr/agents/swarm/dispatch.py:130:    """Return True iff a live guild lock exists for *guild*.
src/optionsr/agents/swarm/dispatch.py:135:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/dispatch.py:153:                correlation_id=guild,
src/optionsr/agents/swarm/dispatch.py:154:                guild=guild,
src/optionsr/agents/swarm/dispatch.py:173:    """One dispatch pass: for each free guild, claim+spawn its oldest queued order.
src/optionsr/agents/swarm/dispatch.py:184:    for guild in GUILDS:
src/optionsr/agents/swarm/dispatch.py:185:        if _guild_busy(guild, lock_dir, log_path=log_path):
src/optionsr/agents/swarm/dispatch.py:187:        wo = q.peek(guild)
src/optionsr/agents/swarm/dispatch.py:191:            result = spawn(guild, wo.id, worktree_root=worktree_root, queue=q, dry_run=dry_run)
src/optionsr/agents/swarm/dispatch.py:192:        except GuildBusyError:
src/optionsr/agents/swarm/dispatch.py:196:            _log(f"{now} DRY dispatch {guild} {wo.id}: {result.command_preview()}", log_path)
src/optionsr/agents/swarm/dispatch.py:198:            _log(f"{now} dispatch {guild} {wo.id}", log_path)
src/optionsr/agents/swarm/__init__.py:5:works inside its own git worktree under a per-guild path allow-list (enforced by
src/optionsr/agents/swarm/__init__.py:6:``.claude/hooks/guild-check.sh``), and opens a PR — **never** self-merging.
src/optionsr/agents/swarm/__init__.py:9:launcher, and the guild-allow-list checker. Wiring the research loop to *emit*
src/optionsr/agents/swarm/__init__.py:24:from optionsr.agents.swarm.work_order import GUILDS, WorkOrder
src/optionsr/agents/swarm/__init__.py:27:    "GUILDS",
src/optionsr/agents/swarm/spawn.py:7:``ACTIVE_GUILD`` in the env, without creating a worktree or spawning anything.
src/optionsr/agents/swarm/spawn.py:42:        wo.guild,
src/optionsr/agents/swarm/spawn.py:57:        print(f"# env ACTIVE_GUILD={result.env.get('ACTIVE_GUILD')}")
src/optionsr/agents/swarm/spawn.py:61:    queue.claim(wo.id, wo.guild)
src/optionsr/agents/swarm/spawn.py:62:    print(f"spawned {wo.guild} Lead for {wo.id} (pid {result.pid})")
src/optionsr/agents/swarm/work_order.py:22:    "GUILDS",
src/optionsr/agents/swarm/work_order.py:23:    "Guild",
src/optionsr/agents/swarm/work_order.py:29:# The six swarm guild identities. lead-a/b/c are the Quants sub-leads (they share
src/optionsr/agents/swarm/work_order.py:31:# are the Devs leads. Mirrored in ``.claude/guild_allowlists.yaml``.
src/optionsr/agents/swarm/work_order.py:32:Guild = Literal["lead-a", "lead-b", "lead-c", "lead-platform", "lead-infra", "lead-runtime"]
src/optionsr/agents/swarm/work_order.py:33:GUILDS: tuple[Guild, ...] = (
src/optionsr/agents/swarm/work_order.py:66:    """One unit of swarm work, routed to exactly one guild.
src/optionsr/agents/swarm/work_order.py:68:    ``owner_lead`` MUST equal ``guild`` (the lead that owns a guild *is* that
src/optionsr/agents/swarm/work_order.py:69:    guild for routing purposes); a mismatch is a construction error. ``result``
src/optionsr/agents/swarm/work_order.py:79:    guild: Guild
src/optionsr/agents/swarm/work_order.py:89:    def _owner_matches_guild(self) -> WorkOrder:
src/optionsr/agents/swarm/work_order.py:90:        if self.owner_lead != self.guild:
src/optionsr/agents/swarm/work_order.py:92:                f"owner_lead {self.owner_lead!r} must match guild {self.guild!r}"
src/optionsr/agents/swarm/work_order.py:103:        field, wrong type, or owner/guild mismatch."""
src/optionsr/agents/swarm/launcher.py:1:"""Spawn a guild Lead as an autonomous Claude Code subprocess.
src/optionsr/agents/swarm/launcher.py:4:- ``ACTIVE_GUILD`` exported (the guild hook reads it),
src/optionsr/agents/swarm/launcher.py:8:  self-merge", and the requires-other-guild escape hatch.
src/optionsr/agents/swarm/launcher.py:10:Concurrency: ≤ 1 Lead per guild (an ``O_EXCL`` lock under
src/optionsr/agents/swarm/launcher.py:11:``optionsr_logs/work_orders/_locks/<guild>.lock``).
src/optionsr/agents/swarm/launcher.py:28:from optionsr.agents.swarm.guild_check import load_allowlists
src/optionsr/agents/swarm/launcher.py:30:from optionsr.agents.swarm.work_order import GUILDS, WorkOrder
src/optionsr/agents/swarm/launcher.py:33:    "GuildBusyError",
src/optionsr/agents/swarm/launcher.py:41:_GUILD_HOOK = _REPO_ROOT / ".claude" / "hooks" / "guild-check.sh"
src/optionsr/agents/swarm/launcher.py:86:# the per-worktree guild-check.sh hook gates pre-commit/pre-push by allowlist,
src/optionsr/agents/swarm/launcher.py:91:class GuildBusyError(RuntimeError):
src/optionsr/agents/swarm/launcher.py:92:    """A Lead for this guild is already active (the guild lock is held)."""
src/optionsr/agents/swarm/launcher.py:99:    guild: str
src/optionsr/agents/swarm/launcher.py:110:        return f"ACTIVE_GUILD={self.env.get('ACTIVE_GUILD')} " + " ".join(shown)
src/optionsr/agents/swarm/launcher.py:113:def _guild_role(guild: str, allowlists: dict[str, dict[str, object]]) -> str:
src/optionsr/agents/swarm/launcher.py:114:    spec = allowlists.get(guild, {})
src/optionsr/agents/swarm/launcher.py:116:    return str(role) if role else guild
src/optionsr/agents/swarm/launcher.py:120:    guild: str, wo: WorkOrder, allowlists: dict[str, dict[str, object]] | None = None
src/optionsr/agents/swarm/launcher.py:122:    """The guild-pinning system prompt (A1.2 + the A1.4 no-merge clause)."""
src/optionsr/agents/swarm/launcher.py:124:    if guild not in al:
src/optionsr/agents/swarm/launcher.py:125:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:126:    spec = al[guild]
src/optionsr/agents/swarm/launcher.py:129:    role = _guild_role(guild, al)
src/optionsr/agents/swarm/launcher.py:134:            f"You are {guild} ({role}), an autonomous Lead in the OptionsRR build swarm.",
src/optionsr/agents/swarm/launcher.py:149:            f"   optionsr.agents.swarm.queue.fail({wo.id!r}, 'requires_other_guild: <path> -> <guild>')",
src/optionsr/agents/swarm/launcher.py:150:            "   and state which guild must take it.",
src/optionsr/agents/swarm/launcher.py:187:    guild: str,
src/optionsr/agents/swarm/launcher.py:199:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:200:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:201:    system_prompt = build_system_prompt(guild, wo, allowlists)
src/optionsr/agents/swarm/launcher.py:220:    env["ACTIVE_GUILD"] = guild  # the hook reads this
src/optionsr/agents/swarm/launcher.py:230:        guild=guild,
src/optionsr/agents/swarm/launcher.py:244:def _acquire_guild_lock(guild: str, lock_dir: Path, work_order_id: str = "") -> Path:
src/optionsr/agents/swarm/launcher.py:246:    lock = lock_dir / f"{guild}.lock"
src/optionsr/agents/swarm/launcher.py:257:        raise GuildBusyError(f"a {guild} Lead is already active ({lock})") from exc
src/optionsr/agents/swarm/launcher.py:277:def _install_guild_hook(worktree: Path) -> None:
src/optionsr/agents/swarm/launcher.py:278:    """Install the guild hook as the worktree's pre-commit/pre-push (worktree-scoped).
src/optionsr/agents/swarm/launcher.py:289:        hook.write_text(f'#!/usr/bin/env bash\nexec "{_GUILD_HOOK}" {mode}\n', encoding="utf-8")
src/optionsr/agents/swarm/launcher.py:306:    guild: str,
src/optionsr/agents/swarm/launcher.py:320:    spawned); otherwise acquires the guild lock, creates the worktree, installs
src/optionsr/agents/swarm/launcher.py:323:    if guild not in GUILDS:
src/optionsr/agents/swarm/launcher.py:324:        raise KeyError(f"unknown guild {guild!r}")
src/optionsr/agents/swarm/launcher.py:328:    worktree = Path(worktree_root) / f"lead-{guild}-{short}"
src/optionsr/agents/swarm/launcher.py:329:    branch = f"lead/{guild}/{short}"
src/optionsr/agents/swarm/launcher.py:332:        guild,
src/optionsr/agents/swarm/launcher.py:343:    _acquire_guild_lock(guild, q.root / "_locks", wo.id)
src/optionsr/agents/swarm/launcher.py:345:    _install_guild_hook(worktree)
src/optionsr/agents/swarm/guild_check.py:1:"""Per-guild path allow-list enforcement (the swarm firewall).
src/optionsr/agents/swarm/guild_check.py:3:A spawned Lead runs with ``ACTIVE_GUILD`` set; ``.claude/hooks/guild-check.sh``
src/optionsr/agents/swarm/guild_check.py:8:**Closed-by-default:** a missing or unknown ``ACTIVE_GUILD`` is a hard fail. The
src/optionsr/agents/swarm/guild_check.py:14:    python -m optionsr.agents.swarm.guild_check [PATH ...]        # explicit paths
src/optionsr/agents/swarm/guild_check.py:15:    python -m optionsr.agents.swarm.guild_check --staged          # git diff --cached
src/optionsr/agents/swarm/guild_check.py:16:    python -m optionsr.agents.swarm.guild_check --push [BASE]      # vs origin/main
src/optionsr/agents/swarm/guild_check.py:18:Exit 0 = all changed paths allowed; exit 1 = a violation (or no/unknown guild).
src/optionsr/agents/swarm/guild_check.py:35:    "GuildAllowlists",
src/optionsr/agents/swarm/guild_check.py:42:# repo root = .../<repo>/src/optionsr/agents/swarm/guild_check.py -> parents[4]
src/optionsr/agents/swarm/guild_check.py:45:GuildAllowlists = dict[str, dict[str, Any]]
src/optionsr/agents/swarm/guild_check.py:49:    env = os.environ.get("GUILD_ALLOWLISTS")
src/optionsr/agents/swarm/guild_check.py:52:    return _REPO_ROOT / ".claude" / "guild_allowlists.yaml"
src/optionsr/agents/swarm/guild_check.py:56:def _load_cached(path_str: str) -> GuildAllowlists:
src/optionsr/agents/swarm/guild_check.py:58:    guilds = data.get("guilds", {})
src/optionsr/agents/swarm/guild_check.py:59:    if not isinstance(guilds, dict):
src/optionsr/agents/swarm/guild_check.py:60:        raise ValueError(f"{path_str}: top-level 'guilds' mapping missing or malformed")
src/optionsr/agents/swarm/guild_check.py:61:    return guilds
src/optionsr/agents/swarm/guild_check.py:64:def load_allowlists(path: Path | str | None = None) -> GuildAllowlists:
src/optionsr/agents/swarm/guild_check.py:65:    """Load and cache the guild → {allow, deny, carveouts} mapping."""
src/optionsr/agents/swarm/guild_check.py:98:def is_allowed(path: str, guild_spec: dict[str, Any]) -> bool:
src/optionsr/agents/swarm/guild_check.py:100:    allow = list(guild_spec.get("allow", [])) + list(guild_spec.get("carveouts", []))
src/optionsr/agents/swarm/guild_check.py:101:    deny = list(guild_spec.get("deny", []))
src/optionsr/agents/swarm/guild_check.py:108:    guild: str, paths: list[str], allowlists: GuildAllowlists | None = None
src/optionsr/agents/swarm/guild_check.py:110:    """Return the subset of ``paths`` the ``guild`` may NOT write. Raises
src/optionsr/agents/swarm/guild_check.py:111:    ``KeyError`` for an unknown guild (the caller maps that to a hard fail)."""
src/optionsr/agents/swarm/guild_check.py:113:    if guild not in al:
src/optionsr/agents/swarm/guild_check.py:114:        raise KeyError(guild)
src/optionsr/agents/swarm/guild_check.py:115:    spec = al[guild]
src/optionsr/agents/swarm/guild_check.py:129:    parser = argparse.ArgumentParser(prog="guild-check", description=__doc__)
src/optionsr/agents/swarm/guild_check.py:134:    parser.add_argument("--allowlists", default=None, help="override guild_allowlists.yaml path")
src/optionsr/agents/swarm/guild_check.py:137:    guild = os.environ.get("ACTIVE_GUILD", "").strip()
src/optionsr/agents/swarm/guild_check.py:138:    if not guild:
src/optionsr/agents/swarm/guild_check.py:139:        print("BLOCKED: ACTIVE_GUILD not set (closed-by-default)", file=sys.stderr)
src/optionsr/agents/swarm/guild_check.py:143:    if guild not in allowlists:
src/optionsr/agents/swarm/guild_check.py:145:            f"BLOCKED: ACTIVE_GUILD={guild} is not a known guild (closed-by-default)",
src/optionsr/agents/swarm/guild_check.py:155:    bad = violations_for(guild, paths, allowlists)
src/optionsr/agents/swarm/guild_check.py:158:            print(f"BLOCKED: guild={guild} attempted to write {p}", file=sys.stderr)
src/optionsr/agents/monitor.py:66:    ``agents/`` can use ``isinstance`` checks without cross-guild contract
src/optionsr/agents/__init__.py:3:Public surface for the Devs Guild runtime nodes.  Cross-group contracts
config/universe.yaml:2:# Owner: Lead-Platform (Devs Guild)
.claude/guild_allowlists.yaml:1:# Machine-readable mirror of CLAUDE.md §Guild allow/deny — the per-guild path
.claude/guild_allowlists.yaml:2:# allow-lists the swarm hook (.claude/hooks/guild-check.sh) enforces.
.claude/guild_allowlists.yaml:17:# separately by the drift test); `tests/**` is a universal addition (every guild
.claude/guild_allowlists.yaml:20:guilds:
tests/swarm/test_dispatch.py:18:    _guild_busy,
tests/swarm/test_dispatch.py:52:def _enqueue(q: WorkOrderQueue, guild: str, created: str) -> WorkOrder:
tests/swarm/test_dispatch.py:55:        guild=guild,

## Strategy 005 files exact
feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml
feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml
tests/strategies/__pycache__/test_strategy_005_band_sensitivity.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_band_sensitivity_record.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_card_runtime_consistency.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_extractors.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_extractors.cpython-312.pyc
tests/strategies/__pycache__/test_strategy_005_gate_smoke.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_l1_features.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_live_panel.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_massive_loader.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_meta_labeler.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_orats_loader.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_primary_rule.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_primary_rule.cpython-312.pyc
tests/strategies/__pycache__/test_strategy_005_sensitivity_record.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_sensitivity_sweep.cpython-312-pytest-8.4.2.pyc
tests/strategies/__pycache__/test_strategy_005_training_matrix.cpython-312-pytest-8.4.2.pyc
tests/strategies/test_strategy_005_band_sensitivity.py
tests/strategies/test_strategy_005_band_sensitivity_record.py
tests/strategies/test_strategy_005_card_runtime_consistency.py
tests/strategies/test_strategy_005_extractors.py
tests/strategies/test_strategy_005_gate_smoke.py
tests/strategies/test_strategy_005_l1_features.py
tests/strategies/test_strategy_005_live_panel.py
tests/strategies/test_strategy_005_massive_loader.py
tests/strategies/test_strategy_005_meta_labeler.py
tests/strategies/test_strategy_005_orats_loader.py
tests/strategies/test_strategy_005_primary_rule.py
tests/strategies/test_strategy_005_sensitivity_record.py
tests/strategies/test_strategy_005_sensitivity_sweep.py
tests/strategies/test_strategy_005_training_matrix.py
scripts/eod_backtester_greenlight.py:3:Runs the strategy_005 AFML pipeline END-TO-END off the **EOD S3 research
scripts/eod_backtester_greenlight.py:5:the existing ``scripts/strategy_005/run_lock_018_gate.py --live`` runner uses —
scripts/eod_backtester_greenlight.py:36:pipeline (``simulate_iron_condor_pnl`` →
scripts/eod_backtester_greenlight.py:37:``build_training_matrix_from_iron_condor`` → ``walk_forward`` →
scripts/eod_backtester_greenlight.py:73:from optionsr.strategies.strategy_005_vrp_ic_index import (
scripts/eod_backtester_greenlight.py:78:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
scripts/eod_backtester_greenlight.py:79:    build_training_matrix_from_iron_condor,
scripts/eod_backtester_greenlight.py:81:from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
scripts/eod_backtester_greenlight.py:82:    simulate_iron_condor_pnl,
scripts/eod_backtester_greenlight.py:84:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
scripts/eod_backtester_greenlight.py:87:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
scripts/eod_backtester_greenlight.py:263:    Output (the contract ``simulate_iron_condor_pnl`` / ``_pick_*`` consume):
scripts/eod_backtester_greenlight.py:488:    pnl_df, skips_df = simulate_iron_condor_pnl(
scripts/eod_backtester_greenlight.py:532:    matrix = build_training_matrix_from_iron_condor(panel, trigger, pnl_df)
scripts/eod_backtester_greenlight.py:634:        label_name = "strategy_005_eod_greenlight_iron_condor"
scripts/eod_backtester_greenlight.py:658:            sleeve="strategy_005_vrp_ic_index",
scripts/eod_backtester_greenlight.py:667:    # Card grade for strategy_005 is triple-stack (triple_stack in card).
scripts/eod_backtester_greenlight.py:818:        "iron_condor_sim": {
scripts/eod_backtester_greenlight.py:876:                "skip_pct": results["iron_condor_sim"]["skip_pct"],
tests/strategies/test_strategy_005_live_panel.py:17:from optionsr.strategies.strategy_005_vrp_ic_index import live_panel
tests/strategies/test_strategy_005_live_panel.py:18:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_live_panel.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
tests/strategies/test_strategy_005_live_panel.py:25:from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
tests/strategies/test_strategy_005_extractors.py:132:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:153:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:169:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:187:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:205:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:224:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:239:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:259:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_extractors.py:279:    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel
tests/strategies/test_strategy_005_gate_smoke.py:3:Runs ``scripts/strategy_005/run_lock_018_gate.py --synthetic`` as a
tests/strategies/test_strategy_005_gate_smoke.py:26:_SCRIPT = _REPO_ROOT / "scripts" / "strategy_005" / "run_lock_018_gate.py"
tests/strategies/test_strategy_005_meta_labeler.py:8:from optionsr.strategies.strategy_005_vrp_ic_index import build_meta_labeler
tests/strategies/test_strategy_005_l1_features.py:1:"""Tests for ``strategy_005_vrp_ic_index.l1_features``.
tests/strategies/test_strategy_005_l1_features.py:15:from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
tests/strategies/test_strategy_005_band_sensitivity_record.py:11:from scripts.strategy_005.band_sensitivity_sweep import (
tests/strategies/test_strategy_005_training_matrix.py:12:from optionsr.strategies.strategy_005_vrp_ic_index import (
tests/strategies/test_strategy_005_training_matrix.py:16:from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:11:_CARD_PATH = _REPO_ROOT / "feature_registry" / "feature_cards" / "strategy_005_vrp_ic_index.yaml"
tests/strategies/test_strategy_005_card_runtime_consistency.py:21:    assert card["strategy_id"] == "strategy_005_vrp_ic_index"
tests/strategies/test_strategy_005_card_runtime_consistency.py:36:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:48:    from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
tests/strategies/test_strategy_005_card_runtime_consistency.py:57:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:67:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:78:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:88:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_card_runtime_consistency.py:99:    from optionsr.strategies.strategy_005_vrp_ic_index import primary_rule
tests/strategies/test_strategy_005_massive_loader.py:1:"""Tests for ``strategy_005_vrp_ic_index.massive_loader``.
tests/strategies/test_strategy_005_massive_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
tests/strategies/test_strategy_005_sensitivity_record.py:11:from scripts.strategy_005.sensitivity_sweep import (
tests/strategies/test_strategy_005_sensitivity_sweep.py:9:from scripts.strategy_005 import sensitivity_sweep as sweep
tests/strategies/test_strategy_005_sensitivity_sweep.py:10:from scripts.strategy_005.sensitivity_sweep import (
tests/strategies/test_strategy_005_sensitivity_sweep.py:116:    assert (tmp_path / "diagnostics" / f"strategy_005_vrp_sensitivity_{today}.json").is_file()
tests/strategies/test_strategy_005_orats_loader.py:21:from optionsr.strategies.strategy_005_vrp_ic_index import orats_loader
tests/strategies/test_strategy_005_orats_loader.py:22:from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
tests/strategies/test_strategy_005_orats_loader.py:23:    build_panels_for_strategy_005,
tests/strategies/test_strategy_005_orats_loader.py:147:def test_build_panels_for_strategy_005_shape(mock_orats, tmp_path: Path) -> None:
tests/strategies/test_strategy_005_orats_loader.py:151:    summaries, ivrank = build_panels_for_strategy_005(raw)
tests/strategies/test_strategy_005_orats_loader.py:168:    summ, iv = build_panels_for_strategy_005(pd.DataFrame())
tests/strategies/test_strategy_005_orats_loader.py:185:    summ, iv = build_panels_for_strategy_005(panel)
tests/strategies/test_strategy_005_primary_rule.py:37:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:49:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:61:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:72:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:83:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:93:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_primary_rule.py:110:    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule
tests/strategies/test_strategy_005_band_sensitivity.py:7:from scripts.strategy_005.band_sensitivity_sweep import (
feature_registry/strategy_charter/bucket_B_T1_summary.md:14:| 1 | strategy_005_vrp_ic_index | VRP-IC-Index | D | 1 | 1.0–1.4 | _(none)_ |
feature_registry/strategy_charter/bucket_B_T1_summary.md:29:- **ID:** strategy_005_vrp_ic_index  
feature_registry/strategy_charter/bucket_B_T1_summary.md:42:- **YAML:** `strategy_005_vrp_ic_index.yaml`
feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml:1:strategy_id: strategy_005_vrp_ic_index
feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml:164:#   See LOCK-026_strategy_005_deprecation.md.
feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml:2:# feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml (LOCK-023).
feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml:15:# optionsr_logs/decisions/LOCK-023_amendment_001_strategy_005_card_reconciliation.md
feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml:17:strategy_id: strategy_005_vrp_ic_index
feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml:57:# (optionsr_logs/decisions/LOCK-023_amendment_004_strategy_005_band_loosening.md),

## zero_dte files exact
docs/zero_dte/CAPTURE_SETUP.md
docs/zero_dte/CHART_LOADOUT.md
docs/zero_dte/DAILY_DRIVER.md
docs/zero_dte/DATA_FOUNDATION.md
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md
docs/zero_dte/EDGE_RESEARCH_CHARTER.md
docs/zero_dte/EXIT_PLAYBOOK.md
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md
docs/zero_dte/INDICATOR_SCOREBOARD.md
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md
scripts/zero_dte/__init__.py
scripts/zero_dte/__pycache__/capture_spx.cpython-312.pyc
scripts/zero_dte/__pycache__/generate_marketstate.cpython-312.pyc
scripts/zero_dte/__pycache__/generate_tos_levels.cpython-312.pyc
scripts/zero_dte/__pycache__/generate_trade_assistant.cpython-312.pyc
scripts/zero_dte/backfill_intraday.py
scripts/zero_dte/backfill_massive_intraday.py
scripts/zero_dte/capture_spx.py
scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist
scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist
scripts/zero_dte/generate_marketstate.py
scripts/zero_dte/generate_tos_levels.py
scripts/zero_dte/generate_trade_assistant.py
scripts/zero_dte/probe_massive.py
scripts/zero_dte/run_confluence_study.py
scripts/zero_dte/run_delta1_momcont_oos.py
scripts/zero_dte/run_excursion_exit.py
scripts/zero_dte/run_nearmiss_oos.py
scripts/zero_dte/run_scoreboard.py
scripts/zero_dte/run_signal_study.py
scripts/zero_dte/validate_pricer.py
scripts/zero_dte/verify_capture_fired.py
src/optionsr/sims/.DS_Store
src/optionsr/sims/__init__.py
src/optionsr/sims/__pycache__/__init__.cpython-312.pyc
src/optionsr/sims/__pycache__/__init__.cpython-314.pyc
src/optionsr/sims/__pycache__/zero_dte_costs.cpython-312.pyc
src/optionsr/sims/__pycache__/zero_dte_pricer.cpython-312.pyc
src/optionsr/sims/zero_dte_costs.py
src/optionsr/sims/zero_dte_pricer.py
src/optionsr/sims/zero_dte_study/__init__.py
src/optionsr/sims/zero_dte_study/__pycache__/__init__.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/__init__.cpython-314.pyc
src/optionsr/sims/zero_dte_study/__pycache__/confluence.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/confluence.cpython-314.pyc
src/optionsr/sims/zero_dte_study/__pycache__/excursion.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/nearmiss_oos.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/oos_trial.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/regime.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/scoreboard.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/stage_a.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/stage_b.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/structure_pnl.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/tier_f.cpython-312.pyc
src/optionsr/sims/zero_dte_study/__pycache__/triggers.cpython-312.pyc
src/optionsr/sims/zero_dte_study/confluence.py
src/optionsr/sims/zero_dte_study/excursion.py
src/optionsr/sims/zero_dte_study/nearmiss_oos.py
src/optionsr/sims/zero_dte_study/oos_trial.py
src/optionsr/sims/zero_dte_study/regime.py
src/optionsr/sims/zero_dte_study/scoreboard.py
src/optionsr/sims/zero_dte_study/stage_a.py
src/optionsr/sims/zero_dte_study/stage_b.py
src/optionsr/sims/zero_dte_study/structure_pnl.py
src/optionsr/sims/zero_dte_study/tier_f.py
src/optionsr/sims/zero_dte_study/triggers.py
tests/sims/__init__.py
tests/sims/__pycache__/__init__.cpython-312.pyc
tests/sims/__pycache__/test_zero_dte_costs.cpython-312-pytest-8.4.2.pyc
tests/sims/__pycache__/test_zero_dte_pricer.cpython-312-pytest-8.4.2.pyc
tests/sims/test_zero_dte_costs.py
tests/sims/test_zero_dte_pricer.py
tests/sims/zero_dte_study/__init__.py
tests/sims/zero_dte_study/__pycache__/__init__.cpython-312.pyc
tests/sims/zero_dte_study/__pycache__/test_confluence.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_excursion_exit.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_nearmiss_oos.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_no_handrolled_gates.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_no_handrolled_gates.cpython-312.pyc
tests/sims/zero_dte_study/__pycache__/test_oos_trial.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_scoreboard.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_stage_a.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_stage_b.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/__pycache__/test_tier_f.cpython-312-pytest-8.4.2.pyc
tests/sims/zero_dte_study/test_confluence.py
tests/sims/zero_dte_study/test_excursion_exit.py
tests/sims/zero_dte_study/test_nearmiss_oos.py
tests/sims/zero_dte_study/test_no_handrolled_gates.py
tests/sims/zero_dte_study/test_oos_trial.py
tests/sims/zero_dte_study/test_scoreboard.py
tests/sims/zero_dte_study/test_stage_a.py
tests/sims/zero_dte_study/test_stage_b.py
tests/sims/zero_dte_study/test_tier_f.py
src/optionsr/sims/__init__.py:1:"""0DTE / intraday option pricing-approximation sims (PR-0DTE-Data-Foundation)."""
src/optionsr/sims/zero_dte_pricer.py:1:"""SPX 0DTE pricing-approximation (PR-0DTE-Data-Foundation, instrument only).
src/optionsr/sims/zero_dte_pricer.py:3:Black-Scholes reprice of any SPX 0DTE leg / vertical / fly / condor at any
src/optionsr/sims/zero_dte_pricer.py:7:SPXW are **PM-settled** 0DTE options: they expire and cash-settle on the
src/optionsr/sims/zero_dte_pricer.py:15:forward-capture (``scripts/zero_dte/capture_spx.py``) has something to be
src/optionsr/sims/zero_dte_pricer.py:19:  snapshot and held CONSTANT through the session. Real 0DTE IV moves violently
src/optionsr/sims/zero_dte_pricer.py:31:``scripts/zero_dte/validate_pricer.py`` once captured chains accrue — it is NOT
src/optionsr/sims/zero_dte_pricer.py:191:    intraday 0DTE decay approximation.
src/optionsr/sims/zero_dte_pricer.py:207:    """Theoretical mid of a multi-leg SPX 0DTE structure at intraday ``now``.
src/optionsr/sims/zero_dte_costs.py:1:"""Spread-crossing cost model for the 0DTE study (pre-reg §8) — all Stage-B NET.
src/optionsr/sims/zero_dte_costs.py:4:captured ORATS/UW 0DTE chain snapshots (`data/capture/zero_dte/chain`), with a
src/optionsr/sims/zero_dte_costs.py:25:# Moneyness bin edges: ±3% of spot in 0.5% steps (SPX 0DTE strikes cluster here).
src/optionsr/sims/zero_dte_costs.py:55:    """Calibrate a :class:`CostModel` from a captured 0DTE chain snapshot.
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:3:FROZEN by ``optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md``
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:5:cells that survived FULL-GRID Bonferroni across 0DTE studies 1-2 yet were killed
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:41:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:50:from optionsr.sims.zero_dte_study.oos_trial import (
src/optionsr/sims/zero_dte_study/nearmiss_oos.py:54:from optionsr.sims.zero_dte_study.stage_a import run_stage_a
src/optionsr/sims/zero_dte_study/scoreboard.py:1:"""Indicator scoreboard for the 0DTE visual-trading package (DESCRIPTIVE only).
src/optionsr/sims/zero_dte_study/scoreboard.py:27:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/scoreboard.py:32:from optionsr.sims.zero_dte_study.regime import RegimeModel
src/optionsr/sims/zero_dte_study/scoreboard.py:33:from optionsr.sims.zero_dte_study.stage_a import WINDOWS
src/optionsr/sims/zero_dte_study/scoreboard.py:34:from optionsr.sims.zero_dte_study.triggers import (
src/optionsr/sims/zero_dte_study/regime.py:1:"""Pre-declared regime bins for the 0DTE visual-trading package (DESCRIPTIVE only).
src/optionsr/sims/zero_dte_study/triggers.py:1:"""Pre-registered trigger generation for the 0DTE signal study (Tier-H).
src/optionsr/sims/zero_dte_study/triggers.py:4:``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`` §5: for each
src/optionsr/sims/zero_dte_study/confluence.py:1:"""SPY-signal confluence engine for the second 0DTE study (Tier-H).
src/optionsr/sims/zero_dte_study/confluence.py:3:Pre-registration: ``optionsr_logs/decisions/ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md``.
src/optionsr/sims/zero_dte_study/confluence.py:33:from optionsr.sims.zero_dte_study.stage_a import WINDOWS, run_stage_a
src/optionsr/sims/zero_dte_study/confluence.py:34:from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers
src/optionsr/sims/zero_dte_study/confluence.py:36:LOGGER = logging.getLogger("optionsr.sims.zero_dte_study.confluence")
src/optionsr/sims/zero_dte_study/oos_trial.py:1:"""Out-of-sample confirmatory delta-1 trial engine (third 0DTE campaign).
src/optionsr/sims/zero_dte_study/oos_trial.py:3:FROZEN by ``optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md``
src/optionsr/sims/zero_dte_study/oos_trial.py:30:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/oos_trial.py:35:from optionsr.sims.zero_dte_study.stage_a import run_stage_a
src/optionsr/sims/zero_dte_study/oos_trial.py:36:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
src/optionsr/sims/zero_dte_study/structure_pnl.py:2:the operator's actual 0DTE structures (DESCRIPTIVE, NO predictive claims).
src/optionsr/sims/zero_dte_study/structure_pnl.py:4:Reuses the study-1 machinery ONLY (``zero_dte_pricer`` + ``zero_dte_costs`` + the 39
src/optionsr/sims/zero_dte_study/structure_pnl.py:22:from optionsr.sims.zero_dte_costs import (
src/optionsr/sims/zero_dte_study/structure_pnl.py:28:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure, year_fraction_to_close
src/optionsr/sims/zero_dte_study/structure_pnl.py:29:from optionsr.sims.zero_dte_study.stage_b import (
src/optionsr/sims/zero_dte_study/structure_pnl.py:37:_SMILE_CACHE = Path("data/cache/orats_0dte_smiles")
src/optionsr/sims/zero_dte_study/structure_pnl.py:86:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
src/optionsr/sims/zero_dte_study/structure_pnl.py:88:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
src/optionsr/sims/zero_dte_study/stage_a.py:1:"""Stage-A underlying screen for the 0DTE signal study (Tier-H).
src/optionsr/sims/zero_dte_study/stage_a.py:6:session close (0DTE — no overnight carry). The locked purged CPCV
src/optionsr/sims/zero_dte_study/stage_a.py:38:from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers
src/optionsr/sims/zero_dte_study/stage_a.py:85:    last_in_session)`` — 0DTE positions never carry past the 16:00 ET close.
src/optionsr/sims/zero_dte_study/__init__.py:1:"""SPX 0DTE pre-registered signal study (PR-0DTE-Signal-Study).
src/optionsr/sims/zero_dte_study/__init__.py:5:``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`` (committed
src/optionsr/sims/zero_dte_study/__init__.py:7:``ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md``. Reproduce with
src/optionsr/sims/zero_dte_study/__init__.py:8:``scripts/zero_dte/run_signal_study.py``.
src/optionsr/sims/zero_dte_study/__init__.py:11:from optionsr.sims.zero_dte_study.confluence import (
src/optionsr/sims/zero_dte_study/__init__.py:26:from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, StageACell, run_stage_a
src/optionsr/sims/zero_dte_study/__init__.py:27:from optionsr.sims.zero_dte_study.stage_b import (
src/optionsr/sims/zero_dte_study/__init__.py:34:from optionsr.sims.zero_dte_study.tier_f import (
src/optionsr/sims/zero_dte_study/__init__.py:40:from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers
src/optionsr/sims/zero_dte_study/excursion.py:1:"""Excursion & exit analysis for the 0DTE visual-trading package (DESCRIPTIVE only).
src/optionsr/sims/zero_dte_study/excursion.py:22:from optionsr.sims.zero_dte_study.regime import RegimeModel
src/optionsr/sims/zero_dte_study/excursion.py:23:from optionsr.sims.zero_dte_study.stage_a import WINDOWS
src/optionsr/sims/zero_dte_study/stage_b.py:1:"""Stage-B option-PnL evaluation for the 0DTE study (Tier-H, passers only).
src/optionsr/sims/zero_dte_study/stage_b.py:5:the **frozen prior-EOD ORATS smile** (`zero_dte_pricer`) + the spread-crossing
src/optionsr/sims/zero_dte_study/stage_b.py:11:and cached to ``data/cache/orats_0dte_smiles/`` (gitignored). `ORATS_BASE_URL` is
src/optionsr/sims/zero_dte_study/stage_b.py:27:from optionsr.sims.zero_dte_costs import CostModel
src/optionsr/sims/zero_dte_study/stage_b.py:28:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure, year_fraction_to_close
src/optionsr/sims/zero_dte_study/stage_b.py:30:_SMILE_CACHE = Path("data/cache/orats_0dte_smiles")
src/optionsr/sims/zero_dte_study/stage_b.py:31:_RATE = 0.04  # flat short-rate for BSM (0DTE — immaterial)
src/optionsr/sims/zero_dte_study/stage_b.py:53:    """Frozen prior-EOD ORATS smile for the 0DTE expiry ``expiry``.
src/optionsr/sims/zero_dte_study/tier_f.py:1:"""Tier-F FORWARD scoring harness for the SPX 0DTE signal study.
src/optionsr/sims/zero_dte_study/tier_f.py:3:PRE-REGISTRATION: ``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`` §13.
src/optionsr/sims/zero_dte_study/tier_f.py:18:    lines total / 0DTE-only / call / put; divergence vs price slope
src/optionsr/sims/zero_dte_study/tier_f.py:27:    Net 0DTE charm sign x time-of-day (14:30+ window highlighted).
src/optionsr/sims/zero_dte_study/tier_f.py:58:# CAPTURE-STORE NOTE: the capture store (scripts/zero_dte/capture_spx.py) does NOT
src/optionsr/sims/zero_dte_study/tier_f.py:73:    zero_dte: float | None  # None if is_0dte column absent
src/optionsr/sims/zero_dte_study/tier_f.py:199:            Optional columns: ``is_0dte`` (bool), ``right`` ('C'/'P').
src/optionsr/sims/zero_dte_study/tier_f.py:225:    has_0dte = "is_0dte" in df.columns
src/optionsr/sims/zero_dte_study/tier_f.py:240:    dte0_s = _make_ts_series(df["is_0dte"].astype(bool)) if has_0dte else None
src/optionsr/sims/zero_dte_study/tier_f.py:250:                zero_dte=_rolling_sum_at_last(dte0_s, w) if dte0_s is not None else None,
src/optionsr/sims/zero_dte_study/tier_f.py:505:    """Computed CHARM features (net 0DTE charm x time-of-day).
src/optionsr/sims/zero_dte_study/tier_f.py:541:            (net per-strike 0DTE charm, summed or per-contract).  If None or
src/optionsr/sims/zero_dte_study/tier_f.py:728:    """Daily forward scorecard for one SPX 0DTE session.
src/optionsr/sims/zero_dte_study/tier_f.py:747:        CHARM (Tier-B-) net 0DTE charm x time-of-day.
src/optionsr/sims/zero_dte_study/tier_f.py:772:        "pre-registered paper protocol only (ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04 §13)."
src/optionsr/sims/zero_dte_study/tier_f.py:919:        timestamp, side_sign, delta, size, spot, [is_0dte], [right]
src/optionsr/sims/zero_dte_study/tier_f.py:933:        ``spot``, ``is_0dte``.  Empty DataFrame if the endpoint returns no rows.
src/optionsr/sims/zero_dte_study/tier_f.py:968:        return pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"])
src/optionsr/sims/zero_dte_study/tier_f.py:987:        is_0dte = bool(record.get("is_zero_dte") or record.get("is_0dte") or False)
src/optionsr/sims/zero_dte_study/tier_f.py:1009:                "is_0dte": is_0dte,
src/optionsr/sims/zero_dte_study/tier_f.py:1014:        return pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"])
scripts/zero_dte/validate_pricer.py:1:"""Validate the 0DTE pricer against captured real chain mids (Task 3 hook).
scripts/zero_dte/validate_pricer.py:3:As the forward capture (``capture_spx.py``) accrues real SPXW 0DTE marks, this
scripts/zero_dte/validate_pricer.py:10:Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/validate_pricer.py
scripts/zero_dte/validate_pricer.py:20:from optionsr.sims.zero_dte_pricer import Leg, Smile, price_structure
scripts/zero_dte/validate_pricer.py:22:CAPTURE = "data/capture/zero_dte"
scripts/zero_dte/validate_pricer.py:36:        print("no captured chains yet — run scripts/zero_dte/capture_spx.py first.")
scripts/zero_dte/run_excursion_exit.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_excursion_exit.py
scripts/zero_dte/run_excursion_exit.py:21:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_excursion_exit.py:28:from optionsr.sims.zero_dte_study.excursion import (
scripts/zero_dte/run_excursion_exit.py:33:from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_excursion_exit.py:34:from optionsr.sims.zero_dte_study.scoreboard import (
scripts/zero_dte/run_excursion_exit.py:38:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
scripts/zero_dte/run_excursion_exit.py:40:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_excursion_exit.py:156:    from optionsr.sims.zero_dte_study.structure_pnl import summarize, translate
scripts/zero_dte/backfill_massive_intraday.py:1:"""Massive minute-bar backfill (PR-0DTE-Data-Expansion Task 2) — resumable.
scripts/zero_dte/backfill_massive_intraday.py:15:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_massive_intraday.py \
scripts/zero_dte/backfill_intraday.py:1:"""Backfill SPY intraday candles for the 0DTE underlying proxy (Task 2).
scripts/zero_dte/backfill_intraday.py:9:Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_intraday.py
scripts/zero_dte/run_nearmiss_oos.py:1:"""Reproducible driver for the IC-screen near-miss OOS re-adjudication (4th 0DTE campaign).
scripts/zero_dte/run_nearmiss_oos.py:8:``optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md`` (committed before
scripts/zero_dte/run_nearmiss_oos.py:13:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_nearmiss_oos.py
scripts/zero_dte/run_nearmiss_oos.py:24:from optionsr.sims.zero_dte_study.nearmiss_oos import (
scripts/zero_dte/run_nearmiss_oos.py:29:from optionsr.sims.zero_dte_study.oos_trial import QUARANTINE_START
scripts/zero_dte/run_nearmiss_oos.py:31:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_nearmiss_oos.py:47:            f"0dte_nearmiss_{c['indicator']}_{c['frame']}_{c['direction']}_"
scripts/zero_dte/run_nearmiss_oos.py:56:                "sleeve_id": "_0DTE",
scripts/zero_dte/capture_spx.py:1:"""SPX 0DTE forward-capture daemon — the data clock (Task 1).
scripts/zero_dte/capture_spx.py:5:``docs/zero_dte/CAPTURE_SETUP.md``) fires it every 30 min RTH and once at/after
scripts/zero_dte/capture_spx.py:10:    0DTE chain (option-contracts), GEX by strike (greek-exposure/strike-expiry),
scripts/zero_dte/capture_spx.py:14:  * **ORATS** (EOD authoritative): the SPX 0DTE strikes chain (bid/ask/IV/greeks/
scripts/zero_dte/capture_spx.py:21:Output: append-only partitioned parquet under ``data/capture/zero_dte/<table>/
scripts/zero_dte/capture_spx.py:27:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py [--eod] [--strike-pct 0.05]
scripts/zero_dte/capture_spx.py:44:LOGGER = logging.getLogger("zero_dte.capture")
scripts/zero_dte/capture_spx.py:45:ROOT = Path("data/capture/zero_dte")
scripts/zero_dte/capture_spx.py:477:    print(f"  SPX spot={rec['spot']:.2f}  0DTE expiry={rec['expiry']}")
scripts/zero_dte/run_delta1_momcont_oos.py:1:"""Reproducible driver for the OOS delta-1 MomentumContinuation trial (3rd 0DTE campaign).
scripts/zero_dte/run_delta1_momcont_oos.py:7:``optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md`` (committed
scripts/zero_dte/run_delta1_momcont_oos.py:12:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_delta1_momcont_oos.py
scripts/zero_dte/run_delta1_momcont_oos.py:23:from optionsr.sims.zero_dte_study.confluence import resample_ohlcv_1m, to_indexed
scripts/zero_dte/run_delta1_momcont_oos.py:24:from optionsr.sims.zero_dte_study.oos_trial import (
scripts/zero_dte/run_delta1_momcont_oos.py:31:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_delta1_momcont_oos.py:43:        sid = f"0dte_delta1_MomentumContinuation_15m_OPEN_long_cell{c['cell']}_hold{c['hold_min']}"
scripts/zero_dte/run_delta1_momcont_oos.py:50:                "sleeve_id": "_0DTE",
scripts/zero_dte/generate_trade_assistant.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_trade_assistant.py
scripts/zero_dte/generate_trade_assistant.py:30:# Layer-2 execution companion for 0DTE. Paste onto your 3/5/15m $SPX (or SPY) chart.
scripts/zero_dte/generate_trade_assistant.py:82:Alert(mark60, "TradeAssistant: 60-min HARD MAX — flatten (0DTE)", Alert.ONCE, Sound.Chimes);
scripts/zero_dte/generate_marketstate.py:14:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_marketstate.py
scripts/zero_dte/generate_marketstate.py:36:# Generated for {as_of.isoformat()} | Layer-1 Market/regime read for 0DTE.
scripts/zero_dte/generate_marketstate.py:145:    from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_scoreboard.py:1:"""Driver for the 0DTE indicator scoreboard (visual-trading package, DESCRIPTIVE).
scripts/zero_dte/run_scoreboard.py:9:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_scoreboard.py
scripts/zero_dte/run_scoreboard.py:19:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_scoreboard.py:26:from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
scripts/zero_dte/run_scoreboard.py:27:from optionsr.sims.zero_dte_study.scoreboard import (
scripts/zero_dte/run_scoreboard.py:33:OUT_CSV = Path("optionsr_logs/zero_dte_study/indicator_scoreboard.csv")
scripts/zero_dte/run_scoreboard.py:34:OUT_MD = Path("docs/zero_dte/INDICATOR_SCOREBOARD.md")
scripts/zero_dte/generate_tos_levels.py:9:TOS once each morning (the 60-second routine is in ``docs/zero_dte/DISCRETIONARY_PLAYBOOK.md``).
scripts/zero_dte/generate_tos_levels.py:13:support-touch long), but the 0DTE *option-structure* expression of it FAILED the four-metric
scripts/zero_dte/generate_tos_levels.py:27:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py \
scripts/zero_dte/generate_tos_levels.py:44:CAPTURE_ROOT = Path("data/capture/zero_dte")
scripts/zero_dte/run_signal_study.py:1:"""Reproducible driver for the SPX 0DTE signal study (Tier-H Stage-A + Stage-B).
scripts/zero_dte/run_signal_study.py:6:``optionsr_logs/zero_dte_study/``, appends FAILs to ``data/cemetery.parquet``, and
scripts/zero_dte/run_signal_study.py:8:frozen by ``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md``.
scripts/zero_dte/run_signal_study.py:11:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_signal_study.py
scripts/zero_dte/run_signal_study.py:23:from optionsr.sims.zero_dte_costs import calibrate_cost_model
scripts/zero_dte/run_signal_study.py:24:from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, run_stage_a
scripts/zero_dte/run_signal_study.py:25:from optionsr.sims.zero_dte_study.stage_b import run_stage_b
scripts/zero_dte/run_signal_study.py:26:from optionsr.sims.zero_dte_study.triggers import build_all_triggers
scripts/zero_dte/run_signal_study.py:28:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_signal_study.py:107:            f"0dte_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
scripts/zero_dte/run_signal_study.py:115:                "sleeve_id": "_0DTE",
scripts/zero_dte/run_signal_study.py:117:                "retirement_reason": "0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844",
scripts/zero_dte/run_signal_study.py:148:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
scripts/zero_dte/run_signal_study.py:150:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
scripts/zero_dte/probe_massive.py:1:"""Massive entitlement probe (PR-0DTE-Data-Expansion Task 0) — measure, don't assume.
scripts/zero_dte/probe_massive.py:4:0DTE program: SPY minute-bar lookback depth, I:SPX index aggregates, options
scripts/zero_dte/probe_massive.py:10:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/probe_massive.py
scripts/zero_dte/verify_capture_fired.py:1:"""Self-test: did the SPX 0DTE capture scheduler fire on schedule today?
scripts/zero_dte/verify_capture_fired.py:11:writing anything. See docs/zero_dte/CAPTURE_SETUP.md.
scripts/zero_dte/verify_capture_fired.py:13:Usage:  python scripts/zero_dte/verify_capture_fired.py [BASELINE_RUN_COUNT]
scripts/zero_dte/verify_capture_fired.py:23:MANIFEST = Path("data/capture/zero_dte/capture_manifest.json")
scripts/zero_dte/verify_capture_fired.py:54:            f"See docs/zero_dte/CAPTURE_SETUP.md. Verify with: launchctl list | grep optionsrr"
scripts/zero_dte/run_confluence_study.py:1:"""Reproducible driver for the SPY-signal confluence 0DTE study (Tier-H).
scripts/zero_dte/run_confluence_study.py:3:Runs the second 0DTE campaign end-to-end from on-disk data (SPY + I:SPX minute bars
scripts/zero_dte/run_confluence_study.py:6:``optionsr_logs/zero_dte_study/``, appends Stage-B FAILs to ``data/cemetery.parquet``,
scripts/zero_dte/run_confluence_study.py:8:FROZEN by ``optionsr_logs/decisions/ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md``
scripts/zero_dte/run_confluence_study.py:17:    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_confluence_study.py
scripts/zero_dte/run_confluence_study.py:29:from optionsr.sims.zero_dte_costs import calibrate_cost_model
scripts/zero_dte/run_confluence_study.py:30:from optionsr.sims.zero_dte_study.confluence import (
scripts/zero_dte/run_confluence_study.py:41:from optionsr.sims.zero_dte_study.stage_b import run_stage_b
scripts/zero_dte/run_confluence_study.py:43:OUT = Path("optionsr_logs/zero_dte_study")
scripts/zero_dte/run_confluence_study.py:141:    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
scripts/zero_dte/run_confluence_study.py:143:        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
scripts/zero_dte/run_confluence_study.py:187:    reason = f"0DTE confluence study Stage-B FAIL: gate not cleared at N_study2={n_study2}"
scripts/zero_dte/run_confluence_study.py:197:        sid = f"0dte_conf_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
scripts/zero_dte/run_confluence_study.py:204:                "sleeve_id": "_0DTE",
docs/zero_dte/EXIT_PLAYBOOK.md:1:# OptionsRR — 0DTE Exit Playbook (descriptive)
docs/zero_dte/EXIT_PLAYBOOK.md:44:- **60-min hard max:** flat by 60 min regardless (0DTE — theta + pin risk into the close).
docs/zero_dte/EXIT_PLAYBOOK.md:93:  costs almost no theta (-0.12). This is the default 0DTE scalp structure.
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:1:# OptionsRR — The Complete Discretionary 0DTE Playbook
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:21:| **DEAD** | Tested and killed; recorded in the cemetery — never re-litigate | Confluence/vote stacking (0/320, #112) · the 0DTE option-structure expression of KDE at crossed spreads (#110 Stage-B, net Sharpe −4…−18) · MomentumContinuation delta-1 (#113 OOS: 61.6% → 50.4%, Sharpe +2.11 → −0.64) · the daily trend-direction family (closed earlier) |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:31:- **Instrument:** SPX 0DTE (SPXW, PM-settled), traded discretionarily on thinkorswim.
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:34:- **Holds:** 5–10 min typical, **60-minute hard maximum** (0DTE theta + pin risk).
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:132:   PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:250:1. **Long calls/puts are the default 0DTE scalp structure.** They capture ~5.5 of a
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:266:- **Daily stop:** pre-set a max daily loss; honor it. 0DTE gamma punishes "one more try."
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:299:  delta1_spy/delta1_mes/0dte_call/0dte_vertical/skip; `notes` carries the regime page,
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:313:| Levels generator | Daily KDE S/R + flip/walls/max-pain → dated `.ts` + CSV | `PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:314:| `OptionsRR_MarketState` | Layer-1 regime header (regenerate when cuts/date change) | `scripts/zero_dte/generate_marketstate.py` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:315:| `OptionsRR_TradeAssistant` | Entry → target/stop lines + minute counters + alerts | `scripts/zero_dte/generate_trade_assistant.py` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:317:| Indicator scoreboard | Per-regime descriptive rankings (29,450 cells) | `docs/zero_dte/INDICATOR_SCOREBOARD.md` + CSV |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:318:| Exit playbook | The §5 pages in full detail | `docs/zero_dte/EXIT_PLAYBOOK.md` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:319:| Chart loadout | Exact keep/remove lists per chart | `docs/zero_dte/CHART_LOADOUT.md` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:320:| Daily driver | The one-page routine | `docs/zero_dte/DAILY_DRIVER.md` |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK_COMPLETE.md:330:- **0DTE option-structure expression at crossed spreads** — #110 Stage-B: the validated
docs/zero_dte/EDGE_RESEARCH_CHARTER.md:45:4. **Intraday VRP / theta harvesting** — 0DTE premium selling paced by IV-vs-RV
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:1:# The OptionsRR Discretionary 0DTE Playbook — Complete Edition
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:40:| **#110** (840 cells, pre-registered) | Do the 21 indicators carry standalone 0DTE edge? | **One does**: KDE-support touch, long, OPEN window — hit 73%, path-IC 0.045, p≈1e-10. Its *option-structure* expression FAILED net of spread costs (Sharpe −4 to −18). |
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:59:   `PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py`
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:160:hold = **60 minutes**, flat regardless. Flat into the close — no 0DTE babysitting.
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:190:- **Daily stop:** pre-set a max daily loss; honor it mechanically. 0DTE gamma punishes
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:239:Evidence: `ZERO_DTE_SIGNAL_STUDY_{PREREG,RESULTS}_2026-06-04.md` (#110),
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:240:`ZERO_DTE_CONFLUENCE_STUDY_*_2026-06-05.md` (#112),
docs/zero_dte/OPTIONSRR_0DTE_PLAYBOOK.md:241:`ZERO_DTE_DELTA1_MOMCONT_TRIAL_*_2026-06-05.md` (#113), PR #114 (visual package).
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:1:# SPX 0DTE discretionary playbook — KDE-support OPEN scalp
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:12:0DTE signal study (`optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md`):
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:20:- ❌ **FAILED — the 0DTE option-structure expression of it.** Both pre-registered structures
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:23:  ~0.15-pt ATM half-spread × 4 crossings (~0.6 pts round-trip) plus 0DTE theta overwhelmed a
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:29:this by crossing wide 0DTE spreads, you re-create the −4…−18 Sharpe. This playbook exists to
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:47:| **Hold / time-stop** | The two **validated** holds are **5 min and 60 min** (both reported, both significant; 60-min was strongest). For an OPEN-window 0DTE scalp, treat **5–10 min** as the primary tier and the **60-min** as the "let-it-work" tier; **hard time-stop at the tier** regardless. No overnight — it is 0DTE. |
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:57:(`docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md` §5). These overlays are **Tier-F and
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:66:  `DIVERGING` is the "0DTE-flow-vs-price divergence ⇒ VWAP-revert" trap; stand aside.
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:95:**(b) 0DTE options — ONLY with patient limit fills well inside the spread.**
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:96:If you must use 0DTE options, **the whole game is the fill.** Use limit orders placed
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:97:**inside** the bid/ask and wait; **crossing the wide 0DTE spread re-creates the backtest
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:100:Never market-order a 0DTE spread on this setup.
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:104:**1-tick ($0.05) per-leg-per-side floor** (`src/optionsr/sims/zero_dte_costs.py`, LOCK-005
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:120:PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py   # --as-of YYYY-MM-DD optional
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:167:  | `structure` | `delta1_spy` / `delta1_mes` / `0dte_call` / `0dte_vertical` / `skip` |
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:177:  (`optionsr.sims.zero_dte_study.tier_f`) alongside the week's `trades.csv` rows, and re-tally
docs/zero_dte/DISCRETIONARY_PLAYBOOK.md:191:- **Daily stop:** pre-set a max daily loss; honour it. 0DTE gamma punishes "one more try".
docs/zero_dte/CHART_LOADOUT.md:1:# OptionsRR — 0DTE Chart Loadout (visual-trading package)
docs/zero_dte/DAILY_DRIVER.md:1:# OptionsRR — 0DTE Daily Driver (the one-page routine)
docs/zero_dte/DAILY_DRIVER.md:8:This is the morning-to-close routine for the personal-use 0DTE visual-trading bundle. It
docs/zero_dte/DAILY_DRIVER.md:107:PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py   # --as-of YYYY-MM-DD optional
docs/zero_dte/DAILY_DRIVER.md:134:- **Hold:** **5-10 min typical**, **60-min HARD max** (it is 0DTE — theta + pin risk into close).
docs/zero_dte/DAILY_DRIVER.md:157:  single long option on a patient limit inside the spread — never market a 0DTE spread.
docs/zero_dte/DAILY_DRIVER.md:175:- `structure`: `delta1_spy` / `delta1_mes` / `0dte_call` / `0dte_vertical` / `skip`
docs/zero_dte/DATA_FOUNDATION.md:1:# SPX 0DTE data foundation
docs/zero_dte/DATA_FOUNDATION.md:3:The data + instrumentation foundation for the discretionary **SPX 0DTE** track
docs/zero_dte/DATA_FOUNDATION.md:5:work.** The binding constraint: our ORATS subscription is **EOD**, and 0DTE
docs/zero_dte/DATA_FOUNDATION.md:15:| SPX EOD option chain (bid/ask/IV/greeks/OI/vol) | ✅ `hist/strikes` `ticker=SPX`, `dte=0,1` → 0DTE/1DTE | ✅ `option-contracts` (SPXW symbols) | — *(options ORATS-only per operator rule)* |
docs/zero_dte/DATA_FOUNDATION.md:36:- **EOD SPX 0DTE chains + smile** from ORATS → the pricer's frozen-smile input
docs/zero_dte/DATA_FOUNDATION.md:46:    `scripts/zero_dte/backfill_massive_intraday.py`. Store layout:
docs/zero_dte/DATA_FOUNDATION.md:86:`scripts/zero_dte/capture_spx.py` (see `CAPTURE_SETUP.md`) appends, per snapshot:
docs/zero_dte/DATA_FOUNDATION.md:87:SPX spot, the SPXW 0DTE chain (strikes ±5% of spot), GEX by strike, market-tide,
docs/zero_dte/DATA_FOUNDATION.md:90:close. Append-only partitioned parquet under `data/capture/zero_dte/<table>/
docs/zero_dte/DATA_FOUNDATION.md:113:2. **0DTE option pricing → frozen prior-EOD smile** (`optionsr.sims.zero_dte_pricer`).
docs/zero_dte/DATA_FOUNDATION.md:114:   Black-Scholes reprice of any SPX 0DTE leg/vertical/fly/condor at any intraday
docs/zero_dte/DATA_FOUNDATION.md:117:   **Known, intentional error:** real 0DTE IV moves violently intraday; on
docs/zero_dte/DATA_FOUNDATION.md:123:`scripts/zero_dte/validate_pricer.py` reprices captured legs with the frozen
docs/zero_dte/DATA_FOUNDATION.md:127:deliverable of the pre-registered 0DTE signal study that follows, never asserted
docs/zero_dte/DATA_FOUNDATION.md:132:This PR mutates no charter/registry/LOCK. The `_0DTE` sleeve already exists in
docs/zero_dte/DATA_FOUNDATION.md:134:trend-direction family stays **closed** (PR #103) — 0DTE is a distinct intraday
docs/zero_dte/CAPTURE_SETUP.md:1:# SPX 0DTE capture — scheduling setup
docs/zero_dte/CAPTURE_SETUP.md:3:`scripts/zero_dte/capture_spx.py` captures **one snapshot per invocation**. The scheduler
docs/zero_dte/CAPTURE_SETUP.md:9:- **Intraday:** every 30 min during RTH (09:30–15:30 ET, Mon–Fri) — UW spot + SPXW 0DTE
docs/zero_dte/CAPTURE_SETUP.md:17:> (`data/capture/zero_dte/capture_manifest.json` → `clock_start`). The scheduler keeps it
docs/zero_dte/CAPTURE_SETUP.md:68:cp scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist ~/Library/LaunchAgents/
docs/zero_dte/CAPTURE_SETUP.md:69:cp scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist      ~/Library/LaunchAgents/
docs/zero_dte/CAPTURE_SETUP.md:81:PYTHONPATH=src .venv/bin/python -c "import json;m=json.load(open('data/capture/zero_dte/capture_manifest.json'));print('runs',len(m['runs']),'last',m['last_run'])"
docs/zero_dte/CAPTURE_SETUP.md:100:cp scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist ~/Library/LaunchAgents/
docs/zero_dte/CAPTURE_SETUP.md:112:# 30,0 10-15 * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py            >> ...
docs/zero_dte/CAPTURE_SETUP.md:113:# 30   9     * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py            >> ...
docs/zero_dte/CAPTURE_SETUP.md:114:# 5    16    * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py --eod      >> ...
docs/zero_dte/CAPTURE_SETUP.md:117:`scripts/zero_dte/verify_capture_fired.py [BASELINE]` is a stdlib-only self-test that reads the
docs/zero_dte/CAPTURE_SETUP.md:126:data/capture/zero_dte/
docs/zero_dte/CAPTURE_SETUP.md:136:The GEX + chain partitions feed `scripts/zero_dte/generate_tos_levels.py`, which derives the
docs/zero_dte/CAPTURE_SETUP.md:138:levels study — see `docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`.
docs/zero_dte/CAPTURE_SETUP.md:141:`scripts/zero_dte/backfill_massive_intraday.py` → `data/cache/intraday_massive/`, read via
docs/zero_dte/CAPTURE_SETUP.md:156:PYTHONPATH=src .venv/bin/python -c "import json; m=json.load(open('data/capture/zero_dte/capture_manifest.json')); print('clock_start', m['clock_start'], '| runs', len(m['runs']), '| last', m['last_run'])"
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:8:**trading-guidance layer**, (b) feature candidates for the pre-registered 0DTE signal
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:29:| Vendor / product | Core signal | Methodology claim | 0DTE-specific |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:31:| **SpotGamma TRACE** | Intraday SPX strike-plot (GEX/OI) + time×strike heatmap with 3 lenses (gamma / delta-pressure / charm); Stability Gauge | Per-print real-time feed + proprietary **DDOI** dealer-inventory model. Index assumption: dealers **short puts, LONG calls**. "DDOI… we can only estimate it with modeling" | 0DTE toggle on strike plot; charm lens for EOD pin ("price moves toward zones where ± charm meet at EOD") |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:33:| **SpotGamma HIRO** | Rolling sum of **signed delta notional** per option trade (sign = aggressor side from vendor metadata; mid = neutral); SPY+ES+SPX+XSP aggregate; rolling windows 1m–1d (30m default, **1–5m recommended for 0DTE**); Next-Expiry (0DTE) line; put/call lines; retail line; proprietary down-weighting of pre-hedged upstairs blocks | "Model-free" aggressor flags from per-trade OPRA feed | 0DTE-flow-vs-price divergence ⇒ "revert to VWAP"; walls + HIRO flattening ⇒ top/bottom; **hard exit by 15:30 ET** for 0DTE |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:34:| **UW (probed + docs)** | Market/sector/ETF Tide (net ask-side − bid-side premium, 1m); Net Prem Ticks (per-ticker, incl. `net_delta`); **greek-flow** (`/stock/{t}/greek-flow[,/{expiry}]`: per-minute dir delta/vega flow = HIRO-equivalent, pre-aggregated); **spot-exposures** (1-min GEX/VEX/CEX, OI- *and* volume- *and* directionalized-volume-based); GEX by strike/expiry (+charm/vanna); zero-dte net flow; flow alerts (sweep/floor/rules); per-trade tape w/ side tags; OI change; max pain; dark pool | GEX assumption **dealers short calls, long puts** (opposite of SpotGamma's index DDOI — documented disagreement worth remembering); side = bid/ask proximity, mid excluded | `/zero-dte` dashboard; `expiration=zero_dte` filter; per-expiry greek flow & spot-GEX; ticker GEX page shows a **"Volatility Regime: Dampening/Amplifying" badge + closest-levels-by-proximity + 0DTE GEX share + gamma decay ladder** (the guidance pattern to copy) |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:35:| **Volland** | GEX/VEX/CEX from real-time OPRA per-trade reconstruction; **charm per HOUR** (changed from daily for 0DTE); claims 90%+ accuracy vs Cboe data (99% 0DTE) | Per-trade aggressor inference, not OI-sign; no direct dealer books (nobody has them) | Hourly charm = scheduled, clock-driven hedge drift into close |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:36:| **SPXGammaEdge** | Net GEX tables + **OI-based vs volume-weighted GEX divergence** ("structural vs active positioning"); straddle-center tracking (vol-sellers' big ATM straddles = institutional expected range) | OI-sign, limitations stated openly; most transparent of the group | Entirely SPX/0DTE-focused |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:38:| **Menthor Q** | GEX levels pushed to chart platforms; 1D expected move; **Blind Spots** (levels from correlated assets: ES/VIX→SPX) | OI-sign | Dedicated 0DTE levels product |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:41:| **TradingVolatility.net** | GEX charts; skew-adjusted MM exposure (May 2025); per-quadrant charm/vanna tables; SPX 0DTE page; API → TOS/TradingView levels | Skew-adjusted OI-sign | Dedicated 0DTE chart |
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:52:  trade-level, true OMM flags): OMM 0DTE gamma usually **positive** → dampens vol (max
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:54:  short 0DTE gamma → dealers long. Adams et al. 2024: 0DTE introduction *reduced* vol
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:56:- **Tier B− (working paper, 0DTE-relevant): charm flows near expiry** (Flynn 2024/25;
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:75:0DTE chain. (Filter quirk noted: `ticker_symbol=SPXW` returned non-SPX rows — use
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:80:flow — **a pre-aggregated HIRO-equivalent, total and 0DTE-only**); `/stock/SPX/
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:83:`net-flow/expiry?expiration=zero_dte`; `flow-per-strike-intraday`; `oi-change`.
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:90:lines: total, 0DTE-only, calls, puts. Differences vs real HIRO, to document on-panel:
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:106:   (all-expiry AND 0DTE-only), key gamma strike (max |combined| near spot), flip, max
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:110:   total + 0DTE + put/call split) from greek-flow (RT fallback: interval-flow/tide);
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:114:4. **Charm clock** → per-strike 0DTE charm (UW CEX by strike), hourly-decay framing
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:124:   - `AMPLIFYING` + flow DIVERGING → *stand aside (0DTE-flow-vs-price divergence ⇒
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:130:     0DTE trades are done after 3:30" — overrides SpotGamma's blanket exit-only guidance).
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:141:   our edge until the pre-registered 0DTE study passes; until then this dashboard is a
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:146:Register as **primary family**: signed delta-notional flow (5/10/30m windows; total/0DTE/
docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md:149:**Charm window family**: net 0DTE charm sign × time-of-day (14:30+). **Exploratory (label
tests/sims/test_zero_dte_costs.py:1:"""Hermetic tests for the 0DTE spread-crossing cost model (no network)."""
tests/sims/test_zero_dte_costs.py:8:from optionsr.sims.zero_dte_costs import TICK, CostModel, calibrate_cost_model
tests/sims/test_zero_dte_costs.py:12:    # Wider spreads in the wings, tight ATM — typical 0DTE shape.
tests/sims/test_zero_dte_pricer.py:1:"""Hand-computed tests for the SPX 0DTE pricing approximation.
tests/sims/test_zero_dte_pricer.py:16:from optionsr.sims.zero_dte_pricer import (
tests/sims/zero_dte_study/test_excursion_exit.py:16:from optionsr.sims.zero_dte_pricer import Smile, price_structure, year_fraction_to_close
```

## State/cemetery/smoke/git-log evidence

### State files (text heads only)

```text
# State hygiene files
 M PROGRESS.md
?? optionsr_logs/audit_2026_07_10_fugu/
?? optionsr_logs/memos/BUILDOUT_PLAN_2026-07-08.md
?? optionsr_logs/memos/BUILDOUT_SURVEY_2026-07-08.md
?? optionsr_logs/memos/PR-CLEAN-003_body.md
?? optionsr_logs/memos/PR-L3-Risk-001_body.md
?? optionsr_logs/memos/PR-L6-Monitor-001_body.md
?? optionsr_logs/memos/PR-WaveBeta-init-exports.patch
?? optionsr_logs/memos/WaveBeta_review_2026-07-08.md
### data/cemetery.parquet
[binary parquet bytes omitted from evidence book; see stage_cemetery_probe.txt for parsed rows]
```

### Cemetery probe

```text
# Cemetery parquet quick probe
exists True size 13380
rows 17 cols ['trace_id', 'schema_version', 'emitted_at', 'signal_id', 'sleeve_id', 'retirement_date', 'retirement_reason', 'moratorium_until_date', 'triggering_detector', 's3_certificate_path', 'final_sharpe_252d', 'total_live_trades', 'total_pnl', 'final_kelly_tier']
                                                   trace_id schema_version                       emitted_at                                                   signal_id                   sleeve_id retirement_date                                                                                                                                                                                                                                               retirement_reason moratorium_until_date       triggering_detector                                                       s3_certificate_path  final_sharpe_252d  total_live_trades   total_pnl final_kelly_tier
       0dte_KdeSupportResistance_long_OPEN_5_debit_vertical              1 2026-06-04T09:02:43.405599+00:00        0dte_KdeSupportResistance_long_OPEN_5_debit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                   -15.046851                180  -96.233356                0
      0dte_KdeSupportResistance_long_OPEN_5_credit_vertical              1 2026-06-04T09:02:43.405599+00:00       0dte_KdeSupportResistance_long_OPEN_5_credit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                   -18.063494                180 -142.633413                0
      0dte_KdeSupportResistance_long_OPEN_60_debit_vertical              1 2026-06-04T09:02:43.405599+00:00       0dte_KdeSupportResistance_long_OPEN_60_debit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                    -4.268168                180  -54.394251                0
     0dte_KdeSupportResistance_long_OPEN_60_credit_vertical              1 2026-06-04T09:02:43.405599+00:00      0dte_KdeSupportResistance_long_OPEN_60_credit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                    -9.561910                180 -142.345956                0
0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15              1 2026-06-05T01:25:48.977805+00:00 0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15                       _0DTE      2026-06-05                                                                                                                  OOS delta-1 MomCont trial FAIL (cell A, hold 15m): OOS net Sharpe=-0.642 DSR=0.073 binom_p=0.4483 at N_trial3=2; MomCont-delta-1 family CLOSED                       run_delta1_momcont_oos.py                                                                                    -0.642120                532   -0.036460                0
0dte_delta1_MomentumContinuation_15m_OPEN_long_cellB_hold60              1 2026-06-05T01:25:48.977805+00:00 0dte_delta1_MomentumContinuation_15m_OPEN_long_cellB_hold60                       _0DTE      2026-06-05                                                                                                                   OOS delta-1 MomCont trial FAIL (cell B, hold 60m): OOS net Sharpe=0.010 DSR=0.307 binom_p=0.3167 at N_trial3=2; MomCont-delta-1 family CLOSED                       run_delta1_momcont_oos.py                                                                                     0.009733                532    0.000858                0
               0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h30              1 2026-06-08T04:58:05.953969+00:00                0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h30                       _0DTE      2026-06-08            IC-screen near-miss OOS FAIL (EmaFibStack/MIDDAY/h30): binom_p(drift-null)=0.7062 t_stat=-3.067 net_Sharpe=-1.219 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.218828               3587   -0.233122                0
               0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h60                       _0DTE      2026-06-08             IC-screen near-miss OOS FAIL (EmaFibStack/MIDDAY/h60): binom_p(drift-null)=0.713 t_stat=-2.025 net_Sharpe=-0.870 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.869557               3587   -0.211566                0
        0dte_nearmiss_KdeSupportResistance_5m_long_OPEN_h30              1 2026-06-08T04:58:05.953969+00:00         0dte_nearmiss_KdeSupportResistance_5m_long_OPEN_h30                       _0DTE      2026-06-08       IC-screen near-miss OOS FAIL (KdeSupportResistance/OPEN/h30): binom_p(drift-null)=0.04069 t_stat=0.785 net_Sharpe=0.401 DSR=0.328 crit_binom=True crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                     0.400570                670    0.047622                0
                 0dte_nearmiss_GannSwing_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                  0dte_nearmiss_GannSwing_5m_long_MIDDAY_h60                       _0DTE      2026-06-08              IC-screen near-miss OOS FAIL (GannSwing/MIDDAY/h60): binom_p(drift-null)=0.6464 t_stat=-1.995 net_Sharpe=-0.721 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.720577               5988   -0.259577                0
      0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_OPEN_h15              1 2026-06-08T04:58:05.953969+00:00       0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_OPEN_h15                       _0DTE      2026-06-08   IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/OPEN/h15): binom_p(drift-null)=0.1458 t_stat=-0.499 net_Sharpe=-0.223 DSR=0.015 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.222632               3297   -0.044825                0
    0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h30              1 2026-06-08T04:58:05.953969+00:00     0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h30                       _0DTE      2026-06-08  IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/MIDDAY/h30): binom_p(drift-null)=0.937 t_stat=-3.878 net_Sharpe=-1.922 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.921527               8670   -0.621812                0
    0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00     0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h60                       _0DTE      2026-06-08 IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/MIDDAY/h60): binom_p(drift-null)=0.8444 t_stat=-2.053 net_Sharpe=-1.248 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.247532               8670   -0.505792                0
                   0dte_nearmiss_MaLines_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                    0dte_nearmiss_MaLines_5m_long_MIDDAY_h60                       _0DTE      2026-06-08                IC-screen near-miss OOS FAIL (MaLines/MIDDAY/h60): binom_p(drift-null)=0.4265 t_stat=-1.326 net_Sharpe=-0.552 DSR=0.001 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.551834               3765   -0.134019                0
             0dte_nearmiss_C1_confluence_3m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00              0dte_nearmiss_C1_confluence_3m_long_MIDDAY_h60                       _0DTE      2026-06-08       IC-screen near-miss OOS FAIL (C1_confluence@3m/MIDDAY/h60): binom_p(drift-null)=0.4366 t_stat=-2.086 net_Sharpe=-0.787 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.787343               5483   -0.241159                0
                    0dte_nearmiss_C2_mtf_3m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                     0dte_nearmiss_C2_mtf_3m_long_MIDDAY_h60                       _0DTE      2026-06-08              IC-screen near-miss OOS FAIL (C2_mtf@3m/MIDDAY/h60): binom_p(drift-null)=0.3479 t_stat=-2.527 net_Sharpe=-0.908 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.907970               3847   -0.206322                0
                       b8d36478-ff4f-4019-9772-1f92130c80cb              1 2026-06-09T22:02:36.095121+00:00                                 EDGE-01-ivfcst-revert-short EDGE-01-ivfcst-revert-short      2026-06-09                                                                                                                                                                                     gate FAIL (research_loop): n_events_discovery=21.0000, n_events_oos=86.0000            2027-05-27             research_loop s3://optionsr-cemetery/EDGE-01-ivfcst-revert-short/death_certificate.json                NaN                  0         NaN             None
```

### Smoke/import probes

```text
# Targeted smoke/import probes
## run_loop disabled preflight
Traceback (most recent call last):
  File "/Users/charleslyding/Documents/Projects/optionsrr/scripts/research/run_loop_cycle.py", line 651, in <module>
    sys.exit(main())
             ^^^^^^
  File "/Users/charleslyding/Documents/Projects/optionsrr/scripts/research/run_loop_cycle.py", line 576, in main
    from optionsr.agents.research.controls import SafetyControls
ModuleNotFoundError: No module named 'optionsr'

## import critical modules
ERR optionsr.agents.research.loop ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.generated_hypothesis ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.campaign_runner ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.gate ModuleNotFoundError No module named 'optionsr'
ERR optionsr.lib.afml.gates ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.board ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.research.reports ModuleNotFoundError No module named 'optionsr'
ERR optionsr.data.orats_lake ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.intent ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.sizing ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.risk ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.alpaca_adapter ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.tastytrade_adapter ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.reconciliation ModuleNotFoundError No module named 'optionsr'
ERR optionsr.agents.broker.monitor ModuleNotFoundError No module named 'optionsr'

## git status after probes
 M PROGRESS.md
?? optionsr_logs/audit_2026_07_10_fugu/
?? optionsr_logs/memos/BUILDOUT_PLAN_2026-07-08.md
?? optionsr_logs/memos/BUILDOUT_SURVEY_2026-07-08.md
?? optionsr_logs/memos/PR-CLEAN-003_body.md
?? optionsr_logs/memos/PR-L3-Risk-001_body.md
?? optionsr_logs/memos/PR-L6-Monitor-001_body.md
?? optionsr_logs/memos/PR-WaveBeta-init-exports.patch
?? optionsr_logs/memos/WaveBeta_review_2026-07-08.md
# Targeted smoke/import probes with PYTHONPATH=src
## run_loop disabled preflight with PYTHONPATH=src
research-loop: not running this tick -- loop disabled (global enable flag is off; scheduler ships disabled)

## import critical modules with PYTHONPATH=src
OK optionsr.agents.research.loop
OK optionsr.agents.research.generated_hypothesis
OK optionsr.agents.research.campaign_runner
OK optionsr.agents.research.gate
OK optionsr.lib.afml.gates
OK optionsr.agents.research.board
OK optionsr.agents.research.reports
OK optionsr.data.orats_lake
OK optionsr.agents.broker.intent
OK optionsr.agents.broker.sizing
OK optionsr.agents.broker.risk
OK optionsr.agents.broker.alpaca_adapter
OK optionsr.agents.broker.tastytrade_adapter
OK optionsr.agents.broker.reconciliation
OK optionsr.agents.broker.monitor

## git status after PYTHONPATH probes
 M PROGRESS.md
?? optionsr_logs/audit_2026_07_10_fugu/
?? optionsr_logs/memos/BUILDOUT_PLAN_2026-07-08.md
?? optionsr_logs/memos/BUILDOUT_SURVEY_2026-07-08.md
?? optionsr_logs/memos/PR-CLEAN-003_body.md
?? optionsr_logs/memos/PR-L3-Risk-001_body.md
?? optionsr_logs/memos/PR-L6-Monitor-001_body.md
?? optionsr_logs/memos/PR-WaveBeta-init-exports.patch
?? optionsr_logs/memos/WaveBeta_review_2026-07-08.md
```

### Git log for retired-window files

```text
# Git log follow retired-window probes
### src/optionsr/agents/swarm/dispatch.py
86f2a0e fix(review): JSON guild-lock writer in launcher + non-dict JSON guard in stale-lock checks
1ef84bc fix(swarm): dispatcher guild-lock TTL, dead-PID liveness, queue-scoped lock dir
9fff6ee feat(swarm): bootstrap Group A swarm orchestration (Phase A1) (#130)
### src/optionsr/sims/zero_dte_study/__init__.py
51cbf34 PR-0DTE-Confluence-Study — pre-registered SPY-signal confluence study (3m/5m/15m) + MomentumContinuation completion (Stage-A FAIL) (#112)
cbae93b PR-0DTE-Signal-Study — pre-registered SPX 0DTE scalp study (Tier-H FAIL; Tier-F registered) (#110)
### scripts/zero_dte/capture_spx.py
653f7ea PR-0DTE-Data-Expansion — Massive intraday backfill + capture candles partition (#109)
86e603f feat(0dte): SPY dark-pool partition for the SPX 0DTE capture daemon (#108)
acec8ea feat(0dte): SPX 0DTE data foundation — capture clock + intraday loader + pricer (#106)
### src/optionsr/indicators/tsp/flow_panel.py
f60ffba PR-TrendSpider-Indicators — clean-room TrendSpider indicator substrate (tsp) + intraday branches (#107)
### src/optionsr/indicators/tsp/dark_pool_levels.py
f60ffba PR-TrendSpider-Indicators — clean-room TrendSpider indicator substrate (tsp) + intraday branches (#107)
### config/costs.yaml
44d38c6 lock(LOCK-042): enforcement — archive docs/guilds/, rewrite CLAUDE.md §authority, relabel config owners, retire glossary entry (D2–D5)
3735d65 chore: bootstrap repo skeleton + carry-forward (9 indicators, costs, cemetery)
### docs/manual/OptionsRR_CLAUDE_MANUAL.md
d5cf9c5 docs(charter): Charter v2 - holding-period books, system primaries, Alpaca paper venue, discretionary branch (LOCK-034) (#146)
9ca646f PR-Validation-Recalibration — fix the false-negative machinery (LOCK-027 engine/data fixes) (#115)
9956847 PR-P.2.4: Governance batch — LOCK-001 carve-out + pyproject ownership + LOCK-006 §3 wording (#46)
0712446 docs: land OptionsRR_CLAUDE_MANUAL.md as project constitution
### .claude/agents/lead-runtime.md
51b122d PR-P.2.3.b.1: Lead-Runtime persona — force-push policy + LOCK-007 reviewer rule (#45)
43d9b46 chore(phase8): add 9 dev-agent personas, PR-O handoff, gitignore worktrees/
```

## Text-only state summary replacement

The raw `stage_state_files.txt` contains binary parquet bytes from `sed` over `data/cemetery.parquet`; use parsed text evidence below instead.

```text
# Cemetery parquet quick probe
exists True size 13380
rows 17 cols ['trace_id', 'schema_version', 'emitted_at', 'signal_id', 'sleeve_id', 'retirement_date', 'retirement_reason', 'moratorium_until_date', 'triggering_detector', 's3_certificate_path', 'final_sharpe_252d', 'total_live_trades', 'total_pnl', 'final_kelly_tier']
                                                   trace_id schema_version                       emitted_at                                                   signal_id                   sleeve_id retirement_date                                                                                                                                                                                                                                               retirement_reason moratorium_until_date       triggering_detector                                                       s3_certificate_path  final_sharpe_252d  total_live_trades   total_pnl final_kelly_tier
       0dte_KdeSupportResistance_long_OPEN_5_debit_vertical              1 2026-06-04T09:02:43.405599+00:00        0dte_KdeSupportResistance_long_OPEN_5_debit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                   -15.046851                180  -96.233356                0
      0dte_KdeSupportResistance_long_OPEN_5_credit_vertical              1 2026-06-04T09:02:43.405599+00:00       0dte_KdeSupportResistance_long_OPEN_5_credit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                   -18.063494                180 -142.633413                0
      0dte_KdeSupportResistance_long_OPEN_60_debit_vertical              1 2026-06-04T09:02:43.405599+00:00       0dte_KdeSupportResistance_long_OPEN_60_debit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                    -4.268168                180  -54.394251                0
     0dte_KdeSupportResistance_long_OPEN_60_credit_vertical              1 2026-06-04T09:02:43.405599+00:00      0dte_KdeSupportResistance_long_OPEN_60_credit_vertical                       _0DTE      2026-06-04                                                                                                                                                                                             0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844                             run_signal_study.py                                                                                    -9.561910                180 -142.345956                0
0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15              1 2026-06-05T01:25:48.977805+00:00 0dte_delta1_MomentumContinuation_15m_OPEN_long_cellA_hold15                       _0DTE      2026-06-05                                                                                                                  OOS delta-1 MomCont trial FAIL (cell A, hold 15m): OOS net Sharpe=-0.642 DSR=0.073 binom_p=0.4483 at N_trial3=2; MomCont-delta-1 family CLOSED                       run_delta1_momcont_oos.py                                                                                    -0.642120                532   -0.036460                0
0dte_delta1_MomentumContinuation_15m_OPEN_long_cellB_hold60              1 2026-06-05T01:25:48.977805+00:00 0dte_delta1_MomentumContinuation_15m_OPEN_long_cellB_hold60                       _0DTE      2026-06-05                                                                                                                   OOS delta-1 MomCont trial FAIL (cell B, hold 60m): OOS net Sharpe=0.010 DSR=0.307 binom_p=0.3167 at N_trial3=2; MomCont-delta-1 family CLOSED                       run_delta1_momcont_oos.py                                                                                     0.009733                532    0.000858                0
               0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h30              1 2026-06-08T04:58:05.953969+00:00                0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h30                       _0DTE      2026-06-08            IC-screen near-miss OOS FAIL (EmaFibStack/MIDDAY/h30): binom_p(drift-null)=0.7062 t_stat=-3.067 net_Sharpe=-1.219 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.218828               3587   -0.233122                0
               0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                0dte_nearmiss_EmaFibStack_5m_long_MIDDAY_h60                       _0DTE      2026-06-08             IC-screen near-miss OOS FAIL (EmaFibStack/MIDDAY/h60): binom_p(drift-null)=0.713 t_stat=-2.025 net_Sharpe=-0.870 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.869557               3587   -0.211566                0
        0dte_nearmiss_KdeSupportResistance_5m_long_OPEN_h30              1 2026-06-08T04:58:05.953969+00:00         0dte_nearmiss_KdeSupportResistance_5m_long_OPEN_h30                       _0DTE      2026-06-08       IC-screen near-miss OOS FAIL (KdeSupportResistance/OPEN/h30): binom_p(drift-null)=0.04069 t_stat=0.785 net_Sharpe=0.401 DSR=0.328 crit_binom=True crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                     0.400570                670    0.047622                0
                 0dte_nearmiss_GannSwing_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                  0dte_nearmiss_GannSwing_5m_long_MIDDAY_h60                       _0DTE      2026-06-08              IC-screen near-miss OOS FAIL (GannSwing/MIDDAY/h60): binom_p(drift-null)=0.6464 t_stat=-1.995 net_Sharpe=-0.721 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.720577               5988   -0.259577                0
      0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_OPEN_h15              1 2026-06-08T04:58:05.953969+00:00       0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_OPEN_h15                       _0DTE      2026-06-08   IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/OPEN/h15): binom_p(drift-null)=0.1458 t_stat=-0.499 net_Sharpe=-0.223 DSR=0.015 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.222632               3297   -0.044825                0
    0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h30              1 2026-06-08T04:58:05.953969+00:00     0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h30                       _0DTE      2026-06-08  IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/MIDDAY/h30): binom_p(drift-null)=0.937 t_stat=-3.878 net_Sharpe=-1.922 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.921527               8670   -0.621812                0
    0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00     0dte_nearmiss_ChandeAdaptiveDonchian_5m_long_MIDDAY_h60                       _0DTE      2026-06-08 IC-screen near-miss OOS FAIL (ChandeAdaptiveDonchian/MIDDAY/h60): binom_p(drift-null)=0.8444 t_stat=-2.053 net_Sharpe=-1.248 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -1.247532               8670   -0.505792                0
                   0dte_nearmiss_MaLines_5m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                    0dte_nearmiss_MaLines_5m_long_MIDDAY_h60                       _0DTE      2026-06-08                IC-screen near-miss OOS FAIL (MaLines/MIDDAY/h60): binom_p(drift-null)=0.4265 t_stat=-1.326 net_Sharpe=-0.552 DSR=0.001 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.551834               3765   -0.134019                0
             0dte_nearmiss_C1_confluence_3m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00              0dte_nearmiss_C1_confluence_3m_long_MIDDAY_h60                       _0DTE      2026-06-08       IC-screen near-miss OOS FAIL (C1_confluence@3m/MIDDAY/h60): binom_p(drift-null)=0.4366 t_stat=-2.086 net_Sharpe=-0.787 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.787343               5483   -0.241159                0
                    0dte_nearmiss_C2_mtf_3m_long_MIDDAY_h60              1 2026-06-08T04:58:05.953969+00:00                     0dte_nearmiss_C2_mtf_3m_long_MIDDAY_h60                       _0DTE      2026-06-08              IC-screen near-miss OOS FAIL (C2_mtf@3m/MIDDAY/h60): binom_p(drift-null)=0.3479 t_stat=-2.527 net_Sharpe=-0.908 DSR=0.000 crit_binom=False crit_economic=False crit_bh=False crit_advance=False at N_trial4=10; delta-1 SPY OOS edge not confirmed                             run_nearmiss_oos.py                                                                                    -0.907970               3847   -0.206322                0
                       b8d36478-ff4f-4019-9772-1f92130c80cb              1 2026-06-09T22:02:36.095121+00:00                                 EDGE-01-ivfcst-revert-short EDGE-01-ivfcst-revert-short      2026-06-09                                                                                                                                                                                     gate FAIL (research_loop): n_events_discovery=21.0000, n_events_oos=86.0000            2027-05-27             research_loop s3://optionsr-cemetery/EDGE-01-ivfcst-revert-short/death_certificate.json                NaN                  0         NaN             None
```
