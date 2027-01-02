#!/usr/bin/env python3
# hth-covers: packs/amazon-ecr/cli packs/amazon-ecr/monitoring
"""Offline ECR CLI contract checks with an exact allowlisted AWS stub."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACK_DIR = Path(__file__).resolve().parents[1] / "packs" / "amazon-ecr" / "cli"
ACCOUNT = "123456789012"
REGION = "us-east-1"
REPO = "release/api"
DIGEST = "sha256:" + "1" * 64
IDENTITY = {"Account": ACCOUNT, "Arn": f"arn:aws:iam::{ACCOUNT}:role/audit"}
TARGET = {"registryId": ACCOUNT, "repositoryName": REPO}
STUB = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args[:7] != ["--profile", "audit", "--region", "us-east-1", "--no-cli-pager", "--output", "json"]:
    sys.exit(98)
key = " ".join(args[7:9])
with open(os.environ["HTH_TEST_CALLS"], "a") as log:
    log.write(key + "\\n")
if os.environ.get("AWS_IGNORE_CONFIGURED_ENDPOINT_URLS") != "true":
    sys.exit(97)
fixture = json.loads(os.environ["HTH_TEST_FIXTURE"])
if key not in fixture or args[9:] != fixture[key][0]:
    sys.exit(96)
print(json.dumps(fixture[key][1]))
"""
REPO_ARGS = ["--registry-id", ACCOUNT, "--repository-name", REPO]


class EcrPacks(unittest.TestCase):
    def run_pack(self, prefix, fixture, *, identity=IDENTITY, overrides=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stub = root / "aws"
            stub.write_text(STUB)
            stub.chmod(0o755)
            calls = root / "calls"
            env = {"PATH": str(root) + os.pathsep + os.environ["PATH"],
                   "HTH_AWS_PROFILE": "audit", "HTH_AWS_REGION": REGION,
                   "HTH_AWS_ACCOUNT_ID": ACCOUNT, "HTH_ECR_REPOSITORY": REPO,
                   "HTH_ECR_DIGEST": DIGEST, "HTH_TEST_CALLS": str(calls),
                   "HTH_TEST_FIXTURE": json.dumps({"sts get-caller-identity": [[], identity], **fixture})}
            env.update(overrides or {})
            script, = PACK_DIR.glob(f"*-{prefix}-*.sh")
            result = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, check=False)
            orders = calls.read_text().splitlines() if calls.exists() else []
            return result, orders

    def test_immutable_modes_and_exclusions(self):
        for mode, exclusions, want in [
                ("IMMUTABLE", [], 0), ("MUTABLE", [], 1),
                ("IMMUTABLE_WITH_EXCLUSION", [{"filter": "edge"}], 1),
                ("IMMUTABLE", [{"filter": "edge"}], 1), ("unknown", [], 2)]:
            with self.subTest(mode=mode, exclusions=exclusions):
                fixture = {"ecr describe-repositories": [
                    ["--registry-id", ACCOUNT, "--repository-names", REPO],
                    {"repositories": [{**TARGET, "imageTagMutability": mode,
                                       "imageTagMutabilityExclusionFilters": exclusions}]}]}
                result, calls = self.run_pack("1.01", fixture)
                self.assertEqual(result.returncode, want, result.stderr)
                self.assertEqual(calls, ["sts get-caller-identity", "ecr describe-repositories"])

    def test_scope_mismatch_and_bad_input_fail_before_ecr(self):
        result, calls = self.run_pack("1.01", {}, identity={**IDENTITY, "Account": "000000000000"})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(calls, ["sts get-caller-identity"])
        result, calls = self.run_pack("1.01", {}, overrides={"HTH_ECR_REPOSITORY": "--example"})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(calls, [])

    def test_policy_shape_does_not_assert_effective_permissions(self):
        fixture = {"ecr get-repository-policy": [REPO_ARGS, {**TARGET, "policyText": '{"Statement":[{}]}'}]}
        result, _ = self.run_pack("1.02", fixture)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"statementCount": 1, "policyPresent": True,
                                                     "effectiveAuthorizationEvaluated": False})
        result, _ = self.run_pack("1.02", {})
        self.assertEqual(result.returncode, 2)

    def test_scanning_mode_frequency_and_arn(self):
        for mode, frequency, on_push, region, want in [
                ("ENHANCED", "CONTINUOUS_SCAN", False, REGION, 0),
                ("BASIC", "SCAN_ON_PUSH", True, REGION, 0),
                ("BASIC", "MANUAL", False, REGION, 1),
                ("ENHANCED", "CONTINUOUS_SCAN", False, "us-east-2", 2)]:
            with self.subTest(mode=mode, frequency=frequency, region=region):
                fixture = {
                    "ecr get-registry-scanning-configuration": [
                        [], {"registryId": ACCOUNT, "scanningConfiguration": {"scanType": mode}}],
                    "ecr batch-get-repository-scanning-configuration": [
                        ["--repository-names", REPO], {"failures": [], "scanningConfigurations": [
                            {"repositoryName": REPO, "repositoryArn": f"arn:aws:ecr:{region}:{ACCOUNT}:repository/{REPO}",
                             "scanOnPush": on_push, "scanFrequency": frequency}]}]}
                result, _ = self.run_pack("2.01", fixture)
                self.assertEqual(result.returncode, want, result.stderr)

    def test_scan_digest_status_and_severity(self):
        for status, digest, counts, want in [
                ("COMPLETE", DIGEST, {"HIGH": 2}, 0), ("ACTIVE", DIGEST, {}, 0),
                ("FAILED", DIGEST, {}, 2), ("COMPLETE", "wrong", {}, 2),
                ("ACTIVE", DIGEST, {"HIGH": -1}, 2)]:
            with self.subTest(status=status, digest=digest, counts=counts):
                fixture = {"ecr describe-image-scan-findings": [
                    REPO_ARGS + ["--image-id", f"imageDigest={DIGEST}", "--no-paginate"],
                    {**TARGET, "imageId": {"imageDigest": digest}, "imageScanStatus": {"status": status},
                     "imageScanFindings": {"findingSeverityCounts": counts}}]}
                result, _ = self.run_pack("2.02", fixture)
                self.assertEqual(result.returncode, want, result.stderr)
                if want == 0:
                    self.assertEqual(json.loads(result.stdout)["counts"], counts)
                    self.assertFalse(json.loads(result.stdout)["releasePolicyEvaluated"])

    def test_lifecycle_presence_is_not_preview(self):
        fixture = {"ecr get-lifecycle-policy": [REPO_ARGS, {**TARGET, "lifecyclePolicyText": '{"rules":[{}]}'}]}
        result, _ = self.run_pack("3.01", fixture)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["impactPreviewEvaluated"])
        result, _ = self.run_pack("3.01", {"ecr get-lifecycle-policy": [
            REPO_ARGS, {**TARGET, "lifecyclePolicyText": '{"rules":[]}'}]})
        self.assertEqual(result.returncode, 2)



