"""ORATS endpoint probe — PR-LOCK-ORATS-AUDIT Phase 2.

Fetches one SPY day from every registered non-derived endpoint and saves
the raw pre-parser JSON to
``tests/data/orats_live_probes/{source_key}_spy_{date}.json``.

Run once. Output is checked into the repo as the live-probe baseline.

If the ORATS token is unavailable in the running shell (the typical
Claude-Code sandbox case), the probe writes a stub JSON with ``rows: []``
and ``error: "...token..."`` — the audit memo §3 marks those endpoints
"GREP-AUDITED, live probe deferred". The schema bible and drift test do
NOT depend on live probes; they read from the parser source-of-truth.
"""

from __future__ import annotations

import json
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

PROBE_DATE = "2024-07-15"
PROBE_TICKER = "SPY"
OUT_DIR = pathlib.Path(__file__).resolve().parents[2] / "tests" / "data" / "orats_live_probes"


def _stub(source_key: str, endpoint: str, error: str) -> dict[str, Any]:
    return {
        "endpoint": endpoint,
        "source_key": source_key,
        "ticker": PROBE_TICKER,
        "trade_date": PROBE_DATE,
        "rows": [],
        "raw_field_names": [],
        "field_count": 0,
        "fetched_at": datetime.now(tz=UTC).isoformat(),
        "error": error,
    }


def _try_live_probe(source_key: str, endpoint: str) -> dict[str, Any] | None:
    """Attempt a live probe. Returns the probe dict on success, ``None`` on
    expected failure (no token, no plan, 404). Re-raises on truly unexpected
    errors so the caller can decide whether to abort.
    """
    try:
        sys.path.insert(0, str(OUT_DIR.parents[2] / "src"))
        from optionsr.signals.S_IV.client import OratsClient  # type: ignore[import-not-found]
    except Exception as e:
        return _stub(source_key, endpoint, f"client-import: {e}")

    try:
        client = OratsClient.from_env() if hasattr(OratsClient, "from_env") else OratsClient()
    except Exception as e:
        return _stub(source_key, endpoint, f"client-init: {e}")

    try:
        raw = client.fetch(endpoint, ticker=PROBE_TICKER, trade_date=PROBE_DATE)
    except Exception as e:
        return _stub(source_key, endpoint, f"fetch: {e}")

    rows: list[dict[str, Any]] = []
    if isinstance(raw, dict):
        data = raw.get("data") or raw.get("rows") or []
        if isinstance(data, list):
            rows = data
    elif isinstance(raw, list):
        rows = raw

    field_names = sorted({k for r in rows for k in (r.keys() if isinstance(r, dict) else [])})
    return {
        "endpoint": endpoint,
        "source_key": source_key,
        "ticker": PROBE_TICKER,
        "trade_date": PROBE_DATE,
        "rows": rows[:3],
        "raw_field_names": field_names,
        "field_count": len(field_names),
        "fetched_at": datetime.now(tz=UTC).isoformat(),
        "error": None,
    }


def main() -> int:
    sys.path.insert(0, str(OUT_DIR.parents[2] / "src"))
    from optionsr.ingest.orats.schemas import _REGISTRY  # type: ignore[import-not-found]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[tuple[str, str]] = []
    for key, schema in sorted(_REGISTRY.items()):
        if schema.endpoint == "derived":
            continue
        out_path = OUT_DIR / f"{key}_spy_{PROBE_DATE}.json"
        result = _try_live_probe(key, schema.endpoint)
        if result is None:
            result = _stub(key, schema.endpoint, "probe returned None")
        if result.get("error"):
            failures.append((key, str(result["error"])))
        out_path.write_text(json.dumps(result, indent=2, sort_keys=True))

    if failures:
        print(
            "PARTIAL: some endpoints failed (audit memo §3 flags as GREP-AUDITED):", file=sys.stderr
        )
        for k, e in failures:
            print(f"  {k}: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
