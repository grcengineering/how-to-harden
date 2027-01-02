#!/usr/bin/env python3
# hth-covers: packs/aws-iam-credential-broker/cli packs/aws-iam-credential-broker/sdk
"""Exercise scoped AWS IAM Credential Broker packs with offline fixtures."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "packs" / "aws-iam-credential-broker"
ACCOUNT = "123456789012"
REGION = "us-east-1"
POOL_ARN = f"arn:aws:credentialbroker:{REGION}:{ACCOUNT}:credentialproviderpool/poola1"
PROVIDER_ARN = f"{POOL_ARN}/credentialprovider/providerb2"
TRAIL = f"arn:aws:cloudtrail:{REGION}:{ACCOUNT}:trail/qa-audit-trail"
RESOURCE = "AWS::CredentialBroker::CredentialProvider"
IDENTITY = {"Account": ACCOUNT, "Arn": f"arn:aws:iam::{ACCOUNT}:role/audit"}
STUB = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args[:7] != ["--profile", "audit", "--region", "us-east-1", "--no-cli-pager", "--output", "json"]:
    sys.exit(98)
operation = " ".join(args[7:9])
with open(os.environ["TEST_LOG"], "a") as log:
    log.write(operation + "\\n")
fixture = json.loads(os.environ["TEST_FIXTURE"])
if os.environ.get("AWS_IGNORE_CONFIGURED_ENDPOINT_URLS") != "true" or operation not in fixture:
    sys.exit(97)
expected, value = fixture[operation]
if args[9:] != expected:
    sys.exit(96)
print(json.dumps(value))
"""