class EcrMonitoringEvidenceTests(unittest.TestCase):
    def check(self, file, source, expected, observed, result, **capture_overrides):
        scope = dict(tenant="fixture-account", parent="fixture-region", subject="fixture-repo",
                     case="review-case", custodian="fixture-reviewer", source=source)
        approval = dict(scope, review_at="2026-12-07T13:00:00Z", max_age_seconds=7200, expected=expected)
        capture = dict(scope, captured_at="2026-12-07T12:00:00Z", complete=True, observed=observed,
                       http_status=200)
        capture.update(capture_overrides)
        with tempfile.TemporaryDirectory() as isolated:
            baseline = Path(isolated) / "baseline.json"
            baseline.write_text(json.dumps(approval), encoding="utf-8")
            script = PACK_DIR.parent / "monitoring" / ("hth-amazon-ecr-" + file + ".py")
            run = subprocess.run([sys.executable, str(script), str(baseline)],
                                 input=json.dumps(capture), text=True, capture_output=True, check=False)
        self.assertEqual((run.returncode, run.stdout, run.stderr),
                         (result, ["PASS", "FAIL", "UNKNOWN"][result] + "\n", ""))

    def test_tag_mutability_monitor(self):
        src = "ECR DescribeRepositories scoped imageTagMutability and exclusion count"
        exact = dict(mode="IMMUTABLE", exclusions=0)
        for found, result, extra in [
            (exact, 0, {}),
            (dict(mode="IMMUTABLE_WITH_EXCLUSION", exclusions=1), 1, {}),
            (dict(mode="MUTABLE", exclusions=0), 1, {}),
            (dict(mode="IMMUTABLE", exclusions=True), 2, {}),
            (exact, 2, dict(subject="another-repo")),
            (exact, 2, dict(captured_at="2026-12-05T12:00:00Z")),
        ]:
            with self.subTest(found=found, extra=extra):
                self.check("1.01-tag-mutability", src, exact, found, result, **extra)

    def test_scan_mode_monitor(self):
        src = ("ECR GetRegistryScanningConfiguration plus BatchGetRepositoryScanningConfiguration "
               "scoped scan mode and frequency")
        for minimum, mode, freq, push, result, extra in [
            ("CONTINUOUS_SCAN", "ENHANCED", "CONTINUOUS_SCAN", False, 0, {}),
            ("SCAN_ON_PUSH", "ENHANCED", "CONTINUOUS_SCAN", False, 0, {}),
            ("SCAN_ON_PUSH", "BASIC", "SCAN_ON_PUSH", True, 0, {}),
            ("CONTINUOUS_SCAN", "BASIC", "SCAN_ON_PUSH", True, 1, {}),
            ("SCAN_ON_PUSH", "BASIC", "MANUAL", False, 1, {}),
            ("SCAN_ON_PUSH", "BASIC", "CONTINUOUS_SCAN", True, 2, {}),
            ("SCAN_ON_PUSH", "ENHANCED", "SCAN_ON_PUSH", False, 2, {}),
            ("SCAN_ON_PUSH", "BASIC", "SCAN_ON_PUSH", True, 2, dict(complete=False)),
        ]:
            with self.subTest(minimum=minimum, mode=mode, freq=freq, extra=extra):
                self.check("2.01-effective-scan-mode", src, dict(minimum=minimum),
                           dict(mode=mode, frequency=freq, scan_on_push=push), result, **extra)


if __name__ == "__main__":
    unittest.main()
