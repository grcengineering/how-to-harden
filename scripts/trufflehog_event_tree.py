"""Gate the pinned v3.100.0 filesystem scan. Never log the scanner's report."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path


# models.dev public enumeration, vendored with provenance in the adjacent README.
# The detector reports the last path component of the enum member on this line.
FIXTURE = Path("tests/fixtures/agent-hardening/models.schema.json")
FILE_SHA256 = "fc1d371a407080cfd19511ea53155abf4a5f73951ed555c4c681074e32861a51"
RAW_SHA256 = "e7011658b00b41d313d7255fbffc11ca9e98eac04d1ba8b86d5d6ca9298a87f1"
FINDINGS_EXIT = 183
MAX_REPORT = 64 * 1024  # At most one JSONL record can qualify.


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def invalid_number(_):
    raise ValueError("unexpected JSON number")


def matches_public_enum(row, fixture):
    if not isinstance(row, dict):
        return False
    raw = row.get("Raw")
    if not isinstance(raw, str) or hashlib.sha256(raw.encode("utf-8")).hexdigest() != RAW_SHA256:
        return False
    # In production --results=verified,unknown is mandatory. An emitted
    # Verified:false row can only qualify from its unknown result class.
    if row.get("Verified") is not False or row.get("VerificationFromCache") is not False:
        return False
    expected = {
        "SourceMetadata": {"Data": {"Filesystem": {"file": str(fixture), "line": 2970}}},
        "SourceID": 1,
        "SourceType": 15,
        "SourceName": "trufflehog - filesystem",
        "DetectorType": 9,
        "DetectorName": "Gitlab",
        "DetectorDescription": (
            "GitLab is a web-based DevOps lifecycle tool that provides a Git repository manager "
            "providing wiki, issue-tracking, and CI/CD pipeline features. GitLab API tokens can "
            "be used to access and modify repository data and other resources."
        ),
        "DecoderName": "PLAIN",
        "Verified": False,
        "VerificationFromCache": False,
        "Raw": raw,
        "RawV2": raw + "https://gitlab.com",
        "Redacted": "",
        "ExtraData": {"version": "1", "rotation_guide": "https://howtorotate.com/docs/tutorials/gitlab/"},
        "StructuredData": None,
        "SecretParts": {"host": "https://gitlab.com", "key": raw},
    }
    if "VerificationError" in row:
        error = row["VerificationError"]
        if not isinstance(error, str) or not error:
            return False
        expected["VerificationError"] = error
    # JSON booleans compare equal to 0/1 in Python.
    return type(row.get("SourceID")) is int and row == expected


def decide(fixture, status, report):
    """Classify the scanner exit and bounded report after checking the fixture."""
    if status == 0 and report == b"":
        return "clean"
    if status != FINDINGS_EXIT or not report or not report.endswith(b"\n") or report.count(b"\n") != 1:
        return "blocked"
    try:
        row = json.loads(report.decode("utf-8"), object_pairs_hook=unique_keys,
                         parse_float=invalid_number, parse_constant=invalid_number)
        if matches_public_enum(row, fixture):
            return "recognized public enum"
    except (ValueError, RecursionError):
        pass
    return "blocked"


def run(scanner, tree):
    tree = tree.resolve(strict=True)
    command = [scanner, "filesystem", str(tree), "--results=verified,unknown", "--fail",
               "--fail-on-scan-errors", "--no-update", "--json"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        report = child.stdout.read(MAX_REPORT + 1)
        if len(report) > MAX_REPORT:
            report = None
            while child.stdout.read(MAX_REPORT):
                pass  # Drain without buffering or interrupting the scan.
        status = child.wait()
    # The exporter supplies a private, immutable regular-file tree. Reject a
    # missing, relocated, symlinked or drifted fixture, even on a clean report.
    fixture = tree / FIXTURE
    if (fixture.resolve(strict=True) != fixture or not fixture.is_file()
            or hashlib.sha256(fixture.read_bytes()).hexdigest() != FILE_SHA256):
        return "blocked"
    return decide(fixture, status, report)


def main(args):
    try:
        scanner, tree = args
        verdict = run(scanner, Path(tree))
    except (OSError, ValueError, RuntimeError):
        verdict = "blocked"
    print("TruffleHog event tree:", verdict)
    return int(verdict == "blocked")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