class BrokerPacks(unittest.TestCase):
    def cli(self, section, fixtures, identity=IDENTITY):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stub, log = root / "aws", root / "calls.jsonl"
            stub.write_text(STUB)
            stub.chmod(0o755)
            env = {
                "PATH": str(root) + os.pathsep + os.environ["PATH"],
                "HTH_AWS_PROFILE": "audit", "HTH_AWS_REGION": REGION,
                "HTH_AWS_ACCOUNT_ID": ACCOUNT, "HTH_BROKER_POOL_ARN": POOL_ARN,
                "HTH_BROKER_TRAIL_NAME": "qa-audit-trail",
                "TEST_LOG": str(log),
                "TEST_FIXTURE": json.dumps({"sts get-caller-identity": [[], identity], **fixtures}),
            }
            file, = (PACKS / "cli").glob(f"*-{section}-*.sh")
            result = subprocess.run(["bash", str(file)], env=env, capture_output=True,
                                    text=True, check=False)
            return result, log.read_text().splitlines() if log.exists() else []

    def test_pool_read_reports_encryption_shape_not_sensitive_fields(self):
        base = {"credentialProviderPoolArn": POOL_ARN, "credentialProviderPoolId": "poola1", "status": "READY"}
        for enc, expected in [(None, []), ({"mappedEncryptionSetting": "fixture-not-for-output"},
                                           ["mappedEncryptionSetting"])]:
            with self.subTest(enc=enc):
                result, calls = self.cli("3.01", {"credentialbroker-control get-credential-provider-pool": [
                    ["--credential-provider-pool-identifier", POOL_ARN],
                    {**base, "encryptionConfiguration": enc}]})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls, ["sts get-caller-identity", "credentialbroker-control get-credential-provider-pool"])
                self.assertEqual(json.loads(result.stdout)["encryptionFields"], expected)
                self.assertNotIn("fixture-not-for-output", result.stdout)

    def test_wrong_account_does_not_contact_broker(self):
        result, calls = self.cli("3.01", {}, {**IDENTITY, "Account": "000000000000"})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(calls, ["sts get-caller-identity"])

    def test_cloudtrail_selectors_distinguish_other_filters_and_delivery(self):
        fields = [{"Field": "eventCategory", "Equals": ["Data"]},
                  {"Field": "resources.type", "Equals": [RESOURCE]}]
        for selector, arn, count, filters, want in [
                (fields, TRAIL, 1, False, 0),
                (fields + [{"Field": "resources.ARN", "Equals": [PROVIDER_ARN]}], TRAIL, 1, True, 0),
                ([{"Field": "eventCategory", "Equals": ["Management"]}], TRAIL, 0, False, 0),
                (fields, TRAIL + "wrong", 0, False, 2)]:
            with self.subTest(selector=selector, arn=arn):
                result, calls = self.cli("3.02", {"cloudtrail get-event-selectors": [
                    ["--trail-name", TRAIL], {"TrailARN": arn,
                    "AdvancedEventSelectors": [{"Name": "private-fixture", "FieldSelectors": selector}]}]})
                self.assertEqual(result.returncode, want, result.stderr)
                self.assertEqual(calls, ["sts get-caller-identity", "cloudtrail get-event-selectors"])
                if want == 0:
                    report = json.loads(result.stdout)
                    self.assertEqual(report["candidateSelectors"], count)
                    self.assertEqual(report["additionalFiltersPresent"], filters)
                    self.assertFalse(report["deliveredEventsVerified"])
                    self.assertNotIn("private-fixture", result.stdout)
                    self.assertNotIn(PROVIDER_ARN, result.stdout)

    def test_provider_sdk_never_fetches_or_prints_credential_material(self):
        file, = (PACKS / "sdk").glob("*.py")
        for status, provider_type, arn, want in [
                ("READY", "OAUTH", PROVIDER_ARN, 0), ("FAILED", "OAUTH", PROVIDER_ARN, 1),
                ("READY", "API_KEY", PROVIDER_ARN, 1), ("UPDATING", "OAUTH", PROVIDER_ARN, 2),
                ("READY", "OAUTH", PROVIDER_ARN + "wrong", 2)]:
            with self.subTest(status=status, provider_type=provider_type, arn=arn):
                actions = []

                def read(**kwargs):
                    actions.append(kwargs)
                    return {"credentialProviderArn": arn, "credentialProviderPoolId": "poola1",
                            "credentialProviderId": "providerb2", "status": status,
                            "providerType": provider_type,
                            "providerConfiguration": {"reference": "private-fixture-value"}}

                def get_client(service, **kwargs):
                    self.assertTrue(kwargs["config"].ignore_configured_endpoint_urls)
                    if service == "sts":
                        return types.SimpleNamespace(get_caller_identity=lambda: IDENTITY)
                    self.assertEqual(service, "credentialbroker-control")
                    return types.SimpleNamespace(get_credential_provider=read)

                boto = types.SimpleNamespace(Session=lambda **kwargs: types.SimpleNamespace(client=get_client))
                cfg = types.SimpleNamespace(Config=lambda **kwargs: types.SimpleNamespace(**kwargs))
                errors = types.SimpleNamespace(BotoCoreError=type("BotoCoreError", (Exception,), {}),
                                               ClientError=type("ClientError", (Exception,), {}))
                argv = [str(file), "--profile", "audit", "--provider-arn", PROVIDER_ARN, "--expected-type", "OAUTH"]
                spec = importlib.util.spec_from_file_location("broker_pack", file)
                mod = importlib.util.module_from_spec(spec)
                out, err = io.StringIO(), io.StringIO()
                with patch.dict("sys.modules", {"boto3": boto, "botocore.config": cfg, "botocore.exceptions": errors}), \
                     patch("sys.argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    spec.loader.exec_module(mod)
                    self.assertEqual(mod.main(), want, err.getvalue())
                self.assertEqual(actions, [{"credentialProviderPoolIdentifier": POOL_ARN,
                                            "credentialProviderIdentifier": PROVIDER_ARN}])
                self.assertNotIn("private-fixture-value", out.getvalue() + err.getvalue())


if __name__ == "__main__":
    unittest.main()
