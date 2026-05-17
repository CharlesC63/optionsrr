"""S-IV — IV-surface state signal sleeve (Phase 7 PR-A2).

LOCK-007: signal sleeves never trade; never import from strategy sleeves.

Public surface:

    OratsClient           — five-endpoint ORATS Advanced Live Intraday client
    resolve_orats_token   — hybrid AWS SM → env → ~/.optionsrr/.env resolver
    features              — re-export module: 10 f<N>.compute functions

Manual: §2 (S-IV row), §12, §13, §15, Appendix E.
"""

from __future__ import annotations

from optionsr.signals.S_IV import features
from optionsr.signals.S_IV.client import (
    InMemoryCache,
    NullSnapshotter,
    OratsAuthError,
    OratsClient,
    OratsClientError,
    OratsEndpointError,
    OratsHTTPError,
    S3Snapshotter,
    resolve_orats_token,
)

__all__ = [
    "InMemoryCache",
    "NullSnapshotter",
    "OratsAuthError",
    "OratsClient",
    "OratsClientError",
    "OratsEndpointError",
    "OratsHTTPError",
    "S3Snapshotter",
    "features",
    "resolve_orats_token",
]
