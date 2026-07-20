# A2 dry-run promo PR artifact — replication pre-Board

Task: A2 (`replication.py` pre-Board prerequisite + Station ⑤ dry-run promo PR + path-allowlist CI proof).

This is **not** a survivor and does not authorize a registry change. It is a dry-run packet constructed in a throwaway git repository on branch `promo/DRYRUN-A2-REPLICATION-PREBOARD` with exactly the five decision-document paths permitted by `scripts/ci/check_promo_branch.py`:

- `optionsr_logs/research/promotions/DRYRUN-A2-REPLICATION-PREBOARD/promotion_manifest.yaml`
- `optionsr_logs/reports/promotion/DRYRUN-A2-REPLICATION-PREBOARD/A1.md`
- `optionsr_logs/research/memos/DRYRUN-A2-REPLICATION-PREBOARD.md`
- `optionsr_logs/research/held_promotions/DRYRUN-A2-REPLICATION-PREBOARD.json`
- `optionsr_logs/research/auto_promo/DRYRUN-A2-REPLICATION-PREBOARD.md`

Guard invocation:

```bash
python3 scripts/ci/check_promo_branch.py main promo/DRYRUN-A2-REPLICATION-PREBOARD --repo /tmp/a2-promo-guard-repo
```

Observed result:

```text
check_promo_branch: PASS — 5 file(s) in main...promo/DRYRUN-A2-REPLICATION-PREBOARD, all allowlisted; exactly one promotion_manifest.yaml.
```

Companion test coverage: `tests/scripts/test_check_promo_branch.py` exercises clean packets, forbidden `scripts/**`, forbidden `models/registry.yaml`, forbidden `.github/**`, missing manifest, duplicate manifests, bad refs, and empty diffs.
