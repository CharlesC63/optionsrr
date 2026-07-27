# VOID-citation predicate table — the 29 research-evidence artifacts of PR #302

**Status:** audit record, not a governance decision. It changes no rule and grants no
authority. Produced 2026-07-27 while building `gov/research-evidence-remediated`.

**Purpose.** State, per artifact and per line, exactly which LOCK-035 amendment 001 §A1(a)
VOID adjudicative product it contains or cites — so that a reader can check the claim
rather than take it on trust.

All line numbers below are those of the **original** artifact as committed at `f7de4f0`
(commit A of `gov/research-evidence-remediated`). `git diff 4561522 f7de4f0 --
optionsr_logs/research/` is empty, so those bytes are also recoverable from `4561522` on
`gov/commit-research-evidence` (PR #302). Commit B prepends a banner to 14 of these files,
which shifts their line numbers; recover the originals with `git show f7de4f0:<path>`.

---

## 1. The controlling rule

`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:74-81`
(Decision A1(a)):

> **(a) Results VOID.** No gate verdict, DSR, path-IC, AUC, Sharpe, PBO, backtest
> statistic, Board opinion, or cemetery burial produced by the four campaigns in the table
> above carries **any** adjudicative weight. None may be cited — for or against any edge,
> family, sleeve, indicator, or system — in a prereg, edge report, Board record, promotion
> memo, master-plan row, or any later LOCK. They are retained as **history** and are
> stamped VOID by this record.

The four campaigns, from the table at `…LOCK-035_amendment_001….md:51-54`:

| row | correlation id | edge id | grid_size | running n_configurations |
|---:|---|---|---:|---:|
| 1 | `CAMP-7e58b8cbec974100` | `GEN-termslope-calm-condor-01` | 4 | 17 |
| 2 | `CAMP-e572eae594284ea7` | `GEN-ivrank-elevated-condor-h3` | 3 | 20 |
| 3 | `CAMP-1e81d85375a44322` | `GEN-rv10spike-dipbuy-cdv-01` | 3 | 23 |
| 4 | `CAMP-9159cf1c124148be` | `GEN-hvregime-longput-etf-01` | 4 | 27 |

## 2. The phantom burial

Three preregs and five memos — eight files, nine citation sites, enumerated in §3.3 —
cite a cemetery burial of `GEN-termslope-calm-condor-01`. **That burial does not exist.**

- `data/cemetery.parquet` holds **18 rows**. Read directly on 2026-07-27; no row carries
  `signal_id == "GEN-termslope-calm-condor-01"`.
- The 19th row was deliberately **discarded, never written** —
  `optionsr_logs/MASTER_LOG.md:1733-1736` (D-R13-2): *"`GEN-termslope-calm-condor-01`
  **discarded**, not restored … Cemetery stays at **18 rows**."*
- The only cemetery row carrying a `2027-07-06` moratorium is row 17,
  `GEN-ivstress-pcs-01` — a **different** edge, from `CAMP-6b6a0dc05fcd4eca`, which is
  **not** one of the four VOID campaigns and whose burial is genuine and citable.

So each such citation fails twice over: the cited fact is false, **and** the edge it names
is row 1 of the VOID table, so even a real burial could not have been cited.

---

## 3. Predicate table

Legend for **predicate**:

- **P** — *product*: the artifact **is** an adjudicative product of a VOID campaign.
- **C** — *citation*: the artifact **cites** a VOID campaign's product.
- **Ø** — *phantom*: the cited cemetery burial does not exist in `data/cemetery.parquet`.

### 3.1 Artifacts that are products of a VOID campaign (predicate **P**)

| # | artifact | VOID campaign (row) | where the VOID product lives |
|---:|---|---|---|
| 1 | `optionsr_logs/research/memos/CAMP-7e58b8cbec974100_gate_fail.md` | row 1 | `:6` outcome `CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium)`; `:55` `**Verdict:** FAIL (advanced=False)`; `:58-64` the four-metric table incl. `:61` `DSR 0.0000`; `:109` per-ticker Sharpe over 8681 events |
| 2 | `optionsr_logs/research/memos/CAMP-7e58b8cbec974100_pre_gate.md` | row 1 | `:93` per-ticker backtest statistics (n=8681, mean_pnl −105.2382, hit_rate 0.516, sharpe −0.090) |
| 3 | `optionsr_logs/research/memos/CAMP-e572eae594284ea7_gate_underpowered.md` | row 2 | `:6` outcome `UNDERPOWERED`; `:56` `**Verdict:** UNDERPOWERED (advanced=False)`; `:62` `DSR n/a`; `:110` per-ticker Sharpe |
| 4 | `optionsr_logs/research/memos/CAMP-e572eae594284ea7_pre_gate.md` | row 2 | `:94` per-ticker backtest statistics (n=27, sharpe −1.283); `:134` Sharpe bootstrap CI `(-4.9162, -1.2826, -0.6344)` |
| 5 | `optionsr_logs/research/memos/CAMP-1e81d85375a44322_gate_underpowered.md` | row 3 | `:6` outcome `UNDERPOWERED`; `:51` `**Verdict:** UNDERPOWERED (advanced=False)`; `:57` `DSR n/a`; `:105` per-ticker Sharpe |
| 6 | `optionsr_logs/research/memos/CAMP-1e81d85375a44322_pre_gate.md` | row 3 | `:89` per-ticker backtest statistics |
| 7 | `optionsr_logs/research/memos/CAMP-9159cf1c124148be_gate_underpowered.md` | row 4 | `:6` outcome `UNDERPOWERED`; `:56` `**Verdict:** UNDERPOWERED (advanced=False)`; `:62` `DSR 0.0000`; `:110` per-ticker Sharpe |
| 8 | `optionsr_logs/research/memos/CAMP-9159cf1c124148be_pre_gate.md` | row 4 | `:94` per-ticker backtest statistics |

### 3.2 Preregs of a VOID campaign (predicate **P**, weaker form)

A prereg contains no gate verdict, so it is not itself one of the products §A1(a)
enumerates. It is nonetheless the hypothesis record of a campaign whose every result is
VOID, and is banner-stamped so no reader mistakes the campaign for live evidence.

| # | artifact | VOID campaign (row) | anchor |
|---:|---|---|---|
| 9 | `optionsr_logs/research/prereg/PREREG-CAMP-7e58b8cbec974100.md` | row 1 | `:5`, `:6` `GEN-termslope-calm-condor-01`; `:25` `'edge_id': 'GEN-termslope-calm-condor-01'` |
| 10 | `optionsr_logs/research/prereg/PREREG-CAMP-e572eae594284ea7.md` | row 2 | `:5`, `:6`, `:25` `GEN-ivrank-elevated-condor-h3` |
| 11 | `optionsr_logs/research/prereg/PREREG-CAMP-1e81d85375a44322.md` | row 3 | `:5`, `:6`, `:25` `GEN-rv10spike-dipbuy-cdv-01` |
| 12 | `optionsr_logs/research/prereg/PREREG-CAMP-9159cf1c124148be.md` | row 4 | `:5`, `:6`, `:25` `GEN-hvregime-longput-etf-01` |

### 3.3 Citations of a VOID campaign product (predicate **C**) — all also **Ø**

**Nine sites in eight files.** Every one cites the `GEN-termslope-calm-condor-01` cemetery
burial — row 1 of the VOID table — and every one cites a row that does not exist.

One row per site; the `#` column continues the numbering of §3.1/§3.2, so a file that
already appeared there keeps its number.

| # | artifact | line | verbatim citation |
|---:|---|---:|---|
| 13 | `optionsr_logs/research/prereg/PREREG-CAMP-d7a5c35798c84b0f.md` | `:25` | `'GEN-termslope-calm-condor-01 (buried, moratorium 2027-07-06): acknowledged — calm-regime condor selling on term_slope_30_90; no overlap in column, regime, side, or structure.'` (inside `cemetery_ack`) |
| 14 | `optionsr_logs/research/prereg/PREREG-CAMP-e2fd59554d824e22.md` | `:25` | `'GEN-termslope-calm-condor-01: buried term-slope calm-regime iron condor. Material difference: opposite regime …'` (inside `cemetery_ack`; asserts the burial, names no moratorium date) |
| 11 | `optionsr_logs/research/prereg/PREREG-CAMP-1e81d85375a44322.md` | `:22` | `MATERIAL DIFFERENCES from acknowledged burials: … GEN-termslope-calm-condor-01 was a CALM-regime positive-term-slope iron condor …` (inside `## Mechanism`) |
| 11 | *(same file, second site)* | `:25` | `'cemetery_ack': ['EDGE-01-ivfcst-revert-short', 'GEN-ivstress-pcs-01', 'GEN-termslope-calm-condor-01']` |
| 1 | `optionsr_logs/research/memos/CAMP-7e58b8cbec974100_gate_fail.md` | `:154-157` (§7 header at `:152`) | §7 *Nearest cemetery analog* → `**signal_id:** GEN-termslope-calm-condor-01` + a full gate-FAIL `retirement_reason` (`bh_fdr_pass=1.0000, binom_p_discovery=0.0013, … threshold=0.0250`). Self-referential: the campaign's own never-written burial. |
| 3 | `optionsr_logs/research/memos/CAMP-e572eae594284ea7_gate_underpowered.md` | `:155-158` (§7 header at `:153`) | §7 *Nearest cemetery analog* → same `signal_id` + same `retirement_reason` string |
| 4 | `optionsr_logs/research/memos/CAMP-e572eae594284ea7_pre_gate.md` | `:139-142` (§7 header at `:137`) | §7 *Nearest cemetery analog* → same `signal_id` + same `retirement_reason` string |
| 5 | `optionsr_logs/research/memos/CAMP-1e81d85375a44322_gate_underpowered.md` | `:13` | `MATERIAL DIFFERENCES from acknowledged burials: … GEN-termslope-calm-condor-01 was a CALM-regime positive-term-slope iron condor …` |
| 6 | `optionsr_logs/research/memos/CAMP-1e81d85375a44322_pre_gate.md` | `:13` | same sentence |

`PREREG-CAMP-1e81d85375a44322.md` and the two `CAMP-1e81d85375a44322_*` memos carry
**both** predicates: they are products of VOID row 3 *and* they cite VOID row 1.

**Reproducing the nine sites.**

```
git grep -n GEN-termslope-calm-condor-01 f7de4f0 -- \
    optionsr_logs/research/prereg optionsr_logs/research/memos \
    optionsr_logs/research/needs_human_review | wc -l      # -> 18
git grep -l GEN-termslope-calm-condor-01 f7de4f0 -- \
    optionsr_logs/research/prereg optionsr_logs/research/memos \
    optionsr_logs/research/needs_human_review | wc -l      # -> 10
```

Of those 18 lines, **9 are identity lines** of `CAMP-7e58b8cbec974100` itself — the
campaign whose edge id *is* `GEN-termslope-calm-condor-01`: its prereg `:5`, `:6`, `:25`;
`…_pre_gate.md` `:1`, `:5`, `:93`; `…_gate_fail.md` `:1`, `:5`, `:109`. Those name the edge
because the file belongs to it, not because they cite a burial. 18 − 9 = **9 burial
citations**. Two of the 10 files (`PREREG-CAMP-7e58b8cbec974100.md` and
`CAMP-7e58b8cbec974100_pre_gate.md`) contain identity lines only, so 10 − 2 = **8 files**.

### 3.4 Artifacts with no VOID predicate (post-hoc provenance block only, no banner)

Fifteen artifacts: 29 total, minus the 8 of §3.1, the 4 of §3.2, and the 2 files whose
only predicate is a §3.3 citation (`PREREG-CAMP-d7a5c35798c84b0f.md`,
`PREREG-CAMP-e2fd59554d824e22.md` — every other §3.3 row is already counted in §3.1 or
§3.2). None of the 15 carries a banner.

| artifact | why no predicate |
|---|---|
| `prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md` | `GEN-ivstress-pcs-01`; adjudicated 2026-07-17, pre-dates the four tainted campaigns; not in the VOID table |
| `prereg/PREREG-CAMP-6cb0c15230dc4e50.md` | `GEN-skewrich-putcredit-h2-01`; same |
| `prereg/PREREG-CAMP-edb3eccaf02540b9.md` | BLOCKED-ON-DATA; gate never ran |
| `prereg/PREREG-CAMP-54e484f5a8b54505.md` | BLOCKED-ON-DATA; gate never ran |
| `prereg/PREREG-CAMP-23cf1127de354974.md` | BLOCKED-ON-DATA; gate never ran; cites no VOID edge |
| `memos/CAMP-6b6a0dc05fcd4eca_gate_fail.md` | its §7 cemetery analog at `:150` is `GEN-ivstress-pcs-01` — cemetery row 17, a **real** burial from a **non-VOID** campaign |
| `memos/CAMP-6b6a0dc05fcd4eca_pre_gate.md` | §7 at `:135-137` = "No comparable cemetery entry within similarity threshold." |
| `memos/CAMP-6cb0c15230dc4e50_gate_underpowered.md` | §7 at `:148-150`, same sentence |
| `memos/CAMP-6cb0c15230dc4e50_pre_gate.md` | §7 at `:135-137`, same sentence |
| `memos/CAMP-23cf1127de354974_blocked.md` | blocked; gate did not run; no VOID citation |
| `memos/CAMP-54e484f5a8b54505_blocked.md` | same |
| `memos/CAMP-d7a5c35798c84b0f_blocked.md` | same — the memo's `## 3. Edge spec` table does not reproduce `cemetery_ack`, so the phantom citation in its prereg does **not** appear here |
| `memos/CAMP-e2fd59554d824e22_blocked.md` | same |
| `memos/CAMP-edb3eccaf02540b9_blocked.md` | same |
| `needs_human_review/NEEDS-REVIEW-CAMP-14b3bce9484748dc.md` | `EDGE-01-ivfcst-revert-short`, 2026-06-09; not a VOID campaign. Separately: its ADVANCE was later diagnosed as a `_series` self-join `n_events` leak and the gate repaired — `optionsr_logs/decisions/LOCK-031_gate_fix_uniqueness.md:9-10,71,89` |

### 3.5 Totals, each reproducible by the command beside it

29 artifacts (`git diff --name-only f7de4f0^ f7de4f0 | wc -l` → 29).

| count | what | command |
|---:|---|---|
| 12 | files carrying the `⛔ VOID — DO NOT CITE ⛔` banner — the 8 of §3.1 plus the 4 of §3.2 | `grep -rl "VOID — DO NOT CITE" optionsr_logs/research \| wc -l` |
| 2 | files carrying the weaker `⚠️ CITATION CORRECTION` banner — `PREREG-CAMP-d7a5c35798c84b0f.md` and `PREREG-CAMP-e2fd59554d824e22.md`, which cite a VOID product but are **not** themselves VOID (§3.6) | `grep -rl "CITATION CORRECTION" optionsr_logs/research \| wc -l` |
| 14 | files carrying a banner of either kind | sum of the two rows above |
| 29 | files carrying a post-hoc commit-provenance block | `grep -rl "POST-HOC COMMIT PROVENANCE" optionsr_logs/research \| wc -l` |
| 9 | phantom-burial citation sites, across 8 files | derivation at the end of §3.3 |
| 1 | of the four §3.2 VOID-campaign preregs that *also* carries phantom-burial citations — `PREREG-CAMP-1e81d85375a44322.md`, at two sites | `git grep -l GEN-termslope-calm-condor-01 f7de4f0 -- optionsr_logs/research/prereg` → 4 files: `1e81`, `7e58`, `d7a5`, `e2fd`; of these only `1e81` is in §3.2, and `7e58`'s hits are its own edge id |

### 3.6 Why `d7a5` and `e2fd` are NOT stamped VOID

`CAMP-d7a5c35798c84b0f` and `CAMP-e2fd59554d824e22` appear in **neither** the
four-campaign VOID table (`…LOCK-035_amendment_001….md:51-54`) nor either trial manifest
(`grep -c d7a5c35798c84b0f optionsr_logs/trial_manifest.json
optionsr_logs/generated_trial_manifest.json` → `0` for both; same for `e2fd59554d824e22`).
Both campaigns were BLOCKED-ON-DATA, so the gate never ran and they produced no
adjudicative product and consumed no §A1(b) multiplicity spend. What is defective in each
is a **single citation**, not the artifact. Their banners say exactly that.

---

## 4. The separate defect: none of these was committed prereg-first

`optionsr_logs/decisions/LOCK-034_charter_v2.md:186` names "prereg-first commits" in the
charter's **Append-only evidence** invariant — bullet 7 under the heading at `:172`:

> 7. **Append-only evidence:** activity ledger, prereg-first commits, cemetery with
>    moratoria, trial manifest as the DSR denominator.

Check it with
`grep -Hn "prereg-first commits" optionsr_logs/decisions/LOCK-034_charter_v2.md`, which
returns line 186 and nothing else. None of the 11 preregs satisfied it.

`git log --all -- optionsr_logs/research/prereg/` shows the whole directory's history:
five 2026-06 preregs were committed contemporaneously (e.g. `16dc924`, 2026-06-09
22:02:29Z, matching `PREREG-CAMP-1787a8f15e3d40d7.md`'s own `Committed:` stamp to the
second), and then the practice stopped. All **11** preregs in this tranche first entered
git on 2026-07-27 as `4561522` (commit A of this branch carries byte-identical copies —
`git diff 4561522 f7de4f0 -- optionsr_logs/research/` is empty) — days to weeks after
their campaigns ran. Per-file check: for each of the 29 artifacts,
`git log --all --diff-filter=A --format='%h %cI' -- <path>` lists `4561522` (committer
date 2026-07-27T06:31:08Z) as the earliest add, and nothing before it. Sort by **committer**
date, not author date — cherry-picking commit A carried `4561522`'s author date forward, so
its copies share it.

| prereg | loop wrote to disk | campaign adjudicated | results landed on `origin/main` | prereg entered git | verdict |
|---|---|---|---|---|---|
| `CAMP-54e484f5a8b54505` | 2026-07-10T16:40:16Z | BLOCKED (gate never ran) | — | 2026-07-27 | retro-commit |
| `CAMP-6b6a0dc05fcd4eca` | 2026-07-17T22:10:40Z | gate FAIL 2026-07-17T22:18Z | `1170903` / `61b7a00` (2026-07-17T22:18Z) + `b6f0a96` cemetery burial (2026-07-18T00:49:52Z) | 2026-07-27 | retro-commit; **results on main 9 days earlier** |
| `CAMP-6cb0c15230dc4e50` | 2026-07-17T22:18:56Z | gate UNDERPOWERED 2026-07-17T22:41Z | `f3412c4` / `5f2c82b` (2026-07-17T22:41Z) | 2026-07-27 | retro-commit; **results on main 9 days earlier** |
| `CAMP-edb3eccaf02540b9` | 2026-07-17T22:41:11Z | BLOCKED (gate never ran) | — | 2026-07-27 | retro-commit |
| `CAMP-7e58b8cbec974100` | 2026-07-18T07:06:31Z | gate FAIL 2026-07-18T08:00Z **(VOID)** | `18945ef` / `38ed37f`, authored 2026-07-18T08:00Z, on main 2026-07-27T02:47:24Z | 2026-07-27T06:31:08Z | retro-commit; **results on main ~3h44m earlier** |
| `CAMP-e572eae594284ea7` | 2026-07-18T08:00:16Z | gate UNDERPOWERED 2026-07-18T08:07Z **(VOID)** | `9fe64f7` / `5fe1646`, authored 2026-07-18T08:07Z, on main 2026-07-27T02:47:24Z | 2026-07-27T06:31:08Z | retro-commit; **results on main ~3h44m earlier** |
| `CAMP-1e81d85375a44322` | 2026-07-18T08:33:35Z | gate UNDERPOWERED 2026-07-18T08:39Z **(VOID)** | `529278c` / `7ac998e`, authored 2026-07-18T08:39Z, on main 2026-07-27T02:47:24Z | 2026-07-27T06:31:08Z | retro-commit; **results on main ~3h44m earlier** |
| `CAMP-9159cf1c124148be` | 2026-07-21T01:29:14Z | gate UNDERPOWERED 2026-07-21T01:38Z **(VOID)** | `b7a160a` / `f90f4f7`, authored 2026-07-21T01:38Z, on main 2026-07-27T02:47:24Z | 2026-07-27T06:31:08Z | retro-commit; **results on main ~3h44m earlier** |
| `CAMP-e2fd59554d824e22` | 2026-07-22T00:03:47Z | BLOCKED (gate never ran) | — | 2026-07-27 | retro-commit |
| `CAMP-d7a5c35798c84b0f` | 2026-07-22T00:03:49Z | BLOCKED (gate never ran) | — | 2026-07-27 | retro-commit |
| `CAMP-23cf1127de354974` | 2026-07-22T01:14:49Z | BLOCKED (gate never ran) | — | 2026-07-27 | retro-commit |

**11 of 11 are retro-commits. 6 of 11 had their campaign's results committed to
`origin/main` before the prereg itself reached git.** The remaining 5 blocked on data, so
they produced no result to land — but their campaigns still ran, and blocked, first.

The four VOID rows' result commits reached `origin/main` through the PR #297 rebase-replay
(`2f15d1d`), which is why their author dates (2026-07-18 / 07-21) and their commit dates
(2026-07-27T02:47:24Z) differ. Both dates precede `4561522`.

---

## 5. Durability — why the memos could not simply be withheld

`src/optionsr/lib/persist.py:89-97` `_MIRROR_DIRS`:

```
optionsr_logs/reports
optionsr_logs/activity
optionsr_logs/research/prereg          <-- mirrored
optionsr_logs/research/auto_promo
optionsr_logs/research/needs_human_review   <-- mirrored
optionsr_logs/audits
optionsr_logs/decisions
```

`optionsr_logs/research/memos` is **not** in `_MIRROR_DIRS`, and no memo appears in
`_MIRROR_FILES` (`persist.py:100-105`). The live mirror state confirms it empirically:
`optionsr_logs/.persist_mirror_state.json` has **228 entries** — **14** under
`research/prereg`, **1** under `research/needs_human_review`, **0** under
`research/memos`. That file is ignored by `.gitignore:77`
(`git check-ignore -v optionsr_logs/.persist_mirror_state.json` prints that rule), so it
exists only in the operator's working copy and every mirror-state claim below must be
checked there.

Hashing each of the 29 committed blobs and looking it up in that state file:

| class | count | S3 copy byte-identical to the committed bytes? |
|---|---:|---|
| preregs | 11 | **yes** — all 11 sha256s match the mirror-state entry exactly |
| `NEEDS-REVIEW` record | 1 | **yes** |
| memos | 17 | **no mirror entry at all** |

`optionsr_logs/research/memos` also has **zero** files on `origin/main`
(`git ls-tree -r origin/main --name-only | grep -c optionsr_logs/research/memos` → `0`),
and the path is not ignored
(`git check-ignore -v optionsr_logs/research/memos/CAMP-7e58b8cbec974100_gate_fail.md`
exits 1 with no output).

**The memo files no longer exist in the operator's main checkout.** A four-probe search of
the machine on 2026-07-27 found:

1. `ls -la /…/optionsrr/optionsr_logs/research/memos` → **No such file or directory**;
2. `find /…/optionsrr -name CAMP-7e58b8cbec974100_gate_fail.md -not -path '*/.git/*'` →
   hits only inside git **worktrees** of this repo that have commit A checked out; none in
   the main checkout;
3. `find /…/optionsrr -name memos -type d -not -path '*/.git/*'` → `optionsr_logs/memos`,
   `quants/_template/memos`, and per-worktree copies of those; every `research/memos` hit
   is a worktree with commit A checked out;
4. `grep -RHn CAMP-7e58b8cbec974100 src/ tests/ scripts/ docs/ --exclude=void_citation_predicate_table.md`
   → no match (exit 1). **This file is excluded because it quotes that correlation id
   throughout**; without the exclusion the only file the grep matches is this one.

The operator's `optionsr_logs/research/prereg/` likewise holds only **3** files today (the
2026-06 tranche), not 14.

