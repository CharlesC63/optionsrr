"""Promotion bridge — station ⑤ of the operator-approval flow (P2.1, LOCK-030 amendment 001).

The research loop's ONLY terminal for a Board-approved survivor is the held-
promotion record (LOCK-030 amendment 001 A2 — no code path from the loop to a
registry write). This bridge turns that held record into an OPERATOR DECISION
PACKET: a ``promo/<key>`` branch carrying exactly the allowlisted decision
documents plus one ``promotion_manifest.yaml`` (the content contract in
:mod:`optionsr.agents.research.promotion_manifest`), and a GitHub PR whose
**operator squash-merge is the approval artifact** (amendment 001 A1). A PR
closed without merge is the reject path (amendment 001 A3):
:func:`detect_rejected_promotions` surfaces it so the caller can route the
strategy to the retest queue with the operator's closing comment attached.

Mechanism notes (deliberate, documented choices):

* **``git add -f``** — ``optionsr_logs/research/**`` and
  ``optionsr_logs/reports/**`` are LOCAL-ONLY via ``.git/info/exclude``; the
  forced add is the one mechanism that makes the decision documents durable on
  the promo branch for operator review. Nothing else in the repo un-excludes
  those paths.
* **Temporary worktree, never a checkout of the caller's tree** — the branch is
  built in a throwaway ``git worktree add -B promo/<key> <tmpdir> <base>``:
  every step stays on auditable porcelain commands (visible verbatim through
  the ``run_git`` seam) and the caller's HEAD/working tree are never touched
  because the only checkout happens inside the throwaway worktree. Index-only
  plumbing (``GIT_INDEX_FILE`` + ``commit-tree``) was the alternative; it was
  rejected because it hides the file set inside environment state instead of
  argv, which the recorder-seam tests could not pin.
* **``push --force``** — the promo branch is machine-owned and regenerated
  from ``base_branch`` on every attempt, so a stale branch from a previously
  interrupted attempt must not deadlock the retry as a non-fast-forward.
  Approval integrity does NOT rest on promo-branch history: it rests on the
  content-based merged-manifest guard (sha256 vs ``origin/main``) plus the
  operator's web-flow squash-merge signature (amendment 001 A1).
* **Errors never raise** — a GitHub outage, a bad held record, or a git
  failure returns ``BridgeResult(state='error', ...)``; the research loop must
  not crash on the bridge. No ``bridge_state.json`` is written on failure, so
  the next cycle retries from scratch.

Idempotency: an existing ``bridge_state.json`` with status ``open`` returns
``state='already_open'`` without touching git or gh. Terminal statuses
(``merged`` / ``rejected``) short-circuit the same way — the bridge never
re-pushes a decided packet; a rejected strategy re-enters via the retest queue
under a fresh campaign, never by reopening this PR.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from optionsr.agents.research.promotion_manifest import (
    FOUR_METRIC_KEYS,
    MANIFEST_RELDIR,
    PromotionManifestError,
    build_manifest,
    render_manifest,
    sha256_bytes,
)

__all__ = [
    "BRIDGE_STATE_BASENAME",
    "HELD_RECORD_FIELDS",
    "BridgeResult",
    "detect_rejected_promotions",
    "open_promotion_pr",
]

#: Per-key bridge state file, next to the manifest under
#: ``<repo>/<MANIFEST_RELDIR>/<key>/``.
BRIDGE_STATE_BASENAME = "bridge_state.json"

#: The held-promotion record schema written by the loop's held terminal
#: (``scripts/research/run_loop_cycle.py`` — ``optionsr_logs/research/held_promotions/<key>.json``).
HELD_RECORD_FIELDS: tuple[str, ...] = (
    "held_at",
    "reason",
    "slot",
    "key",
    "artifact_uri",
    "metrics",
    "lock_ref",
    "initiated_by",
    "promoted_by",
)

#: Statuses a bridge_state.json may legitimately carry; any of them means the
#: packet was already pushed once and MUST NOT be re-pushed.
_KNOWN_STATUSES = frozenset({"open", "merged", "rejected"})

_TIMESTAMP_FMT = "%Y-%m-%dT%H:%M:%SZ"  # matches promotion_manifest.created_at


def _run_git(*args: str, cwd: Path | None = None) -> str:
    """Default git seam: list-form argv (never shell), stdout on success,
    ``RuntimeError`` on any failure. Injectable for hermetic tests."""
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(cwd) if cwd is not None else None,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed (rc={result.returncode}): {result.stderr.strip()}"
        )
    return result.stdout


def _run_gh(*args: str, cwd: Path | None = None) -> str:
    """Default gh seam — same contract as :func:`_run_git`."""
    result = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(cwd) if cwd is not None else None,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"gh {' '.join(args)} failed (rc={result.returncode}): {result.stderr.strip()}"
        )
    return result.stdout


@dataclass(frozen=True)
class BridgeResult:
    """Outcome of one :func:`open_promotion_pr` attempt (never an exception)."""

    key: str
    branch: str
    pr_url: str | None
    manifest_relpath: str
    state: Literal["opened", "already_open", "error"]
    detail: str


def _read_held_record(path: Path, *, key: str) -> tuple[dict[str, Any] | None, str]:
    """Load + validate the held-promotion record. Returns ``(record, '')`` or
    ``(None, why)`` — fail-closed on any schema drift."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"held record {path} unreadable: {exc}"
    if not isinstance(raw, dict):
        return None, f"held record {path}: root must be a JSON object"
    missing = [k for k in HELD_RECORD_FIELDS if k not in raw]
    if missing:
        return None, f"held record {path} missing fields: {missing}"
    if str(raw["key"]) != key:
        return None, f"held record key {raw['key']!r} != requested key {key!r}"
    metrics = raw["metrics"]
    if not isinstance(metrics, dict):
        return None, f"held record {path}: metrics must be a mapping"
    missing_metrics = [k for k in FOUR_METRIC_KEYS if k not in metrics]
    if missing_metrics:
        return None, f"held record {path} metrics missing required keys: {missing_metrics}"
    return raw, ""


