# scripts/promote.py — Registry Write Path

`scripts/promote.py` is the **sole legal writer** for `models/registry.yaml` (LOCK-001, LOCK-002).
No other process, script, or human hand-edit may modify that file.

## Modes

| Mode | Flag | Description |
|---|---|---|
| Create | _(neither flag)_ | Write a new entry. Aborts if key already exists in slot. |
| Force-overwrite | `--force` | Full overwrite of an existing entry. Fields not supplied on the CLI are dropped. |
| Amend | `--amend` | Narrow field-update of an existing entry. Only fields explicitly supplied are changed; every other field is preserved byte-for-byte. Mutually exclusive with `--force`. |

## CLI synopsis

```
python scripts/promote.py \
    --slot  <current_paper|current_live|cemetery> \
    --key   <registry_key> \
    [--artifact-uri  <s3://…|file://…>] \
    [--metrics-json  <path>] \
    [--lock-ref      <LOCK-NNN>] \
    [--artifact-sha256 <filename>=<64-hex>]  # repeatable
    [--force | --amend]
```

`--artifact-uri` is required in create/force mode; optional in `--amend` mode.

## --amend: field-preservation semantics

Under `--amend`, only the fields explicitly supplied on the CLI are modified.
Every other field — including `promoted_at` — is preserved byte-for-byte.

| Field | If supplied on CLI | If NOT supplied on CLI |
|---|---|---|
| `artifact_uri` | overwrite | preserve existing value |
| `lock_ref` | overwrite | preserve existing value |
| `metrics` | overwrite entire dict | preserve existing dict |
| `artifact_sha256` | **merge**: add new keys, update existing keys, do NOT remove keys not mentioned | preserve existing dict |
| `promoted_at` | **always preserve** — the original promotion timestamp is immutable | preserve |
| any other top-level field | preserve | preserve |

### artifact_sha256 merge semantics

Given an existing entry `{hmm.pkl: OLD, lightgbm.txt: Y}` and the invocation:

```
--amend --artifact-sha256 hmm.pkl=NEW --artifact-sha256 newfile.txt=X
```

The result is `{hmm.pkl: NEW, lightgbm.txt: Y, newfile.txt: X}`.
`lightgbm.txt` is untouched because it was not mentioned.

## Mutual-exclusion matrix

| Flags | Behavior |
|---|---|
| neither `--force` nor `--amend` | abort if entry already exists |
| `--force` only | full overwrite — unsupplied fields are dropped |
| `--amend` only | narrow update per table above |
| `--force` AND `--amend` | abort: `error: --force and --amend are mutually exclusive` |
| `--amend`, entry missing | abort: `error: --amend requires existing entry at <slot>.<key>; none found` |
| `--amend`, no field flags | abort: `error: --amend requires at least one of --artifact-uri / --lock-ref / --metrics-json / --artifact-sha256` |

## Git trailers

Every registry commit carries:

```
X-Promoted-By: promote.py
```

In `--amend` mode a second trailer is added:

```
X-Promote-Mode: amend
```

This allows `git log --format=%(trailers)` to distinguish amend commits from
full-write commits in the audit trail.

## Promotion log

Every invocation writes a JSON log under `optionsr_logs/promotions/`.

- Create / force mode: `<UTC-iso>.json`
- Amend mode: `<UTC-iso>_<slot>_<key>_amend.json`

Amend-mode logs contain:

```json
{
  "mode": "amend",
  "slot": "current_paper",
  "key": "regime_v0_1_0",
  "fields_updated": ["artifact_sha256"],
  "fields_preserved": ["artifact_uri", "lock_ref", "metrics", "promoted_at"],
  "prior_entry_sha256": "<64-hex sha256 of prior YAML serialization>",
  "new_entry_sha256":   "<64-hex sha256 of amended YAML serialization>",
  "cli_args": ["--slot", "current_paper", "--key", "regime_v0_1_0", "--amend", ...]
}
```

## Worked example — sha256-only backfill

The canonical use case that motivated `--amend`: an entry was written before
artifact sha256 hashes were required, and you need to add them without
disturbing the original `promoted_at` timestamp or `metrics` dict.

```bash
python scripts/promote.py \
    --slot current_paper \
    --key  regime_v0_1_0 \
    --amend \
    --artifact-sha256 hmm.pkl=74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6 \
    --artifact-sha256 lightgbm.txt=f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4 \
    --artifact-sha256 standardizer.pkl=67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67 \
    --artifact-sha256 regime_hmm.pkl=74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6 \
    --artifact-sha256 regime_lgbm.txt=f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4 \
    --artifact-sha256 scaler.pkl=67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67
```

After this command:
- `artifact_sha256` block is populated / merged.
- `artifact_uri`, `lock_ref`, `metrics`, and `promoted_at` are unchanged.
- A new commit is added carrying both trailers.
- An `*_amend.json` log records the forensic chain.

## LOCK references

- LOCK-001: Three-group invariants — Infra owns the registry write path.
- LOCK-002: `models/registry.yaml` is the A→B firewall; only `promote.py` writes it.
