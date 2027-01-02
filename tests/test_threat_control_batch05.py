# hth-covers: packs/box/monitoring packs/docusign/monitoring packs/figma/monitoring packs/intercom/monitoring
# hth-covers: packs/mural/monitoring packs/slack/monitoring packs/zendesk/monitoring packs/zoom/monitoring
"""Exercise batch 5 monitoring packs through their published offline entry points."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
GUIDES = "box docusign figma intercom mural slack zendesk zoom".split()


class BatchFiveCaptures(unittest.TestCase):
    def test_reciprocal_fixtures_and_verdicts(self):
        for slug in GUIDES:
            model = yaml.safe_load((ROOT / f"docs/_data/threat_control_models/{slug}.yml").read_text())
            techniques = {control["monitoring"]["technique"] for control in model["controls"].values()
                          if control["monitoring"]["status"] == "pack"}
            examples = json.loads((ROOT / f"tests/fixtures/threat-control-{slug}.json").read_text())
            self.assertEqual(set(examples), techniques, slug)
            for key, example in examples.items():
                with self.subTest(technique=key):
                    packs = [p for p in (ROOT / f"packs/{slug}/monitoring").glob("*.py")
                             if f"# HTH Guide Excerpt: begin {key}\n" in p.read_text()]
                    self.assertEqual(len(packs), 1)
                    with tempfile.TemporaryDirectory() as tmp:
                        approval = Path(tmp) / "baseline.json"
                        approval.write_text(json.dumps(example["approval"]))
                        def verify(capture, code, label):
                            result = subprocess.run([sys.executable, str(packs[0]), str(approval)],
                                                    input=json.dumps(capture), text=True,
                                                    capture_output=True, timeout=5)
                            self.assertEqual((result.returncode, result.stdout, result.stderr),
                                             (code, label + "\n", ""))
                        original = example["capture"]
                        verify(original, 0, "PASS")
                        changed = copy.deepcopy(original)
                        parent = changed["response"]
                        for part in example["at"][:-1]:
                            parent = parent[part]
                        last = example["at"][-1]
                        parent[last] = example["fail"]
                        if key == "monitor-zoom-3-1-app-request-status":
                            # The vendor returns the status selected by the request filter.
                            changed["status_filter"] = example["fail"]
                            changed["source_url"] = original["source_url"].replace("approved", example["fail"])
                        verify(changed, 1, "FAIL")
                        del parent[last]
                        verify(changed, 2, "UNKNOWN")
                        for field, value in (("source_url", "wrong"), ("tenant", "other"),
                                             ("subject", "other"), ("http_status", 403),
                                             ("captured_at", "2000-01-01T00:00:00Z"),
                                             ("captured_at", "2099-01-01T00:00:00Z")):
                            verify({**original, field: value}, 2, "UNKNOWN")
                        if "lock_capture" in original:
                            changed = copy.deepcopy(original)
                            changed["lock_capture"]["response"]["in_meeting"]["remote_control"] = False
                            verify(changed, 1, "FAIL")
                            changed["lock_capture"]["captured_at"] = "2026-12-05T11:00:00Z"
                            verify(changed, 2, "UNKNOWN")
                        if "request_parameters" in original:
                            verify({**original, "request_parameters": {}}, 2, "UNKNOWN")
                        if slug == "mural":
                            verify({**original, "response": {**original["response"], "next": "more"}}, 2, "UNKNOWN")
                            verify({**original, "response": {"value": []}}, 2, "UNKNOWN")
                        if slug == "figma" and "meta" in original["response"]:
                            changed = copy.deepcopy(original)
                            events = changed["response"]["meta"]["activity_logs"]
                            events.append(copy.deepcopy(events[0]))
                            verify(changed, 2, "UNKNOWN")
                            events.pop()
                            events[0]["context"]["org_id"] = "another-org"
                            verify(changed, 2, "UNKNOWN")
