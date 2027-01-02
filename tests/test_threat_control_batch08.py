# hth-covers: packs/adp/monitoring packs/bamboohr/monitoring packs/greenhouse/monitoring packs/gusto/monitoring
# hth-covers: packs/paylocity/monitoring packs/rippling/monitoring packs/sap-successfactors/monitoring packs/workday/monitoring
"""Run every batch-eight monitoring pack against minimized synthetic observations."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "adp bamboohr greenhouse gusto paylocity rippling sap-successfactors workday".split()


class BatchEightCaptures(unittest.TestCase):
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
        for key in ("tenant", "subject", "parent", "artifact"):
            expect({**capture, key: "other-context"}, "UNKNOWN")
        for date in ("2000-01-01T00:00:00Z", "2099-01-01T00:00:00Z"):
            expect({**capture, "captured_at": date}, "UNKNOWN")
        for name in fixture["approval"]["qualifiers"]:
            check_rows([{**row, name: None}], "UNKNOWN")
        for name in ("occurred_at", "request.time"):
            if name in row:
                check_rows([{**row, name: "2000-01-01T00:00:00Z"}], "UNKNOWN")
                check_rows([{**row, name: "2099-01-01T00:00:00Z"}], "UNKNOWN")
        if "retirement" in technique:
            check_rows([{**row, field: fixture["approval"]["expected"]}], "PASS")
            check_rows([{**row, field: "2026-12-04T08:00:00"}], "UNKNOWN")
            check_rows([{**row, field: "2099-01-01T00:00:00Z"}], "UNKNOWN")
        if "requested_fields" in capture:
            changed = copy.deepcopy(capture)
            changed["requested_fields"].pop()
            expect(changed, "UNKNOWN")
        if technique.endswith(("issued-scopes", "partner-offline-access")):
            check_rows([{**row, field: "example  duplicate"}], "UNKNOWN")
            check_rows([{**row, field: "example example"}], "UNKNOWN")
        if technique.endswith("enforcing-static-csp"):
            check_rows([{**row, field: "script-src 'nonce-redacted'"}], "UNKNOWN")
