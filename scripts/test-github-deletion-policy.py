#!/usr/bin/env python3
# hth-covers: packs/github/api packs/github/cli
"""Exercise the GitHub deletion-policy packs with fake transports; no network."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKS = (
    ("curl", ROOT / "packs/github/api/hth-github-1.06-restrict-org-member-repository-deletion.sh"),
    ("gh", ROOT / "packs/github/cli/hth-github-1.06-verify-org-member-repository-deletion.sh"),
)
TRANSPORT = """#!/usr/bin/env bash
set -euo pipefail
case "${0##*/}" in
  curl)
    [[ " $* " == *' --request GET '* ]]
    [[ "$*" == *'https://api.github.com/orgs/example-org'* ]]
    IFS= read -r authorization
    [[ "$authorization" == 'Authorization: Bearer fixture_token' ]]
    [[ "$*" != *fixture_token* ]]
    ;;
  gh)
    [[ " $* " == *' --method GET '* ]]
    [[ "$*" == *'orgs/example-org'* ]]
    ;;
  *) exit 50 ;;
esac
[[ " $* " != *' PATCH '* && " $* " != *' POST '* ]]
printf 'called\n' > "$CALL_LOG"
printf '%s' "$FIXTURE"
exit "$TRANSPORT_EXIT"
"""


class TestGitHubDeletionPolicy(unittest.TestCase):
    def exercise(self, fixture, code, status, *, transport_exit=0, login="example-org", called=True):
        for transport, script in PACKS:
            with self.subTest(transport=transport, fixture=fixture, login=login), tempfile.TemporaryDirectory() as tmp:
                fake = Path(tmp) / transport
                fake.write_text(TRANSPORT)
                fake.chmod(0o700)
                log = Path(tmp) / "calls"
                env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"],
                           GITHUB_ORG=login, GITHUB_TOKEN="fixture_token",
                           CALL_LOG=str(log), FIXTURE=fixture, TRANSPORT_EXIT=str(transport_exit))
                result = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertIn(status + ":", result.stdout + result.stderr)
                self.assertNotIn("fixture_token", result.stdout + result.stderr)
                self.assertEqual(log.exists(), called)

    def test_restricted_without_relying_on_creation_or_base_permission(self):
        self.exercise('{"members_can_delete_repositories":false,"members_can_create_repositories":true}', 0, "PASS")

    def test_allowed_even_when_creation_is_disabled(self):
        self.exercise('{"members_can_delete_repositories":true,"members_can_create_repositories":false,"default_repository_permission":"read"}', 1, "FAIL")

    def test_unavailable_evidence(self):
        for fixture in ('{}', '{"members_can_delete_repositories":null}',
                        '{"members_can_delete_repositories":"false"}', '[]', '', 'invalid', '{}{}'):
            self.exercise(fixture, 2, "UNKNOWN")

    def test_denied_collection_cannot_pass_with_a_partial_body(self):
        self.exercise('{"members_can_delete_repositories":false}', 2, "UNKNOWN", transport_exit=22)

    def test_invalid_organization_cannot_make_a_request(self):
        self.exercise('{}', 2, "UNKNOWN", login="wrong/path", called=False)


if __name__ == "__main__":
    unittest.main()
