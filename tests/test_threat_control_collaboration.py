# hth-covers: packs/15five/monitoring packs/aha-roadmaps/monitoring packs/basecamp/monitoring packs/trello/monitoring
"""Exercise published monitoring packs with synthetic, minimized vendor responses."""
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path

PACKS = Path(__file__).resolve().parents[1] / "packs"


class CollaborationMonitoring(unittest.TestCase):
    def check(self, slug, args, capture, verdict):
        script, = (PACKS / slug / "monitoring").glob("*.py")
        payload = capture if isinstance(capture, str) else json.dumps(capture)
        result = subprocess.run([sys.executable, script, *args], input=payload, text=True,
                                capture_output=True, check=False)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         ({"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict], verdict + "\n", ""))

    def test_15five(self):
        args = ["example", "123", "true", "false"]
        user = {"id": 123, "is_active": True, "is_company_admin": False}
        capture = {"source_url": "https://example.15five.com/api/public/user/123/",
                   "current_for_review": True, "user": user}
        self.check("15five", args, capture, "PASS")
        for changes, wanted in [({"is_active": False}, "FAIL"), ({"is_company_admin": True}, "FAIL"),
                                ({"is_company_admin": 0}, "UNKNOWN"), ({"id": 124}, "UNKNOWN")]:
            self.check("15five", args, {**capture, "user": {**user, **changes}}, wanted)
        for args2 in [["other", *args[1:]], ["my", *args[1:]], [*args[:3], "unknown"]]:
            self.check("15five", args2, capture, "UNKNOWN")

    def test_basecamp(self):
        args = ["101", "303", "client"]
        person = {"id": 303, "personable_type": "User", "client": True,
                  "employee": False, "admin": False, "owner": False}
        capture = {"source_url": "https://3.basecampapi.com/101/people/303.json",
                   "current_for_review": True, "person": person}
        self.check("basecamp", args, capture, "PASS")
        for changes, wanted in [({"admin": True}, "FAIL"), ({"owner": True}, "FAIL"), ({"employee": True}, "FAIL"),
                                ({"client": False}, "FAIL"), ({"client": "false"}, "UNKNOWN"),
                                ({"personable_type": "Agent"}, "UNKNOWN"), ({"id": 999}, "UNKNOWN")]:
            self.check("basecamp", args, {**capture, "person": {**person, **changes}}, wanted)
        self.check("basecamp", ["999", *args[1:]], capture, "UNKNOWN")

    def test_trello(self):
        board, workspace = "b" * 24, "a" * 24
        args = [board, workspace]
        item = {"id": board, "idOrganization": workspace}
        for value, wanted in [("private", "PASS"), ("public", "FAIL"), ("org", "FAIL"), ("domain", "FAIL"),
                              ("enterprise", "FAIL"), ("redaction-canary", "UNKNOWN"), (None, "UNKNOWN")]:
            capture = {"board": {**item, "prefs": {"permissionLevel": value}}, "current_for_review": True}
            self.check("trello", args, capture, wanted)
        capture["board"]["prefs"]["permissionLevel"] = "private"
        self.check("trello", [board, "f" * 24], capture, "UNKNOWN")
        self.check("trello", ["c" * 24, workspace], capture, "UNKNOWN")
        self.check("trello", args, {**capture, "current_for_review": False}, "UNKNOWN")
        # A parser that silently accepts the last copy would report PASS here.
        ambiguous = json.dumps(capture).replace('"permissionLevel": "private"',
                                                '"permissionLevel": "public", "permissionLevel": "private"')
        self.check("trello", args, ambiguous, "UNKNOWN")

    def test_aha_roster(self):
        pages = [{"users": [{"id": str(i)}], "pagination": {"current_page": i, "total_pages": 2, "total_records": 2}}
                 for i in (1, 2)]
        capture = {"source_url": "https://example.aha.io/api/v1/users", "current_for_review": True,
                   "approved_ids": ["2", "1"], "unfiltered_account_inventory": True, "pages": pages}
        self.check("aha-roadmaps", ["example"], capture, "PASS")
        self.check("aha-roadmaps", ["example"], {**capture, "approved_ids": ["3", "1"]}, "FAIL")
        self.check("aha-roadmaps", ["different"], capture, "UNKNOWN")
        for changes in [{"approved_ids": []}, {"approved_ids": ["1", "1"]}, {"pages": []},
                        {"pages": pages[:1]}, {"pages": list(reversed(pages))},
                        {"unfiltered_account_inventory": False}, {"current_for_review": False}]:
            self.check("aha-roadmaps", ["example"], {**capture, **changes}, "UNKNOWN")
        for field, val in [("current_page", True), ("total_pages", 4), ("total_records", 3)]:
            inconsistent = deepcopy(pages)
            inconsistent[1]["pagination"][field] = val
            self.check("aha-roadmaps", ["example"], {**capture, "pages": inconsistent}, "UNKNOWN")
        pages[1]["users"] = pages[0]["users"]
        self.check("aha-roadmaps", ["example"], capture, "UNKNOWN")

    def test_malformed_inputs_are_redacted(self):
        for slug in ("15five", "aha-roadmaps", "basecamp", "trello"):
            for payload in ("redaction-canary", "null", '{"current_for_review":true,"current_for_review":false}'):
                with self.subTest(slug=slug, payload=payload):
                    self.check(slug, [], payload, "UNKNOWN")