def _write_state(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _pr_body(*, a1_text: str, manifest: Any, manifest_text: str) -> str:
    """The PR body the operator reviews: approval semantics up top, the manifest
    summary (with its content sha256 — the merged-manifest guard's digest), and
    the full A1 report inlined."""
    manifest_sha = sha256_bytes(manifest_text.encode("utf-8"))
    lines = [
        "## Promotion decision packet — operator approval required",
        "",
        "**Squash-merging this PR via the GitHub web UI IS the approval artifact** for entry to",
        "`current_paper` (LOCK-030 amendment 001 A1). `scripts/promote.py --from-merged-manifest`",
        "verifies the manifest content sha256 against `origin/main` before any registry write.",
        "**Closing this PR without merging rejects the promotion**: the strategy routes to the",
        "retest queue as OPERATOR-REJECTED with your closing comment attached (amendment 001 A3).",
        "",
        "### Manifest summary",
        "",
        f"- key: `{manifest.key}`",
        f"- correlation_id: `{manifest.correlation_id}`",
        f"- created_at: `{manifest.created_at}`",
        f"- lock_ref: `{manifest.lock_ref}`",
        f"- initiated_by: `{manifest.initiated_by}`",
        f"- artifact_uri: `{manifest.artifact_uri}`",
        f"- board_votes_digest: `{manifest.board_votes_digest}`",
        f"- manifest sha256: `{manifest_sha}`",
        "- metrics:",
        *(f"  - {k}: {manifest.metrics[k]}" for k in FOUR_METRIC_KEYS),
        "- artifacts:",
        *(f"  - `{a.relpath}` — `{a.sha256}`" for a in manifest.artifacts),
        "",
        "---",
        "",
        "## A1 report",
        "",
        a1_text,
    ]
    return "\n".join(lines)


def open_promotion_pr(
    *,
    key: str,
    correlation_id: str,
    held_record_path: Path,
    a1_path: Path,
    memo_path: Path,
    auto_promo_path: Path,
    repo_root: Path,
    board_votes_digest: str,
    now: datetime,
    run_git: Callable[..., str] = _run_git,
    run_gh: Callable[..., str] = _run_gh,
    base_branch: str = "main",
) -> BridgeResult:
    """Build the decision packet for one survivor and open its promotion PR.

    Steps: validate the held record -> build + write the manifest (repo copy at
    ``<MANIFEST_RELDIR>/<key>/promotion_manifest.yaml`` — the "local manifest
    being promoted" that promote.py later compares against origin/main) ->
    temporary worktree from ``base_branch`` -> ``add -f`` exactly the five
    packet files -> commit -> force-push ``promo/<key>`` -> ``gh pr create`` ->
    persist ``bridge_state.json``. Never raises; see module docstring.
    """
    repo = Path(repo_root)
    branch = f"promo/{key}"
    manifest_relpath = f"{MANIFEST_RELDIR}/{key}/promotion_manifest.yaml"

    def _err(detail: str, *, pr_url: str | None = None) -> BridgeResult:
        return BridgeResult(
            key=key,
            branch=branch,
            pr_url=pr_url,
            manifest_relpath=manifest_relpath,
            state="error",
            detail=detail,
        )

    # -- idempotency gate (before ANY seam call) --------------------------------
    state_path = repo / MANIFEST_RELDIR / key / BRIDGE_STATE_BASENAME
    if state_path.is_file():
        try:
            existing = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            # Fail-closed: an unreadable state might hide an open PR — never
            # risk a duplicate push; the operator reconciles the file by hand.
            return _err(f"state: bridge_state {state_path} unreadable ({exc}); refusing to re-open")
        status = existing.get("status") if isinstance(existing, dict) else None
        if status in _KNOWN_STATUSES:
            recorded_url = existing.get("pr_url") or None
            return BridgeResult(
                key=key,
                branch=str(existing.get("branch", branch)),
                pr_url=str(recorded_url) if recorded_url else None,
                manifest_relpath=manifest_relpath,
                state="already_open",
                detail=f"bridge_state status is {status!r}; not re-pushing",
            )
        return _err(f"state: bridge_state {state_path} has unknown status {status!r}")

    # -- 1. held record ---------------------------------------------------------
    record, why = _read_held_record(Path(held_record_path), key=key)
    if record is None:
        return _err(f"held_record: {why}")

    # -- 2+3. manifest (build, render, write the repo copy) ----------------------
    artifact_paths = [Path(held_record_path), Path(a1_path), Path(memo_path), Path(auto_promo_path)]
    for p in artifact_paths:
        if not p.is_file():
            return _err(f"manifest: bundled artifact missing: {p}")
    try:
        manifest = build_manifest(
            key=key,
            correlation_id=correlation_id,
            lock_ref=str(record["lock_ref"]),
            initiated_by=str(record["initiated_by"]),
            metrics={str(k): float(v) for k, v in record["metrics"].items()},
            artifact_paths=artifact_paths,
            repo_root=repo,
            board_votes_digest=board_votes_digest,
            artifact_uri=str(record["artifact_uri"]),
            now=now,
            extra={
                "held_at": record["held_at"],
                "held_reason": record["reason"],
                "promoted_by": record["promoted_by"],
                "slot": record["slot"],
            },
        )
        manifest_text = render_manifest(manifest)
        manifest_path = repo / manifest_relpath
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(manifest_text, encoding="utf-8")
    except (PromotionManifestError, ValueError, TypeError, OSError) as exc:
        return _err(f"manifest: {exc}")

    # -- 4. promo branch in a throwaway worktree (caller's tree never touched) ---
    relpaths = sorted([manifest_relpath, *(a.relpath for a in manifest.artifacts)])
    try:
        parent_tmp = Path(tempfile.mkdtemp(prefix="promo_bridge_wt_"))
    except OSError as exc:
        return _err(f"git: {exc}")
    worktree = parent_tmp / "wt"
    try:
        run_git("worktree", "add", "-B", branch, str(worktree), base_branch, cwd=repo)
        for rel in relpaths:
            dst = worktree / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo / rel, dst)
        # -f: these paths are local-only via .git/info/exclude — see module docstring.
        run_git("add", "-f", "--", *relpaths, cwd=worktree)
        run_git(
            "-c",
            "commit.gpgSign=false",
            "commit",
            "-m",
            f"promo({key}): promotion decision packet",
            cwd=worktree,
        )
        run_git("push", "--force", "origin", branch, cwd=worktree)
    except Exception as exc:
        return _err(f"git: {exc}")
    finally:
        try:
            run_git("worktree", "remove", "--force", str(worktree), cwd=repo)
        except Exception:
            pass  # best-effort cleanup; a stale worktree entry is prune-able
        shutil.rmtree(parent_tmp, ignore_errors=True)

    # -- 5. the PR --------------------------------------------------------------
    try:
        a1_text = Path(a1_path).read_text(encoding="utf-8")
        out = run_gh(
            "pr",
            "create",
            "--base",
            base_branch,
            "--head",
            branch,
            "--title",
            f"promo({key}): promotion decision packet",
            "--body",
            _pr_body(a1_text=a1_text, manifest=manifest, manifest_text=manifest_text),
            cwd=repo,
        )
    except Exception as exc:
        return _err(f"gh: {exc}")
    pr_url = out.strip().splitlines()[-1].strip() if out.strip() else ""

    # -- 6. bridge state (the idempotency witness) ------------------------------
    state = {
        "key": key,
        "branch": branch,
        "pr_url": pr_url,
        "opened_at": now.strftime(_TIMESTAMP_FMT),
        "status": "open",
    }
    try:
        _write_state(state_path, state)
    except OSError as exc:
        return _err(
            f"state: PR opened at {pr_url or '(no url returned)'} but bridge_state write "
            f"failed ({exc}); reconcile {state_path} by hand before the next cycle",
            pr_url=pr_url or None,
        )
    return BridgeResult(
        key=key,
        branch=branch,
        pr_url=pr_url or None,
        manifest_relpath=manifest_relpath,
        state="opened",
        detail=f"PR opened: {pr_url or '(no url returned)'}",
    )


