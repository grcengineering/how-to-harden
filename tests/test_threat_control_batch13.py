# hth-covers: packs/abnormal/monitoring packs/bird-email/monitoring packs/gmail/monitoring packs/google-chat/monitoring
# hth-covers: packs/mimecast/monitoring packs/proofpoint/monitoring packs/sendgrid/monitoring packs/twilio/monitoring
"""Exercise each batch-thirteen monitoring CLI with scoped synthetic evidence."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "abnormal bird-email gmail google-chat mimecast proofpoint sendgrid twilio".split()
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class CommunicationMonitoringFixtures(unittest.TestCase):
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
        if "status_code" in capture["response"]:
            expect(changed(["response", "status_code"], 403), "UNKNOWN")
            expect(changed(["response", "status"], "error"), "UNKNOWN")
        for field_name, baseline in fixture["approval"].get("other_settings", {}).items():
            expect(changed(["response", "rows", 0, field_name], not baseline), "FAIL")
            expect(changed(["response", "rows", 0, field_name], None), "UNKNOWN")
        if "last_evaluated_at" in row:
            expect(changed(field, "PENDING_EVALUATION"), "UNKNOWN")
            expect(changed(field, "PERMISSIONS_NEEDED"), "UNKNOWN")

        if type(row[field[-1]]) is str:
            expect(changed(field, "unrecognized"), "UNKNOWN")
        if "owner_account_sid" in row:
            expect(changed(["response", "rows", 0, "owner_account_sid"], "other"), "UNKNOWN")
        if "Advanced BEC" in row:
            expect(changed(["response", "rows", 0, "Advanced BEC"], False), "UNKNOWN")
        if "report_day" in fixture["approval"]:
            day = "date" if "date" in row else "reviewed_day"
            for invalid in ("2026-12-05", "2000-01-01", "invalid"):
                expect(changed(["response", "rows", 0, day], invalid), "UNKNOWN")
                approval_file.write_text(json.dumps({**fixture["approval"], "report_day": invalid}))
                expect(changed(["response", "rows", 0, day], invalid), "UNKNOWN")
                approval_file.write_text(json.dumps(fixture["approval"]))
        if "report_zone" in capture:
            expect({**capture, "report_zone": "UTC"}, "UNKNOWN")
            # New York's fall-back day ends at 05:00 UTC, 25 hours after it begins.
            approval = {**fixture["approval"], "report_day": "2026-11-01",
                        "review_at": "2026-11-02T05:01:00Z"}
            approval_file.write_text(json.dumps(approval))
            record = changed(["response", "rows", 0, "date"], "2026-11-01")
            expect({**record, "captured_at": "2026-11-02T04:59:59Z"}, "UNKNOWN")
            expect({**record, "captured_at": "2026-11-02T05:00:00Z"}, "PASS")
            approval_file.write_text(json.dumps(fixture["approval"]))
        if "scopes" in row or "exchanges" in row:
            expect(changed(field, []), "FAIL")
        if "allowed_ip_addresses" in row:
            expect(changed(field, ["not-an-address"]), "UNKNOWN")
        if "Admin IP Ranges" in row:
            expect(changed(field, []), "FAIL")
            expect(changed(field, ["not-a-network"]), "UNKNOWN")
        if "scopes" in row and row["scopes"] and isinstance(row["scopes"][0], dict):
            expect(changed(field, [{"scope": "emails", "level": "other"}]), "UNKNOWN")
            expect(changed(field, row["scopes"] * 2), "UNKNOWN")
        if "status" in row and "reviewed_day" in row:
            expect(changed(field, "Running"), "UNKNOWN")
            expect(changed(field, "CompletedEmptyRecords"), "FAIL")
