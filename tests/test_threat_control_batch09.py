# hth-covers: packs/concur/monitoring packs/coupa/monitoring packs/expensify/monitoring packs/netsuite/monitoring
# hth-covers: packs/ramp/monitoring packs/sap-ariba/monitoring packs/square/monitoring packs/stripe/monitoring
"""Run every batch-nine monitoring pack against minimized synthetic observations."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "concur coupa expensify netsuite ramp sap-ariba square stripe".split()


class BatchNineCaptures(unittest.TestCase):
    def test_observations(self):
        for slug in GUIDES:
            model = yaml.safe_load((ROOT / f"docs/_data/threat_control_models/{slug}.yml").read_text())
            examples = json.loads((ROOT / f"tests/fixtures/threat-control-{slug}.json").read_text())
            techniques = {control["monitoring"]["technique"] for control in model["controls"].values()
                          if control["monitoring"]["status"] == "pack"}
            self.assertEqual(set(examples), techniques, slug)
            sources = list((ROOT / "packs" / slug / "monitoring").glob("*.py"))
            self.assertEqual(len(sources), len(techniques), slug)
            for technique, fixture in examples.items():
                with self.subTest(technique=technique), tempfile.TemporaryDirectory() as tmp:
                    marker = f"# HTH Guide Excerpt: begin {technique}\n"
                    pack, = [source for source in sources if marker in source.read_text()]
                    self.check_capture(pack, Path(tmp) / "approved.json", technique, fixture)

    def check_capture(self, pack, approval_path, technique, fixture):
        approval_path.write_text(json.dumps(fixture["approval"]))
        capture = fixture["capture"]
        row, = capture["response"]["rows"]
        field = fixture["at"][-1]

        def expect(record, verdict):
            result = subprocess.run([sys.executable, str(pack), str(approval_path)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            code = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict]
            self.assertEqual((result.returncode, result.stdout, result.stderr), (code, verdict + "\n", ""))

        def check_rows(rows, verdict):
            expect({**capture, "response": {"rows": rows}}, verdict)

        expect(capture, "PASS")
        check_rows([{**row, field: fixture["fail"]}], "FAIL")
        check_rows([{key: value for key, value in row.items() if key != field}], "UNKNOWN")
        check_rows([{**row, field: None}], "UNKNOWN")
        for rows in ([], [row, row], [None], [{**row, "unexpected": "extra"}]):
            check_rows(rows, "UNKNOWN")
        for key in ("tenant", "subject", "parent", "artifact", "evidence_ref"):
            expect({**capture, key: "other-context"}, "UNKNOWN")
        for date in ("2000-01-01T00:00:00Z", "2099-01-01T00:00:00Z"):
            expect({**capture, "captured_at": date}, "UNKNOWN")
        for name in fixture["approval"]["qualifiers"]:
            check_rows([{**row, name: None}], "UNKNOWN")
        expect({**capture, "complete": False}, "UNKNOWN")
        expect({k: v for k, v in capture.items() if k != "complete"}, "UNKNOWN")
        for key in ("Date", "updated-at", "Step Action Date/Time", "event_time", "change time"):
            if key in row:
                check_rows([{**row, key: "2000-01-01T00:00:00Z"}], "UNKNOWN")
                check_rows([{**row, key: "2099-01-01T00:00:00Z"}], "UNKNOWN")
        if technique.endswith("guest-deactivation-date"):
            check_rows([{**row, field: "2026-12-31T07:00:00-05:00"}], "PASS")
            check_rows([{**row, field: "2026-12-31"}], "UNKNOWN")
        if technique.endswith("key-change-event"):
            expect({**capture, "event_observed_at": "2000-01-01T00:00:00Z"}, "UNKNOWN")
        if technique.endswith("workspace-role"):
            check_rows([{**row, field: "unrecognized role"}], "UNKNOWN")
        if isinstance(row[field], list):
            check_rows([{**row, field: row[field] + row[field]}], "UNKNOWN")
        if technique.endswith("assigned-locations"):
            check_rows([{**row, "assignment_type": "ALL_CURRENT_AND_FUTURE_LOCATIONS"}], "UNKNOWN")
