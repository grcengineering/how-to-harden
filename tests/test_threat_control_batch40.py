# hth-covers: packs/sift/monitoring
"""Sift monitoring checks, exercised offline with synthetic captures."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}
FIXTURES = json.loads((ROOT / "tests/fixtures/threat-control-sift.json").read_text())
BEACON = "https://hexagon-analytics.com/images/a1.gif?"


def script(key):
    number, _, slug = key.removeprefix("monitor-sift-").partition("-")
    minor, _, slug = slug.partition("-")
    return ROOT / f"packs/sift/monitoring/hth-sift-{number}.{int(minor):02d}-{slug}.py"


class SiftObservations(unittest.TestCase):
    def verdict(self, key, expected, capture, approval=None, notes=None):
        with tempfile.TemporaryDirectory() as temp:
            baseline = Path(temp) / "approval.json"
            baseline.write_text(json.dumps(approval or FIXTURES[key]["approval"]))
            result = subprocess.run([sys.executable, str(script(key)), str(baseline)],
                                    input=json.dumps(capture), capture_output=True, text=True, timeout=10)
        lines = result.stdout.splitlines()
        self.assertEqual((result.returncode, lines[0], result.stderr), (EXIT[expected], expected, ""))
        if notes is not None:
            self.assertEqual([line.strip() for line in lines[1:]], notes)
        return result.stdout

    def case(self, short):
        key = next(k for k in FIXTURES if k.startswith(f"monitor-sift-{short}-"))
        return key, copy.deepcopy(FIXTURES[key]["capture"])

    def test_reciprocal_ids_and_time_window(self):
        model = yaml.safe_load((ROOT / "docs/_data/threat_control_models/sift.yml").read_text())
        linked = {c["monitoring"]["technique"] for c in model["controls"].values() if c["monitoring"]["status"] == "pack"}
        self.assertEqual(linked, set(FIXTURES))
        for key, fixture in FIXTURES.items():
            if "review_at" not in fixture["approval"]:
                continue
            with self.subTest(key):
                self.verdict(key, "PASS", fixture["capture"], notes=[])
                for change in ({"review_at": "2027-02-01T12:00:00Z"}, {"review_at": "2026-12-31T12:00:00Z"},
                               {"review_at": "2027-01-01"}, {"max_age_hours": True}, {"max_age_hours": 0}):
                    self.verdict(key, "UNKNOWN", fixture["capture"], {**fixture["approval"], **change})
                for broken in ({}, [], None, {"log": {"entries": []}}, {"data": []}):
                    self.verdict(key, "UNKNOWN", broken)

    def test_pages(self):
        key, capture = self.case("1-1")
        capture["pages"][1]["har"]["log"]["entries"].append(
            {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": "https://cdn.sift.com/s.js"}})
        self.verdict(key, "FAIL", capture, notes=["/chat"])
        key, capture = self.case("1-1")
        self.verdict(key, "UNKNOWN", {"pages": capture["pages"][:1]})
        capture["pages"][1]["har"]["log"]["entries"][0]["request"]["url"] = "https://shop.example/login"
        self.verdict(key, "UNKNOWN", capture)

    def test_page_text(self):
        for query, note in (("t=Chat%3A%20divorce", "t (page title)"),
                            ("u=https%3A%2F%2Fshop.example%2Fchat", "u (page address)"),
                            ("u=https%3A%2F%2Fshop.example%2Fsignup%3Fq%3Dsecret", "u (page address)"),
                            ("u=https%3A%2F%2Fshop.example%2Fsignup%23secret", "u (page address)"),
                            ("rf=https%3A%2F%2Fshop.example%2Fchat%2F42", "rf (referrer)")):
            key, capture = self.case("1-2")
            capture["log"]["entries"][-1]["request"]["url"] = BEACON + query
            shown = self.verdict(key, "FAIL", capture, notes=[note])
            self.assertNotIn("secret", shown)
            self.assertNotIn("divorce", shown)
        key, capture = self.case("1-2")
        capture["log"]["entries"].pop()
        self.verdict(key, "UNKNOWN", capture)

    def test_web_fields(self):
        key, capture = self.case("1-3")
        capture["log"]["entries"][-1]["request"]["url"] += "&t=secret&cf=1"
        shown = self.verdict(key, "FAIL", capture, notes=["unnamed field: cf", "unnamed field: t"])
        self.assertNotIn("secret", shown)
        for method, url in (("POST", BEACON), ("GET", "https://api3.siftscience.com/v3/x"), ("GET", "https://x.hexagon-analytics.com/new")):
            key, capture = self.case("1-3")
            capture["log"]["entries"][-1]["request"].update(method=method, url=url)
            self.verdict(key, "FAIL", capture)
        key, capture = self.case("1-3")
        capture["log"]["entries"][-1]["request"]["url"] = "https://nothexagon-analytics.com/images/a.gif?t=1"
        self.verdict(key, "UNKNOWN", capture)

    def test_mobile(self):
        key, capture = self.case("1-4")
        capture["data"][0]["ios_app_state"]["location"] = {"latitude": 1.5, "longitude": 2.5}
        capture["data"][1]["android_app_state"]["activity_class_name"] = "ChatWithDoctor"
        shown = self.verdict(key, "FAIL", capture, notes=["location data", "unapproved screen name"])
        self.assertNotIn("Doctor", shown)
        key, capture = self.case("1-4")
        self.verdict(key, "UNKNOWN", {"data": [{"time": 1798804500000, "user_id": "u1"}]})
        key, capture = self.case("1-5")
        capture["data"][0]["ios_device_properties"] = {"device_name": "Sam's phone"}
        self.verdict(key, "FAIL", capture, notes=["unnamed field: ios_device_properties.device_name"])

    def test_events(self):
        key, capture = self.case("1-6")
        capture["bodies"][1]["$items"][0]["$title"] = "x"
        self.verdict(key, "FAIL", capture, notes=["unnamed field: $create_order $items.$title"])
        key, capture = self.case("1-6")
        capture["bodies"][0]["$type"] = "$send_message"
        self.verdict(key, "FAIL", capture, notes=["unapproved event: $send_message"])
        key, capture = self.case("1-6")
        self.verdict(key, "UNKNOWN", {**capture, "bodies": capture["bodies"][:1]})

    def test_key_scope(self):
        key, capture = self.case("2-3")
        for status, expected in ((404, "FAIL"), (200, "FAIL"), (0, "UNKNOWN"), (500, "UNKNOWN")):
            capture["probes"][0]["http_status"] = status
            self.verdict(key, expected, capture)
        capture["probes"] = [{"key": "events-service", "http_status": 403}, {"key": "privacy-job", "http_status": 403}]
        self.verdict(key, "UNKNOWN", capture)
        self.verdict(key, "UNKNOWN", {**capture, "probes": capture["probes"][:1]})

    def test_script_version(self):
        key, capture = self.case("3-1")
        capture["log"]["entries"][1]["response"]["content"]["text"] += "x"
        self.verdict(key, "FAIL", capture, notes=["content differs from the pinned hash"])
        key, capture = self.case("3-1")
        capture["log"]["entries"][1]["request"]["url"] = "https://cdn.sift.com/s.js"
        self.verdict(key, "FAIL", capture, notes=["other script: /s.js"])
        key, capture = self.case("3-1")
        del capture["log"]["entries"][1]["response"]["content"]["text"]
        self.verdict(key, "UNKNOWN", capture)
        self.verdict(key, "UNKNOWN", self.case("3-1")[1], {**FIXTURES[key]["approval"], "integrity": "sha256-AAAA"})

    def test_webhook_rejection(self):
        key, capture = self.case("3-2")
        for status, expected in ((200, "FAIL"), (204, "FAIL"), (0, "UNKNOWN"), (404, "UNKNOWN"), (500, "UNKNOWN"), (403, "PASS")):
            capture["probes"][1]["http_status"] = status
            self.verdict(key, expected, capture)
        self.verdict(key, "UNKNOWN", {**capture, "probes": capture["probes"][:1]})

    def test_deletion_status(self):
        key, capture = self.case("4-1")
        rows = capture["response"]["requests"]
        for status, expected in (("FRAUDULENT", "FAIL"), ("ID_FAILURE", "FAIL"), ("LOCATION_UNKNOWN", "FAIL"),
                                 ("UNCHECKED", "UNKNOWN"), ("REVIEWING", "UNKNOWN"), ("NOT_IN_SIFT", "UNKNOWN"), ("NEW", "UNKNOWN")):
            rows[1]["request_status"] = status
            self.verdict(key, expected, capture, notes=sorted(["ACCEPT: 1", f"{status}: 1"]))
        capture["response"]["requests"] = rows[:1]
        self.verdict(key, "UNKNOWN", capture, notes=["ACCEPT: 1", "MISSING: 1"])

    def test_copy_held_by_sift(self):
        key, files = self.case("4-2")

        def check(expected, members, approval=None):
            with tempfile.TemporaryDirectory() as temp:
                baseline, archive = Path(temp) / "approval.json", Path(temp) / "copy.zip"
                baseline.write_text(json.dumps(approval or FIXTURES[key]["approval"]))
                if members is None:
                    archive.write_text("not a zip")
                else:
                    with zipfile.ZipFile(archive, "w") as out:
                        for name, text in members.items():
                            out.writestr(name, text)
                result = subprocess.run([sys.executable, str(script(key)), str(baseline), str(archive)],
                                        capture_output=True, text=True, timeout=10)
            self.assertEqual((result.returncode, result.stdout.split("\n")[0], result.stderr), (EXIT[expected], expected, ""))
            self.assertNotIn("7f3a", result.stdout)

        check("PASS", files)
        check("FAIL", {**files, "pages.csv": "title\nChat: HTH-TITLE-7F3A"})
        check("FAIL", {**files, "pages.csv": "url\nhttps://x/?q=hth%2Dquery%2D91bc"})
        check("UNKNOWN", {"events.json": "{}"})
        check("UNKNOWN", {**files, "more.zip": "x"})
        check("UNKNOWN", {})
        check("UNKNOWN", None)
        check("UNKNOWN", files, {**FIXTURES[key]["approval"], "planted": ["short"]})

    def test_planted_text_sent(self):
        for change, note in (
            ({"url": BEACON + "zz=Chat%20HTH-title-7f3a"}, "address"),
            ({"url": BEACON + "u=https%253A%252F%252Fx%252F%253Fq%253Dhth%25252Dquery%25252D91bc"}, None),
            ({"url": BEACON + "u=https%3A%2F%2Fx%2F%3Fq%3Dhth%252Dquery%252D91bc"}, "address"),
            ({"headers": [{"name": "Referer", "value": "https://shop.example/?q=hth-query-91bc"}]}, "header"),
            ({"postData": {"text": "{\"a\": \"hth-title-7f3a\"}"}}, "body"),
        ):
            key, capture = self.case("5-1")
            capture["log"]["entries"][-1]["request"].update(change)
            if note is None:  # three rounds of encoding are beyond what the check claims to undo
                self.verdict(key, "PASS", capture)
            else:
                self.verdict(key, "FAIL", capture, notes=["planted text in a Sift request " + note])
        key, capture = self.case("5-1")
        self.verdict(key, "UNKNOWN", {"log": {"entries": capture["log"]["entries"][1:]}})
        self.verdict(key, "UNKNOWN", {"log": {"entries": capture["log"]["entries"][:2]}})


if __name__ == "__main__":
    unittest.main()
