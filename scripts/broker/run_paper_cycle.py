"""One deterministic paper-cycle pass over the broker ladder (LOCK-029 am-002).

The '10 clean shadow days' instrument. Each run performs exactly one cycle:

    allowlist -> FileStrategyLoader intents -> L1 (IntentNode, canary bounds)
    -> L2 (SizingNode) -> L3 (RiskNode) -> shadow-log OR route (Alpaca paper)

Two modes, shadow by default:

* ``--shadow`` (default) — NOTHING routes. The full per-order decision chain is
  printed and one JSONL line per order is appended under
  ``optionsr_logs/runtime/shadow/<YYYY-MM-DD>.jsonl``. No adapter call is made.
* ``--route`` — requires the explicit flag AND, per order, a canary- or
  paper-allowlisted tier. Snapshots per-leg arrival quotes (TCA, am-002 D4),
  places via ``AlpacaAdapter.place_order`` (paper venue hard-assert), records
  the order — and any streamed fills, bounded by ``--fill-wait`` — through the
  reconciliation writer into ``state.db``. Canary TCA rows carry
  ``venue=alpaca_paper_sim, tier=canary``; live-tier intents are NEVER routed
  by this driver.

A third, standalone mode backstops fill evidence (the doctrine target is a
FILL, not a placement):

* ``--reconcile`` — no ladder, nothing places. For each recorded order that
  reached the venue but has zero fill rows, re-query its current state over
  the adapter's REST surface and backfill fill rows + order status into
  ``state.db``. Exists because a fill can land after the ``--fill-wait`` drain
  window ends (the drain default stays ``0.0``; the operator sets the wait —
  this pass makes late fills recoverable instead of lost).

If ``state.db`` is absent it is initialised in place with the same mechanics as
``python scripts/init_state_db.py --db-path <path>`` (idempotent, WAL).

Sync nodes bridge to the async adapter with ``asyncio.run`` at this driver
boundary only. Exit code 0 only on a fully clean cycle: no L1 canary rejection,
every order sized and approved, and (``--route``) every order placed, recorded,
and — when awaited — its fills recorded without error.

Sizing defaults to ``fixed_contracts`` with ``contracts=1`` — the 1-lot bound
inscribed by LOCK-029 am-002 D2, not a discretionary size (LOCK-040 §D6.1).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

# Make the in-tree ``optionsr`` package importable when run directly on a fresh
# checkout (mirrors scripts/init_state_db.py). parents[2] == repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_SRC = _REPO_ROOT / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


from optionsr.agents.broker import (  # noqa: E402
    AccountSnapshot,
    AccountStateError,
    AlpacaAdapter,
    BrokerError,
    FileStrategyLoader,
    IntentNode,
    ReconciliationAccountReader,
    ReconciliationReader,
    ReconciliationWriter,
    RiskError,
    RiskNode,
    RiskRejected,
    SizingError,
    SizingNode,
    init_state_db,
)
from optionsr.agents.broker.reconciliation_schema import (  # noqa: E402
    ArrivalQuote,
    BalanceSnapshot,
)
from optionsr.agents.broker.symbology import is_occ21, occ21_to_alpaca, parse_occ  # noqa: E402
from optionsr.agents.broker.tca import arrival_mid  # noqa: E402
from optionsr.contracts import OrderResult, OrderSpec  # noqa: E402

_DEF_ALLOWLIST = _REPO_ROOT / "config" / "runtime" / "strategy_allowlist.yaml"
_DEF_LIMITS = _REPO_ROOT / "config" / "runtime" / "risk_limits.yaml"
_DEF_FIXTURE = _REPO_ROOT / "config" / "runtime" / "account_state_fixture.yaml"
_DEF_EXIT_QUEUE = _REPO_ROOT / "src" / "optionsr" / "agents" / "broker" / "exit_queue"
_DEF_STRATEGIES = _REPO_ROOT / "optionsr_logs" / "runtime" / "strategies"
_DEF_SHADOW_DIR = _REPO_ROOT / "optionsr_logs" / "runtime" / "shadow"

# Tiers this PAPER-cycle driver may route (am-002 D1: canary is paper-venue
# only). ``live`` is absent by construction — the live path stays behind
# LOCK-029. Exit-queue orders (the kill arm) ARE risk-reviewed like everything
# else — the kill/halt flags bind them identically (am-002 D5) — so a trapped
# exit surfaces as an UNCLEAN cycle rather than being silently forced through.
_ROUTABLE_TIERS = frozenset({"paper", "canary", "exit"})
# LOCK-029 am-002 D2 inscribes the canary package cap ("1-lot only"). Re-checked
# on the POST-SIZING order because L2 may rewrite leg quantities after L1's
# intent-time bound check — sizing must never widen a canary.
_CANARY_MAX_PACKAGE_QTY = 1
# Placement statuses that are NOT a clean placement (adapter _STATUS_MAP
# vocabulary): a broker-rejected or instantly-cancelled order must fail the
# cycle even though place_order returned without raising.
_UNCLEAN_PLACEMENT_STATUSES = frozenset({"rejected", "cancelled"})
# Strategy label recorded for exit-queue orders (exit files carry no
# attribution; the label keeps ledger rows and risk correlation ids honest).
_EXIT_STRATEGY_ID = "__exit__"
# Sentinel identity for a package-level fill on a multi-leg order whose event
# carries no per-leg detail: the fill must be recorded (evidence is the whole
# point), but its price is attributable to NO single leg, so the row is keyed
# off the real leg-index space and off every real occ_symbol — the per-leg TCA
# join (arrival_quotes.occ_symbol) skips it by construction.
_PACKAGE_LEG_INDEX = -1
_PACKAGE_FILL_SYMBOL = "__package__"


class _CycleAccountReader:
    """AccountStateReader for one cycle: ledger first, fixture as fallback.

    ``ReconciliationAccountReader`` falls back to the fixture only when the db
    FILE is absent. On the very first routed cycle the db exists (auto-init)
    but holds no balance row yet, so this wrapper adds one more rung: a
    balance-less db also falls back to the fixture — through a second
    ``ReconciliationAccountReader`` pointed at a guaranteed-absent path, so the
    substitution reuses the reader's own logged fixture fallback.
    """

    def __init__(
        self,
        account_id: str,
        *,
        db_path: Path,
        fixture_path: Path,
        activity_root: Path | None,
    ) -> None:
        self._account_id = account_id
        self._db_path = db_path
        self._fixture_path = fixture_path
        self._activity_root = activity_root

    def snapshot(self) -> AccountSnapshot:
        primary = ReconciliationAccountReader(
            self._account_id,
            db_path=self._db_path,
            fixture_path=self._fixture_path,
            activity_root=self._activity_root,
        )
        try:
            return primary.snapshot()
        except AccountStateError:
            if not self._fixture_path.is_file():
                raise
            fallback = ReconciliationAccountReader(
                self._account_id,
                db_path=self._db_path.with_name(self._db_path.name + ".absent"),
                fixture_path=self._fixture_path,
                activity_root=self._activity_root,
            )
            return fallback.snapshot()


# ---------------------------------------------------------------------------
# TCA arrival snapshot + routing (async; bridged via asyncio.run in main)
# ---------------------------------------------------------------------------
def _entry_quote(entry: dict[str, Any]) -> tuple[Decimal, Decimal] | None:
    """Extract (bid, ask) from one chain-snapshot entry, tolerating key shapes."""
    quote = entry.get("latestQuote") or entry.get("latest_quote") or entry.get("quote")
    if isinstance(quote, dict) and quote.get("bp") is not None and quote.get("ap") is not None:
        return Decimal(str(quote["bp"])), Decimal(str(quote["ap"]))
    if entry.get("bid") is not None and entry.get("ask") is not None:
        return Decimal(str(entry["bid"])), Decimal(str(entry["ask"]))
    return None


async def _snapshot_arrival(
    adapter: AlpacaAdapter,
    spec: OrderSpec,
    *,
    snapshot_at: datetime,
    venue: str,
    tier: str,
) -> list[ArrivalQuote]:
    """Per-leg arrival quotes via the adapter's chain surface (option legs).

    A leg with no chain entry or no quote fails loud (``BrokerError``): an
    order must not be placed without its arrival benchmark — TCA evidence is
    the canary's whole point (am-002 D4). Equity legs (no chain surface) are
    skipped; the caller notes the omission.
    """
    quotes: list[ArrivalQuote] = []
    chains: dict[tuple[str, date], dict[str, dict[str, Any]]] = {}
    for leg in spec.legs:
        if not is_occ21(leg.occ_symbol):
            continue
        parts = parse_occ(leg.occ_symbol)
        key = (parts.root, parts.expiration)
        if key not in chains:
            chain = await adapter.get_option_chain(parts.root, parts.expiration)
            chains[key] = {str(entry.get("symbol")): entry for entry in chain}
        entry = chains[key].get(occ21_to_alpaca(leg.occ_symbol))
        if entry is None:
            raise BrokerError(f"no chain entry for leg {leg.occ_symbol!r}; cannot snapshot arrival")
        pair = _entry_quote(entry)
        if pair is None:
            raise BrokerError(f"no arrival quote for leg {leg.occ_symbol!r} in chain entry")
        bid, ask = pair
        quotes.append(
            ArrivalQuote(
                occ_symbol=leg.occ_symbol,
                bid=bid,
                ask=ask,
                mid=arrival_mid(bid, ask),
                snapshot_at=snapshot_at,
                venue=venue,
                tier=tier,
            )
        )
    return quotes


async def _route_order(
    adapter: AlpacaAdapter,
    account: str,
    spec: OrderSpec,
    *,
    strategy_id: str,
    tier: str,
    writer: ReconciliationWriter,
    as_of: datetime,
) -> tuple[str, str, int]:
    """Snapshot arrival -> place -> record. Returns (order_id, status, n_quotes).

    Order of operations is load-bearing: the arrival snapshot is taken BEFORE
    submit (it is the benchmark), and persisted after ``record_order`` (the
    ``arrival_quotes`` FK needs the order row).
    """
    venue_tag = "alpaca_paper_sim" if tier == "canary" else "alpaca_paper"
    arrivals = await _snapshot_arrival(adapter, spec, snapshot_at=as_of, venue=venue_tag, tier=tier)
    result = await adapter.place_order(account, spec)
    writer.record_order(account, strategy_id, result, spec, observed_at=as_of)
    for quote in arrivals:
        writer.record_arrival_quote(result.order_id, quote)
    return result.order_id, result.status, len(arrivals)


def _parse_event_ts(raw: Any) -> datetime | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _record_fill_event(
    writer: ReconciliationWriter,
    order_id: str,
    fill_seq: int,
    spec: OrderSpec,
    payload: dict[str, Any],
    fallback_at: datetime,
) -> int:
    """Record one streamed fill event's per-leg fills; returns rows written."""
    by_alpaca_symbol = {
        (occ21_to_alpaca(leg.occ_symbol) if is_occ21(leg.occ_symbol) else leg.occ_symbol): (
            index,
            leg,
        )
        for index, leg in enumerate(spec.legs)
    }
    filled_at = _parse_event_ts(payload.get("timestamp")) or fallback_at
    legs_info = (payload.get("order") or {}).get("legs")
    written = 0
    if isinstance(legs_info, list) and legs_info:
        for item in legs_info:
            if not isinstance(item, dict):
                continue
            symbol = str(item.get("symbol", ""))
            price = item.get("filled_avg_price")
            qty = item.get("filled_qty") or item.get("qty")
            if symbol not in by_alpaca_symbol or price is None or qty is None:
                continue
            index, leg = by_alpaca_symbol[symbol]
            writer.record_fill(
                order_id,
                fill_seq,
                index,
                leg.occ_symbol,
                Decimal(str(qty)),
                Decimal(str(price)),
                filled_at,
            )
            written += 1
        if written:
            return written
    # Package-level fallback (legless events, or leg entries carrying no fill
    # detail): with exactly one leg the package price IS that leg's price; with
    # several it is attributable to no single leg — writing it against legs[0]
    # would corrupt the fill-vs-arrival-mid evidence the canary exists to
    # collect (am-002 D4) — so the fill is preserved as a package sentinel row
    # (``_PACKAGE_LEG_INDEX``/``_PACKAGE_FILL_SYMBOL``, quantity = packages).
    price = payload.get("price")
    qty = payload.get("qty")
    if price is None or qty is None:
        return written
    if len(spec.legs) == 1:
        leg_index, symbol = 0, spec.legs[0].occ_symbol
    else:
        leg_index, symbol = _PACKAGE_LEG_INDEX, _PACKAGE_FILL_SYMBOL
    writer.record_fill(
        order_id, fill_seq, leg_index, symbol, Decimal(str(qty)), Decimal(str(price)), filled_at
    )
    return written + 1


