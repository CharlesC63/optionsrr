"""Assemble the B4 before/after measurement table from the two harness JSONs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
before = json.loads((HERE / "before.json").read_text())
after = json.loads((HERE / "after.json").read_text())


def _entry(r: dict) -> float:
    # The three PNL-row vocabularies: shared PNL_COLUMNS, condor, debit vertical.
    for k in ("entry_credit_or_debit", "entry_credit", "entry_debit"):
        if k in r:
            return r[k]
    raise KeyError(f"no entry-premium key in {sorted(r)}")


def _state(s: dict) -> str:
    if "error" in s:
        return "ERROR"
    if s["pnl"]:
        return "PRICED"
    if s["skips"]:
        return "SKIP"
    return "EMPTY"


def _fmt(v: object, nd: int = 4) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}f}".rstrip("0").rstrip(".") if v != int(v) else f"{v:.2f}"
    return str(v)


rows = []
for sid in sorted(before["scenarios"], key=lambda k: (k.startswith("EDGE"), k)):
    b = before["scenarios"][sid]
    a = after["scenarios"][sid]
    sb, sa = _state(b), _state(a)
    if sb == sa == "PRICED":
        rb, ra = b["pnl"][0], a["pnl"][0]
        rows.append(
            {
                "scenario": sid,
                "transition": "PRICED -> PRICED",
                "entry_b": _entry(rb),
                "entry_a": _entry(ra),
                "d_entry": _entry(ra) - _entry(rb),
                "cost_b": rb["cost_dollars"],
                "cost_a": ra["cost_dollars"],
                "d_cost": ra["cost_dollars"] - rb["cost_dollars"],
                "net_b": rb["net_pnl"],
                "net_a": ra["net_pnl"],
                "d_net": ra["net_pnl"] - rb["net_pnl"],
                "note": (
                    f"settle {rb.get('settle_mode')}->{ra.get('settle_mode')}"
                    if rb.get("settle_mode") != ra.get("settle_mode")
                    else ""
                ),
            }
        )
    else:
        def _why(s: dict, st: str) -> str:
            if st == "SKIP":
                return s["skips"][0]["reason"]
            if st == "ERROR":
                return s["error"][:60]
            if st == "PRICED":
                r = s["pnl"][0]
                return f"entry={_fmt(_entry(r))} net={_fmt(r['net_pnl'], 2)}"
            return "?"

        rows.append(
            {
                "scenario": sid,
                "transition": f"{sb} -> {sa}",
                "note": f"before: {_why(b, sb)} | after: {_why(a, sa)}",
            }
        )

# markdown
print("### Priced-in-both scenarios (per-event deltas, 1 contract)\n")
print(
    "| scenario | entry pre | entry post | Δ entry | cost pre $ | cost post $"
    " | Δ cost $ | net pre $ | net post $ | Δ net $ | note |"
)
print("|---|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    if r["transition"] == "PRICED -> PRICED":
        print(
            f"| {r['scenario']} | {_fmt(r['entry_b'])} | {_fmt(r['entry_a'])} |"
            f" {r['d_entry']:+.4f} | {r['cost_b']:.4f} | {r['cost_a']:.4f} |"
            f" {r['d_cost']:+.4f} | {r['net_b']:.2f} | {r['net_a']:.2f} |"
            f" {r['d_net']:+.2f} | {r['note']} |"
        )
print("\n### Transition / edge scenarios\n")
print("| scenario | transition | detail |")
print("|---|---|---|")
for r in rows:
    if r["transition"] != "PRICED -> PRICED":
        print(f"| {r['scenario']} | {r['transition']} | {r['note']} |")

# sanity echo of source trees
print(
    f"\nbefore tree: {before['optionsr_file']}\nafter tree: {after['optionsr_file']}",
    file=sys.stderr,
)
