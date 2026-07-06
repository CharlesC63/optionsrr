"""Canonical S3 substrate names. Single source of truth (LOCK-045 am-003)."""

from __future__ import annotations

import os

# Successor to optionsrr-research-lake (deleted 2026-07-04 00:47:52 EDT).
# Ratified by LOCK-045 am-003 on 2026-07-05. This module is the ONLY place
# in src/** or scripts/** where the literal bucket name may appear; all
# other code imports OPTIONSRR_RESEARCH_BUCKET from here.
OPTIONSRR_RESEARCH_BUCKET: str = os.environ.get(
    "OPTIONSRR_RESEARCH_BUCKET",
    "optionsrr-703-research-569016464204",
)