async def _drain_fills(
    adapter: AlpacaAdapter,
    account: str,
    writer: ReconciliationWriter,
    placed: dict[str, OrderSpec],
    *,
    wait_seconds: float,
    fallback_at: datetime,
) -> int:
    """Bounded drain of the account stream: record fills for placed orders.

    Deterministic termination: the drain ends when the stream ends, when no
    event arrives within ``wait_seconds`` (per-event timeout), OR at a hard
    overall deadline of ``10 x wait_seconds`` — a chatty stream of non-fill
    events must not extend the drain indefinitely. Events for unknown orders
    are ignored.
    """
    stream = adapter.stream_account(account).__aiter__()
    seq: dict[str, int] = {}
    recorded = 0
    loop = asyncio.get_running_loop()
    deadline = loop.time() + (wait_seconds * 10)
    while True:
        remaining = deadline - loop.time()
        if remaining <= 0:
            break
        try:
            event = await asyncio.wait_for(stream.__anext__(), timeout=min(wait_seconds, remaining))
        except (StopAsyncIteration, TimeoutError):
            break
        if event.event_type != "fill":
            continue
        payload = dict(event.payload or {})
        order_id = str((payload.get("order") or {}).get("id") or payload.get("order_id") or "")
        if order_id not in placed:
            continue
        seq[order_id] = seq.get(order_id, 0) + 1
        recorded += _record_fill_event(
            writer, order_id, seq[order_id], placed[order_id], payload, event.as_of or fallback_at
        )
    return recorded


