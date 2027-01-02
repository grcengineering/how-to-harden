# hth-covers: packs/akamai-control-center/monitoring packs/aptible/monitoring packs/google-cloud/monitoring packs/hashicorp-cloud-platform/monitoring
# hth-covers: packs/hashicorp-vault/monitoring packs/mongodb-atlas/monitoring packs/redis-cloud/monitoring packs/terraform-cloud/monitoring
"""Exercise the eight cloud infrastructure guides against synthetic local evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SLUGS = (
    "akamai-control-center", "aptible", "google-cloud", "hashicorp-cloud-platform",
    "hashicorp-vault", "mongodb-atlas", "redis-cloud", "terraform-cloud",
)
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class CloudInfrastructureEvidenceTests(unittest.TestCase):
    def test_each_linked_capture(self):
        for slug in SLUGS:
            model = yaml.safe_load((ROOT / "docs/_data/threat_control_models" / f"{slug}.yml").read_text())
            generated = yaml.safe_load((ROOT / "docs/_data/packs" / f"{slug}.yml").read_text())
            fixtures = json.loads((ROOT / "tests/fixtures" / f"threat-control-{slug}.json").read_text())
            links = {num: c["monitoring"]["technique"] for num, c in model["controls"].items()
                     if c["monitoring"]["status"] == "pack"}
            self.assertEqual(set(links.values()), set(fixtures))
            for num, technique in links.items():
                with self.subTest(technique=technique), tempfile.TemporaryDirectory() as temp:
                    entry = generated[num]["monitoring"]
                    self.assertEqual(set(entry["excerpts"]), {technique})
                    pack = ROOT / "packs" / slug / "monitoring" / entry["filename"]
                    fixture = fixtures[technique]
                    self.exercise(pack, fixture, Path(temp) / "approval.json")

    def exercise(self, pack, fixture, approval_path):
        capture, approval = fixture["capture"], fixture["approval"]

        def expect(record, verdict, baseline=approval):
            approval_path.write_text(json.dumps(baseline))
            result = subprocess.run(
                [sys.executable, str(pack), str(approval_path)], input=json.dumps(record),
                capture_output=True, text=True, timeout=5,
            )
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (EXIT[verdict], verdict + "\n", ""))

        expect(capture, "PASS")
        observed = capture["observed"]
        self.assertEqual(set(observed), set(fixture["mismatches"]))
        for key, different in fixture["mismatches"].items():
            expect({**capture, "observed": {**observed, key: different}}, "FAIL")
            if key != "expired-at":
                expect({**capture, "observed": {**observed, key: None}}, "UNKNOWN")
            expect({**capture, "observed": {k: v for k, v in observed.items() if k != key}}, "UNKNOWN")
            if isinstance(observed[key], list):
                expect({**capture, "observed": {**observed, key: different * 2}}, "UNKNOWN")
            if type(observed[key]) is int:
                expect({**capture, "observed": {**observed, key: True}}, "UNKNOWN")
        for key in ("case", "tenant", "parent", "subject", "custodian", "source"):
            expect({**capture, key: "different-scope"}, "UNKNOWN")
        for stamp in ("2000-01-01T00:00:00Z", "2099-01-01T00:00:00Z", "2026-12-05"):
            expect({**capture, "captured_at": stamp}, "UNKNOWN")
        expect({**capture, "complete": False}, "UNKNOWN")
        expect({**capture, "unexpected": "redacted"}, "UNKNOWN")
        expect({**capture, "observed": {**observed, "unexpected": "redacted"}}, "UNKNOWN")
        expect(capture, "UNKNOWN", {**approval, "max_age_seconds": True})
        if "http_status" in capture:
            expect({**capture, "http_status": 403}, "UNKNOWN")

        if "release_family" in capture:
            expect({**capture, "release_family": "Vault 1.x"}, "UNKNOWN")
            expect({**capture, "observed": {"enable_unauthenticated_access": ["unrecognized"]}}, "UNKNOWN")
        if "default_ttl" in observed:
            expect({**capture, "observed": {**observed, "default_ttl": observed["max_ttl"] + 1}}, "UNKNOWN")
        if "release" in observed:
            for release in ("1.1.0-rc1", "unknown", "01.1.0"):
                expect({**capture, "observed": {"release": release}}, "UNKNOWN")
            expect(capture, "UNKNOWN", {**approval, "expected": {"release": "1.0.0"}})
        if "expired-at" in observed:
            expect({**capture, "observed": {"expired-at": "2026-12-31T19:00:00-05:00"}}, "PASS")
            expect({**capture, "observed": {"expired-at": "not-a-date"}}, "UNKNOWN")
            expect(capture, "UNKNOWN", {**approval, "expected": {"expired-at": None}})
            expect(capture, "UNKNOWN", {**approval, "expected": {"expired-at": capture["captured_at"]}})
        if "networks" in observed:
            for networks in ([], ["192.0.2.1/24"], ["unverified"], ["2001:db8::/32"]):
                expect({**capture, "observed": {**observed, "networks": networks}}, "UNKNOWN")
        if "entry_limit" in capture:
            subnet_list = [f"192.0.2.{i}/32" for i in range(5)]
            essentials = {**approval, "plan": "Essentials", "entry_limit": 4}
            sample = {**capture, "plan": "Essentials", "entry_limit": 4}
            expect(sample, "PASS", essentials)
            expect({**sample, "observed": {"networks": subnet_list}}, "UNKNOWN", essentials)
            expect({**capture, "plan": "unrecognized"}, "UNKNOWN")
        if "constraints" in capture:
            expect({**capture, "constraints": {"creation": capture["constraints"]["upload"]}}, "UNKNOWN")
            expect({**capture, "policy_view": "dry-run"}, "UNKNOWN")
