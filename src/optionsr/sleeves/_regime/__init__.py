"""Regime Agent model (Phase 8 Step 8.1, LOCK-006).

A 4-state Gaussian HMM (hmmlearn) + LightGBM twin classifier on the LOCK-006
5-vector regime input (or 7-vector when the GEX coverage flag x6 and the IV
coverage flag x7 are enabled per strategy (b), PR-P.1). Trained on
2010-01-01 -> 2026-05-01 SPY + VIX historical parquets backfilled in
PR-P.0.5 / PR-P.0.6 / PR-P.0.7 / PR-P.0.7.1 / PR-P.0.8 (close column).

LOCK-006 gates (verbatim — NOT the four-metric ship rule):
1. HMM out-of-fold log-likelihood improvement >= 0.10 nats/bar vs
   single-state Gaussian baseline, walk-forward CPCV.
2. LightGBM out-of-fold AUC >= 0.60 on binary "regime change in next K=5
   bars".
3. HMM-most-likely-state vs LightGBM-argmax agreement >= 70% on held-out
   fold.

Public surface kept minimal because the runtime consumer (Lead-Runtime,
Stage 2 / Step 8.4) loads artifacts from S3 via the registry; this module
is responsible for training and artifact emission only.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.1.0"
