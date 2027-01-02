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
UNKNOWN: not a readable ZIP, it holds another archive (found by content, not by
name), or the test user's ID is not in it. UTF-16 files are read, and text is
also searched after percent-encoding and JSON escapes such as \\u002d are undone.
Sift does not document the contents, so a pass covers only what it returned.
"""
import json
import re
import sys
import zipfile
import zlib
from urllib.parse import unquote_to_bytes

MAX_BYTES = 200_000_000
# First bytes of archive and compression formats: zip, gzip, 7z, bzip2, xz, rar, zstd.
ARCHIVE_MAGIC = (b"PK\x03\x04", b"PK\x05\x06", b"\x1f\x8b", b"7z\xbc\xaf\x27\x1c", b"BZh",
                 b"\xfd7zXZ\x00", b"Rar!\x1a\x07", b"\x28\xb5\x2f\xfd")
ARCHIVE_NAMES = (".zip", ".gz", ".tgz", ".tar", ".7z", ".bz2", ".xz", ".rar", ".zst")
JSON_ESCAPE = re.compile(rb"\\u([0-9a-fA-F]{4})|\\([^u])")


def is_archive(name, data):
    # A tar file says "ustar" at offset 257.
    return name.lower().endswith(ARCHIVE_NAMES) or data.startswith(ARCHIVE_MAGIC) or data[257:262] == b"ustar"


def as_utf8(data):
    """UTF-16 and UTF-32 text (with a byte order mark) as UTF-8; anything else unchanged."""
    if data.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        return data.decode("utf-32").encode("utf-8")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16").encode("utf-8")
    return data


def unescape_json(data):
    """Undo JSON string escapes such as \\u002d and \\/ without parsing the file."""
    return JSON_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)).encode("utf-8", "surrogatepass")
                           if m.group(1) else m.group(2), data)


def assess(approval, path):
    planted = approval["planted"]
    if type(planted) is not list or not planted or not all(isinstance(p, str) and len(p) >= 8 for p in planted):
        return "UNKNOWN", []
    held, known, nested = set(), False, False
    with zipfile.ZipFile(path) as archive:
        files = [f for f in archive.infolist() if not f.is_dir()]
        if sum(f.file_size for f in files) > MAX_BYTES:
            return "UNKNOWN", ["archive too large"]
        for file in files:
            data = archive.read(file)
            # An archive inside cannot be read, but it must not hide planted text in later files.
            if is_archive(file.filename, data):
                nested = True
                continue
            text = (file.filename + "\n").encode() + as_utf8(data)
            # Cover JSON escapes and percent-encoded addresses as well as plain text.
            text = text + b"\n" + unescape_json(text)
            text = (text + b"\n" + unquote_to_bytes(text)).lower()
            known |= approval["user_id"].lower().encode() in text
            held |= {p for p in planted if p.lower().encode() in text}
    if held:
        return "FAIL", [f"planted texts held: {len(held)} of {len(planted)}"]
    if nested:
        return "UNKNOWN", ["archive holds another archive"]
    return ("PASS" if known else "UNKNOWN"), []


def main():
    try:
        if len(sys.argv) != 3:
            raise ValueError("expected the approval file and the ZIP")
        with open(sys.argv[1], encoding="utf-8") as stream:
            verdict, notes = assess(json.load(stream), sys.argv[2])
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, NotImplementedError,
            UnicodeError, zipfile.BadZipFile, zlib.error):
        verdict, notes = "UNKNOWN", []
    print(verdict)
    for note in sorted(set(notes)):
        print("  " + note)
    return {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
# HTH Guide Excerpt: end monitor-sift-4-2-planted-text-held