So the 17 memo **files** exist only as git objects reachable from
`gov/commit-research-evidence` and `gov/research-evidence-remediated`, plus the working
copies in the worktrees that have those branches checked out. Close both branches unmerged
and remove those worktrees, and the files are reachable from no ref; a later `git gc` then
collects them.

**But the campaigns' RESULTS are not unique to the memos, and this table previously implied
they were.** `optionsr_logs/reports/` is excluded by the repo's local, untracked exclude
file: `git check-ignore -v
optionsr_logs/reports/EDGE_GEN-termslope-calm-condor-01_2026-07-18.md` prints
`.git/info/exclude:34: optionsr_logs/reports/`. It therefore exists only in the operator's
working copy — the commands in this paragraph must be run **there**. There it holds **13**
edge reports (`ls optionsr_logs/reports | wc -l` → 13). That directory **is** in
`_MIRROR_DIRS` (`src/optionsr/lib/persist.py:90`), and all 13 have an entry in
`optionsr_logs/.persist_mirror_state.json` — so all 13 have an S3 copy. Among them are the
edge reports of all four VOID campaigns:

| VOID row | edge report on disk and in the mirror state |
|---:|---|
| 1 | `optionsr_logs/reports/EDGE_GEN-termslope-calm-condor-01_2026-07-18.md` |
| 2 | `optionsr_logs/reports/EDGE_GEN-ivrank-elevated-condor-h3_2026-07-18.md` |
| 3 | `optionsr_logs/reports/EDGE_GEN-rv10spike-dipbuy-cdv-01_2026-07-18.md` |
| 4 | `optionsr_logs/reports/EDGE_GEN-hvregime-longput-etf-01_2026-07-21.md` |

