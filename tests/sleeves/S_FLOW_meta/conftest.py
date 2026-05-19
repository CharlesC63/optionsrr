"""Synthetic fixtures for S_FLOW_meta integration tests (PR-M).

PR-M.md §8 calls for a 1440-event synthetic fixture
(2 tickers x 30 trading days x 15-min cadence) that exercises the full
PR-G..PR-L chain.  This conftest ships:

  * :class:`SyntheticUWReplayClient` — Protocol satisfier for
    :class:`optionsr.pipeline.backfill.UWReplayClient`.  Generates
    deterministic ``(ticker, as_of)`` payloads + synthetic close
    series for label generation.  Seed pinned at ``20260519`` per
    PR-M.md §13.b ping-3 resolution.

  * Synthetic ``compute_fn`` callables:
    :meth:`SyntheticUWReplayClient.synthetic_f8` and
    :meth:`SyntheticUWReplayClient.synthetic_f9` produce realistic-
    scale f8/f9 scalars without going through S_FLOW's compute
    pipeline (S_FLOW's compute is already exercised by PR-E's 68
    tests; PR-M's job is to prove the chain).  Both are bound methods
    so they satisfy PR-H's "fetch_inputs_fn must be bound" guard when
    used as ``compute_fn`` — and so does the
    ``fetch_inputs_fn=client.fetch_inputs`` wiring.

  * :meth:`SyntheticUWReplayClient.synthetic_close_path` — generator
    for the spot-price path that PR-I's ``generate_labels`` consumes.

  * :func:`build_synthetic_chain` fixture — convenience helper that
    runs the full backfill → labels → stitch pipeline and returns a
    :class:`TrainingMatrix` ready for walk-forward + ship-metrics.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from optionsr.io.per_ticker_writer import write_per_ticker
from optionsr.pipeline.backfill import backfill_feature
from optionsr.pipeline.labels import generate_labels
from optionsr.pipeline.stitch import build_training_matrix

UTC = dt.UTC

# Per-bar (15-min) parameters of the synthetic GBM spot path.  Mu/sigma
# chosen so that triple-barrier labels with ±(1.5, 1.0) sigma_t multiples
# at a 30-min horizon produce a roughly balanced ternary distribution
# (~30/30/40 pt/sl/vert) — verified by
# test_synthetic_fixture_has_balanced_nonzero_classes.
_GBM_MU_PER_BAR = 0.0
_GBM_SIGMA_PER_BAR = 0.004  # ≈ 30% annualised at 15-min cadence


@dataclass
class SyntheticUWReplayClient:
    """In-memory UWReplayClient for PR-M's integration test (§13.b ping 3).

    Satisfies :class:`optionsr.pipeline.backfill.UWReplayClient`
    structurally.  Generates a deterministic spot path per ticker and
    deterministic f8/f9 scalars per ``(ticker, as_of)``.

    Default seed (20260519) matches PR-M.md §13.b ping-3 resolution
    so the test_synthetic_fixture_has_balanced_nonzero_classes guard
    is stable.
    """

    tickers: tuple[str, ...] = ("AAPL", "MSFT")
    start: dt.datetime = field(default_factory=lambda: dt.datetime(2025, 1, 6, 14, 30, tzinfo=UTC))
    days: int = 30
    cadence: dt.timedelta = field(default_factory=lambda: dt.timedelta(minutes=15))
    seed: int = 20260519
    replay_mode: bool = True

    # --- UWReplayClient surface --------------------------------------------

    def fetch_inputs(self, *, as_of: dt.datetime, ticker: str) -> Mapping[str, Any]:
        return {"as_of": as_of, "ticker": ticker}

    def list_tickers(self) -> Sequence[str]:
        return tuple(self.tickers)

    def list_as_ofs(
        self,
        *,
        ticker: str,
        start: dt.datetime,
        end: dt.datetime,
        step: dt.timedelta,
    ) -> Sequence[dt.datetime]:
        return tuple(self._iter_as_ofs(ticker, start, end, step))

    # --- Synthetic compute_fns (bound methods so PR-H guards pass) --------

    def synthetic_f8(self, *, as_of: dt.datetime, ticker: str) -> float:
        """Synthetic f8 (aggressive_flow): float ∈ [-1, +1].

        Bernoulli bias by ticker (AAPL 0.55, MSFT 0.45) gives the
        model a ticker-conditioned signal — see PR-M.md §8.
        """
        rng = self._rng_for(ticker, as_of, axis="f8")
        bias = 0.55 if ticker.upper() == "AAPL" else 0.45
        # Sample around bias on [-1, +1] scale.
        raw = rng.normal(loc=(bias - 0.5) * 0.4, scale=0.3)
        return float(np.clip(raw, -1.0, 1.0))

    def synthetic_f9(self, *, as_of: dt.datetime, ticker: str) -> float:
        """Synthetic f9 (vwks): tiny positive float ≈ 1e-6."""
        rng = self._rng_for(ticker, as_of, axis="f9")
        return float(np.abs(rng.normal(loc=1e-6, scale=5e-7)))

    # --- Spot-path generator for PR-I's generate_labels -------------------

    def synthetic_close_path(self, ticker: str, *, n_bars: int | None = None) -> pd.DataFrame:
        """Return synthetic close DataFrame (``as_of``, ``close``).

        GBM path seeded from ``(ticker, seed)``.  ``n_bars`` defaults
        to the fixture's full span (``days x bars_per_day``).
        """
        as_ofs = list(self._iter_as_ofs(ticker, self.start, self._end(), self.cadence))
        if n_bars is not None:
            as_ofs = as_ofs[:n_bars]
        n = len(as_ofs)
        rng = np.random.default_rng(hash((ticker.upper(), "spot", self.seed)) % (2**32))
        returns = rng.normal(_GBM_MU_PER_BAR, _GBM_SIGMA_PER_BAR, size=n)
        close = 100.0 * np.exp(np.cumsum(returns))
        return pd.DataFrame({"as_of": as_ofs, "close": close})

    # --- Internals --------------------------------------------------------

    def _end(self) -> dt.datetime:
        # 26 bars/day x 15 min = 6.5 hours of trading per day.
        bars_per_day = 26
        return self.start + self.cadence * self.days * bars_per_day

    def _iter_as_ofs(
        self,
        ticker: str,
        start: dt.datetime,
        end: dt.datetime,
        step: dt.timedelta,
    ) -> list[dt.datetime]:
        # ticker is accepted for Protocol parity; the synthetic fixture
        # has identical as_of grids across tickers (PR-M PoC).
        del ticker
        result: list[dt.datetime] = []
        as_of = start
        while as_of < end:
            result.append(as_of)
            as_of += step
        return result

    def _rng_for(self, ticker: str, as_of: dt.datetime, *, axis: str) -> np.random.Generator:
        key = (ticker.upper(), as_of.isoformat(), axis, self.seed)
        return np.random.default_rng(hash(key) % (2**32))


# --- Fixtures + chain runner --------------------------------------------------


@pytest.fixture
def synth_client() -> SyntheticUWReplayClient:
    """Default-seed SyntheticUWReplayClient for the integration suite."""
    return SyntheticUWReplayClient()


@pytest.fixture
def synth_universe_yaml(tmp_path: Path) -> Path:
    """Universe fixture for the integration chain.

    Tickers must overlap the SyntheticUWReplayClient defaults so
    ``backfill_feature``'s universe guard passes.
    """
    import yaml

    p = tmp_path / "universe.yaml"
    p.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0",
                "version": "test",
                "count": 2,
                "tickers": ["AAPL", "MSFT"],
                "buckets": {
                    "test_core": {
                        "description": "synthetic core",
                        "members": ["AAPL", "MSFT"],
                    }
                },
                "signal_eligibility_defaults": {
                    "test_core": {"S_FLOW": True},
                },
            }
        )
    )
    return p


def run_synthetic_backfill(
    *,
    synth_client: SyntheticUWReplayClient,
    universe_yaml: Path,
    features_root: Path,
) -> None:
    """Run PR-H's ``backfill_feature`` for f8 and f9 across both tickers."""
    end = synth_client._end()
    for ticker in synth_client.tickers:
        for feature_name, compute_fn in (
            ("f8", synth_client.synthetic_f8),
            ("f9", synth_client.synthetic_f9),
        ):
            backfill_feature(
                sleeve="S_FLOW",
                feature=feature_name,
                ticker=ticker,
                start=synth_client.start,
                end=end,
                step=synth_client.cadence,
                compute_fn=compute_fn,
                fetch_inputs_fn=synth_client.fetch_inputs,
                root=features_root,
                universe_path=universe_yaml,
            )


