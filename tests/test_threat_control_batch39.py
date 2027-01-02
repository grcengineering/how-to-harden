# hth-covers: packs/github/monitoring
"""GitHub monitoring evidence and legacy pack numbering, exercised offline."""
import json
from pathlib import Path
import re
import subprocess
import sys

import yaml

import test_threat_control_batch19 as contract


class GitHubObservations(contract.SecurityPlatformObservations):
    guides = ("github",)

    def check_observation(self, path, fixture, baseline_path):
        approval, capture = fixture["approval"], fixture["capture"]

        def verdict(expected, record=capture, baseline=approval):
            baseline_path.write_text(json.dumps(baseline))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True,
                                    text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (contract.EXIT[expected], expected + "\n", ""))

        if path.name.endswith("-default-branch-signatures.py"):
            policy = capture["observed"]
            for classic, complete, present, result in (
                (True, False, None, "PASS"), (None, True, True, "PASS"),
                (False, True, True, "PASS"), (False, True, False, "FAIL"),
                (None, True, False, "UNKNOWN"), (False, False, True, "UNKNOWN"),
                (False, True, None, "UNKNOWN"), ("true", True, False, "UNKNOWN"),
                ("malformed", True, True, "PASS"),
            ):
                with self.subTest(classic=classic, complete=complete, present=present):
                    verdict(result, {**capture, "observed": {
                        **policy, "classic_enabled": classic, "rules_complete": complete,
                        "signature_rule_present": present}})
            for change in ({"effective_source": "evaluate-only-definition"},
                           {"classic_enabled": True, "classic_source": "commit-sample",
                            "signature_rule_present": False},
                           {"branch_name": "different-branch"}, {"protected": "true"}):
                verdict("UNKNOWN", {**capture, "observed": {**policy, **change}})
            verdict("UNKNOWN", {**capture, "observed": {"sample_verified": True}})
            for field in ("source", "case", "tenant", "subject", "custodian", "parent"):
                verdict("UNKNOWN", {**capture, field: "wrong-scope"})
            verdict("UNKNOWN", {**capture, "complete": False})
            verdict("UNKNOWN", {**capture, "captured_at": "1999-01-01T00:00:00Z"})
            verdict("UNKNOWN", baseline={**approval, "expected": {"signature_requirement": False}})
            return

        super().check_observation(path, fixture, baseline_path)
        common = {"source", "tenant", "subject", "custodian", "parent", "case",
                  "complete", "captured_at", "observed"}
        for field in capture.keys() - common:
            verdict("UNKNOWN", {**capture, field: False})
        if "members_can_delete_repositories" in capture["observed"]:
            verdict("UNKNOWN", {**capture, "observed": {"members_can_create_repositories": False}})
            verdict("UNKNOWN", baseline={**approval, "expected": {
                **approval["expected"], "members_can_delete_repositories": True}})
        if path.name.endswith("-8.03-status.py"):
            for pending in ("attaching", "updating"):
                verdict("UNKNOWN", {**capture, "observed": {"status": pending}})

    def test_legacy_pack_lookups_and_policy_locations(self):
        root = Path(__file__).resolve().parents[1]
        guide = (root / "docs/_guides/github.md").read_text()
        data = yaml.safe_load((root / "docs/_data/packs/github.yml").read_text())
        locations = {}
        for body in re.split(r"(?=^### \d+\.\d+ )", guide, flags=re.M):
            heading = re.match(r"### (\d+\.\d+) ", body)
            if not heading:
                continue
            locations[heading[1]] = []
            for include in re.findall(r'{% include pack-code.html vendor="github" ([^%]+)%}', body):
                params = dict(re.findall(r'(\w+)="([^"]+)"', include))
                if "monitoring_only=true" in include:
                    continue
                native = params.get("native_section") or params["section"]
                self.assertIn(native, data)
                locations[heading[1]].append(native)
        self.assertIn("1.6", locations["1.2"])
        self.assertIn("3.7", locations["2.4"])
        self.assertEqual(set(data["1.6"]), {"api", "cli", "sigma"})
        self.assertFalse((root / "packs/github/terraform/hth-github-1.06-restrict-org-member-repository-deletion.tf").exists())
