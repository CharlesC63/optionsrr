# DATA-4 — Research-lake QA cadence (scheduled data audit)

**Closes §13-DATA DATA-4.** The 34-check / 6-dimension research-lake audit
(`scripts/audit_research_lake.py`) is repeatable and budget-bounded, but until
now it was scheduled **nowhere** (no workflow, no launchd job, the loop never
invoked it). This stands up the missing **cadence** so silent lake regressions
surface within a week instead of at the next campaign. It is the SR 26-2
*ongoing monitoring* leg — distinct from the event-driven §9-A P1.5 re-run that
fires on an *expanded* substrate.

## What ships (build artifacts — nothing is armed)

| File | Role |
|---|---|
| `scripts/research/com.optionsrr.lake-qa.plist.template` | launchd TEMPLATE — weekly (Sun 20:00), `RunAtLoad=false`, caffeinate-wrapped, runs the audit with `--dimensions all`. `__REPO_ROOT__` placeholders. |
| `scripts/research/arm_lake_qa.sh` | operator-only `arm`/`disarm`/`status` — renders the template, `plutil -lint`s it, `launchctl bootstrap`s the weekly job. `arm` refuses without the ack phrase. |
| `tests/scripts/test_lake_qa_arming.py` | CI structural guard — plist shape, weekly cadence, repo-anchored logs, points at the real audit entry, ack-refusal is side-effect-free (launchctl tripwire). |

Scheduling is **launchd only** — cron is forbidden (it silently skips events
missed during sleep; launchd fires a missed weekly event on wake). Secrets are
never in the plist: AWS credentials resolve from the operator's profile
in-process. The audit is read-only and bounded by its pre-declared read budget
(`--budget-requests` / `--budget-gb`), halting loud rather than overrunning.

## Install (operator, on the machine that holds the lake credentials)

```sh
scripts/research/arm_lake_qa.sh status                              # inspect
scripts/research/arm_lake_qa.sh arm --operator-ack "proceed lake-qa weekly"
```

`arm` validates prerequisites (venv python, audit entry, launchctl, the audit
CLI parses its scheduled args), renders + lints the plist, and bootstraps the
job. `RunAtLoad=false`, so the first audit runs at the next Sunday 20:00, not at
bootstrap.

To change the cadence, edit `StartCalendarInterval` in the template and re-arm.

## Disarm

```sh
scripts/research/arm_lake_qa.sh disarm
```

## Acceptance (✓)

Each scheduled run writes a dated artifact under
`optionsr_logs/audits/DATA_AUDIT_703_<as_of>/` (`report.md` + JSON) — the same
artifact shape as an on-demand run. `arm_lake_qa.sh status` lists the most
recent audit directories. The DATA-4 ✓ ("a scheduler entry invokes
`audit_research_lake` on a declared cadence and each run's artifact lands under
`optionsr_logs/audits/`") is met once the operator arms the job on the
credential-holding host.

## What this does NOT do

- It does not run in GitHub Actions CI (CI holds no AWS/vendor credentials — a
  scheduled cloud run would fail closed; the credential-holding host is the
  operator's Mac, where the loop already runs).
- It does not replace the §9-A P1.5 event-driven re-run on an expanded
  substrate; the two are complementary (clock-driven vs coverage-driven).