# ---------------------------------------------------------------------------
# Standalone reconcile pass (fill-evidence backstop; no ladder, nothing places)
# ---------------------------------------------------------------------------
async def _reconcile_order_fills(
    adapter: AlpacaAdapter,
    account: str,
    writer: ReconciliationWriter,
    row: dict[str, Any],
    *,
    as_of: datetime,
) -> tuple[str, int]:
    """Re-query one order's venue state; backfill status + fill rows.

    ``row`` is an ``orders_missing_fills`` ledger row. The venue body's fills
    are recorded through the same :func:`_record_fill_event` path the WS drain
    uses (per-leg detail preferred, package sentinel otherwise); ``fill_seq``
    is 1 because the candidate set is defined by having zero fill rows.
    Returns ``(status, fill_rows_written)``.
    """
    order_id = str(row["broker_order_id"])
    body = await adapter.get_order(account, order_id)
    spec = OrderSpec.model_validate_json(row["spec_json"])
    status = str(body.get("status") or row["status"])
    result = OrderResult(
        order_id=order_id,
        status=status,  # already contract vocabulary (the adapter maps it)
        submitted_at=datetime.fromisoformat(row["submitted_at"]),
        message=row["message"],
    )
    writer.record_order(row["account_id"], row["strategy_id"], result, spec, observed_at=as_of)
    payload = {
        "timestamp": body.get("filled_at"),
        "order": {"id": order_id, "legs": body.get("legs")},
        "price": body.get("filled_avg_price"),
        "qty": body.get("filled_qty"),
    }
    written = _record_fill_event(writer, order_id, 1, spec, payload, as_of)
    return status, written