Row 1's report carries, verbatim, `**gate verdict:** FAIL (advanced=False)`,
`**AUC:** 0.5175`, `**path-IC:** 0.0424`, `**DSR:** 0.0000`,
`**net Sharpe √(events/yr):** -2.8576`, `**n events (discovery):** 8681`, and a full
"Disjoint OOS confirmation window" block — the same adjudicative figures §A1(a) voids. So:

- what is genuinely unique to the memos is the **memo text**: the literature layer, the
  Board critique, the empirics/bootstrap sections and the §7 cemetery analog. The gate
  numbers themselves survive elsewhere;
- these reports are **not tracked by git** (`git ls-tree -r origin/main --name-only |
  grep -c optionsr_logs/reports` → `0`), and are locally excluded (`.git/info/exclude:34`),
  so they are invisible to a reviewer working from the repo — but they are on disk and in
  S3;
- **and therefore the §A1(a) VOID sweep is incomplete in a way this PR does not fix.** Four
  VOID campaigns' gate verdicts sit **unstamped** in an S3-mirrored directory. Stamping
  them is out of scope here — `optionsr_logs/reports/` is not in this PR's diff — and is
  recorded as follow-up work, not as something this PR accomplished.

Withholding the memos is still not the conservative option: it deletes the only copy of
the memo text. But the claim is narrower than "the loop's only record of eleven campaigns".
The 11 preregs and the `NEEDS-REVIEW` record are safe either way, because S3 holds
byte-identical copies.

