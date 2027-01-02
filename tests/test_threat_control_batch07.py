# hth-covers: packs/amplitude/monitoring packs/databricks/monitoring packs/fivetran/monitoring packs/looker/monitoring
# hth-covers: packs/power-bi/monitoring packs/segment/monitoring packs/snowflake/monitoring packs/tableau/monitoring
"""Exercise the local observation CLI shipped for each batch-seven monitoring technique."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "amplitude databricks fivetran looker power-bi segment snowflake tableau".split()


class BatchSevenCaptures(unittest.TestCase):
    def test_observations(self):
        for slug in GUIDES:
            model = yaml.safe_load((ROOT / f"docs/_data/threat_control_models/{slug}.yml").read_text())
            examples = json.loads((ROOT / f"tests/fixtures/threat-control-{slug}.json").read_text())
            techniques = {m["technique"] for c in model["controls"].values()
                          if (m := c["monitoring"])["status"] == "pack"}
            self.assertEqual(set(examples), techniques, slug)
            for technique, fixture in examples.items():
                with self.subTest(technique=technique), tempfile.TemporaryDirectory() as tmp:
                    marker = f"# HTH Guide Excerpt: begin {technique}\n"
                    packs = [p for p in (ROOT / f"packs/{slug}/monitoring").glob("*.py")
                             if marker in p.read_text()]
                    self.assertEqual(len(packs), 1)
                    baseline = Path(tmp) / "approved.json"
                    baseline.write_text(json.dumps(fixture["approval"]))
                    def expect(record, status, code):
                        run = subprocess.run([sys.executable, str(packs[0]), str(baseline)],
                                             input=json.dumps(record), capture_output=True,
                                             text=True, timeout=5)
                        self.assertEqual((run.returncode, run.stdout, run.stderr),
                                         (code, status + "\n", ""))
                    record = fixture["capture"]
                    expect(record, "PASS", 0)
                    changed = copy.deepcopy(record)
                    obj = changed["response"]
                    for part in fixture["at"][:-1]:
                        obj = obj[part]
                    field = fixture["at"][-1]
                    obj[field] = fixture["fail"]
                    expect(changed, "FAIL", 1)
                    del obj[field]
                    expect(changed, "UNKNOWN", 2)
                    invalid = {"tenant": "another", "subject": "another",
                               "captured_at": "2000-01-01T00:00:00Z"}
                    for name in ("artifact", "scope"):
                        if name in record:
                            invalid[name] = None
                    for name, value in invalid.items():
                        expect({**record, name: value}, "UNKNOWN", 2)
                    expect({**record, "captured_at": "2099-01-01T00:00:00Z"}, "UNKNOWN", 2)
                    expect({**record, "response": {}}, "UNKNOWN", 2)
                    rows = record["response"]["rows"]
                    self.assertEqual(len(rows), 1)
                    for bad_rows in ([], rows + rows, [None]):
                        expect({**record, "response": {"rows": bad_rows}}, "UNKNOWN", 2)
                    if "scope" in record:
                        changed = copy.deepcopy(record)
                        field = next(iter(changed["scope"]))
                        changed["scope"][field] = "different-parent"
                        expect(changed, "UNKNOWN", 2)
                    row = rows[0]
                    if "DELETED_ON" in row:
                        revoked = {**row, "DELETED_ON": "2026-12-04T01:00:00Z"}
                        expect({**record, "response": {"rows": [revoked]}}, "UNKNOWN", 2)
                    if "canSpecifySecurityGroups" in row:
                        malformed = {**row, "canSpecifySecurityGroups": None}
                        expect({**record, "response": {"rows": [malformed]}}, "UNKNOWN", 2)
                        if row["enabled"] and row["canSpecifySecurityGroups"]:
                            widened = {**row, "enabledSecurityGroups": [{"graphId": "other"}]}
                            expect({**record, "response": {"rows": [widened]}}, "FAIL", 1)
                    if technique == "monitor-segment-2-2-explicit-resource-ids":
                        changed = copy.deepcopy(record)
                        changed["response"]["rows"][0]["permissions"][0]["labels"] = [{"key": "team"}]
                        expect(changed, "UNKNOWN", 2)
