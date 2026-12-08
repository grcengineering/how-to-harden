#!/usr/bin/env python3
"""Inventory the pinned, local Prowler source tree without importing or running it."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

RELEASE = "5.53.0"
REVISION = "4e3e5b3ae31df7f6cd6d7e0c7eba0ae09c1d0b21"
ECR = {
    "ecr_repositories_tag_immutability": "1.1",
    "ecr_repositories_not_publicly_accessible": "1.2",
    "ecr_registry_enhanced_scanning_enabled": "2.1",
    "ecr_registry_scan_images_on_push_enabled": "2.1",
    "ecr_repositories_scan_images_on_push_enabled": "2.1",
    "ecr_repositories_scan_vulnerabilities_in_latest_image": "2.2",
    "ecr_repository_image_no_secrets": "2.3",
    "ecr_repositories_lifecycle_policy_enabled": "3.1",
}
COLUMNS = ("provider", "service", "check_id", "source", "hth_guide", "control", "disposition")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True)


def inventory(root):
    paths = git(root, "ls-tree", "-r", "--name-only", REVISION, "--", "prowler/providers").splitlines()
    providers = {p.split("/")[2] for p in paths if len(p.split("/")) == 4
                 and p.endswith("_provider.py") and not p.startswith("prowler/providers/common/")}
    checks = {}
    for path in paths:
        if not path.endswith(".metadata.json"):
            continue
        provider = path.split("/")[2]
        raw = json.loads(git(root, "show", f"{REVISION}:{path}"))
        check = raw["CheckID"]
        if provider not in providers or provider != raw["Provider"] or (provider, check) in checks:
            raise ValueError(f"Invalid provider or repeated check: {path}")
        control = ECR.get(check, "") if provider == "aws" else ""
        disposition = "documented-manual" if control == "2.3" else "documented-offline" if control else "unreviewed"
        checks[provider, check] = (provider, raw["ServiceName"], check, path,
                                   "amazon-ecr" if control else "", control, disposition)
    if not set(ECR) <= {check for provider, check in checks if provider == "aws"}:
        raise ValueError("The ECR mapping references a missing check")
    return providers, sorted(checks.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help=f"local Prowler Git repository containing release {RELEASE}")
    args = parser.parse_args()
    providers, rows = inventory(args.source)
    if len(providers) != 23 or len(rows) != 1684:
        raise ValueError("Unexpected pinned corpus counts")
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)


if __name__ == "__main__":
    main()