---

## 6. Method note — why append rather than remove

`optionsr_logs/decisions/LOCK-034_charter_v2.md:186` places "prereg-first commits"
inside the **Append-only evidence** invariant.

`grep -rn immutable optionsr_logs/decisions/` returns 40 lines across 21 files. The only
`*_PREREG_*.md` study records among them are these four, and each scopes immutability to
the experiment's specification, not to the file's bytes:

- `optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md:204` — "the design is
  immutable for this study"
- `optionsr_logs/decisions/ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md:301` — same
  sentence
- `optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md:160` — "the
  design is immutable for this trial"
- `optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md:239` — "After the
  first OOS result is computed, this spec is immutable"

This remediation honours that scoping: `## Mechanism` and `## Params` are untouched in
every prereg, and every reported number in every memo is unchanged. It does **not** claim
that no rule anywhere forbids editing these files — only that the four records that speak
to immutability speak about the design/spec.

A sibling marker file was rejected because it does not travel with the artifact: `git show`,
an S3 fetch, a copy-paste into a Board packet, or a future agent's `read_text` all deliver
the artifact without the marker. The banner does travel.

The original bytes remain recoverable at commit A of this branch (`f7de4f0`) and, since
`git diff 4561522 f7de4f0 -- optionsr_logs/research/` is empty, at `4561522` on
`gov/commit-research-evidence`.
