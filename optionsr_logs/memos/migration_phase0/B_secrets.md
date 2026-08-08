# TASK B — Credential Location Inventory (locations only; no values inspected)

Verified 2026-08-07 on the laptop. Migration target: repo at `~/optionsrr` on the mini, same shortname assumed (plan D2).

## Credential map

| Credential | Storage location (laptop) | Consumer (component that reads it) | Migration transfer method |
|---|---|---|---|
| AWS (research lake S3) | `~/.aws/credentials` profile `[optionsrr]` + `~/.aws/config` `[profile optionsrr]`; profile name also hardcoded/defaulted throughout `src/optionsr` (`boto3.Session(profile_name="optionsrr")` in ingest/persist/data modules; `src/optionsr/lib/persist.py:149`, `src/optionsr/ingest/massive_bars/source.py:73`); `AWS_PROFILE` also exported in `~/.zshrc` and set in `~/.optionsrr/.env` | All lake readers/writers (`src/optionsr/data/**`, `src/optionsr/ingest/**`, `src/optionsr/lib/persist.py`), Secrets Manager lookups (see below), `src/optionsr/lib/buckets.py` (bucket name only, env-overridable via `OPTIONSRR_RESEARCH_BUCKET`) | Copy `~/.aws/credentials` + `~/.aws/config` to mini (or re-run `aws configure --profile optionsrr`). Keep profile NAME `optionsrr` exactly — it is hardcoded. Do NOT copy stale siblings `credentials.bak.1779344349` / `config.broken.1779344349` |
| ORATS token | Primary: AWS Secrets Manager `optionsr/prod/orats/token` (resolved via `optionsrr` AWS profile, us-east-1); fallbacks: env `ORATS_TOKEN`, then `~/.optionsrr/.env` (`ORATS_TOKEN` present there) | `src/optionsr/data/historical/_orats_base.py` (`resolve_orats_token`, AWS-first), `src/optionsr/signals/S_IV/client.py` | Nothing to move for the primary — follows the AWS profile. Copy `~/.optionsrr/.env` for the offline fallback |
| Massive S3 flat-files keys | Primary: AWS Secrets Manager `optionsr/prod/massive/s3` (`src/optionsr/ingest/massive/pullers.py:65`); env fallback `MASSIVE_S3_ACCESS_KEY` / `MASSIVE_S3_SECRET_KEY` / `MASSIVE_S3_ENDPOINT` / `MASSIVE_S3_BUCKET` + `MASSIVE_API_KEY`, all present in `~/.optionsrr/.env` | `src/optionsr/ingest/massive_bars/source.py` (`make_source_s3_client`), `src/optionsr/ingest/massive/pullers.py`, `scripts/ingest_massive_flatfiles.py` | Follows AWS profile for primary; copy `~/.optionsrr/.env` for env fallback |
| Unusual Whales token | Primary: AWS Secrets Manager `optionsr/prod/uw/token`; fallback `UNUSUAL_WHALES_TOKEN` in `~/.optionsrr/.env` (`UW_TOKEN` named in repo `.env.example` only) | `src/optionsr/data/uw.py`, `src/optionsr/data/historical/uw_darkpool.py`, `uw_gex.py` | Follows AWS profile; copy `~/.optionsrr/.env` for fallback |
| Alpaca paper keys | Repo-root `.env` (git-ignored, 288 B, contains exactly `ALPACA_PAPER_API_KEY`, `ALPACA_PAPER_API_SECRET`) | `src/optionsr/agents/broker/config.py` (`resolve_alpaca_credentials`: process env → explicit dotfile → `$CWD/.env`), consumed by `alpaca_adapter.py`; run daily by `scripts/broker/run_paper_cycle.py` via launchd `com.optionsrr.paper-shadow-cycle` (cwd = repo root, no plist env) | Copy repo-root `.env` to `~/optionsrr/.env` on the mini (it is NOT in git). The paper-shadow launchd job depends on it being at the new repo root |
| tastytrade cert creds | **NOT populated anywhere found.** Expected vars `TT_CERT_CLIENT_ID` / `TT_CERT_CLIENT_SECRET` / `TT_CERT_REFRESH_TOKEN` (+ prod `TT_*`) exist only as placeholders in `.env.example`; absent from repo `.env`, `~/.optionsrr/.env`, shell profiles, and Secrets Manager names in code | `src/optionsr/agents/broker/config.py` (`resolve_credentials`: env → dotfile → `$CWD/.env`), `tastytrade_adapter.py` (cert hard-assert) | Nothing to migrate; re-provision OAuth creds into repo `.env` on the mini when the cert path is next exercised |
| Anthropic API key (research loop) | `~/.optionsrr/.env` (`ANTHROPIC_API_KEY`) — the loop resolves process env then `~/.optionsrr/.env` ONLY (`src/optionsr/agents/research/auth.py:62-63`); ALSO exported inline in `~/.zshrc` (duplicate source for interactive shells) | `src/optionsr/agents/research/auth.py` + all loop scripts (`scripts/research/run_loop_cycle.py`, `run_backlog_campaign.py`, `run_retest_campaign.py`, smoke scripts) | Copy `~/.optionsrr/` dir (mode 700, `.env` mode 600) to the mini home. Decide whether to reproduce the `~/.zshrc` export or consolidate to `~/.optionsrr/.env` only |
| GitHub | `gh` CLI: account `CharlesC63`, stored in **keyring** (macOS Keychain), git protocol **https**; remote `origin = https://github.com/CharlesC63/optionsrr.git`; additionally `SWARM_GH_TOKEN` in `~/.optionsrr/.env` | `gh` CLI, git push/pull (https via gh credential helper), swarm scripts using `SWARM_GH_TOKEN` | Re-auth on mini: `gh auth login` (keychain entries do not transfer cleanly). `SWARM_GH_TOKEN` transfers with `~/.optionsrr/.env` |
| IBKR (stale) | `IBKR_HOST` / `IBKR_PORT` / `IBKR_CLIENT_ID` in `~/.optionsrr/.env` | None found in current code (charter forbids `ib_insync`) | Do not migrate; candidate for deletion |
| Polygon key (stale) | `POLYGON_API_KEY` exported inline in `~/.zshrc` | None (charter: never Polygon) | Do not migrate; candidate for deletion |

## Dotenv / secrets files found (existence only)

- `/Users/charleslyding/Documents/Projects/optionsrr/.env` (288 B — Alpaca paper pair only)
- `/Users/charleslyding/Documents/Projects/optionsrr/.env.example` (placeholders, committed)
- `~/.optionsrr/.env` (603 B, mode 600 — main vendor/LLM secrets file) and `~/.optionsrr/.env.save` (older copy — review before migrating)
- `~/.aws/credentials`, `~/.aws/config` (+ stale `credentials.bak.1779344349`, `config.broken.1779344349`)
- `~/.zshrc` contains inline `ANTHROPIC_API_KEY` and `POLYGON_API_KEY` exports (values inline in the rcfile)
- No `.env` in the p0-fix-package worktree; launchd plists carry NO credential env vars (only PYTHONPATH/AWS retry knobs)

## Minimal transfer set for the mini

1. `~/.aws/{credentials,config}` (profile `optionsrr`) — unlocks S3 lake AND all three Secrets Manager-backed vendor tokens (ORATS, Massive, UW).
2. `~/.optionsrr/.env` — Anthropic key (research loop hard-requires this path) + vendor fallbacks + SWARM_GH_TOKEN.
3. Repo-root `.env` → `~/optionsrr/.env` — Alpaca paper keys for the shadow cycle.
4. `gh auth login` fresh on the mini (keychain-backed; re-auth, not copy).
