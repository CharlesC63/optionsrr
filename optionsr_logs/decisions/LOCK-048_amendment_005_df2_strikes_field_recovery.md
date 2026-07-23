# LOCK-048 amendment 005 — DF-2 strikes field-recovery resolution (byte-untouched v1 + versioned extension)

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to make LOCK fixes (SESSION-19, 2026-07-23: "I give you authority for
fixes including lock fixes. please fix."), acting on the Fable-5 institutional
audit (`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, Risk #2 /
Recommendation R1). Ratified under that delegation via the am-002/am-003
ceremony (moved into `optionsr_logs/decisions/`, sha256 appended to
`lock_manifest.txt` in the same commit).

**Amends:** LOCK-048 amendment 002 (RATIFIED 2026-07-17, `b7e147c`) — this is a
**CLARIFICATION consistent with**, not an override of, am-002's binding rail
(Decision A1 derivation notes, lines ~89–90): *"existing transcoded strikes
partitions are NEVER rewritten (R3 byte-stability); all new material lands in the
versioned derived dataset only."* It **supersedes the master-plan §12A DF-2 row's
"widen the transcode … re-upload" wording**, which — as written — directed an
in-place rewrite of the frozen `strikes` dataset that am-002 forbids (a live,
unacknowledged cross-channel contradiction; two audit facets confirmed it
independently, and the transcoder's own guard at
`src/optionsr/ingest/orats/strikes_transcode.py:461,476` already enforces the
prohibition).

---

## Decision A1 — DF-2 recovers the dropped SMV fields into a NEW versioned dataset, never in-place

The ~25 ORATS SMV strikes fields currently dropped by the transcode
(`SMV_HEADER` = 39 cols; the lake `strikes` contract keeps 14) — the
signal-bearing ones being `smoothSmvVol`, `extVol`, the per-side IV bid/ask
(`cBidIv`/`cAskIv`/`pBidIv`/`pAskIv`), the financing fields
(`iRate`/`divRate`/`residualRateData`), the theoreticals
(`cValue`/`pValue`/`extCTheo`/`extPTheo`/`driftlessTheta`), the underlier prices
(`stkPx`/`spot_px`), `yte`, and `rho`/`phi` — are recovered into a **NEW
per-contract derived dataset** (working name `strikes_ext`), keyed identically to
`strikes` (`trade_date, ticker, expir_date, strike, option_type`) so it joins
1:1 to the frozen chain. **The frozen `strikes` v1 partitions remain
byte-identical** — no re-transcode, no re-upload, no schema change to `strikes`;
the O-0 contract and its ~21 consumers are untouched. This is exactly am-002 R3's
"all new material lands in the versioned derived dataset only," and mirrors the
DF-3 / PR #292 (`b28f8e4`) pattern that the audit named the model deliverable
(R3′-versioned, provenance-pinned, alias-folded). All fields are recovered from
the LOCAL SMV bulk (`orats/smv_strikes/**`) — no ORATS API, no new subscription.

## Decision A2 — roles, provenance, per-campaign binding (pinned at build)

When DF-2 builds `strikes_ext` it MUST: (a) pin each recovered column's
provenance and physical type from the SMV header (the O-0 discipline); (b) assign
each a binding column ROLE in `column_roles.py` + the `config/data_coverage.yaml`
mirror (e.g. an IV bid/ask *spread* is an alpha_candidate; the raw financing
`iRate`/`divRate` are control_filter/conditioner — never a standalone alpha
trial; `smoothSmvVol` an alpha_candidate vol estimator); (c) register any
cross-dataset twins in `column_aliases.py` (LOCK-035 dedup — e.g. a `strikes_ext`
smoothed-vol vs an `iv_surface` twin); (d) record per-campaign schema binding in
`config/data_coverage.yaml`; (e) carry the DF-1 honest-data-gate + R3/R3′/R4 rails
and a v1-strikes byte-stability CI invariant. The exact column set and roles are
pinned in the DF-2 build PR under this amendment (a further amendment is NOT
required for that build, provided it conforms to A1).

## Decision A3 — master-plan §12A DF-2 correction

The §12A DF-2 row is edited to cite this amendment and to replace the in-place
"widen the transcode … re-upload" language with the versioned-extension approach.
The plan/ledger channel PROPOSES; a LOCK BINDS (see the omnibus one-way rule the
same remediation lands). DF-2 stays a `blocked/agent-build` task — this amendment
unblocks its APPROACH, it does not build it.

## Conditions

1. No gate constants, book rosters, `liquid_priced` thresholds, publish ceilings,
   or the four-metric ship rule change. No arming (GATE 4) or paper/live
   (LOCK-029) authority granted or implied.
2. Frozen `strikes` v1 byte-stability is preserved and made a CI invariant by the
   DF-2 build; any future need to touch v1 requires its own amendment.
3. The DF-2 build's column set, roles, and aliases are the pin once its first
   `strikes_ext` partition is written; changes thereafter require an amendment.

## Signatures

- Operator: Charles Lyding — RATIFIED via explicit in-session delegation of
  LOCK-fix authority to the build session (2026-07-23), acting on the Fable-5
  audit R1.
- Drafted + ratified by: build session (Claude, SESSION-19 remediation) under
  that delegation.
