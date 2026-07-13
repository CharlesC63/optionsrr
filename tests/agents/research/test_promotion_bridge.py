"""Hermetic tests for station-⑤ promotion_bridge.

No real git remote, GitHub CLI, or network is touched: git/gh seams are
recorders. The tests pin the decision-packet contract that the operator
squash-merges before ``scripts/promote.py --from-merged-manifest`` writes the
registry.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from optionsr.agents.research.promotion_bridge import (
    BRIDGE_STATE_BASENAME,
    BridgeResult,
    detect_rejected_promotions,
    open_promotion_pr,
)
from optionsr.agents.research.promotion_manifest import MANIFEST_RELDIR, parse_manifest


def _packet(repo: Path, key: str = "EDGE-123") -> dict[str, Path]:
    held = repo / "optionsr_logs" / "research" / "held_promotions" / f"{key}.json"
    a1 = repo / "optionsr_logs" / "reports" / "promotion" / key / "A1.md"
    memo = repo / "optionsr_logs" / "research" / "memos" / "CAMP-123_promoted.md"
    auto = repo / "optionsr_logs" / "research" / "auto_promo" / "AUTO-PROMO-CAMP-123.md"
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text(
        json.dumps(
            {
                "held_at": "2026-07-13T12:00:00+00:00",
                "reason": "held for operator squash-merge",
                "slot": "current_paper",
                "key": key,
                "artifact_uri": "s3://optionsrr-703-research-569016464204/artifacts/EDGE-123.json",
                "metrics": {"auc": 0.61, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.4},
                "lock_ref": "LOCK-030",
                "initiated_by": "research_loop",
                "promoted_by": "AUTO-PROMO-CAMP-123",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for path, text in (
        (a1, "# A1\noperator decision report\n"),
        (memo, "# memo\n"),
        (auto, "# AUTO-PROMO-CAMP-123\nthree votes\n"),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {"held": held, "a1": a1, "memo": memo, "auto": auto}


def test_open_promotion_pr_writes_manifest_and_uses_git_and_gh_seams(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    files = _packet(repo)
    git_calls: list[tuple[tuple[str, ...], Path | None]] = []
    gh_calls: list[tuple[tuple[str, ...], Path | None]] = []

    def run_git(*args: str, cwd: Path | None = None) -> str:
        git_calls.append((args, cwd))
        return ""

    def run_gh(*args: str, cwd: Path | None = None) -> str:
        gh_calls.append((args, cwd))
        return "https://github.com/CharlesC63/optionsrr/pull/999\n"

    result = open_promotion_pr(
        key="EDGE-123",
        correlation_id="CAMP-123",
        held_record_path=files["held"],
        a1_path=files["a1"],
        memo_path=files["memo"],
        auto_promo_path=files["auto"],
        repo_root=repo,
        board_votes_digest="b" * 64,
        now=datetime(2026, 7, 13, 12, 0, tzinfo=UTC),
        run_git=run_git,
        run_gh=run_gh,
    )

    assert result == BridgeResult(
        key="EDGE-123",
        branch="promo/EDGE-123",
        pr_url="https://github.com/CharlesC63/optionsrr/pull/999",
        manifest_relpath=f"{MANIFEST_RELDIR}/EDGE-123/promotion_manifest.yaml",
        state="opened",
        detail="PR opened: https://github.com/CharlesC63/optionsrr/pull/999",
    )
    manifest_path = repo / result.manifest_relpath
    manifest = parse_manifest(manifest_path.read_text(encoding="utf-8"))
    assert manifest.key == "EDGE-123"
    assert manifest.correlation_id == "CAMP-123"
    assert manifest.metrics["auc"] == 0.61
    assert [a.relpath for a in manifest.artifacts] == [
        "optionsr_logs/reports/promotion/EDGE-123/A1.md",
        "optionsr_logs/research/auto_promo/AUTO-PROMO-CAMP-123.md",
        "optionsr_logs/research/held_promotions/EDGE-123.json",
        "optionsr_logs/research/memos/CAMP-123_promoted.md",
    ]

    arg_lists = [args for args, _cwd in git_calls]
    assert ("worktree", "add", "-B", "promo/EDGE-123") == arg_lists[0][:4]
    add_call = next(args for args in arg_lists if args[:3] == ("add", "-f", "--"))
    expected_relpaths = tuple(
        sorted([manifest.manifest_relpath(), *[a.relpath for a in manifest.artifacts]])
    )
    assert tuple(sorted(add_call[3:])) == expected_relpaths
    assert any(args[:4] == ("-c", "commit.gpgSign=false", "commit", "-m") for args in arg_lists)
    assert ("push", "--force", "origin", "promo/EDGE-123") in arg_lists

    gh_args, gh_cwd = gh_calls[0]
    assert gh_cwd == repo
    assert gh_args[:5] == ("pr", "create", "--base", "main", "--head")
    body = gh_args[gh_args.index("--body") + 1]
    assert "## A1 report" in body
    assert "# A1" in body

    state = json.loads((repo / MANIFEST_RELDIR / "EDGE-123" / BRIDGE_STATE_BASENAME).read_text())
    assert state["status"] == "open"
    assert state["pr_url"] == "https://github.com/CharlesC63/optionsrr/pull/999"


def test_open_promotion_pr_idempotent_when_state_open(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    state_path = repo / MANIFEST_RELDIR / "EDGE-123" / BRIDGE_STATE_BASENAME
    state_path.parent.mkdir(parents=True)
    state_path.write_text(
        json.dumps(
            {
                "key": "EDGE-123",
                "branch": "promo/EDGE-123",
                "pr_url": "https://example.test/pr/1",
                "status": "open",
            }
        ),
        encoding="utf-8",
    )
    calls: list[Any] = []

    result = open_promotion_pr(
        key="EDGE-123",
        correlation_id="CAMP-123",
        held_record_path=repo / "missing-held.json",
        a1_path=repo / "missing-a1.md",
        memo_path=repo / "missing-memo.md",
        auto_promo_path=repo / "missing-auto.md",
        repo_root=repo,
        board_votes_digest="b" * 64,
        now=datetime(2026, 7, 13, 12, 0, tzinfo=UTC),
        run_git=lambda *a, **k: calls.append((a, k)) or "",
        run_gh=lambda *a, **k: calls.append((a, k)) or "",
    )

    assert result.state == "already_open"
    assert result.pr_url == "https://example.test/pr/1"
    assert calls == []


def test_open_promotion_pr_errors_do_not_raise_or_write_state(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    files = _packet(repo)

    def run_git(*_args: str, cwd: Path | None = None) -> str:
        raise RuntimeError("git down")

    result = open_promotion_pr(
        key="EDGE-123",
        correlation_id="CAMP-123",
        held_record_path=files["held"],
        a1_path=files["a1"],
        memo_path=files["memo"],
        auto_promo_path=files["auto"],
        repo_root=repo,
        board_votes_digest="b" * 64,
        now=datetime(2026, 7, 13, 12, 0, tzinfo=UTC),
        run_git=run_git,
    )

    assert result.state == "error"
    assert "git down" in result.detail
    assert not (repo / MANIFEST_RELDIR / "EDGE-123" / BRIDGE_STATE_BASENAME).exists()


def test_detect_rejected_promotions_routes_closed_and_marks_merged(tmp_path: Path) -> None:
    state_root = tmp_path / "promotions"
    for key, url in (
        ("EDGE-closed", "https://example.test/closed"),
        ("EDGE-merged", "https://example.test/merged"),
        ("EDGE-open", "https://example.test/open"),
    ):
        p = state_root / key / BRIDGE_STATE_BASENAME
        p.parent.mkdir(parents=True)
        p.write_text(
            json.dumps({"key": key, "branch": f"promo/{key}", "pr_url": url, "status": "open"}),
            encoding="utf-8",
        )

    def run_gh(*args: str, cwd: Path | None = None) -> str:
        url = args[2]
        if url.endswith("/closed"):
            return json.dumps({"state": "CLOSED", "comments": [{"body": "needs wider OOS window"}]})
        if url.endswith("/merged"):
            return json.dumps({"state": "MERGED", "comments": []})
        return json.dumps({"state": "OPEN", "comments": []})

    rejected = detect_rejected_promotions(
        state_dir=state_root,
        run_gh=run_gh,
        now=datetime(2026, 7, 13, 12, 30, tzinfo=UTC),
    )

    assert rejected == [
        {
            "key": "EDGE-closed",
            "pr_url": "https://example.test/closed",
            "closing_comment": "needs wider OOS window",
        }
    ]
    assert (
        json.loads((state_root / "EDGE-closed" / BRIDGE_STATE_BASENAME).read_text())["status"]
        == "rejected"
    )
    assert (
        json.loads((state_root / "EDGE-merged" / BRIDGE_STATE_BASENAME).read_text())["status"]
        == "merged"
    )
    assert (
        json.loads((state_root / "EDGE-open" / BRIDGE_STATE_BASENAME).read_text())["status"]
        == "open"
    )


def test_detect_rejected_promotions_leaves_state_untouched_on_gh_failure(tmp_path: Path) -> None:
    state_root = tmp_path / "promotions"
    p = state_root / "EDGE-retry" / BRIDGE_STATE_BASENAME
    p.parent.mkdir(parents=True)
    original = {
        "key": "EDGE-retry",
        "branch": "promo/EDGE-retry",
        "pr_url": "url",
        "status": "open",
    }
    p.write_text(json.dumps(original), encoding="utf-8")

    def run_gh(*_args: str, cwd: Path | None = None) -> str:
        raise RuntimeError("gh outage")

    assert (
        detect_rejected_promotions(
            state_dir=state_root,
            run_gh=run_gh,
            now=datetime(2026, 7, 13, 12, 30, tzinfo=UTC),
        )
        == []
    )
    assert json.loads(p.read_text(encoding="utf-8")) == original
