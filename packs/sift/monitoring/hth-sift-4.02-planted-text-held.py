#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-4.2
#   guide: https://howtoharden.com/guides/sift/#sift/tm-4-2/monitor-sift-4-2-planted-text-held
#   profile: L2
#   mode: read-only
#   requires: Python 3.11+, an approval file and the ZIP from control 4.2
# Source (reviewed 2027-01-01): https://developers.sift.com/docs/curl/privacy-rights-api/overview
# HTH Guide Excerpt: begin monitor-sift-4-2-planted-text-held
"""Look for planted test text in the copy of a test user's data that Sift returns.

Usage: check.py approval.json access_data.zip
approval: {"user_id": "hth-test-user-1", "planted": ["hth-title-7f3a", "hth-query-91bc", ...]}
Plant unique text in the title, address and fields of test pages before you ask
for the copy. Nothing is unpacked to disk and nothing found is printed.
PASS: the copy names the test user and holds none of the planted text.
FAIL: counts how many planted texts Sift holds.
UNKNOWN: not a readable ZIP, or the test user's ID is not in it.
Sift does not document the contents, so a pass covers only what it returned.
"""
import json
import sys
import zipfile
import zlib
from datetime import datetime
from urllib.parse import unquote_to_bytes

MAX_BYTES = 200_000_000


def assess(approval, path):
    planted = approval["planted"]
    if type(planted) is not list or not planted or not all(isinstance(p, str) and len(p) >= 8 for p in planted):
        return "UNKNOWN", []
    held, known = set(), False
    with zipfile.ZipFile(path) as archive:
        files = [f for f in archive.infolist() if not f.is_dir()]
        if sum(f.file_size for f in files) > MAX_BYTES:
            return "UNKNOWN", ["archive too large"]
        for file in files:
            if file.filename.lower().endswith((".zip", ".gz")):
                return "UNKNOWN", ["archive holds another archive"]
            text = (file.filename + "\n").encode() + archive.read(file)
            # Cover percent-encoded addresses as well as plain text.
            text = (text + b"\n" + unquote_to_bytes(text)).lower()
            known |= approval["user_id"].lower().encode() in text
            held |= {p for p in planted if p.lower().encode() in text}
    if held:
        return "FAIL", [f"planted texts held: {len(held)} of {len(planted)}"]
    return ("PASS" if known else "UNKNOWN"), []


def main():
    try:
        if len(sys.argv) != 3:
            raise ValueError("expected the approval file and the ZIP")
        with open(sys.argv[1], encoding="utf-8") as stream:
            verdict, notes = assess(json.load(stream), sys.argv[2])
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, NotImplementedError,
            zipfile.BadZipFile, zlib.error):
        verdict, notes = "UNKNOWN", []
    print(verdict)
    for note in sorted(set(notes)):
        print("  " + note)
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
# HTH Guide Excerpt: end monitor-sift-4-2-planted-text-held