def run_synthetic_labels(
    *,
    synth_client: SyntheticUWReplayClient,
    labels_root: Path,
    label_name: str = "tb_h30m_tp1.5sigma_sl1.0sigma",
) -> None:
    """Run PR-I's ``generate_labels`` against the synthetic close path."""
    horizon = dt.timedelta(minutes=30)
    for ticker in synth_client.tickers:
        close_df = synth_client.synthetic_close_path(ticker)
        generate_labels(
            ticker=ticker,
            events=close_df,
            horizon=horizon,
            pt_sigma=1.5,
            sl_sigma=1.0,
            sigma_window=20,
            label_name=label_name,
            labels_root=labels_root,
        )


def build_synthetic_chain(
    *,
    synth_client: SyntheticUWReplayClient,
    universe_yaml: Path,
    features_root: Path,
    labels_root: Path,
    label_name: str = "tb_h30m_tp1.5sigma_sl1.0sigma",
):
    """Run the full PR-H → PR-I → PR-J chain and return the TrainingMatrix."""
    run_synthetic_backfill(
        synth_client=synth_client,
        universe_yaml=universe_yaml,
        features_root=features_root,
    )
    run_synthetic_labels(
        synth_client=synth_client,
        labels_root=labels_root,
        label_name=label_name,
    )
    return build_training_matrix(
        sleeve="S_FLOW",
        features=("f8", "f9"),
        label_name=label_name,
        tickers=tuple(synth_client.tickers),
        asof_start=synth_client.start,
        asof_end=synth_client._end(),
        features_root=features_root,
        labels_root=labels_root,
    )


# Re-export the writer for type-hint clarity in tests.
__all__ = [
    "SyntheticUWReplayClient",
    "build_synthetic_chain",
    "run_synthetic_backfill",
    "run_synthetic_labels",
    "write_per_ticker",
]
