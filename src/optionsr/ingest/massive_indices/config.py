"""Config loader for the Massive indices lake.

``config/massive_indices_lake.yaml`` is the single source of truth for the
research-lake destination, Path A storage class, Massive flat-file coordinates,
and universe index tiers consumed by the M1.2 sole-writer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from optionsr.ingest.massive_indices.paths import LAKE_FLOOR
from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

# config.py -> massive_indices -> ingest -> optionsr -> src -> <repo root>
_REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG_PATH = _REPO_ROOT / "config" / "massive_indices_lake.yaml"
DEFAULT_UNIVERSE_PATH = _REPO_ROOT / "config" / "universe_v2.yaml"


@dataclass(frozen=True)
class LakeConfig:
    """Resolved configuration for the Massive indices lake."""

    bucket: str
    region: str
    indices_prefix: str
    manifest_key: str
    storage_class: str
    floor_date: date
    source_endpoint: str
    source_bucket: str
    day_aggs_prefix: str
    vendor_namespace: str
    universe_config_path: Path
    universe_blocks: tuple[str, ...]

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


def _resolve_repo_path(value: object, default: Path) -> Path:
    if value is None:
        return default
    path = Path(str(value))
    return path if path.is_absolute() else _REPO_ROOT / path


def load_config(path: Path | str = DEFAULT_CONFIG_PATH) -> LakeConfig:
    """Parse ``massive_indices_lake.yaml`` into a :class:`LakeConfig`."""
    doc = yaml.safe_load(Path(path).read_text()) or {}
    lake = doc.get("lake", {}) or {}
    source = doc.get("source", {}) or {}
    universe = doc.get("universe", {}) or {}
    blocks = tuple(str(b) for b in (universe.get("blocks") or ()))
    if not blocks:
        blocks = ("tier_i1_core_vol", "tier_i2_sector_rates", "tier_i3_specialty")
    return LakeConfig(
        bucket=str(lake.get("bucket", OPTIONSRR_RESEARCH_BUCKET)),
        region=str(lake.get("region", "us-east-1")),
        indices_prefix=str(lake.get("indices_prefix", "massive-indices/by-symbol")),
        manifest_key=str(lake.get("manifest_key", "_manifests/massive-indices.sha256")),
        storage_class=str(lake.get("storage_class", "INTELLIGENT_TIERING")),
        floor_date=_coerce_date(lake.get("floor_date"), LAKE_FLOOR),
        source_endpoint=str(source.get("endpoint", "https://files.massive.com")),
        source_bucket=str(source.get("bucket", "flatfiles")),
        day_aggs_prefix=str(source.get("day_aggs_prefix", "us_indices/day_aggs_v1")),
        vendor_namespace=str(source.get("vendor_namespace", "I:")),
        universe_config_path=_resolve_repo_path(universe.get("config_path"), DEFAULT_UNIVERSE_PATH),
        universe_blocks=blocks,
    )


def load_universe_symbols(cfg: LakeConfig | None = None) -> list[str]:
    """Load configured ``^``-prefixed index symbols from ``config/universe_v2.yaml``.

    Symbols are returned in YAML order with first-seen de-duplication. Only the
    configured index tier blocks are consumed; equity/ETF tiers are ignored.
    """
    cfg = cfg or load_config()
    raw = yaml.safe_load(cfg.universe_config_path.read_text()) or {}
    indices = raw.get("indices", {}) or {}
    if not isinstance(indices, dict):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for block in cfg.universe_blocks:
        tier = indices.get(block, {}) or {}
        if not isinstance(tier, dict):
            continue
        for item in tier.get("tickers", []) or []:
            sym = str(item).strip().upper()
            if not sym or sym in seen:
                continue
            seen.add(sym)
            out.append(sym)
    return out
