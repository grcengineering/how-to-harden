#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: amazon-ecr-1.1
#   guide: https://howtoharden.com/guides/amazon-ecr/
#   profile: L1
#   mode: read-only
#   requires: Python 3, Boto3, named AWS profile with ecr:DescribeRepositories
# Source: https://docs.aws.amazon.com/boto3/latest/reference/services/ecr.html
# HTH Guide Excerpt: begin verify
import argparse
import json
import re
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


def main():
    parser = argparse.ArgumentParser(description="Verify strict ECR release tag immutability")
    for name in ("profile", "region", "account", "repository"):
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args()
    if (not re.fullmatch(r"[0-9]{12}", args.account) or
            not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-[1-9][0-9]*", args.region) or
            not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", args.profile) or
            not 2 <= len(args.repository) <= 256 or
            not re.fullmatch(r"[a-z0-9]+(?:(?:\.|_|__|-+|/)[a-z0-9]+)*", args.repository)):
        parser.error("Use an approved account, Region, profile and private repository")
    try:
        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        config = Config(ignore_configured_endpoint_urls=True)
        identity = session.client("sts", config=config).get_caller_identity()
        if identity.get("Account") != args.account or not identity.get("Arn", "").startswith("arn:aws:"):
            raise ValueError
        result = session.client("ecr", config=config).describe_repositories(
            registryId=args.account, repositoryNames=[args.repository]
        )["repositories"]
        if not isinstance(result, list) or len(result) != 1:
            raise ValueError
        repo = result[0]
        mode = repo["imageTagMutability"]
        filters = repo.get("imageTagMutabilityExclusionFilters", [])
        if (repo.get("registryId"), repo.get("repositoryName")) != (args.account, args.repository):
            raise ValueError
        if mode not in {"IMMUTABLE", "MUTABLE", "IMMUTABLE_WITH_EXCLUSION", "MUTABLE_WITH_EXCLUSION"} or not isinstance(filters, list):
            raise ValueError
    except (BotoCoreError, ClientError, KeyError, ValueError, TypeError, AttributeError):
        print("UNKNOWN: Could not verify scoped repository settings", file=sys.stderr)
        return 2
    print(json.dumps({"repositoryName": args.repository, "imageTagMutability": mode,
                      "exclusionCount": len(filters)}))
    return 0 if mode == "IMMUTABLE" and not filters else 1


if __name__ == "__main__":
    sys.exit(main())
# HTH Guide Excerpt: end verify