def detect_rejected_promotions(
    *,
    state_dir: Path,
    run_gh: Callable[..., str] = _run_gh,
    now: datetime,
) -> list[dict[str, str]]:
    """Poll every ``bridge_state.json`` with status ``open`` (amendment 001 A3).

    * PR ``CLOSED`` (not merged) -> the operator rejected: the state file is
      marked ``rejected`` and ``{key, pr_url, closing_comment}`` is returned so
      the CALLER routes the strategy to the retest queue
      (``queued_by=promotion_bridge``, verdict ``OPERATOR-REJECTED``).
    * PR ``MERGED`` -> terminal: the state file is marked ``merged`` and
      nothing is returned (promote.py's merged-manifest lane takes over).
    * PR still ``OPEN``, gh failure, or malformed gh output -> the state file
      is left untouched (retry next cycle). Never raises.
    """
    rejected: list[dict[str, str]] = []
    stamp = now.strftime(_TIMESTAMP_FMT)
    for state_path in sorted(Path(state_dir).glob(f"*/{BRIDGE_STATE_BASENAME}")):
        try:
            record = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue  # unreadable state -> leave for the operator; never crash
        if not isinstance(record, dict) or record.get("status") != "open":
            continue
        pr_url = str(record.get("pr_url") or "")
        if not pr_url:
            continue  # no URL recorded -> nothing pollable; operator reconciles
        try:
            payload = json.loads(run_gh("pr", "view", pr_url, "--json", "state,comments"))
        except Exception:
            continue  # gh outage / malformed output -> retry next cycle
        if not isinstance(payload, dict):
            continue
        pr_state = str(payload.get("state", "")).upper()
        if pr_state == "MERGED":
            record["status"] = "merged"
            record["merged_at"] = stamp
            try:
                _write_state(state_path, record)
            except OSError:
                continue  # persistence failed -> retry next cycle
        elif pr_state == "CLOSED":
            comments = payload.get("comments") or []
            closing_comment = ""
            if isinstance(comments, list) and comments:
                last = comments[-1]
                if isinstance(last, dict):
                    closing_comment = str(last.get("body", ""))
            record["status"] = "rejected"
            record["rejected_at"] = stamp
            try:
                _write_state(state_path, record)
            except OSError:
                continue  # do NOT route un-persisted rejects (duplicate-routing guard)
            rejected.append(
                {
                    "key": str(record.get("key") or state_path.parent.name),
                    "pr_url": pr_url,
                    "closing_comment": closing_comment,
                }
            )
    return rejected
