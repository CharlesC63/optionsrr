# Handoff: PR-P.2.1 — scripts/promote.py --artifact-sha256

**Guild:** Devs Guild (Lead-Infra).
**Branch:** feat/promote-artifact-sha256.
**LOCK refs:** LOCK-001 (guild invariants), LOCK-002 (registry write-path).
**Closes:** Phase 8 Auditor observation #1 (board report commit 5a24375).

---

## What changed

### New CLI flag

`--artifact-sha256 <filename>=<sha256>` is now a repeatable flag on `scripts/promote.py`.

```
python scripts/promote.py \
    --slot current_paper \
    --key regime_v0_1_0 \
    --artifact-uri s3://optionsrr-models/_regime/v0.1.0/model.joblib \
    --lock-ref LOCK-006 \
    --artifact-sha256 hmm.pkl=74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6 \
    --artifact-sha256 lightgbm.txt=f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4 \
    --artifact-sha256 standardizer.pkl=67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67 \
    --artifact-sha256 spec.yaml=82227d72816778a06ace4845886d70f2eca65b56d6627bbf7a8e312e82c3ac0a \
    --artifact-sha256 cpcv_results.parquet=55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6 \
    --artifact-sha256 model_card.md=30b59a9c76c2501242f364c9a247bdd9abff912e570579371169cd876cba5214
```

Rules enforced at invocation time:

- Each value must be in `<filename>=<sha256>` format.
- `<sha256>` must be exactly 64 lowercase hex characters.
- `<filename>` must be non-empty and must not contain `/` (no path traversal).
- Duplicate filenames in a single invocation are rejected.
- At least one `--artifact-sha256` pair is required when `--slot` is `current_paper` or `current_live`. `cemetery` is exempt.

Optional S3 re-verification (`--verify-artifacts`) is deferred to PR-P.2.1.1. See `TODO(PR-P.2.1.1)` in `scripts/promote.py` for the design sketch.

### Registry schema extension

New entries written by `promote.py` include an `artifact_sha256:` dict:

```yaml
current_paper:
  regime_v0_2_0:
    artifact_uri: s3://optionsrr-models/_regime/v0.2.0/model.joblib
    lock_ref: LOCK-006
    promoted_at: '2026-05-20T...'
    metrics:
      lgbm_auc: 0.63
    artifact_sha256:
      hmm.pkl: "74127b25...ba9bdf6"
      lightgbm.txt: "f3a8ca13...afbbba4"
      standardizer.pkl: "67252e05...fbbb8d67"
      spec.yaml: "82227d72...2c3ac0a"
      cpcv_results.parquet: "55d2e41a...4a267fb6"
      model_card.md: "30b59a9c...6cba5214"
```

The sha256 map is also written to the promotion log at `optionsr_logs/promotions/<timestamp>.json`.

---

## Backward compatibility

The existing `current_paper.regime_v0_1_0` entry was written before this PR and has no `artifact_sha256` block. It is NOT mutated by this PR. The registry reader (`promote_mod._load_registry()`, and any runtime code that calls `yaml.safe_load` on the registry) treats the missing key as absent — no crash, no KeyError. This is verified by `test_promote_existing_entry_without_sha256_still_loads` in `tests/registry/test_promote.py`.

---

## Lead-Runtime's PR-P.2.2 follow-up brief

**Goal:** drop `_REGIME_V0_1_0_ARTIFACT_SHA256` from `src/optionsr/agents/regime.py:47-54` and read sha256s from the registry instead.

**Current situation:** `agents/regime.py:47-54` has:

```python
_REGIME_V0_1_0_ARTIFACT_SHA256: dict[str, str] = {
    "hmm.pkl": "74127b25...ba9bdf6",
    "lightgbm.txt": "f3a8ca13...afbbba4",
    ...
}
```

**Read path available after this PR:**

```python
import yaml
from pathlib import Path

_REGISTRY_PATH = Path(__file__).parents[4] / "models" / "registry.yaml"

def _get_artifact_sha256(slot: str, key: str) -> dict[str, str]:
    with _REGISTRY_PATH.open() as fh:
        reg = yaml.safe_load(fh)
    entry = reg.get(slot, {}).get(key, {})
    sha256_map = entry.get("artifact_sha256")
    if sha256_map is None:
        raise RuntimeError(
            f"No artifact_sha256 block in registry for {slot}.{key}. "
            "Run promote.py --artifact-sha256 to backfill."
        )
    return sha256_map
```

**Two options for handling regime_v0_1_0 — Charles decides in PR-P.2.2:**

### Option A — Re-run promote.py to amend the existing entry in-place

Lead-Infra runs promote.py with `--force` and the full `--artifact-sha256` set against the `regime_v0_1_0` key. This writes a new `artifact_sha256:` block into `current_paper.regime_v0_1_0` and updates `promoted_at`. The six sha256 values are already known from the PR-P.1.1 body and the existing hardcoded manifest:

```
--artifact-sha256 hmm.pkl=74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6
--artifact-sha256 lightgbm.txt=f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4
--artifact-sha256 standardizer.pkl=67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67
--artifact-sha256 spec.yaml=82227d72816778a06ace4845886d70f2eca65b56d6627bbf7a8e312e82c3ac0a
--artifact-sha256 cpcv_results.parquet=55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6
--artifact-sha256 model_card.md=30b59a9c76c2501242f364c9a247bdd9abff912e570579371169cd876cba5214
```

Pros: closes the debt immediately; hardcoded constant in `agents/regime.py` can be dropped right away.
Cons: `promoted_at` timestamp changes; a new registry commit appears on main.

### Option B — Wait for regime_v0_2_0

Do nothing to `regime_v0_1_0`. The hardcoded constant in `agents/regime.py` stays until `regime_v0_2_0` ships via the new flow (which will include `--artifact-sha256` natively and populate the registry block). At that point, Lead-Runtime updates the loader to read from the registry for v0.2.0 and removes the v0.1.0 hardcoded block.

Pros: cleaner — no in-place registry amendment; v0.2.0 is the natural migration point.
Cons: the debt stays in code until v0.2.0 ships.

**Charles's call is needed before PR-P.2.2 begins.**

---

## Files changed in this PR

- `scripts/promote.py` — new `--artifact-sha256` repeatable flag; `_validate_artifact_sha256()` helper; `artifact_sha256` param added to `promote()`; written to registry entry and promotion log.
- `tests/registry/test_promote.py` — 8 new tests (tests 6-13); existing paper/live test calls updated with `artifact_sha256=_FAKE_SHA256_MAP`.
- `docs/handoffs/PR-P_2_1_promote_sha256.md` — this file.
