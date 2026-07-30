"""Stage the plumbing-canary intent file for one day (LOCK-029 am-002).

Writes ``<root>/<strategy_id>/intents/<day>.jsonl`` — one JSON ``OrderSpec``
line that ``FileStrategyLoader`` parses — for a parameterized far-OTM 1-lot
2-leg defined-risk vertical on SPY (or XSP), limit-priced, DAY. The order is
built to clear the am-002 D2 canary bounds L1 enforces at intent time.

Strike selection, two modes:

* ``--strikes NEAR,FAR --limit-price P`` — explicit strikes and net limit
  price (hermetic; no adapter, no network). NEAR is the leg closer to the
  money; strikes may be given in either order and are normalised by right.
* ``--otm-pct F --width W --spot S`` — strikes chosen from an adapter chain
  read: the near strike is the listed strike closest to ``spot * (1 -/+
  otm_pct)`` (puts/calls; ~5-10 delta equivalent by moneyness at the
  operator-chosen ``F``), the far strike the listed strike closest to one
  ``width`` further out, and the net limit price the difference of the two
  legs' quote midpoints (rounded to cents).

Every number that reaches an ``OrderSpec`` field is operator-supplied on the
command line or mechanically derived from venue quotes — never model-chosen
(LOCK-040 §D6.1). Quantity is fixed at 1 lot per leg (am-002 D2).

Direction: ``--direction debit`` (default) buys the near strike and sells the
far strike (net debit, negative limit price — max loss = the debit paid);
``--direction credit`` sells the near strike and buys the far strike (net
credit, positive limit price — defined-risk short vertical).
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

# Make the in-tree ``optionsr`` package importable when run directly on a fresh
# checkout (mirrors scripts/init_state_db.py). parents[2] == repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC = _REPO_ROOT / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from optionsr.agents.broker import AlpacaAdapter, BrokerError  # noqa: E402
from optionsr.agents.broker.symbology import occ21_to_alpaca, occ_symbol, parse_occ  # noqa: E402
from optionsr.contracts import OrderLeg, OrderSpec  # noqa: E402

_DEF_STRATEGIES = _REPO_ROOT / "optionsr_logs" / "runtime" / "strategies"
_CANARY_UNDERLYINGS = ("SPY", "XSP")
_CENT = Decimal("0.01")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Stage <root>/<strategy_id>/intents/<day>.jsonl with one far-OTM "
            "1-lot defined-risk vertical (LOCK-029 am-002 canary)."
        ),
    )
    parser.add_argument("--strategy-id", required=True)
    parser.add_argument("--root", type=Path, default=_DEF_STRATEGIES)
    parser.add_argument("--day", default=None, help="Intent day YYYY-MM-DD (default: today UTC)")
    parser.add_argument("--underlying", choices=_CANARY_UNDERLYINGS, default="SPY")
    parser.add_argument("--expiration", required=True, help="Option expiration YYYY-MM-DD")
    parser.add_argument("--right", choices=("C", "P"), default="P")
    parser.add_argument(
        "--direction",
        choices=("debit", "credit"),
        default="debit",
        help="debit: buy near / sell far (negative net); credit: sell near / buy far.",
    )
    parser.add_argument(
        "--strikes",
        default=None,
        help="Explicit 'NEAR,FAR' strikes (hermetic mode; requires --limit-price).",
    )
    parser.add_argument(
        "--limit-price",
        default=None,
        help="Explicit net limit price (negative = debit, positive = credit).",
    )
    parser.add_argument(
        "--otm-pct",
        type=float,
        default=None,
        help="Chain mode: fractional OTM distance from --spot (e.g. 0.07).",
    )
    parser.add_argument(
        "--width", default=None, help="Chain mode: strike width in points between the legs."
    )
    parser.add_argument("--spot", default=None, help="Chain mode: underlying reference price.")
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to an existing intents file instead of overwriting it (default: overwrite).",
    )
    return parser


def _normalise_strikes(right: str, first: Decimal, second: Decimal) -> tuple[Decimal, Decimal]:
    """Return (near, far) with 'near' the strike closer to the money.

    Far-OTM puts sit BELOW spot, so the higher put strike is nearer the money;
    calls invert. Equal strikes are rejected (not a vertical).
    """
    if first == second:
        raise ValueError("the two strikes of a vertical must differ")
    if right == "P":
        return (max(first, second), min(first, second))
    return (min(first, second), max(first, second))


def _build_vertical(
    underlying: str,
    expiration: date,
    right: str,
    near: Decimal,
    far: Decimal,
    limit_price: Decimal,
    direction: str,
) -> OrderSpec:
    """1-lot defined-risk vertical: two legs, one bought, one sold, qty 1."""
    near_leg = occ_symbol(underlying, expiration, right, near)
    far_leg = occ_symbol(underlying, expiration, right, far)
    if direction == "debit":
        if limit_price >= 0:
            raise ValueError(f"a debit vertical needs a negative net limit, got {limit_price}")
        actions = ("BUY_TO_OPEN", "SELL_TO_OPEN")
    else:
        if limit_price <= 0:
            raise ValueError(f"a credit vertical needs a positive net limit, got {limit_price}")
        actions = ("SELL_TO_OPEN", "BUY_TO_OPEN")
    return OrderSpec(
        legs=[
            OrderLeg(occ_symbol=near_leg, action=actions[0], quantity=1),
            OrderLeg(occ_symbol=far_leg, action=actions[1], quantity=1),
        ],
        limit_price=limit_price,  # LIMIT / DAY are the contract defaults
    )


# ---------------------------------------------------------------------------
# Chain mode: strike + mid selection from an adapter chain read
# ---------------------------------------------------------------------------
def _entry_mid(entry: dict[str, Any]) -> Decimal | None:
    quote = entry.get("latestQuote") or entry.get("latest_quote") or entry.get("quote")
    if isinstance(quote, dict) and quote.get("bp") is not None and quote.get("ap") is not None:
        bid, ask = Decimal(str(quote["bp"])), Decimal(str(quote["ap"]))
    elif entry.get("bid") is not None and entry.get("ask") is not None:
        bid, ask = Decimal(str(entry["bid"])), Decimal(str(entry["ask"]))
    else:
        return None
    if bid < 0 or ask < bid:
        return None
    return (bid + ask) / 2


def _chain_strikes(
    chain: list[dict[str, Any]], underlying: str, expiration: date, right: str
) -> dict[Decimal, dict[str, Any]]:
    """Listed strikes for (underlying, expiration, right), keyed by strike."""
    out: dict[Decimal, dict[str, Any]] = {}
    for entry in chain:
        symbol = str(entry.get("symbol", ""))
        # Alpaca chain entries key by the root-unpadded OSI symbol; re-pad to
        # OCC-21 so parse_occ can decode it.
        if len(symbol) < 16:
            continue
        root, rest = symbol[:-15], symbol[-15:]
        occ = f"{root:<6}{rest}"
        try:
            parts = parse_occ(occ)
        except ValueError:
            continue
        if parts.root != underlying or parts.expiration != expiration or parts.right != right:
            continue
        out[parts.strike] = entry
    return out


def _nearest(strikes: list[Decimal], target: Decimal) -> Decimal:
    return min(strikes, key=lambda s: (abs(s - target), s))


def _select_from_chain(
    chain: list[dict[str, Any]],
    *,
    underlying: str,
    expiration: date,
    right: str,
    spot: Decimal,
    otm_pct: Decimal,
    width: Decimal,
    direction: str,
) -> tuple[Decimal, Decimal, Decimal]:
    """Pick (near, far, net_limit) from a chain read. Fails loud on gaps."""
    listed = _chain_strikes(chain, underlying, expiration, right)
    if len(listed) < 2:
        raise BrokerError(
            f"chain has {len(listed)} {right} strike(s) for {underlying} {expiration}; "
            "cannot build a vertical"
        )
    sign = Decimal(-1) if right == "P" else Decimal(1)
    near_target = spot * (1 + sign * otm_pct)
    strikes = sorted(listed)
    near = _nearest(strikes, near_target)
    far_candidates = [s for s in strikes if (s < near if right == "P" else s > near)]
    if not far_candidates:
        raise BrokerError(f"no strike further OTM than {near} to complete the vertical")
    far = _nearest(far_candidates, near + sign * width)
    near_mid = _entry_mid(listed[near])
    far_mid = _entry_mid(listed[far])
    if near_mid is None or far_mid is None:
        raise BrokerError(f"missing quote for strike {near if near_mid is None else far}")
    net = (near_mid - far_mid).quantize(_CENT, rounding=ROUND_HALF_UP)
    if net <= 0:
        raise BrokerError(
            f"degenerate net mid {net} (near {near_mid}, far {far_mid}); refusing to stage"
        )
    limit = -net if direction == "debit" else net
    return near, far, limit


def main(argv: list[str] | None = None, *, adapter: AlpacaAdapter | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        expiration = date.fromisoformat(args.expiration)
        day = args.day or datetime.now(UTC).strftime("%Y-%m-%d")
        date.fromisoformat(day)  # validate shape
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    explicit = args.strikes is not None
    chain_mode = args.otm_pct is not None or args.width is not None or args.spot is not None
    if explicit == chain_mode:
        print(
            "error: give EITHER --strikes + --limit-price OR --otm-pct + --width + --spot",
            file=sys.stderr,
        )
        return 2

    try:
        if explicit:
            if args.limit_price is None:
                raise ValueError("--strikes requires --limit-price")
            raw = [part.strip() for part in args.strikes.split(",")]
            if len(raw) != 2:
                raise ValueError(f"--strikes must be 'NEAR,FAR', got {args.strikes!r}")
            near, far = _normalise_strikes(args.right, Decimal(raw[0]), Decimal(raw[1]))
            limit = Decimal(args.limit_price)
        else:
            if args.otm_pct is None or args.width is None or args.spot is None:
                raise ValueError("chain mode requires --otm-pct, --width and --spot together")
            if adapter is None:
                adapter = AlpacaAdapter.from_env()
            chain = asyncio.run(adapter.get_option_chain(args.underlying, expiration))
            near, far, limit = _select_from_chain(
                chain,
                underlying=args.underlying,
                expiration=expiration,
                right=args.right,
                spot=Decimal(str(args.spot)),
                otm_pct=Decimal(str(args.otm_pct)),
                width=Decimal(str(args.width)),
                direction=args.direction,
            )
        spec = _build_vertical(
            args.underlying, expiration, args.right, near, far, limit, args.direction
        )
    except (ValueError, ArithmeticError, BrokerError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    intents_dir = args.root / args.strategy_id / "intents"
    intents_dir.mkdir(parents=True, exist_ok=True)
    path = intents_dir / f"{day}.jsonl"
    line = spec.model_dump_json() + "\n"
    if args.append:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)
    else:
        path.write_text(line, encoding="utf-8")
    print(
        f"staged {path}: {args.underlying} {expiration} {args.right} "
        f"{near}/{far} {args.direction} vertical, 1 lot, limit {limit} "
        f"(alpaca legs {occ21_to_alpaca(spec.legs[0].occ_symbol)} / "
        f"{occ21_to_alpaca(spec.legs[1].occ_symbol)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
