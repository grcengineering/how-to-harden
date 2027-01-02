# hth-covers: packs/alteryx-designer-cloud/monitoring packs/domo/monitoring packs/fullstory/monitoring packs/google-analytics-360/monitoring
# hth-covers: packs/heap/monitoring packs/mixpanel/monitoring packs/pendo/monitoring packs/statsig/monitoring
"""Exercise the eight analytics guides against synthetic local evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SLUGS = (
    "alteryx-designer-cloud", "domo", "fullstory", "google-analytics-360",
    "heap", "mixpanel", "pendo", "statsig",
)
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class AnalyticsEvidenceTests(unittest.TestCase):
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
        if "due_at" in approval:
            expect(capture, "UNKNOWN", {**approval, "due_at": approval["review_at"]})
            expect({**capture, "observed": {"status": "UNKNOWN"}}, "UNKNOWN")
            expect(capture, "UNKNOWN", {**approval, "expected": {"status": "PENDING"}})
        if "event_at" in capture:
            expect({**capture, "event_at": approval["review_at"]}, "UNKNOWN")
            expect({**capture, "event_at": "2000-01-01T00:00:00Z"}, "UNKNOWN")
        if "expires" in observed:
            expect({**capture, "observed": {"expires": "2026-12-30T19:00:00-05:00"}}, "PASS")
            expect(capture, "UNKNOWN", {**approval, "expected": {"expires": capture["captured_at"]}})
        if "ingestServer" in observed:
            expect({**capture, "observed": {"ingestServer": "HTTPS://ANALYTICS.EXAMPLE.INVALID:443/"}}, "PASS")
            for origin in ("https://user@host.invalid", "https://host.invalid/a?x=1", "unqualified",
                           "https://bad_host.invalid", "https://%GG", "https://host.invalid:99999"):
                expect({**capture, "observed": {"ingestServer": origin}}, "UNKNOWN")
        if "roles" in observed:
            if isinstance(observed["roles"], list):
                expect({**capture, "observed": {**observed, "roles": ["unrecognized"]}}, "UNKNOWN")
