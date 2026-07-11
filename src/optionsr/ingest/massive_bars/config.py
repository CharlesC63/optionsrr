"""Config loader for the Massive bars-only lake (``config/massive_bars_lake.yaml``).

Single source of truth for the destination bucket/region, the lake prefixes, the
GET-entitlement floor, and the Massive source (flat-file + REST) coordinates.
The reader and the ingest job both read this so the bucket name lives in exactly
one place — the operator confirms it there before the first real write.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from optionsr.ingest.massive_bars.paths import LAKE_FLOOR
from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

# config.py -> massive_bars -> ingest -> optionsr -> src -> <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG_PATH = _REPO_ROOT / "config" / "massive_bars_lake.yaml"


@dataclass(frozen=True)
class LakeConfig:
    """Resolved configuration for the bars lake."""

    bucket: str
    region: str
    bars_prefix: str
    corpactions_prefix: str
    floor_date: date
    source_endpoint: str
    source_bucket: str
    day_aggs_prefix: str
    rest_base: str
    # M1.1 / LOCK-045 additions (defaulted so older YAML stays loadable):
    storage_class: str = "INTELLIGENT_TIERING"  # Path A / K42 — set at PutObject time
    manifest_key: str = "_manifests/massive-stocks.sha256"  # lake-relative manifest key

    @property
    def lake_uri(self) -> str:
        """Canonical destination lake root (``s3://<bucket>``)."""
        return f"s3://{self.bucket}"


def _coerce_date(value: object, default: date) -> date:
    if value is None:
        return default
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def load_config(path: Path | str = DEFAULT_CONFIG_PATH) -> LakeConfig:
    """Parse ``massive_bars_lake.yaml`` into a :class:`LakeConfig`.

    Missing optional keys fall back to the documented defaults; the
    ``floor_date`` defaults to the recon-confirmed :data:`LAKE_FLOOR`.
    """
    doc = yaml.safe_load(Path(path).read_text()) or {}
    lake = doc.get("lake", {}) or {}
    source = doc.get("source", {}) or {}
    return LakeConfig(
        bucket=str(lake.get("bucket", OPTIONSRR_RESEARCH_BUCKET)),
        region=str(lake.get("region", "us-east-1")),
        bars_prefix=str(lake.get("bars_prefix", "massive-stocks/by-ticker")),
        corpactions_prefix=str(lake.get("corpactions_prefix", "massive-stocks/corpactions")),
        floor_date=_coerce_date(lake.get("floor_date"), LAKE_FLOOR),
        # P1.1 / R8: the research-phase defaults point at the OWN-BUCKET raw
        # mirror (empty endpoint = standard AWS credential chain). Vendor
        # coordinates are never a default; the future paper/live phase must
        # configure them explicitly in the YAML.
        source_endpoint=str(source.get("endpoint", "") or ""),
        source_bucket=str(source.get("bucket", OPTIONSRR_RESEARCH_BUCKET)),
        day_aggs_prefix=str(source.get("day_aggs_prefix", "massive/us_stocks_sip/day_aggs_v1")),
        rest_base=str(source.get("rest_base", "") or ""),
        storage_class=str(lake.get("storage_class", "INTELLIGENT_TIERING")),
        manifest_key=str(lake.get("manifest_key", "_manifests/massive-stocks.sha256")),
    )
