# hth-covers: packs/sift/monitoring
"""Sift monitoring checks, exercised offline with synthetic captures."""
import copy
import importlib.util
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
NOW = "2027-01-01T13:00:00Z"  # the fixtures' review_at is 2027-01-01T12:00:00Z


def script(key):
    number, _, slug = key.removeprefix("monitor-sift-").partition("-")
    minor, _, slug = slug.partition("-")
    return ROOT / f"packs/sift/monitoring/hth-sift-{number}.{int(minor):02d}-{slug}.py"


class SiftObservations(unittest.TestCase):
    def verdict(self, key, expected, capture, approval=None, notes=None, now=NOW):
        with tempfile.TemporaryDirectory() as temp:
            baseline = Path(temp) / "approval.json"
            baseline.write_text(json.dumps(approval or FIXTURES[key]["approval"]))
            clock = ["--now", now] if now else []
            result = subprocess.run([sys.executable, str(script(key)), str(baseline), *clock],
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
                # P6: the approval itself goes stale by the clock, not only against the capture.
                self.verdict(key, "UNKNOWN", fixture["capture"], now="2027-01-02T12:00:01Z")
                self.verdict(key, "UNKNOWN", fixture["capture"], now="2027-01-01T11:59:59Z")
                self.verdict(key, "UNKNOWN", fixture["capture"], now=None)  # the real clock is later
                self.verdict(key, "UNKNOWN", fixture["capture"], now="not a time")

    def test_old_approval_and_old_capture(self):
        """P6: a 2020 capture paired with a 2020 approval file must not pass."""
        key, capture = self.case("3-2")
        capture["captured_at"] = "2020-01-01T11:55:00Z"
        old = {**FIXTURES[key]["approval"], "review_at": "2020-01-01T12:00:00Z"}
        self.verdict(key, "PASS", capture, old, now="2020-01-01T13:00:00Z")
        self.verdict(key, "UNKNOWN", capture, old, now=None)

    def test_pages(self):
        key, capture = self.case("1-1")
        capture["pages"][1]["har"]["log"]["entries"].append(
            {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": "https://cdn.sift.com/s.js"}})
        self.verdict(key, "FAIL", capture, notes=["/chat"])
        # COD-410: a trailing dot names the same Sift host.
        key, capture = self.case("1-1")
        capture["pages"][1]["har"]["log"]["entries"].append(
            {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": "https://hexagon-analytics.com./images/a1.gif?bk=1"}})
        self.verdict(key, "FAIL", capture, notes=["/chat"])
        # One-pass sweep: other ways a browser writes the same Sift host.
        for url in ("https://hexagon%2Danalytics.com/images/a1.gif?bk=1", "https://hexagon-analytics\u3002com/images/a1.gif?bk=1",
                    "https://hexagon-analytics.com../images/a1.gif?bk=1", "https://\uff48exagon-analytics.com/images/a1.gif?bk=1"):
            key, capture = self.case("1-1")
            capture["pages"][1]["har"]["log"]["entries"].append(
                {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": url}})
            with self.subTest(url=url):
                self.verdict(key, "FAIL", capture, notes=["/chat"])
        # COD-417: a backslash, an ignored format character, or a login that hides the real host.
        for url in ("https://hexagon-analytics.com\\images\\a1.gif?bk=1", "https://hexagon-analytics.com\\@evil.example/images/a1.gif",
                    "https://sift\u00ad.com/x", "https://sift%E2%80%8B.com/x", "https://sift\ufeff.com/x"):
            key, capture = self.case("1-1")
            capture["pages"][1]["har"]["log"]["entries"].append(
                {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": url}})
            with self.subTest(url=url):
                self.verdict(key, "FAIL", capture, notes=["/chat"])
        # COD-418: other slash counts, and characters browsers ignore that Python's IDNA keeps.
        for url in ("https:/hexagon-analytics.com/images/a1.gif", "https:///hexagon-analytics.com/images/a1.gif",
                    "https://\\cdn.sift.com/js/s.js", "https://sift\u2062.com/x", "https://sift\u180e.com/x",
                    "https://sift\U000e0100.com/x", "https://sift%E2%81%A2.com/x",
                    # COD-419: a bracket that breaks Python's parser, scheme-relative, and no scheme.
                    "https://cdn.sift.com]/js/s.js", "https://[bad", "//hexagon-analytics.com./images/a1.gif",
                    "//sift\u2062.com/js/s.js", "\\\\cdn.sift.com/js/s.js", "hexagon-analytics.com/images/a1.gif"):
            key, capture = self.case("1-1")
            capture["pages"][1]["har"]["log"]["entries"].append(
                {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": url}})
            with self.subTest(url=url):
                self.verdict(key, "FAIL", capture, notes=["/chat"])
        # COD-419: a page without its own visit does not hide a Sift contact on another page.
        key, capture = self.case("1-1")
        capture["pages"][1]["har"]["log"]["entries"].append(
            {"startedDateTime": "2027-01-01T11:55:00Z", "request": {"url": "https://cdn.sift.com/s.js"}})
        capture["pages"][0]["har"]["log"]["entries"] = [
            e for e in capture["pages"][0]["har"]["log"]["entries"] if "shop.example" not in e["request"]["url"]]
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
        # P4: a query name, a login in the address, and a repeated field that hides an earlier one.
        for query, note in (("u=https%3A%2F%2Fshop.example%2Fsignup%3Freset-token-SECRET123", "u (page address)"),
                            ("u=https%3A%2F%2Fshop.example%2Fsignup%3Fsecret%3D", "u (page address)"),
                            ("u=https%3A%2F%2Fsam%3Ahunter2%40shop.example%2Fsignup", "u (page address)"),
                            ("t=Chat%3A%20divorce&t=Sign%20up", "t (page title)"),
                            ("u=https%3A%2F%2Fshop.example%2Fchat&u=https%3A%2F%2Fshop.example%2Fsignup", "u (page address)")):
            key, capture = self.case("1-2")
            capture["log"]["entries"][-1]["request"]["url"] = BEACON + "bk=k&" + query
            shown = self.verdict(key, "FAIL", capture, notes=[note])
            for word in ("SECRET", "secret", "hunter2", "divorce"):
                self.assertNotIn(word, shown)
        # An approved query name with a blank value passes.
        key, capture = self.case("1-2")
        capture["log"]["entries"][-1]["request"]["url"] = BEACON + "t=Sign%20up&u=https%3A%2F%2Fshop.example%2Fsignup%3Fplan%3D"
        self.verdict(key, "FAIL", capture, notes=["u (page address)"])
        self.verdict(key, "PASS", capture, {**FIXTURES[key]["approval"], "query_names": ["plan"]}, notes=[])
        self.verdict(key, "UNKNOWN", capture, {**FIXTURES[key]["approval"], "query_names": "plan"})
        key, capture = self.case("1-2")
        capture["log"]["entries"].pop()
        self.verdict(key, "UNKNOWN", capture)
        # COD-410: a beacon to the same host written with a trailing dot is read too.
        key, capture = self.case("1-2")
        entry = copy.deepcopy(capture["log"]["entries"][-1])
        entry["request"]["url"] = "https://hexagon-analytics.com./images/a2.gif?t=Chat%3A%20divorce"
        capture["log"]["entries"].append(entry)
        self.verdict(key, "FAIL", capture, notes=["address a browser would not record"])
        # One-pass sweep: ';' separates fields too, and an encoded host is still Sift's.
        for url, note in ((BEACON + "bk=k;t=Chat%3A%20divorce", ["t (page title)"]),
                          ("https://hexagon%2Danalytics.com/images/a2.gif?t=Chat%3A%20divorce",
                           ["address a browser would not record"])):
            key, capture = self.case("1-2")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"]["url"] = url
            capture["log"]["entries"].append(entry)
            with self.subTest(url=url):
                shown = self.verdict(key, "FAIL", capture, notes=note)
                self.assertNotIn("divorce", shown)
        # COD-417: every Sift request is read, whatever its path or spelling.
        for url, note in (("https://hexagon-analytics.com/images/a2.GIF?t=Chat%3A%20divorce", "t (page title)"),
                          ("https://hexagon-analytics.com/images/a2.gif;v=1?t=Chat%3A%20divorce", "t (page title)"),
                          ("https://hexagon-analytics.com/v2/collect?t=Chat%3A%20divorce", "t (page title)"),
                          ("https://hexagon-analytics.com\\images\\a2.gif?t=Chat%3A%20divorce", ["address a browser would not record"]),
                          ("https://sift\u00ad.com/x?t=Chat%3A%20divorce", ["address a browser would not record"]),
                          # COD-418: a page address with other slashes or another scheme is not clean.
                          (BEACON + "u=https%3A%2F%2F%2Fsignup", "u (page address)"),
                          (BEACON + "rf=javascript%3A%2F", "rf (referrer)"),
                          # COD-419: an address Python cannot parse, scheme-relative, and an encoded query name.
                          ("https://cdn.sift.com]/x?t=Chat%3A%20divorce", ["address a browser would not record"]),
                          ("//hexagon-analytics.com./images/a2.gif?t=Chat%3A%20divorce", ["address a browser would not record"]),
                          (BEACON + "u=https%3A%2F%2Fshop.example%2Fsignup%3F%2571%3D", "u (page address)"),
                          (BEACON + "rf=https%3A%2F%2Fshop.example%5Cchat%5Cdivorce", "rf (referrer)"),
                          (BEACON + "u=https%3A%2F%2F%40shop.example%2Fsignup", "u (page address)")):
            key, capture = self.case("1-2")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"]["url"] = url
            capture["log"]["entries"].append(entry)
            with self.subTest(url=url):
                shown = self.verdict(key, "FAIL", capture, notes=note if isinstance(note, list) else [note])
                self.assertNotIn("divorce", shown)
        # COD-418: a leak fails even with no page view beacon in the capture, or in a stale capture.
        key, capture = self.case("1-2")
        capture["log"]["entries"][-1]["request"]["url"] = "https://hexagon-analytics.com/v2/collect?t=Chat%3A%20divorce"
        self.verdict(key, "FAIL", capture, notes=["t (page title)"])
        key, capture = self.case("1-2")
        capture["log"]["entries"][-1]["request"]["url"] = BEACON + "t=Chat%3A%20divorce"
        self.verdict(key, "FAIL", capture, notes=["t (page title)"], now="2027-06-01T00:00:00Z")

    def test_web_fields(self):
        key, capture = self.case("1-3")
        capture["log"]["entries"][-1]["request"]["url"] += "&t=secret&cf=1"
        shown = self.verdict(key, "FAIL", capture, notes=["unnamed field: cf", "unnamed field: t"])
        self.assertNotIn("secret", shown)
        for method, url in (("POST", BEACON), ("GET", "https://api3.siftscience.com/v3/x"), ("GET", "https://x.hexagon-analytics.com/new"),
                            ("GET", "https://api3.siftscience.com/images/a1.gif?bk=k"),
                            ("GET", "https://x.hexagon-analytics.com/images/a1.gif?bk=k"),
                            ("GET", "https://hexagon-analytics.com/a1.gif?bk=k"),
                            ("GET", "https://hexagon-analytics.com/images/x/a1.gif?bk=k"),
                            ("GET", "https://evil.sift.com/x.gif?bk=k"),
                            ("GET", "https://hexagon-analytics.com/images/sam%40example.com.gif?bk=k")):
            key, capture = self.case("1-3")
            capture["log"]["entries"][-1]["request"].update(method=method, url=url)
            self.verdict(key, "FAIL", capture)
        # Only a GET of the pinned script passes; any other cdn.sift.com request fails,
        # as the 1.3 filter refuses it (COD-403 round 1).
        for method, url in (("GET", "https://cdn.sift.com/collect/sam-example-com"),
                            ("GET", "https://cdn.sift.com/js/s.js"),
                            ("GET", "http://cdn.sift.com/js/s-122.js"),
                            ("GET", "https://cdn.sift.com:8443/js/s-122.js"),
                            ("GET", "https://cdn.sift.com/js/s-122.js/extra"),
                            ("POST", "https://cdn.sift.com/js/s-122.js")):
            key, capture = self.case("1-3")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"].update(method=method, url=url)
            capture["log"]["entries"].insert(-1, entry)
            with self.subTest(method=method, url=url):
                self.verdict(key, "FAIL", capture)
        # COD-410: trailing-dot Sift hosts are Sift requests, and not the approved beacon or script.
        for url in ("https://hexagon-analytics.com./images/a2.gif?bk=1&secret=x",
                    "https://cdn.sift.com./js/s-122.js", "https://api3.siftscience.com./v3/x"):
            key, capture = self.case("1-3")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"]["url"] = url
            capture["log"]["entries"].insert(-1, entry)
            with self.subTest(url=url):
                self.verdict(key, "FAIL", capture)
        # One-pass sweep: scheme, port, userinfo, case of the beacon host; encoded, international
        # and repeated-dot spellings of a Sift host; ';' as a field separator.
        for url in ("http://hexagon-analytics.com/images/a2.gif?bk=1", "https://hexagon-analytics.com:8443/images/a2.gif?bk=1",
                    "https://hexagon-analytics.com:443/images/a2.gif?bk=1", "https://u:p@hexagon-analytics.com/images/a2.gif?bk=1",
                    "https://HEXAGON-ANALYTICS.COM/images/a2.gif?bk=1",
                    "https://hexagon-analytics.com../images/a2.gif?bk=1", "https://hexagon%2Danalytics.com/images/a2.gif?bk=1",
                    "https://hexagon-analytics\u3002com/images/a2.gif?bk=1", "https://hexagon-analytics.com%2E/images/a2.gif?bk=1",
                    "https://\uff48exagon-analytics.com/images/a2.gif?bk=1",
                    "https://hexagon-analytics.com/images/a2.gif?bk=1;secret=x",
                    # COD-417: a fragment, a backslash, and ignored format characters in the host.
                    "https://hexagon-analytics.com/images/a2.gif?bk=1#secret=x",
                    "https://hexagon-analytics.com\\images\\a2.gif?bk=1&secret=x",
                    "https://hexagon-analytics\u00ad.com/images/a2.gif?bk=1", "https://sift%E2%80%8B.com/x",
                    "https://sift\ufeff.com/x",
                    # COD-418: other slash counts, more ignored characters, and beacons that carry only
                    # named fields but are written in a form no browser records.
                    "https:/hexagon-analytics.com/images/a1.gif?bk=1&t=secret",
                    "https:///hexagon-analytics.com/images/a1.gif?bk=1&t=secret", "https://\\cdn.sift.com/js/s.js",
                    "https://sift\u2062.com/x", "https://sift\u180e.com/x", "https://sift\U000e0100.com/x",
                    "https://hexagon-analytics.com\\images\\a1.gif?bk=1", " https://hexagon-analytics.com/images/a1.gif?bk=1",
                    "https://hexagon-analytics.com/images/a1.gif\t?bk=1", "https://hexagon-analytics.com/images/a1.gif?bk=1#",
                    # COD-419: a bracket, scheme-relative, no scheme, and an encoded field name.
                    "https://cdn.sift.com]/js/s.js", "https://[bad", "//hexagon-analytics.com./images/a2.gif?bk=1",
                    "hexagon-analytics.com/images/a2.gif?bk=1", "https://hexagon-analytics.com/images/a1.gif?%62k=k"):
            key, capture = self.case("1-3")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"]["url"] = url
            capture["log"]["entries"].insert(-1, entry)
            with self.subTest(url=url):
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
        # P12: other names for a position.
        for name in ("lat", "lng", "gps", "coordinates", "geolocation", "lastKnownLocation"):
            key, capture = self.case("1-4")
            capture["data"][0]["ios_app_state"][name] = 1.5
            self.verdict(key, "FAIL", capture, notes=["location data"])
        key, capture = self.case("1-4")
        self.verdict(key, "UNKNOWN", {"data": [{"time": 1798804500000, "user_id": "u1"}]})
        key, capture = self.case("1-5")
        capture["data"][0]["ios_device_properties"] = {"device_name": "Sam's phone"}
        self.verdict(key, "FAIL", capture, notes=["unnamed field: ios_device_properties.device_name"])
        # P1: a key holding a dot, an empty key, and an unnamed key holding an empty value.
        for planted, note in (({"ios_app_state.sdk_version": "Sam's secret"}, 'unnamed field: "ios_app_state.sdk_version"'),
                              ({"": {"user_id": "secret"}}, 'unnamed field: "".user_id'),
                              ({"device_name": {}}, "unnamed field: device_name.(empty)"),
                              ({"contacts": []}, "unnamed field: contacts.(empty)")):
            key, capture = self.case("1-5")
            capture["data"][0].update(planted)
            shown = self.verdict(key, "FAIL", capture, notes=[note])
            self.assertNotIn("secret", shown)
        key, capture = self.case("1-5")
        capture["data"][0]["ios_app_state"]["window_root_view_controller_titles"] = []
        self.verdict(key, "PASS", capture, notes=[])
        self.verdict(key, "UNKNOWN", {"data": {"time": 1}})

    def test_events(self):
        key, capture = self.case("1-6")
        capture["bodies"][1]["$items"][0]["$title"] = "x"
        self.verdict(key, "FAIL", capture, notes=["unnamed field: $create_order $items.$title"])
        key, capture = self.case("1-6")
        capture["bodies"][0]["$type"] = "$send_message"
        self.verdict(key, "FAIL", capture, notes=["unapproved event: $send_message"])
        key, capture = self.case("1-6")
        self.verdict(key, "UNKNOWN", {**capture, "bodies": capture["bodies"][:1]})
        # P1: a top-level key that spells a nested name, or an empty key, is not that name.
        for planted, note in (({"$items.$item_id": "Sam Smith, 1 Main St"}, 'unnamed field: $create_order "$items.$item_id"'),
                              ({"": {"$user_id": "sam@example.com"}}, 'unnamed field: $create_order "".$user_id')):
            key, capture = self.case("1-6")
            capture["bodies"][1].update(planted)
            shown = self.verdict(key, "FAIL", capture, notes=[note])
            self.assertNotIn("Sam", shown)
        key, capture = self.case("1-6")
        capture["bodies"][1]["$items"].append({})
        self.verdict(key, "PASS", capture, notes=[])
        # P14: a capture that still holds the key is not evidence to keep.
        key, capture = self.case("1-6")
        capture["bodies"][0]["$api_key"] = "FAKE-live-key-0000"
        shown = self.verdict(key, "UNKNOWN", capture)
        self.assertNotIn("FAKE", shown)
        # COD-419: a key left in one body does not hide an unnamed field in another.
        capture["bodies"][1]["secret_note"] = "x"
        shown = self.verdict(key, "FAIL", capture)
        self.assertIn("capture holds a key", shown)
        self.assertNotIn("FAKE", shown)

    def test_key_scope(self):
        key, capture = self.case("2-3")
        for status, expected in ((404, "FAIL"), (200, "FAIL"), (0, "UNKNOWN"), (500, "UNKNOWN")):
            capture["probes"][0]["http_status"] = status
            self.verdict(key, expected, capture)
        capture["probes"] = [{"key": "events-service", "http_status": 403}, {"key": "privacy-job", "http_status": 403}]
        self.verdict(key, "UNKNOWN", capture)
        self.verdict(key, "UNKNOWN", {**capture, "probes": capture["probes"][:1]})
        # P7: a later row cannot hide an earlier failure; a repeat alone proves nothing.
        key, capture = self.case("2-3")
        capture["probes"][:1] = [{"key": "events-service", "http_status": 200}, {"key": "events-service", "http_status": 403}]
        self.verdict(key, "FAIL", capture, notes=["can reach user records: events-service"])
        capture["probes"][0]["http_status"] = 403
        self.verdict(key, "UNKNOWN", capture)

    def test_script_version(self):
        key, capture = self.case("3-1")
        capture["log"]["entries"][1]["response"]["content"]["text"] += "x"
        self.verdict(key, "FAIL", capture, notes=["content differs from the pinned hash"])
        key, capture = self.case("3-1")
        capture["log"]["entries"][1]["request"]["url"] = "https://cdn.sift.com/s.js"
        self.verdict(key, "FAIL", capture, notes=["other script: /s.js"])
        # COD-418: a tampered copy fails even after an earlier load that could not be read.
        key, capture = self.case("3-1")
        unread = copy.deepcopy(capture["log"]["entries"][1])
        unread["response"]["status"] = 304
        del unread["response"]["content"]["text"]
        capture["log"]["entries"][1]["response"]["content"]["text"] += "x"
        capture["log"]["entries"].insert(1, unread)
        self.verdict(key, "FAIL", capture, notes=["content differs from the pinned hash"])
        key, capture = self.case("3-1")
        del capture["log"]["entries"][1]["response"]["content"]["text"]
        self.verdict(key, "UNKNOWN", capture)
        self.verdict(key, "UNKNOWN", self.case("3-1")[1], {**FIXTURES[key]["approval"], "integrity": "sha256-AAAA"})
        # P16: an approval that names the unversioned s.js cannot be a pin.
        key, capture = self.case("3-1")
        capture["log"]["entries"][1]["request"]["url"] = "https://cdn.sift.com/s.js"
        self.verdict(key, "UNKNOWN", capture, {**FIXTURES[key]["approval"], "script": "https://cdn.sift.com/s.js"})
        # COD-410: a second script load from the same host written with a trailing dot.
        key, capture = self.case("3-1")
        entry = copy.deepcopy(capture["log"]["entries"][1])
        entry["request"]["url"] = "https://cdn.sift.com./js/s.js"
        capture["log"]["entries"].insert(2, entry)
        self.verdict(key, "FAIL", capture)
        for url in ("https://cdn.sift.com%2E/js/s.js", "https://cdn\u3002sift.com/js/s.js", "https://cdn.sift.com../js/s.js",
                    # COD-417: other script spellings and hosts hidden by a backslash or an ignored character.
                    "https://cdn.sift.com/js/s.JS", "https://cdn.sift.com/js/s.js;v=1", "https://cdn.sift.com/js/s.mjs",
                    "https://cdn.sift.com\\js\\s.js", "https://sift\u00ad.com/js/s.js",
                    # COD-418: an encoded dot, another slash count, and a character browsers ignore.
                    "https://sift.com/js/s%2ejs", "https:/cdn.sift.com/js/s.js", "https://sift\u2062.com/js/s.js",
                    # COD-419: a bracket, scheme-relative, and ;params in a directory.
                    "https://cdn.sift.com]/js/s.js", "//cdn.sift.com%2E/js/s.js", "https://sift.com/v1;a=1/s.js"):
            key, capture = self.case("3-1")
            entry = copy.deepcopy(capture["log"]["entries"][1])
            entry["request"]["url"] = url
            capture["log"]["entries"].insert(2, entry)
            with self.subTest(url=url):
                self.verdict(key, "FAIL", capture)

    def test_webhook_rejection(self):
        key, capture = self.case("3-2")
        for status, expected in ((200, "FAIL"), (204, "FAIL"), (0, "UNKNOWN"), (404, "UNKNOWN"), (500, "UNKNOWN"), (403, "PASS")):
            capture["probes"][1]["http_status"] = status
            self.verdict(key, expected, capture)
        self.verdict(key, "UNKNOWN", {**capture, "probes": capture["probes"][:1]})
        # P7: a forged delivery accepted once is a failure, even if refused later.
        key, capture = self.case("3-2")
        capture["probes"][1:] = [{"probe": "wrong-key", "http_status": 200}, {"probe": "wrong-key", "http_status": 401}]
        self.verdict(key, "FAIL", capture, notes=["accepted: wrong-key"])
        capture["probes"][1]["http_status"] = 401
        self.verdict(key, "UNKNOWN", capture)

    def test_deletion_status(self):
        key, capture = self.case("4-1")
        rows = capture["response"]["requests"]
        for status, expected in (("FRAUDULENT", "FAIL"), ("ID_FAILURE", "FAIL"), ("LOCATION_UNKNOWN", "FAIL"),
                                 ("UNCHECKED", "UNKNOWN"), ("REVIEWING", "UNKNOWN"), ("NOT_IN_SIFT", "UNKNOWN"), ("NEW", "UNKNOWN")):
            rows[1]["request_status"] = status
            self.verdict(key, expected, capture, notes=sorted(["ACCEPT: 1", f"{status}: 1"]))
        capture["response"]["requests"] = rows[:1]
        self.verdict(key, "UNKNOWN", capture, notes=["ACCEPT: 1", "MISSING: 1"])
        # P7: a failed row is a failure even when a later row for the same request says ACCEPT.
        key, capture = self.case("4-1")
        rows = capture["response"]["requests"]
        rows.insert(0, {**rows[0], "request_status": "FAILED"})
        self.verdict(key, "FAIL", capture, notes=["ACCEPT: 1", "CONFLICTING: 1", "rejected in a conflicting row: 1"])
        rows[0]["request_status"] = "REVIEWING"
        self.verdict(key, "UNKNOWN", capture, notes=["ACCEPT: 1", "CONFLICTING: 1"])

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
        # P10: archives found by content, UTF-16 text, and JSON escapes.
        import gzip, io, tarfile
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode="w") as out:
            data = b"hth-title-7f3a"
            info = tarfile.TarInfo("pages.csv")
            info.size = len(data)
            out.addfile(info, io.BytesIO(data))
        for name, member in (("nested.tgz", gzip.compress(tar.getvalue())), ("data.json", gzip.compress(b"hth-title-7f3a")),
                             ("data.bin", b"7z\xbc\xaf\x27\x1c" + b"hth-title-7f3a"), ("data.dat", tar.getvalue())):
            with self.subTest(name):
                check("UNKNOWN", {**files, name: member})
        check("FAIL", {**files, "pages.json": "Chat: hth-title-7f3a".encode("utf-16")})
        check("FAIL", {**files, "pages.json": '{"t": "hth\\u002dtitle\\u002d7f3a"}'})
        check("FAIL", {**files, "pages.json": '{"t": "https:\\/\\/x\\/?q=hth-query-91bc"}'})
        # COD-419: an archive inside the copy does not hide planted text in a later file.
        check("FAIL", {"a_nested.zip": "x", **files, "b_pages.csv": "title\nhth-title-7f3a"})

    def test_copy_size_cap(self):
        """T7: the size cap answers UNKNOWN before anything is read."""
        key, files = self.case("4-2")
        spec = importlib.util.spec_from_file_location("held", script(key))
        module = importlib.util.module_from_spec(spec)
        sys.dont_write_bytecode = True  # keep packs/ free of __pycache__
        spec.loader.exec_module(module)
        module.MAX_BYTES = 10
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "copy.zip"
            with zipfile.ZipFile(archive, "w") as out:
                out.writestr("events.json", "x" * 11)
            self.assertEqual(module.assess(FIXTURES[key]["approval"], archive), ("UNKNOWN", ["archive too large"]))

    def test_planted_text_sent(self):
        for change, note in (
            ({"url": BEACON + "zz=Chat%20HTH-title-7f3a"}, "address"),
            ({"url": BEACON + "u=https%253A%252F%252Fx%252F%253Fq%253Dhth%25252Dquery%25252D91bc"}, None),
            ({"url": BEACON + "u=https%3A%2F%2Fx%2F%3Fq%3Dhth%252Dquery%252D91bc"}, "address"),
            ({"headers": [{"name": "Referer", "value": "https://shop.example/?q=hth-query-91bc"}]}, "header"),
            ({"postData": {"text": "{\"a\": \"hth-title-7f3a\"}"}}, "body"),
            # P17: form parameters, and JSON escapes in a body.
            ({"postData": {"params": [{"name": "a", "value": "hth-title-7f3a"}]}}, "body"),
            ({"postData": {"params": [{"name": "hth-query-91bc", "value": ""}]}}, "body"),
            ({"postData": {"text": "{\"a\": \"hth\\u002dtitle\\u002d7f3a\"}"}}, "body"),
        ):
            key, capture = self.case("5-1")
            capture["log"]["entries"][-1]["request"].update(change)
            if note is None:  # three rounds of encoding are beyond what the check claims to undo
                self.verdict(key, "PASS", capture)
            else:
                self.verdict(key, "FAIL", capture, notes=["planted text in a Sift request " + note])
        # COD-410: planted text sent to the same Sift host written with a trailing dot.
        key, capture = self.case("5-1")
        entry = copy.deepcopy(capture["log"]["entries"][-1])
        entry["request"]["url"] = "https://hexagon-analytics.com./images/a2.gif?bk=1&t=hth-title-7f3a"
        capture["log"]["entries"].append(entry)
        self.verdict(key, "FAIL", capture, notes=["address a browser would not record", "planted text in a Sift request address"])
        for host in ("hexagon-analytics\u3002com", "hexagon%2Danalytics.com", "hexagon-analytics.com..",
                     "hexagon-analytics.com\\", "hexagon\u00ad-analytics.com", "hexagon-analytics%E2%80%8B.com",
                     "sift\u2062.com", "/hexagon-analytics.com", "cdn.sift.com]"):
            key, capture = self.case("5-1")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"]["url"] = "https://" + host + "/images/a2.gif?bk=1&t=hth-title-7f3a"
            capture["log"]["entries"].append(entry)
            with self.subTest(host=host):
                self.verdict(key, "FAIL", capture, notes=["address a browser would not record", "planted text in a Sift request address"])
        # COD-419: an unrecorded address fails on its own, even with no planted text in it.
        for url in ("https://SHOP.EXAMPLE/app.css", "//hexagon-analytics.com./x"):
            key, capture = self.case("5-1")
            entry = copy.deepcopy(capture["log"]["entries"][-1])
            entry["request"]["url"] = url
            capture["log"]["entries"].append(entry)
            with self.subTest(url=url):
                self.verdict(key, "FAIL", capture, notes=["address a browser would not record"])
        key, capture = self.case("5-1")
        self.verdict(key, "UNKNOWN", {"log": {"entries": capture["log"]["entries"][1:]}})
        self.verdict(key, "UNKNOWN", {"log": {"entries": capture["log"]["entries"][:2]}})


if __name__ == "__main__":
    unittest.main()
