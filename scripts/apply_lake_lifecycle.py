"""Apply the LOCK-045 lifecycle policy for the OptionsRR research lake.

Path A is intentionally enforced: writers put raw lake objects directly with
StorageClass='INTELLIGENT_TIERING'.  This lifecycle policy therefore contains
only the cold-archive transition for ORATS raw zips and manifest version cleanup.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

DEFAULT_BUCKET = OPTIONSRR_RESEARCH_BUCKET
DEFAULT_REGION = "us-east-1"
DEFAULT_POLICY_PATH = Path("infra/lifecycle/optionsrr_lake_lifecycle.json")
LOG = logging.getLogger("apply_lake_lifecycle")


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )


def build_lifecycle_policy() -> dict:
    return {
        "Rules": [
            {
                "ID": "orats-raw-to-glacier-ir",
                "Status": "Enabled",
                "Filter": {"Prefix": "orats-strikes/raw/"},
                "Transitions": [{"Days": 180, "StorageClass": "GLACIER_IR"}],
                "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
            },
            {
                "ID": "manifest-versioning-cleanup",
                "Status": "Enabled",
                "Filter": {"Prefix": "_manifests/"},
                "NoncurrentVersionExpiration": {"NoncurrentDays": 90},
            },
        ]
    }


def write_policy_snapshot(policy: dict, path: Path = DEFAULT_POLICY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(policy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    LOG.info("policy_snapshot_written path=%s rules=%s", path, len(policy["Rules"]))


def apply_lifecycle_policy(s3, bucket: str, policy: dict) -> None:
    if len(policy.get("Rules", [])) != 2:
        raise ValueError("LOCK-045 lifecycle policy must contain exactly two rules")
    ids = {rule.get("ID") for rule in policy["Rules"]}
    expected = {"orats-raw-to-glacier-ir", "manifest-versioning-cleanup"}
    if ids != expected:
        raise ValueError(f"unexpected lifecycle rule IDs: {sorted(ids)}")
    s3.put_bucket_lifecycle_configuration(Bucket=bucket, LifecycleConfiguration=policy)
    LOG.info("lifecycle_applied bucket=%s rules=%s", bucket, sorted(ids))


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", default=DEFAULT_BUCKET)
    parser.add_argument("--region", default=DEFAULT_REGION)
    parser.add_argument("--policy-path", type=Path, default=DEFAULT_POLICY_PATH)
    parser.add_argument(
        "--write-only", action="store_true", help="Write JSON snapshot but do not call AWS"
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    configure_logging()
    policy = build_lifecycle_policy()
    write_policy_snapshot(policy, args.policy_path)
    if args.write_only:
        LOG.info("write_only_complete")
        return 0
    try:
        session = boto3.Session(region_name=args.region)
        s3 = session.client(
            "s3",
            config=Config(retries={"max_attempts": 5, "mode": "standard"}),
        )
        apply_lifecycle_policy(s3, args.bucket, policy)
    except (ClientError, ValueError) as exc:
        LOG.error("lifecycle_apply_failed error=%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
