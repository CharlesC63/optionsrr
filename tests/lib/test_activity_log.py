"""Tests for the durable activity log (OBSERVABILITY_POLICY, LOCK-028)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from optionsr.lib.activity_log import log_activity, read_activity, redact

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")


def _emit(root: Path, event: str, cid: str, **fields: object) -> None:
    log_activity(
        event,
        domain="broker",
        env="cert",
        actor="test",
        correlation_id=cid,
        activity_root=root,
        **fields,
    )


def test_redact_masks_secrets_and_accounts() -> None:
    out = redact(
        {
            "client_secret": "SUPERSECRET",
            "refresh_token": "RT-XYZ",
            "TT_CLIENT_SECRET": "abc",
            "authorization": "Bearer zzz",
            "account": "5WX01234",
            "account_number": "12345678",
            "note": "fine",
            "nested": {"password": "pw", "ok": 1},
            "legs": [{"api_key": "k"}, {"strike": 5000}],
        }
    )
    assert out["client_secret"] == "<redacted>"
    assert out["refresh_token"] == "<redacted>"
    assert out["TT_CLIENT_SECRET"] == "<redacted>"
    assert out["authorization"] == "<redacted>"
    assert out["account"] == "****1234"
    assert out["account_number"] == "****5678"
    assert out["note"] == "fine"
    assert out["nested"]["password"] == "<redacted>"
    assert out["nested"]["ok"] == 1
    assert out["legs"][0]["api_key"] == "<redacted>"
    assert out["legs"][1]["strike"] == 5000


def test_redact_scrubs_secret_shaped_values_under_nonsecret_keys() -> None:
    # The order_error leak vector: a token embedded in an exception message
    # logged under the non-secret key "error" must still be scrubbed.
    out = redact(
        {
            "error": "token=RT-LEAK-9999 Authorization: Bearer XYZ123ABC",
            # AKIAIOSFODNN7EXAMPLE is AWS's documented placeholder (allowlisted
            # by secret_scan via its EXAMPLE suffix); it still exercises the
            # AKIA[0-9A-Z]{16} value-scrubber here.
            "tags": ["sk-ant-ABCDEFGHIJKL01234", "AKIAIOSFODNN7EXAMPLE", "fine"],
            "url": "https://api/x?refresh_token=RT-INLINE-7777",
        }
    )
    assert "RT-LEAK-9999" not in out["error"]
    assert "XYZ123ABC" not in out["error"]
    assert "sk-ant-ABCDEFGHIJKL01234" not in out["tags"][0]
    assert "AKIAIOSFODNN7EXAMPLE" not in out["tags"][1]
    assert out["tags"][2] == "fine"
    assert "RT-INLINE-7777" not in out["url"]


def test_redact_masks_int_account() -> None:
    assert redact({"account_number": 12345678})["account_number"] == "****5678"
    # account numbers inside a list under an account-keyed field are masked too
    assert redact({"account_list": ["12345678", "87654321"]})["account_list"] == [
        "****5678",
        "****4321",
    ]


def test_log_activity_redacts_before_write(tmp_path: Path) -> None:
    _emit(tmp_path, "broker.session_auth", "cid-1", client_secret="SUPERSECRET", env_note="cert")
    records = read_activity("broker", _TODAY, activity_root=tmp_path)
    assert len(records) == 1
    rec = records[0]
    assert rec["client_secret"] == "<redacted>"
    # the raw secret never reaches the file
    day_file = tmp_path / "broker" / f"{_TODAY}.jsonl"
    assert "SUPERSECRET" not in day_file.read_text(encoding="utf-8")


def test_required_fields_present(tmp_path: Path) -> None:
    _emit(tmp_path, "broker.get_accounts", "cid-2", count=3)
    rec = read_activity("broker", _TODAY, activity_root=tmp_path)[0]
    for key in ("ts", "event", "env", "actor", "correlation_id"):
        assert key in rec
    assert rec["event"] == "broker.get_accounts"
    assert rec["env"] == "cert"
    assert rec["correlation_id"] == "cid-2"
    assert rec["ts"].endswith("Z")


def test_append_only_never_rewrites_a_line(tmp_path: Path) -> None:
    _emit(tmp_path, "broker.a", "cid-a", n=1)
    day_file = tmp_path / "broker" / f"{_TODAY}.jsonl"
    first_line = day_file.read_text(encoding="utf-8").splitlines()[0]
    _emit(tmp_path, "broker.b", "cid-b", n=2)
    lines = day_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert lines[0] == first_line  # the first record is byte-identical after the 2nd write


def test_replay_reconstructs_order_state(tmp_path: Path) -> None:
    """The policy's live-enablement precondition: replay reconstructs state."""
    cid = "ord-replay"
    _emit(tmp_path, "broker.order_submit", cid, account="5WX01234", status="received")
    _emit(tmp_path, "broker.order_ack", cid, order_id="ORD-1", status="live")
    _emit(tmp_path, "broker.fill", cid, order_id="ORD-1", status="filled", fill_price="1.15")

    # Replay: fold the logged lifecycle into a final order state.
    state: dict[str, dict[str, object]] = {}
    for rec in read_activity("broker", _TODAY, activity_root=tmp_path):
        if rec["correlation_id"] != cid:
            continue
        oid = str(rec.get("order_id", "PENDING"))
        entry = state.setdefault(oid, {})
        if "status" in rec:
            entry["status"] = rec["status"]
        if "fill_price" in rec:
            entry["fill_price"] = rec["fill_price"]

    assert state["ORD-1"]["status"] == "filled"
    assert state["ORD-1"]["fill_price"] == "1.15"


def test_log_never_crashes_on_write_failure(tmp_path: Path) -> None:
    # Point the activity root at a *file* so mkdir of the domain dir fails.
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x", encoding="utf-8")
    # Must not raise despite the unwritable target.
    _emit(blocker, "broker.should_not_crash", "cid-x", v=1)
