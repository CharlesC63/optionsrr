"""Bootstrap IAM roles for OptionsRR research-lake access.

Creates the two LOCK-045 roles used by the developer MacBook write surface and
execution-host Mac mini read-only surface.  The script is idempotent: existing
roles are reused, inline policies are overwritten with the canonical policy, and
a JSON state snapshot is written for review/audit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

DEFAULT_BUCKET = OPTIONSRR_RESEARCH_BUCKET
DEFAULT_REGION = "us-east-1"
DEFAULT_STATE_PATH = Path("infra/iam/optionsrr_lake_iam_state.json")
DEV_ROLE = "OptionsRR-DevSurface-MacBook"
EXEC_ROLE = "OptionsRR-ExecutionHost-MacMini"
DEV_POLICY = "OptionsRR-LakeRW"
EXEC_POLICY = "OptionsRR-LakeRO"
LOG = logging.getLogger("bootstrap_lake_iam")


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha256_policy(policy: dict) -> str:
    return hashlib.sha256(canonical_json(policy).encode("utf-8")).hexdigest()


def trust_policy(account_id: str) -> dict:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"AWS": f"arn:aws:iam::{account_id}:root"},
                "Action": "sts:AssumeRole",
            }
        ],
    }


def lake_rw_policy(bucket: str) -> dict:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "LakeObjectRW",
                "Effect": "Allow",
                "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
                "Resource": f"arn:aws:s3:::{bucket}/*",
            },
            {
                "Sid": "LakeBucketRead",
                "Effect": "Allow",
                "Action": ["s3:ListBucket", "s3:GetBucketLocation", "s3:GetBucketVersioning"],
                "Resource": f"arn:aws:s3:::{bucket}",
            },
        ],
    }


def lake_ro_policy(bucket: str) -> dict:
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "LakeObjectRead",
                "Effect": "Allow",
                "Action": ["s3:GetObject"],
                "Resource": f"arn:aws:s3:::{bucket}/*",
            },
            {
                "Sid": "LakeBucketRead",
                "Effect": "Allow",
                "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
                "Resource": f"arn:aws:s3:::{bucket}",
            },
            {
                "Sid": "LakeMutationDeny",
                "Effect": "Deny",
                "Action": ["s3:Put*", "s3:Delete*", "s3:CreateBucket*", "s3:PutBucketPolicy"],
                "Resource": [f"arn:aws:s3:::{bucket}", f"arn:aws:s3:::{bucket}/*"],
            },
        ],
    }


def ensure_role(iam, name: str, account_id: str, tag_value: str) -> dict:
    assume = canonical_json(trust_policy(account_id))
    try:
        resp = iam.create_role(
            RoleName=name,
            AssumeRolePolicyDocument=assume,
            Tags=[{"Key": "OptionsRR", "Value": tag_value}],
            Description="OptionsRR research lake role managed by scripts/bootstrap_lake_iam.py",
        )
        LOG.info("role_created role=%s arn=%s", name, resp["Role"]["Arn"])
        return resp["Role"]
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "EntityAlreadyExists":
            raise
        role = iam.get_role(RoleName=name)["Role"]
        iam.tag_role(RoleName=name, Tags=[{"Key": "OptionsRR", "Value": tag_value}])
        LOG.info("role_exists role=%s arn=%s", name, role["Arn"])
        return role


def put_policy(iam, role_name: str, policy_name: str, policy: dict) -> None:
    iam.put_role_policy(
        RoleName=role_name, PolicyName=policy_name, PolicyDocument=canonical_json(policy)
    )
    LOG.info(
        "inline_policy_put role=%s policy=%s sha256=%s",
        role_name,
        policy_name,
        sha256_policy(policy),
    )


def isoformat(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    return None


def write_state(path: Path, account_id: str, dev_role: dict, exec_role: dict, bucket: str) -> None:
    dev = lake_rw_policy(bucket)
    exe = lake_ro_policy(bucket)
    state = {
        "generated_at": datetime.now(UTC).isoformat(),
        "status": "bootstrapped",
        "account_id": account_id,
        "bucket": bucket,
        "roles": {
            DEV_ROLE: {
                "arn": dev_role["Arn"],
                "inline_policy": DEV_POLICY,
                "policy_sha256": sha256_policy(dev),
                "created_at": isoformat(dev_role.get("CreateDate")),
                "tag": {"OptionsRR": "DevSurface"},
            },
            EXEC_ROLE: {
                "arn": exec_role["Arn"],
                "inline_policy": EXEC_POLICY,
                "policy_sha256": sha256_policy(exe),
                "created_at": isoformat(exec_role.get("CreateDate")),
                "tag": {"OptionsRR": "ExecutionHost"},
            },
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    LOG.info("state_written path=%s", path)


def print_assume_role_samples(account_id: str) -> None:
    print("\n# STS AssumeRole samples")
    print(
        "aws sts assume-role "
        f"--role-arn arn:aws:iam::{account_id}:role/{DEV_ROLE} "
        "--role-session-name optionsrr-devsurface"
    )
    print(
        "aws sts assume-role "
        f"--role-arn arn:aws:iam::{account_id}:role/{EXEC_ROLE} "
        "--role-session-name optionsrr-executionhost"
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", default=DEFAULT_BUCKET)
    parser.add_argument("--region", default=DEFAULT_REGION)
    parser.add_argument("--state-path", type=Path, default=DEFAULT_STATE_PATH)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    configure_logging()
    try:
        session = boto3.Session(region_name=args.region)
        config = Config(retries={"max_attempts": 5, "mode": "standard"})
        sts = session.client("sts", config=config)
        iam = session.client("iam", config=config)
        ident = sts.get_caller_identity()
        account_id = ident["Account"]
        LOG.info("sts_identity account=%s arn=%s", account_id, ident.get("Arn"))

        dev = ensure_role(iam, DEV_ROLE, account_id, "DevSurface")
        exe = ensure_role(iam, EXEC_ROLE, account_id, "ExecutionHost")
        put_policy(iam, DEV_ROLE, DEV_POLICY, lake_rw_policy(args.bucket))
        put_policy(iam, EXEC_ROLE, EXEC_POLICY, lake_ro_policy(args.bucket))
        write_state(args.state_path, account_id, dev, exe, args.bucket)
        print_assume_role_samples(account_id)
    except ClientError as exc:
        LOG.error("iam_bootstrap_failed error=%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
