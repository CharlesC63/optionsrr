# OptionsRR Glossary (Cowork memory — decoder ring)

Untracked Cowork-session memory. NOT project governance; the governed brief is the root `CLAUDE.md` (never overwrite it).

## Roles / players
| Term | Meaning |
|------|---------|
| Operator / Charles | The user. Sole merge approver. Ratifies gate decisions. |
| Cowork (this session) | Strategy/audit/oversight layer. Writes handoff prompts to `optionsr_logs/handoffs/`, interprets results, holds the rigor line. Does NOT git-write or merge. |
| Claude Code | Parallel executor session on the user's machine. Runs handoffs end-to-end (branch → build → run → PR → CI). Kickoff line: "Read and execute the file at optionsr_logs/handoffs/<file> end-to-end now. Use the branch name specified in that file." |
| Board / Group C | 3 read-only reviewer subagents (Auditor, Tester, Risk) — all must PASS for LOCK-bearing PRs; reports in `optionsr_logs/board_reports/`. |
| Guilds | Quants (sleeves/signals/indicators/feature_registry/notebooks), Devs Platform (contracts/lib/CI), Devs Infra (infra/AWS/registry via promote.py), Devs Runtime (agents/broker). Allow/deny in root CLAUDE.md. |

## Governance / methodology
| Term | Meaning |
|------|---------|
| LOCK-NN | Ratified decision record in `optionsr_logs/decisions/LOCK-*.md`; hash-pinned in `lock_manifest.txt` (lock_integrity CI). LOCK-021 deliberately reserved (S-FLOW-PERSIST, UW-blocked). LOCK-025 = gate hardening. LOCK-026 = Strategy 005 deprecation. |
| advancement gate | The four-metric ship rule: AUC ≥ 0.55, path-IC ≥ 0.04 (informational per LOCK-025 D4 in ship_metrics), DSR > 0.95, post-cost Sharpe ≥ 1.0, plus minBTL hard guard + history ≥ 252d. NEVER use the 8-letter p-word in prose — say "advancement gate" / "advance". |
| DSR | Deflated Sharpe Ratio (`lib/afml/dsr.py`). σ_SR-scaled hurdle (Bailey-LdP eq.17) fixed in PR #100; N=1 ⇒ PSR. |
| minBTL | False-Strategy-Theorem minimum backtest length (`lib/afml/minbtl.py`), hard advancement-blocking guard at threshold Sharpe. N=40@SR*=1.0 ≈ 1208 days. |
| Harvey-Liu haircut | `lib/afml/haircut.py`, report-only second multiple-testing lens. |
| PBO | Single-strategy combinatorial PBO = degenerate ~0.5 proxy → INFORMATIONAL only (LOCK-025). |
| AFML pipeline | triple_barrier(pt=1.25, sl=1.0, vert=20, vol=ewma_100); PurgedCPCV(6,2,0.01); meta-labeling; MDA/SFI in-fold; uniqueness×return weights. Locked params, manual §5. |
| N / trial_count | Honest pre-registered trial budget. No laundering a multi-variant search into N=1; no iterate-until-pass. Pre-result spec corrections (unrunnable spec, nothing peeked) are allowed once and don't increment N. |
| charter | `feature_registry/strategy_charter/*.yaml`, immutable per LOCK-023; edits need commit tagline "LOCK-023 charter amendment per decision record" + manifest re-pin. |
| cemetery | `data/cemetery.parquet` — dead-hypotheses store. Currently EMPTY (0 rows; catalog claim that M-A4 is stored there is false). |

## Data / signals
| Term | Meaning |
|------|---------|
| ORATS | Sole options-data vendor (cores/summaries/strikes EOD; 23 ETFs; Dec-2021→2026). Never modify `S_IV/client.py` ORATS_BASE_URL. Never Polygon/ThetaData. |
| Massive | OHLCV cache (`data/cache/massive`), 23 ETFs, 2020-10→2026-05. |
| UW | Unusual Whales — NO history. 5/6 signal sleeves (S-FLOW, S-NETP, S-DP, S-SM, +) are forward-only; only S-IV (+ self-computed GEX) historically backtestable. |
| GEX | Dealer gamma exposure, self-computed from ORATS strikes gamma×OI via `src/optionsr/data/historical/orats_gex_real.py`. Added nothing in 006 H2. |
| 23-ETF pilot | `PILOT_UNIVERSE_23` (universe_v2.yaml, identity-guarded). Strategy 005's locked universe = SPY/QQQ/IWM (LOCK-024). |
| strikes cache | `data/cache/orats/hist-eod-strikes/<TKR>/<DATE>_dte<lo>-<hi>.parquet`; dte1-30 band pre-warmed for all 1,341 sleeve-A event dates. |

## Indicators / sleeves shorthand
| Term | Meaning |
|------|---------|
| ema_fib_stack / bull_aligned | close > EMA8>13>21>34>55>89 ascending = up-trend regime. "Onset" = False→True transition (~1,341 events / 23 ETFs / 5.4y). |
| RAF / ready_aim_fire | State machine; FIRE_LONG (=+3) = Fisher-oversold turn-up. Rare (36 bars); structurally mutually exclusive with bull_aligned (0-event conjunction — proven). |
| 73 sub-parts / 94 features | The 9 indicators' numeric outputs (94 extracted in practice) + 7 cache-computable S-IV features (f1,f2,f3,f4,f5a,f5b,f5e). |
| Strategy 005 | VRP-IC-Index (iron condor, sleeve D). DEPRECATED (LOCK-026, DOUBLE-RED at honest N=40). |
| Strategy 006 | A-CallSpread-Fire (sleeve A trend). RESEARCH-RESTART; deprecated-on-data as 18–28 DTE debit vertical (PR #101). |
| debit_vertical_sim | `src/optionsr/sleeves/A/debit_vertical_sim.py` — reusable directional option-PnL sim (long ~0.50Δ / short ~0.30Δ, costs.yaml, off-chain MTM at triple-barrier exit). |
