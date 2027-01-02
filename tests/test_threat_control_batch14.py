# hth-covers: packs/docuware/monitoring packs/egnyte/monitoring packs/files-com/monitoring packs/imanage-work/monitoring
# hth-covers: packs/sharefile/monitoring packs/syncplicity/monitoring packs/tresorit/monitoring packs/zoho-workdrive/monitoring
"""Exercise each batch-fourteen monitoring CLI with scoped synthetic evidence."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "docuware egnyte files-com imanage-work sharefile syncplicity tresorit zoho-workdrive".split()
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class DocumentSharingMonitoringFixtures(unittest.TestCase):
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
        for stamp in ("2000-01-01T00:00:00Z", "2099-01-01T00:00:00Z"):
            expect({**capture, "captured_at": stamp}, "UNKNOWN")
            for name in ("timestamp", "last_checked_at", "last_evaluated_at"):
                if name in row:
                    expect(changed(["response", "rows", 0, name], stamp), "UNKNOWN")
        for key in fixture["approval"]["qualifiers"]:
            expect(changed(["response", "rows", 0, key], "other qualifier"), "UNKNOWN")
        expect({**capture, "unrequested_payload": {}}, "UNKNOWN")
        expect({**capture, "custodian": "other-owner"}, "UNKNOWN")
        path = ["response", "rows", 0]
        for name, approved in fixture["approval"].get("other_settings", {}).items():
            alternate = {"userType": "standard", "allowed_devices": []}.get(name, not approved)
            expect(changed([*path, name], alternate), "FAIL")
            expect(changed([*path, name], None), "UNKNOWN")
        if "pages" in row:
            first = [*path, "pages", 0]
            expect(changed([*first, "http_status"], 403), "UNKNOWN")
            expect(changed([*first, "moreEvents"], False), "UNKNOWN")
            expect(changed([*first, "request_cursor"], "different-start"), "FAIL")
            expect(changed([*path, "pages", 1, "request_cursor"], "different-resume"), "FAIL")
            expect(changed([*path, "pages", 1, "moreEvents"], True), "UNKNOWN")
            expect(changed([*path, "pages"], []), "UNKNOWN")
            approval_file.write_text(json.dumps({**fixture["approval"], "checkpoint_at": "2000-01-01T00:00:00Z"}))
            expect(capture, "UNKNOWN")
        if "matched_rows" in row:
            expect(changed([*path, "window_end"], capture["captured_at"]), "UNKNOWN")
            expect(changed([*path, "total_rows"], 0), "UNKNOWN")
            expect(changed([*path, "filter_ref"], "another-case"), "UNKNOWN")
            if "activity-report-window" in pack.stem:
                expect(changed([*path, "total_rows"], 100000), "UNKNOWN")
        if "external_sharing" in row:
            off = {**row, "external_sharing": False, "methods": None}
            expect(changed(path, off), "FAIL")
            expect(changed([*path, "external_sharing"], False), "UNKNOWN")
            approval_file.write_text(json.dumps({**fixture["approval"], "expected": False, "methods": None}))
            expect(changed(path, off), "PASS")
        if "scope_aliases" in row:
            expect(changed(field, ["unmapped-scope"]), "UNKNOWN")
            expect(changed(field, row["scope_aliases"] * 2), "UNKNOWN")
            expect({**capture, "scope_catalog_ref": "different-catalog"}, "UNKNOWN")
        if "EventTimestamp" in row:
            expect(changed([*path, "EventTimestamp"], "2000-01-01T00:00:00Z"), "UNKNOWN")
            expect(changed([*path, "EventTimestamp"], "2099-01-01T00:00:00Z"), "UNKNOWN")
        if "sp-metadata-digest" in pack.stem:
            expect(changed(field, "truncated"), "UNKNOWN")
