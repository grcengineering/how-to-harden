# hth-covers: packs/cloudflare/monitoring packs/couchbase-capella/monitoring packs/fastly/monitoring packs/grafana-cloud/monitoring
"""Offline vendor-shaped captures. No credentials or network access."""
import json
import subprocess
import sys
import unittest
from pathlib import Path


class CloudCaptureTests(unittest.TestCase):
    def verdict(self, slug, args, capture, expected):
        folder = Path(__file__).resolve().parents[1] / "packs" / slug / "monitoring"
        script, = folder.glob("*.py")
        data = capture if isinstance(capture, str) else json.dumps(capture)
        run = subprocess.run([sys.executable, script, *args], input=data, text=True,
                             capture_output=True, check=False)
        self.assertEqual((run.returncode, run.stdout, run.stderr),
                         ({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[expected], expected + "\n", ""))

    def check_records(self, slug, args, url, cases):
        for response, expected in cases:
            with self.subTest(slug=slug, response=response):
                capture = {"source_url": url, "current_for_review": True, "response": response}
                self.verdict(slug, args, capture, expected)
        good = {"source_url": url, "current_for_review": True, "response": cases[0][0]}
        self.verdict(slug, args, {**good, "current_for_review": False}, "UNKNOWN")
        self.verdict(slug, args, {**good, "source_url": url + "?wrong-scope"}, "UNKNOWN")
        self.verdict(slug, args, {**good, "response": {}}, "UNKNOWN")
        duplicate = json.dumps(good).replace('"current_for_review": true',
                                             '"current_for_review": false, "current_for_review": true')
        self.verdict(slug, args, duplicate, "UNKNOWN")
        self.verdict(slug, args, "private-value-canary", "UNKNOWN")

    def test_cloudflare_member_requirement(self):
        account = "a" * 32
        def record(value, *, target=account, success=True):
            return {"success": success, "result": {"id": target, "settings": {"enforce_twofactor": value}}}
        self.check_records("cloudflare", [account], f"https://api.cloudflare.com/client/v4/accounts/{account}", [
            (record(True), "PASS"), (record(False), "FAIL"), (record(1), "UNKNOWN"),
            (record(True, target="b" * 32), "UNKNOWN"), (record(True, success=False), "UNKNOWN"),
        ])

    def test_fastly_customer_requirement(self):
        customer = "ExampleCustomer"
        self.check_records("fastly", [customer], f"https://api.fastly.com/customer/{customer}", [
            ({"id": customer, "force_2fa": True}, "PASS"), ({"id": customer, "force_2fa": False}, "FAIL"),
            ({"id": customer, "force_2fa": "true"}, "UNKNOWN"), ({"id": "other", "force_2fa": True}, "UNKNOWN"),
            ({"id": customer, "force_sso": True}, "UNKNOWN"),
        ])

    def test_grafana_basic_viewer(self):
        account = {"id": 12, "orgId": 4, "role": "Viewer", "isDisabled": False}
        self.check_records("grafana-cloud", ["demo", "4", "12"], "https://demo.grafana.net/api/serviceaccounts/12", [
            (account, "PASS"), ({**account, "role": "Admin"}, "FAIL"), ({**account, "isDisabled": True}, "FAIL"),
            ({**account, "role": "unrecognized"}, "UNKNOWN"), ({**account, "id": 15}, "UNKNOWN"),
            ({**account, "orgId": 3}, "UNKNOWN"), ({**account, "isDisabled": 0}, "UNKNOWN"),
        ])

    def test_capella_cluster_audit_switch(self):
        args = [f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 4)]
        url = ("https://cloudapi.cloud.couchbase.com/v4/organizations/" + args[0]
               + "/projects/" + args[1] + "/clusters/" + args[2] + "/auditLog")
        self.check_records("couchbase-capella", args, url, [
            ({"auditEnabled": True}, "PASS"), ({"auditEnabled": False, "enabledEventIDs": [8243]}, "FAIL"),
            ({"auditEnabled": 1}, "UNKNOWN"), ({"enabledEventIDs": [8243]}, "UNKNOWN"),
        ])
        self.verdict("couchbase-capella", list(reversed(args)),
                     {"source_url": url, "current_for_review": True, "response": {"auditEnabled": True}}, "UNKNOWN")
