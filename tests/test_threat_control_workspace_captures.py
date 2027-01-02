# hth-covers: packs/airtable/monitoring packs/asana/monitoring packs/clickup/monitoring packs/linear/monitoring
# hth-covers: packs/miro/monitoring packs/monday/monitoring packs/notion/monitoring packs/smartsheet/monitoring
"""Offline CLI contracts for the eight batch-four workspace models."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SLUGS = ("airtable", "asana", "clickup", "linear", "miro", "monday", "notion", "smartsheet")


def verify_observation(case, pack, fixture):
    capture = fixture["capture"]
    with tempfile.TemporaryDirectory() as directory:
        approval = Path(directory) / "approval.json"
        approval.write_text(json.dumps(fixture["approval"]))

        def check(observation, verdict):
            raw = observation if isinstance(observation, str) else json.dumps(observation)
            result = subprocess.run([sys.executable, pack, approval], input=raw,
                                    text=True, capture_output=True, timeout=5)
            case.assertEqual((result.returncode, result.stdout, result.stderr),
                             ({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict], verdict + "\n", ""))

        check(capture, "PASS")
        changed = copy.deepcopy(capture)
        container = changed["response"]
        for key in fixture["at"][:-1]:
            container = container[key]
        field = fixture["at"][-1]
        container[field] = fixture["fail"]
        check(changed, "FAIL")
        del container[field]
        check(changed, "UNKNOWN")
        for key, value in (("current_for_review", False), ("source_url", "https://fixture.invalid"),
                           ("tenant", "unrelated"), ("http_status", 403), ("response", {})):
            check({**capture, key: value}, "UNKNOWN")
        check('{"tenant":"a","tenant":"b"}', "UNKNOWN")
        if "graphql" in capture["source_url"] or capture["source_url"] == "https://api.monday.com/v2":
            partial = {**capture["response"], "errors": [{"message": "field unavailable"}]}
            check({**capture, "response": partial}, "UNKNOWN")
        for mutation in fixture.get("unknown", []):
            observation = copy.deepcopy(capture)
            container = observation
            for key in mutation["path"][:-1]:
                container = container[key]
            container[mutation["path"][-1]] = mutation["value"]
            check(observation, "UNKNOWN")
        if pack.name.endswith(("event.py", "action.py", "entry.py", "studio-seat.py",
                               "saml-request.py", "factor-policy.py", "ip-denial.py",
                               "app-revocation.py", "installed-scopes.py", "interaction-actor.py")):
            ambiguous = copy.deepcopy(capture)
            rows = ambiguous["response"]
            for key in fixture["at"]:
                if isinstance(rows, list):
                    rows.append(copy.deepcopy(rows[0]))
                    break
                rows = rows[key]
            else:
                case.fail("event fixture must contain the selected record")
            check(ambiguous, "UNKNOWN")


class WorkspaceCaptures(unittest.TestCase):
    def test_all_reciprocal_techniques_have_fixtures(self):
        for slug in SLUGS:
            model = yaml.safe_load((ROOT / "docs/_data/threat_control_models" / f"{slug}.yml").read_text())
            keys = {c["monitoring"]["technique"] for c in model["controls"].values()
                    if c["monitoring"]["status"] == "pack"}
            self.assertEqual(set(read_fixtures(slug)), keys, slug)


def read_fixtures(slug):
    return json.loads((ROOT / "tests/fixtures" / f"threat-control-{slug}.json").read_text())


for slug in SLUGS:
    for technique, fixture in read_fixtures(slug).items():
        major, minor, name = technique.removeprefix(f"monitor-{slug}-").split("-", 2)
        filename = f"hth-{slug}-{major}.{minor.zfill(2)}-{name}.py"
        pack = ROOT / "packs" / slug / "monitoring" / filename

        def test(self, pack=pack, fixture=fixture):
            verify_observation(self, pack, fixture)

        setattr(WorkspaceCaptures, "test_" + technique.replace("-", "_"), test)
