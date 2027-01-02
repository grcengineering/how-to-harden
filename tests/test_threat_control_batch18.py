# hth-covers: packs/acronis-cyber-protect-cloud/monitoring packs/bitdefender-gravityzone/monitoring packs/crowdstrike/monitoring packs/druva/monitoring
# hth-covers: packs/fleet/monitoring packs/jamf/monitoring packs/microsoft-intune/monitoring packs/sentinelone/monitoring
"""Exercise the eight endpoint management guides against synthetic local evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SLUGS = (
    "acronis-cyber-protect-cloud",
    "bitdefender-gravityzone",
    "crowdstrike",
    "druva",
    "fleet",
    "jamf",
    "microsoft-intune",
    "sentinelone",
)
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class EndpointPolicyEvidenceTests(unittest.TestCase):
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

        if "applications" in observed:
            over_limit = {"applications": [f"application-{i}" for i in range(51)]}
            expect({**capture, "observed": over_limit}, "UNKNOWN", {**approval, "expected": over_limit})
            empty = {"applications": []}
            expect({**capture, "observed": empty}, "PASS", {**approval, "expected": empty})
        if "window_start" in capture:
            expect({**capture, "window_end": capture["window_start"]}, "UNKNOWN")
            expect(capture, "UNKNOWN", {**approval, "expected": {"count": 0}})
            expect({**capture, "observed": {"count": 0}}, "FAIL")
