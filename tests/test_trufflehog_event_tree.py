"""Offline regression tests. Never serialize a scanner finding to a file or console."""

from contextlib import redirect_stdout, redirect_stderr
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import trufflehog_event_tree as gate


def record(path):
    # Reuse the already vendored public enum; keep its spelling out of tests
    # and test output. The production file and raw hashes are independent pins.
    member = json.loads((ROOT / gate.FIXTURE).read_bytes().splitlines()[2969].strip().rstrip(b","))
    host = "https://gitlab.com"
    raw = member.removeprefix("gitlab/")
    return {
        "SourceMetadata": {"Data": {"Filesystem": {"file": str(path), "line": 2970}}},
        "SourceID": 1, "SourceType": 15, "SourceName": "trufflehog - filesystem",
        "DetectorType": 9, "DetectorName": "Gitlab",
        "DetectorDescription": (
            "GitLab is a web-based DevOps lifecycle tool that provides a Git repository manager "
            "providing wiki, issue-tracking, and CI/CD pipeline features. GitLab API tokens can "
            "be used to access and modify repository data and other resources."
        ),
        "DecoderName": "PLAIN", "Verified": False, "VerificationFromCache": False,
        "Raw": raw, "RawV2": raw + host, "Redacted": "", "StructuredData": None,
        "ExtraData": {"version": "1", "rotation_guide": "https://howtorotate.com/docs/tutorials/gitlab/"},
        "SecretParts": {"key": raw, "host": host},
    }


def jsonl(row):
    return json.dumps(row).encode() + b"\n"


class EventTreeGate(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / gate.FIXTURE
        self.row = record(self.path)

    def verdict(self, report, status=183):
        return gate.decide(self.path, status, report)

    def test_exact_row_and_clean_exit(self):
        self.assertEqual(self.verdict(jsonl(self.row)), "recognized public enum")
        self.row["VerificationError"] = "verification unavailable"
        self.assertEqual(self.verdict(jsonl(self.row)), "recognized public enum")
        self.assertEqual(self.verdict(b"", 0), "clean")

    def test_same_file_different_candidate(self):
        other = "synthetic-example-42"
        self.row.update(Raw=other, RawV2=other + "https://gitlab.com")
        self.row["SecretParts"]["key"] = other
        self.assertEqual(self.verdict(jsonl(self.row)), "blocked")

    def test_wrong_identity_or_flag(self):
        for field, invalid in (
            ("Verified", True), ("Verified", 0), ("Verified", None),
            ("VerificationFromCache", True), ("VerificationFromCache", 0),
            ("SourceID", True), ("SourceType", 16), ("DetectorType", 9.0),
            ("DetectorName", "Other"), ("DecoderName", "OTHER"), ("Raw", None),
            ("RawV2", "different"), ("VerificationError", {}),
            ("SecretParts", {}), ("ExtraData", []), ("Unexpected", "field"),
        ):
            with self.subTest(field=field):
                self.assertEqual(self.verdict(jsonl({**self.row, field: invalid})), "blocked")
        for field in self.row:
            with self.subTest(missing=field):
                self.assertEqual(self.verdict(jsonl({k: v for k, v in self.row.items() if k != field})), "blocked")

    def test_coordinates_and_multiple_mismatches(self):
        for field, value in (("file", str(gate.FIXTURE)), ("file", "/other/" + str(gate.FIXTURE)),
                             ("file", str(self.path.parent) + "/../agent-hardening/models.schema.json"),
                             ("line", 2969), ("line", "2970")):
            row = copy.deepcopy(self.row)
            row["SourceMetadata"]["Data"]["Filesystem"][field] = value
            self.assertEqual(self.verdict(jsonl(row)), "blocked")
        self.assertEqual(self.verdict(jsonl({**self.row, "SourceType": 1, "Verified": True})), "blocked")

    def test_exit_and_report_must_agree(self):
        finding = jsonl(self.row)
        for status in (0, 1, 2, 182, -9):
            self.assertEqual(self.verdict(finding, status), "blocked")
        for status in (183, 1, -9):
            self.assertEqual(self.verdict(b"", status), "blocked")
        self.assertEqual(self.verdict(None, 0), "blocked")
        self.assertEqual(self.verdict(b" \n", 0), "blocked")
        other = jsonl({**self.row, "Verified": True})
        for report in (finding * 2, finding + other, other + finding):
            self.assertEqual(self.verdict(report), "blocked")

    def test_malformed_output(self):
        finding = jsonl(self.row)
        for report in (b"\xff\n", b"null\n", b"[]\n", b"{}\n", finding[:-1],
                       finding[:-2] + b',"Verified":false}\n', b"junk\n" + finding,
                       finding.replace(b'"line": 2970', b'"line":NaN'),
                       finding.replace(b'"line": 2970', b'"line":0,"line":2970')):
            self.assertEqual(self.verdict(report), "blocked")

    def test_runner_validates_file_and_discards_output(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, "Popen") as popen:
            tree = Path(tmp).resolve()
            fixture = tree / gate.FIXTURE
            fixture.parent.mkdir(parents=True)
            shutil.copyfile(self.path, fixture)
            child = popen.return_value.__enter__.return_value

            def run(report, status):
                child.stdout = io.BytesIO(report)
                child.wait.return_value = status
                return gate.run("/pinned/scanner", tree)

            self.assertEqual(run(jsonl(record(fixture)), 183), "recognized public enum")
            expected_call = call(
                ["/pinned/scanner", "filesystem", str(tree), "--results=verified,unknown",
                 "--fail", "--fail-on-scan-errors", "--no-update", "--json"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
            self.assertTrue(popen.call_args_list == [expected_call])
            child.stdout = io.BytesIO(jsonl({**record(fixture), "Raw": "synthetic-example-42"}))
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                self.assertNotEqual(gate.main(["/pinned/scanner", str(tree)]), 0)
            self.assertTrue(output.getvalue() == "TruffleHog event tree: blocked\n")
            self.assertEqual(run(b"x" * (gate.MAX_REPORT + 20), 183), "blocked")
            self.assertEqual(child.stdout.read(), b"")
            fixture.write_bytes(b"{}")
            self.assertEqual(run(jsonl(record(fixture)), 183), "blocked")
            self.assertEqual(run(b"", 0), "blocked")
            fixture.unlink()
            fixture.symlink_to(self.path)
            self.assertEqual(run(jsonl(record(fixture)), 183), "blocked")
            fixture.unlink()
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertNotEqual(gate.main(["/pinned/scanner", str(tree)]), 0)

    def test_launch_error_is_redacted(self):
        output = io.StringIO()
        with patch.object(subprocess, "Popen", side_effect=OSError("private diagnostic")), \
                redirect_stdout(output), redirect_stderr(output):
            self.assertNotEqual(gate.main(["/missing", str(ROOT)]), 0)
        self.assertEqual(output.getvalue(), "TruffleHog event tree: blocked\n")


if __name__ == "__main__":
    unittest.main()
