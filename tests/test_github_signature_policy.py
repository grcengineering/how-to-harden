# hth-covers: packs/github/api
"""Offline transport contract for GitHub's signed-commit policy audit."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "packs/github/api/hth-github-3.07-require-signed-commits.sh"
PREFIX = "/repos/example/repo"
REF = "release%2Fstable"
REPO = {"default_branch": "release/stable"}
BRANCH = {"name": "release/stable", "protected": True}
CLASSIC = f"{PREFIX}/branches/{REF}/protection/required_signatures"
RULES = f"{PREFIX}/rules/branches/{REF}?per_page=100&page="
SIGNATURE = {"type": "required_signatures"}
OTHER = {"type": "pull_request"}
CURL = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
argv = sys.argv[1:]
assert argv[argv.index("-X") + 1] == "GET"
uri = argv[argv.index("-X") + 2]
host = "https://api.github.com"
assert uri.startswith(host + "/")
path = uri[len(host):]
with Path(os.environ["TRACE"]).open("a") as trace:
    trace.write(path + chr(10))
responses = json.loads(Path(os.environ["FIXTURE"]).read_text())
if path not in responses:
    sys.exit(22)
print(json.dumps(responses[path]))
"""


class SignaturePolicyTest(unittest.TestCase):
    def run_audit(self, responses, expected_code, message, level=3):
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            data, trace, transport = (temp / n for n in ("payload", "trace", "curl"))
            transport.write_text(CURL)
            transport.chmod(0o700)
            data.write_text(json.dumps(responses))
            env = os.environ | {
                "PATH": f"{temp}{os.pathsep}{os.environ['PATH']}",
                "GITHUB_TOKEN": "synthetic-not-a-token",
                "GITHUB_ORG": "example",
                "GITHUB_REPO": "repo",
                "HTH_PROFILE_LEVEL": str(level),
                "TRACE": str(trace),
                "FIXTURE": str(data),
            }
            result = subprocess.run(["bash", str(PACK)], env=env, text=True,
                                    capture_output=True, timeout=10, check=False)
            self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
            self.assertIn(message, result.stdout)
            calls = trace.read_text().splitlines() if trace.exists() else []
            self.assertFalse(any("/commits" in p for p in calls))
            self.assertNotIn("synthetic-not-a-token", result.stdout + result.stderr)
            return calls

    def evidence(self, **extra):
        return {PREFIX: REPO, f"{PREFIX}/branches/{REF}": BRANCH, **extra}

    def test_classic_policy(self):
        self.run_audit(self.evidence(**{CLASSIC: {"enabled": True}}), 0, "[PASS]")

    def test_active_ruleset_only(self):
        self.run_audit(self.evidence(**{RULES + "1": [SIGNATURE]}), 0, "[PASS]")

    def test_two_pages(self):
        calls = self.run_audit(self.evidence(**{RULES + "1": [OTHER] * 100,
                                               RULES + "2": [SIGNATURE]}), 0, "[PASS]")
        self.assertIn(RULES + "2", calls)

    def test_no_requirement_cannot_pass_on_a_signed_commit_sample(self):
        self.run_audit(self.evidence(**{CLASSIC: {"enabled": False}, RULES + "1": [OTHER],
                                       PREFIX + "/commits?per_page=10": [
                                           {"commit": {"verification": {"verified": True}}}
                                       ]}), 1, "[FAIL]")

    def test_inaccessible_classic_is_not_disabled(self):
        self.run_audit(self.evidence(**{RULES + "1": []}), 2, "UNKNOWN")

    def test_empty_or_null_rules_are_not_interchangeable(self):
        self.run_audit(self.evidence(**{CLASSIC: {"enabled": False}, RULES + "1": []}),
                       1, "[FAIL]")
        self.run_audit(self.evidence(**{CLASSIC: {"enabled": False}, RULES + "1": None}),
                       2, "UNKNOWN")

    def test_incomplete_and_unbounded_evidence(self):
        full = [SIGNATURE] + [OTHER] * 99
        self.run_audit(self.evidence(**{RULES + "1": full}), 2, "UNKNOWN")
        self.run_audit(self.evidence(**{RULES + str(n): full for n in range(1, 11)}),
                       2, "UNKNOWN")

    def test_mismatched_or_missing_default_branch(self):
        self.run_audit({PREFIX: {}, RULES + "1": [SIGNATURE]}, 2, "UNKNOWN")
        self.run_audit(self.evidence(**{f"{PREFIX}/branches/{REF}":
                                      {"name": "main", "protected": True},
                                      RULES + "1": [SIGNATURE]}), 2, "UNKNOWN")

    def test_malformed_boolean(self):
        self.run_audit(self.evidence(**{CLASSIC: {"enabled": "true"}, RULES + "1": []}),
                       2, "UNKNOWN")

    def test_profile_gate(self):
        self.assertEqual(self.run_audit({}, 0, "[SKIP]", level=1), [])


if __name__ == "__main__":
    unittest.main()