def _run_reconcile(
    args: argparse.Namespace,
    adapter: AlpacaAdapter | None,
    as_of: datetime,
    db_path: Path,
) -> int:
    """One standalone reconcile pass over every fill-less routed order.

    Mechanism only: no ladder runs, nothing places, no wait or threshold is
    introduced — an unfilled order simply backfills zero rows and stays a
    candidate for the next pass. Exit 0 only when every candidate was
    re-queried and recorded without error.
    """
    try:
        if adapter is None:
            adapter = AlpacaAdapter.from_env(activity_root=args.activity_root)
        account = args.account
        if account is None:
            accounts = asyncio.run(adapter.get_accounts())
            if not accounts:
                print("error: adapter reports no accounts", file=sys.stderr)
                return 1
            account = accounts[0]
    except BrokerError as exc:
        print(f"error: cannot open the paper adapter: {exc}", file=sys.stderr)
        return 1

    candidates = ReconciliationReader(db_path).orders_missing_fills(account)
    clean = True
    fill_rows = 0
    writer = ReconciliationWriter(db_path)
    try:
        for row in candidates:
            order_id = row["broker_order_id"]
            try:
                status, written = asyncio.run(
                    _reconcile_order_fills(adapter, account, writer, row, as_of=as_of)
                )
            except Exception as exc:
                # Same containment as the route loop: one bad order must not
                # kill the pass for the rest of the candidates.
                print(
                    f"error: reconcile failed for order {order_id}: "
                    f"{type(exc).__name__}: {exc}",
                    file=sys.stderr,
                )
                clean = False
                continue
            fill_rows += written
            print(
                json.dumps(
                    {
                        "as_of": as_of.isoformat(),
                        "broker_order_id": order_id,
                        "fill_rows": written,
                        "mode": "reconcile",
                        "status": status,
                        "strategy_id": row["strategy_id"],
                    },
                    sort_keys=True,
                )
            )
    finally:
        writer.close()

    summary = {
        "mode": "reconcile",
        "orders_checked": len(candidates),
        "fill_rows": fill_rows,
        "clean": clean,
    }
    print(json.dumps({"summary": summary}, sort_keys=True))
    return 0 if clean else 1


