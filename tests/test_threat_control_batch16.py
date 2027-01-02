# hth-covers: packs/coralogix/monitoring packs/cribl-cloud/monitoring packs/dynatrace/monitoring packs/new-relic/monitoring
# hth-covers: packs/pagerduty/monitoring packs/sentry/monitoring packs/splunk/monitoring packs/sumo-logic/monitoring
"""Exercise the eight observability guides against synthetic local evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SLUGS = (
    "coralogix", "cribl-cloud", "dynatrace", "new-relic",
    "pagerduty", "sentry", "splunk", "sumo-logic",
)
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class ObservabilityEvidenceTests(unittest.TestCase):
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

        if "window_start" in capture:
            expect({**capture, "window_end": capture["captured_at"]}, "UNKNOWN")
            expect({**capture, "window_start": capture["window_end"]}, "UNKNOWN")
            expect(capture, "UNKNOWN", {**approval, "expected": {"count": 0}})
            expect({**capture, "observed": {"count": 0}}, "FAIL")
        if "expires" in observed:
            expect({**capture, "observed": {"expires": "2026-12-31T19:00:00-05:00"}}, "PASS")
            expect(capture, "UNKNOWN", {**approval, "expected": {"expires": capture["captured_at"]}})
        for key in ("approved_network", "networks", "blocked_networks"):
            if key in observed:
                for invalid in ([], ["192.0.2.9/24"], ["example.invalid"], ["2001:db8::/32"]):
                    expect({**capture, "observed": {**observed, key: invalid}}, "UNKNOWN")
        if "networks" in observed and "permission" in observed:
            eleven = [f"192.0.2.{i}/32" for i in range(11)]
            expect({**capture, "observed": {**observed, "networks": eleven}}, "UNKNOWN")
        if "scopes" in observed:
            scoped = {"scopes": ["app-engine:apps:run", "storage:logs:read"]}
            expect({**capture, "observed": {"scopes": list(reversed(scoped["scopes"]))}},
                   "PASS", {**approval, "expected": scoped})
