# hth-covers: packs/adobe-acrobat-sign/monitoring packs/calendly/monitoring packs/canva/monitoring packs/datadog/monitoring
# hth-covers: packs/freshdesk/monitoring packs/freshservice/monitoring packs/lucidchart/monitoring packs/wrike/monitoring
"""Exercise the local observation CLI shipped for each batch-six monitoring technique."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = "adobe-acrobat-sign calendly canva datadog freshdesk freshservice lucidchart wrike".split()


class BatchSixCaptures(unittest.TestCase):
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
                    for name in ("source_url", "artifact", "http_status", "request_parameters"):
                        if name in record:
                            invalid[name] = None
                    for name, value in invalid.items():
                        expect({**record, name: value}, "UNKNOWN", 2)
                    expect({**record, "captured_at": "2099-01-01T00:00:00Z"}, "UNKNOWN", 2)
                    expect({**record, "response": {}}, "UNKNOWN", 2)
                    for container in ("collection", "groupInfoList", "data", "approvals", "included", "items"):
                        rows = record["response"].get(container)
                        if isinstance(rows, list) and rows:
                            duplicate = copy.deepcopy(record)
                            duplicate["response"][container].append(rows[0])
                            expect(duplicate, "UNKNOWN", 2)
                    if technique == "monitor-datadog-2-2-admin-role-members":
                        incomplete = copy.deepcopy(record)
                        incomplete["response"]["meta"]["page"]["total_count"] += 1
                        expect(incomplete, "UNKNOWN", 2)
                    if technique == "monitor-canva-3-1-organization-roster":
                        partial = {**record["response"], "continuation": "next-page"}
                        expect({**record, "response": partial}, "UNKNOWN", 2)
                    if technique == "monitor-freshservice-4-1-agent-audit-action":
                        partial = {**record["response"], "next_page_token": "next-page"}
                        expect({**record, "response": partial}, "UNKNOWN", 2)