# ---------------------------------------------------------------------------
# Shadow ledger
# ---------------------------------------------------------------------------
def _write_shadow_line(shadow_dir: Path, as_of: datetime, record: dict[str, Any]) -> None:
    shadow_dir.mkdir(parents=True, exist_ok=True)
    path = shadow_dir / f"{as_of:%Y-%m-%d}.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, default=str, sort_keys=True) + "\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "One deterministic paper cycle: allowlist -> L1 -> L2 -> L3 -> "
            "shadow (default) or --route to the Alpaca paper venue."
        ),
    )
    parser.add_argument(
        "--route",
        action="store_true",
        help="Actually place approved paper/canary orders (default: shadow, nothing routes).",
    )
    parser.add_argument(
        "--shadow",
        action="store_true",
        help="Explicit shadow mode (the default); mutually exclusive with --route.",
    )
    parser.add_argument(
        "--reconcile",
        action="store_true",
        help=(
            "Standalone pass (no ladder, nothing places): re-query venue state for "
            "recorded orders with zero fill rows and backfill fills + status — the "
            "backstop for fills that land after the --fill-wait drain window."
        ),
    )
    parser.add_argument("--allowlist", type=Path, default=_DEF_ALLOWLIST)
    parser.add_argument("--limits", type=Path, default=_DEF_LIMITS)
    parser.add_argument("--account-fixture", type=Path, default=_DEF_FIXTURE)
    parser.add_argument("--exit-queue", type=Path, default=_DEF_EXIT_QUEUE)
    parser.add_argument("--strategies-root", type=Path, default=_DEF_STRATEGIES)
    parser.add_argument("--shadow-dir", type=Path, default=_DEF_SHADOW_DIR)
    parser.add_argument("--db-path", type=Path, default=None, help="state.db (default: canonical)")
    parser.add_argument("--account", default=None, help="Account id (route: default from adapter)")
    parser.add_argument("--as-of", default=None, help="Cycle instant, ISO-8601 (default: now UTC)")
    parser.add_argument("--sizing-rule", default="fixed_contracts")
    parser.add_argument(
        "--sizing-params",
        default='{"contracts": 1}',
        help="JSON params for the sizing rule (default: the am-002 D2 1-lot canary bound).",
    )
    parser.add_argument(
        "--fill-wait",
        type=float,
        default=0.0,
        help="Route mode: seconds to await each account-stream fill event (0 = skip drain).",
    )
    parser.add_argument("--activity-root", type=Path, default=None)
    return parser


