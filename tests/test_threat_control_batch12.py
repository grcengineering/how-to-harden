# hth-covers: packs/clari/monitoring packs/cognism/monitoring packs/gainsight/monitoring packs/hubspot/monitoring
# hth-covers: packs/marketo/monitoring packs/outreach/monitoring packs/pipedrive/monitoring packs/salesforce-marketing-cloud/monitoring
"""Exercise each batch-twelve monitoring CLI with scoped synthetic evidence."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "clari cognism gainsight hubspot marketo outreach pipedrive salesforce-marketing-cloud".split()
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class RevenuePlatformMonitoringFixtures(unittest.TestCase):
    def test_capture_contract(self):
        for slug in GUIDES:
            model = yaml.safe_load((ROOT / f"docs/_data/threat_control_models/{slug}.yml").read_text())
            fixtures = json.loads((ROOT / f"tests/fixtures/threat-control-{slug}.json").read_text())
            linked = {c["monitoring"]["technique"] for c in model["controls"].values()
                      if c["monitoring"]["status"] == "pack"}
            self.assertEqual(set(fixtures), linked)
            sources = list((ROOT / "packs" / slug / "monitoring").glob("*.py"))
            self.assertEqual(len(sources), len(fixtures))
            for technique, fixture in fixtures.items():
                with self.subTest(technique=technique), tempfile.TemporaryDirectory() as tmp:
                    marker = f"# HTH Guide Excerpt: begin {technique}\n"
                    pack, = [source for source in sources if marker in source.read_text()]
                    self.check_example(pack, Path(tmp) / "approval.json", fixture)

    def check_example(self, pack, approval_file, fixture):
        approval_file.write_text(json.dumps(fixture["approval"]))
        capture = fixture["capture"]

        def expect(record, verdict):
            result = subprocess.run([sys.executable, str(pack), str(approval_file)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (EXIT[verdict], verdict + "\n", ""))

        def changed(path, value):
            record = copy.deepcopy(capture)
            parent = record
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = value
            return record

        expect(capture, "PASS")
        field = ["response", *fixture["at"]]
        expect(changed(field, fixture["fail"]), "FAIL")
        expect(changed(field, None), "UNKNOWN")
        for key in ("tenant", "subject", "artifact", "parent", "evidence_ref"):
            expect({**capture, key: "different-case"}, "UNKNOWN")
        expect({**capture, "complete": False}, "UNKNOWN")
        expect({**capture, "capture_succeeded": False}, "UNKNOWN")
        if "http_status" in capture:
            expect({**capture, "http_status": 403}, "UNKNOWN")
        expect({k: v for k, v in capture.items() if k != "complete"}, "UNKNOWN")
        row, = capture["response"]["rows"]
        for rows in ([], [row, row], [{**row, "unapproved_field": "redacted"}]):
            expect({**capture, "response": {**capture["response"], "rows": rows}}, "UNKNOWN")
        if "success" in capture["response"]:
            expect(changed(["response", "success"], False), "UNKNOWN")
            expect(changed(["response", "success"], 1), "UNKNOWN")
        for stamp in ("2000-01-01T00:00:00Z", "2099-01-01T00:00:00Z"):
            expect({**capture, "captured_at": stamp}, "UNKNOWN")
            if "event_observed_at" in capture:
                expect({**capture, "event_observed_at": stamp}, "UNKNOWN")
            for name in ("eventTimestamp",):
                if name in row:
                    value = (946684800 if stamp.startswith("2000") else 4070908800) if type(row[name]) is int else stamp
                    expect(changed(["response", "rows", 0, name], value), "UNKNOWN")
        for key in fixture["approval"]["qualifiers"]:
            expect(changed(["response", "rows", 0, key], "other qualifier"), "UNKNOWN")
        expect({**capture, "unrequested_payload": {}}, "UNKNOWN")
        if any(key in row for key in ("actorType", "submitter role", "Admin Permission")):
            expect(changed(field, "unrecognized"), "UNKNOWN")
        if "company_id" in row:
            expect(changed(["response", "rows", 0, "id"], "another-principal"), "FAIL")
            expect(changed(["response", "rows", 0, "id"], None), "UNKNOWN")
        if "dncRestrictedCountries" in row:
            expect(changed(field, []), "FAIL")
            expect(changed(field, ["not-a-country-code"]), "UNKNOWN")
            expect(changed(["response", "rows", 0, "geoRestrictedCountries"], []), "FAIL")
            expect(changed(["response", "rows", 0, "geoRestrictedCountries"], None), "UNKNOWN")
        if "date" in row and "total" in row:
            expect(changed(field, 0), "PASS")
            expect(changed(field, -1), "UNKNOWN")
            expect({**capture, "report_zone": "Pacific/Honolulu"}, "UNKNOWN")
            for other in ("2020-01-01", "2026-12-05", "2026-12-07", "unparseable"):
                expect(changed(["response", "rows", 0, "date"], other), "UNKNOWN")
                approval_file.write_text(json.dumps({**fixture["approval"], "report_day": other}))
                expect(changed(["response", "rows", 0, "date"], other), "UNKNOWN")
            approval_file.write_text(json.dumps(fixture["approval"]))
        if "hours" in row:
            expect(changed(field, 0), "UNKNOWN")
        if "scope" in row or "scopes" in row:
            expect(changed(field, []), "FAIL")
            expect(changed(field, row[field[-1]] * 2), "UNKNOWN")
