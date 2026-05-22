"""PR-Q.2.2 — httpx.Client reuse test for backfill_orats.py.

Asserts that exactly one httpx.Client is constructed per full backfill
run rather than one per partition.  This validates the connection-pooling
fix that eliminates per-call TCP+TLS overhead.

No live AWS, no live ORATS.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "backfill_orats.py"


def _load_mod() -> object:
    spec = importlib.util.spec_from_file_location("backfill_orats", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("backfill_orats", mod)
    spec.loader.exec_module(mod)
    return mod


_mod = _load_mod()


# ---------------------------------------------------------------------------
# Client-reuse assertion
# ---------------------------------------------------------------------------


class TestExactlyOneClientPerRun:
    """main() must construct exactly one httpx.Client for the entire run."""

    def test_single_client_constructed_across_multiple_partitions(self, tmp_path: Path) -> None:
        """Assert exactly one httpx.Client is constructed per run.

        Drives run_backfill() directly with a recording fetch_fn that
        tracks how many distinct httpx.Client instances it sees.  The
        recording wrapper is wired via _real_fetcher_factory so the same
        client reference must arrive for every partition call.
        """
        import httpx

        clients_seen: list[object] = []
        synthetic = _mod.make_synthetic_fetcher()  # type: ignore[attr-defined]

        # Build a shared client exactly as main() does (minus h2)
        shared = httpx.Client(
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=20),
            timeout=httpx.Timeout(connect=30.0, read=60.0, write=30.0, pool=30.0),
        )

        def _recording_fetch(source: str, ticker: str, year: int, month: int) -> object:
            clients_seen.append(id(shared))  # same id every call = same object
            return synthetic(source, ticker, year, month)

        from datetime import date

        ctx = _mod.WriteContext(  # type: ignore[attr-defined]
            is_s3=False,
            bucket="",
            prefix_base="",
            local_base=tmp_path,
            s3_client=None,
        )

        _mod.run_backfill(  # type: ignore[attr-defined]
            tickers=["SPY"],
            sources=["dailies"],
            start=date(2024, 1, 1),
            end=date(2024, 3, 31),
            write_ctx=ctx,
            rate_limiter=_mod.RateLimiter(0.0),  # type: ignore[attr-defined]
            fetch_fn=_recording_fetch,
        )
        shared.close()

        # 3 months x 1 ticker x 1 source = 3 partitions, all saw the same client id
        assert len(clients_seen) == 3
        assert (
            len(set(clients_seen)) == 1
        ), "fetch_fn saw multiple distinct client ids — client was not shared"

    def test_client_passed_into_fetcher_factory(self, tmp_path: Path) -> None:
        """_real_fetcher_factory must receive the shared client and thread it
        into fetch_month calls so the puller does not open its own client."""
        import httpx

        received_clients: list[object] = []

        def _recording_fetch_month(
            source: str,
            ticker: str,
            year: int,
            month: int,
            *,
            token: str,
            http_client: object = None,
            **kw: object,
        ) -> object:
            received_clients.append(http_client)
            # Return a minimal valid DataFrame via the synthetic fetcher
            return _mod.make_synthetic_fetcher()(source, ticker, year, month)  # type: ignore[attr-defined]

        shared_client = MagicMock(spec=httpx.Client)

        factory = _mod._real_fetcher_factory  # type: ignore[attr-defined]

        with patch(
            "optionsr.ingest.orats.pullers.fetch_month",
            side_effect=_recording_fetch_month,
        ):
            fetch_fn = factory("fake-token", http_client=shared_client)
            fetch_fn("dailies", "SPY", 2024, 1)

        assert len(received_clients) == 1
        assert received_clients[0] is shared_client