def _resolve_as_of(raw: str | None) -> datetime:
    if raw is None:
        return datetime.now(UTC)
    moment = datetime.fromisoformat(raw)
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def main(argv: list[str] | None = None, *, adapter: AlpacaAdapter | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.route and args.shadow:
        print("error: --route and --shadow are mutually exclusive", file=sys.stderr)
        return 2
    if args.reconcile and (args.route or args.shadow):
        print(
            "error: --reconcile is a standalone pass; it excludes --route and --shadow",
            file=sys.stderr,
        )
        return 2
    mode = "route" if args.route else "shadow"
    as_of = _resolve_as_of(args.as_of)
    cycle_id = f"cycle-{as_of:%Y%m%dT%H%M%S}"
    db_path: Path = args.db_path
    if db_path is None:
        from optionsr.agents.broker.reconciliation import CANONICAL_DB_PATH

        db_path = CANONICAL_DB_PATH

    # L3/L5 need the ledger in both modes (empty tables read as a flat book).
    # Schema convergence runs UNCONDITIONALLY: a pre-existing v1 db (amendment-1
    # era) must be migrated to v2 (arrival_quotes) BEFORE any order routes, or
    # record_arrival_quote fails mid-cycle after place_order already succeeded.
    existed = db_path.exists()
    version = init_state_db(db_path)
    if not existed:
        print(
            f"state.db absent; initialised {db_path} at schema v{version} "
            f"(same mechanics as: python scripts/init_state_db.py --db-path {db_path})"
        )

    if args.reconcile:
        return _run_reconcile(args, adapter, as_of, db_path)

    # L1 — deterministic intent emission (canary D2 bounds enforced inside).
    node = IntentNode(
        exit_queue_dir=args.exit_queue,
        allowlist_path=args.allowlist,
        strategy_loader=FileStrategyLoader(strategies_root=args.strategies_root),
        clock=lambda: as_of,
        activity_root=args.activity_root,
    )
    try:
        batch = node.emit()
    except BrokerError as exc:
        print(f"error: L1 emit failed: {exc}", file=sys.stderr)
        return 1

    clean = True
    records: list[dict[str, Any]] = []

    for rejection in batch.canary_rejections:
        clean = False
        records.append(
            {
                "cycle_id": cycle_id,
                "as_of": as_of.isoformat(),
                "mode": mode,
                "strategy_id": rejection.strategy_id,
                "tier": "canary",
                "order": json.loads(rejection.spec.model_dump_json()),
                "l1": {"verdict": "rejected", "reason": rejection.reason},
                "routed": False,
            }
        )

    # Route-mode account + balance reconciliation happen before sizing so L2
    # reads the venue's real equity when it is available.
    account = args.account
    if mode == "route":
        try:
            if adapter is None:
                adapter = AlpacaAdapter.from_env(activity_root=args.activity_root)
            if account is None:
                accounts = asyncio.run(adapter.get_accounts())
                if not accounts:
                    print("error: adapter reports no accounts", file=sys.stderr)
                    return 1
                account = accounts[0]
        except BrokerError as exc:
            print(f"error: cannot open the paper adapter: {exc}", file=sys.stderr)
            return 1
    elif account is None:
        account = "SHADOW"

    account_reader = _CycleAccountReader(
        account,
        db_path=db_path,
        fixture_path=args.account_fixture,
        activity_root=args.activity_root,
    )
    # Ladder mode: this driver is definitionally the PAPER path -- it routes
    # exclusively to the Alpaca paper venue (paper-endpoint hard-assert in the
    # adapter) and _ROUTABLE_TIERS contains no live tier -- so the per-trade
    # max-loss rung is "paper" ("paper runs the full 5% profile from day one",
    # risk_limits.yaml header). No live fills counter is wired: paper mode
    # never consults it, and a mis-set live mode without one fails closed.
    sizing_node = SizingNode(
        account_state_reader=account_reader,
        limits_path=args.limits,
        mode="paper",
        clock=lambda: as_of,
        activity_root=args.activity_root,
    )
    risk_node = RiskNode(
        ledger_reader=ReconciliationReader(db_path),
        account_id=account,
        limits_path=args.limits,
        mode="paper",
        account_state_reader=account_reader,
        clock=lambda: as_of,
        activity_root=args.activity_root,
    )
    try:
        sizing_params = json.loads(args.sizing_params)
        if not isinstance(sizing_params, dict):
            raise ValueError("--sizing-params must be a JSON object")
    except ValueError as exc:
        print(f"error: bad --sizing-params: {exc}", file=sys.stderr)
        return 2

    # Ordered work list: exits FIRST (§A7), already sized by the kill arm.
    work: list[tuple[OrderSpec, str, str, bool]] = [
        *((spec, _EXIT_STRATEGY_ID, "exit", True) for spec in batch.exits),
        *((ai.spec, ai.strategy_id, ai.tier, False) for ai in batch.new_intents),
    ]

    placed: dict[str, OrderSpec] = {}
    writer: ReconciliationWriter | None = None
    try:
        if mode == "route":
            writer = ReconciliationWriter(db_path)
            _reconcile_account(writer, adapter, account, as_of)

        for seq, (spec, strategy_id, tier, presized) in enumerate(work):
            record: dict[str, Any] = {
                "cycle_id": cycle_id,
                "as_of": as_of.isoformat(),
                "mode": mode,
                "seq": seq,
                "strategy_id": strategy_id,
                "tier": tier,
                "order": json.loads(spec.model_dump_json()),
                "l1": "pass",
                "routed": False,
            }
            records.append(record)

            # L2 — exits arrive pre-sized from the kill arm; never resize them.
            if presized:
                record["l2"] = {"verdict": "skipped-exit-presized"}
                sized = spec
            else:
                try:
                    sizing = sizing_node.size(
                        spec,
                        strategy_id=strategy_id,
                        rule=args.sizing_rule,
                        params=sizing_params,
                    )
                except SizingError as exc:
                    record["l2"] = {"verdict": "error", "reason": str(exc)}
                    clean = False
                    continue
                sized = sizing.sized_order
                record["l2"] = {
                    "verdict": "sized",
                    "rule": sizing.rule,
                    "quantities": [leg.quantity for leg in sized.legs],
                    "warnings": sizing.warnings,
                }
                record["order"] = json.loads(sized.model_dump_json())

            # L3 — approve-or-reject; never rewrite (D17).
            try:
                decision = risk_node.review(sized, strategy_id=strategy_id)
            except RiskRejected as exc:
                record["l3"] = {
                    "verdict": "rejected",
                    "check": exc.check,
                    "reason": exc.reason,
                    "observed": exc.observed,
                    "limit": exc.limit,
                }
                clean = False
                continue
            except RiskError as exc:
                record["l3"] = {"verdict": "error", "reason": str(exc)}
                clean = False
                continue
            record["l3"] = {"verdict": "approved", "checks": decision.checks}

            if mode == "shadow":
                continue  # NOTHING routes in shadow mode.

            # L4 — route. Only paper/canary (and kill-arm exits) may route.
            if tier not in _ROUTABLE_TIERS:
                record["l4"] = {
                    "verdict": "not-routed",
                    "reason": f"tier {tier!r} is not routable by the paper-cycle driver",
                }
                clean = False
                continue
            # am-002 D2 re-check on the POST-SIZING order: L1 bounds the intent,
            # but L2 rewrites leg quantities — sizing must never widen a canary.
            if tier == "canary":
                sized_qty = max(leg.quantity for leg in decision.approved_order.legs)
                if sized_qty > _CANARY_MAX_PACKAGE_QTY:
                    record["l4"] = {
                        "verdict": "rejected",
                        "reason": (
                            f"post-sizing canary package quantity {sized_qty} exceeds "
                            f"the LOCK-029 am-002 D2 cap of {_CANARY_MAX_PACKAGE_QTY}"
                        ),
                    }
                    clean = False
                    continue
            assert adapter is not None and writer is not None  # route-mode invariants
            try:
                order_id, status, n_quotes = asyncio.run(
                    _route_order(
                        adapter,
                        account,
                        decision.approved_order,
                        strategy_id=strategy_id,
                        tier=tier,
                        writer=writer,
                        as_of=as_of,
                    )
                )
            except Exception as exc:
                # cycle: place_order raises httpx.HTTPStatusError on non-2xx and the
                # ledger raises sqlite3 errors — neither is a BrokerError, and an
                # uncaught escape here would kill the per-order loop entirely.
                record["l4"] = {"verdict": "error", "reason": f"{type(exc).__name__}: {exc}"}
                clean = False
                continue
            if status in _UNCLEAN_PLACEMENT_STATUSES:
                # A 2xx body can still carry a broker rejection (adapter maps
                # rejected/suspended -> "rejected"); that is not a clean placement.
                record["l4"] = {
                    "verdict": "rejected",
                    "broker_order_id": order_id,
                    "status": status,
                    "arrival_quotes": n_quotes,
                }
                clean = False
                continue
            placed[order_id] = decision.approved_order
            record["routed"] = True
            record["l4"] = {
                "verdict": "placed",
                "broker_order_id": order_id,
                "status": status,
                "arrival_quotes": n_quotes,
            }

        fill_rows = 0
        if mode == "route" and placed and args.fill_wait > 0:
            assert adapter is not None and writer is not None
            try:
                fill_rows = asyncio.run(
                    _drain_fills(
                        adapter,
                        account,
                        writer,
                        placed,
                        wait_seconds=args.fill_wait,
                        fallback_at=as_of,
                    )
                )
            except BrokerError as exc:
                print(f"error: fill drain failed: {exc}", file=sys.stderr)
                clean = False
    finally:
        if writer is not None:
            writer.close()

    for record in records:
        print(json.dumps(record, default=str, sort_keys=True))
        if mode == "shadow":
            _write_shadow_line(args.shadow_dir, as_of, record)

    summary = {
        "cycle_id": cycle_id,
        "mode": mode,
        "orders": len(work),
        "canary_rejections": len(batch.canary_rejections),
        "placed": len(placed),
        "fill_rows": fill_rows if mode == "route" else 0,
        "clean": clean,
    }
    print(json.dumps({"summary": summary}, sort_keys=True))
    return 0 if clean else 1


def _reconcile_account(
    writer: ReconciliationWriter,
    adapter: AlpacaAdapter | None,
    account: str,
    as_of: datetime,
) -> None:
    """Upsert the account and (when parseable) its current balance snapshot."""
    assert adapter is not None
    writer.upsert_account(account, "alpaca_paper", seen_at=as_of)
    balances = asyncio.run(adapter.get_balances(account))
    try:
        snapshot = BalanceSnapshot(
            account_id=account,
            as_of=as_of,
            equity=Decimal(str(balances["equity"])),
            cash=Decimal(str(balances["cash"])),
            buying_power=Decimal(str(balances["buying_power"])),
        )
    except (KeyError, ArithmeticError, ValueError):
        # No parseable balance envelope: sizing falls back to the fixture
        # (logged substitution). The cycle itself stays clean — balances are
        # observational here, not a gate.
        print("note: balance envelope not parseable; sizing will use the fixture fallback")
        return
    writer.record_balance(snapshot)


if __name__ == "__main__":
    raise SystemExit(main())
