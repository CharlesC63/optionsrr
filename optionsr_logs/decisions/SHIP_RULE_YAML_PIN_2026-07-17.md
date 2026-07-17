# hash-pin `config/ship_rule.yaml` in `lock_manifest.txt` (P-7)

**Status:** APPLIED — operator hand-commit 2026-07-17 (executed on the operator's
explicit direction, "please do the hand commit"; moved from `_staging/`, pin
line appended to `lock_manifest.txt` in the same commit). sha256 re-verified
against merged main (`4cc7eec8…`, byte-identical to the staged value — #256 did
not touch the yaml) before applying.

**Date:** 2026-07-17
**Item:** r3-ship-constants / P-7 (SESSION-10 audit finding)

## Problem

`config/ship_rule.yaml` is the sole source of truth for the promotion
thresholds (LOCK-018). Its own header asserts it is *"Hash-pinned in
lock_manifest.txt under LOCK-018"*, and `LOCK-018.md:53-55` requires a re-pin on
any mutation. **But the file is not actually present in
`optionsr_logs/decisions/lock_manifest.txt`.** The pin was never added, so the
"mutation requires a new LOCK + re-pin" invariant is currently unenforced by the
manifest — the promotion thresholds could drift with no manifest tripwire.

Verification (worktree `wf_88863a57-ee1-1`, HEAD `ab1046a`):

```
$ grep -n "ship_rule" optionsr_logs/decisions/lock_manifest.txt
(no output — not pinned)
```

## Fix (operator action)

Append the following line to `optionsr_logs/decisions/lock_manifest.txt`. Paths
in the manifest are relative to `optionsr_logs/decisions/`, so the config file
is referenced as `../../config/ship_rule.yaml` (same convention the
`../../feature_registry/...` entries already use).

```
4cc7eec86a7775bb4367c9e75601b92fb6c3962d953320888f553497a3ee6b2a  ../../config/ship_rule.yaml
```

### sha256 provenance

```
$ shasum -a 256 config/ship_rule.yaml
4cc7eec86a7775bb4367c9e75601b92fb6c3962d953320888f553497a3ee6b2a  config/ship_rule.yaml
```

The R3 branch (`fix/r3-ship-constants-single-source`) does **not** modify
`config/ship_rule.yaml` (no value change, no import — the yaml cannot import; it
is instead covered by the drift test
`tests/afml/test_ship_rule_single_source.py::test_yaml_thresholds_match_gates`).
The sha above is therefore stable across that branch's merge. If any later PR
edits `config/ship_rule.yaml` before this pin is committed, recompute the sha
from the post-edit content before appending.

## Rationale

- Restores the LOCK-018 invariant the yaml header already advertises.
- The value-drift vector (yaml thresholds diverging from `lib/afml/gates.py`) is
  now also caught in CI by `test_yaml_thresholds_match_gates`; the manifest pin
  is the second, tamper-evidence layer (any byte change to the yaml breaks the
  pinned hash).
- No LOCK text change is required: LOCK-018 already mandates the pin; this only
  makes the manifest match the standing requirement.
