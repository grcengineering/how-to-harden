#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.5
#   guide: https://howtoharden.com/guides/sift/#15-relay-mobile-data-through-your-own-filter
#   profile: L3
#   mode: mutating
#   requires: Python 3.11+, a TLS front end, SIFT_ACCOUNT_ID
# =============================================================================
# HTH Sift Control 1.5: Relay Mobile Data Through Your Own Filter
# Profile Level: L3 (Run)
# Frameworks: NIST SC-7, AC-4, PT-2
# The SDKs send PUT {serverUrlFormat} with a gzip JSON body {"data": [...]}.
# serverUrlFormat is a public setting in all three SDKs (read 2027-01-01):
#   https://github.com/SiftScience/sift-ios
#   https://github.com/SiftScience/sift-android
#   https://github.com/SiftScience/sift-react-native
# Sift documents it for a test server, not for a filter. Agree on this in
# writing first. Field names come from SDK source and can change in a release.
# Point serverUrlFormat at https://{your relay}/v3/accounts/%@/mobile_events
# on iOS (%s on Android). Sift then sees the relay's IP address, not the phone's.
# =============================================================================

# HTH Guide Excerpt: begin mobile-relay-filter
import gzip
import json
import math
import os
import re
import urllib.error
import urllib.request
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def checked_upstream(url):
    """HTTPS only, so the SDK's key never crosses the network in clear text.

    Plain http is accepted for 127.0.0.1 and localhost, for local tests.
    """
    # The same rule as the API scripts: a plain host name and an optional numeric port,
    # so no login (even an empty one), path, query or fragment.
    if not (re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]+)?/?", url)
            or re.fullmatch(r"http://(127\.0\.0\.1|localhost)(:[0-9]+)?/?", url)):
        raise ValueError("SIFT_UPSTREAM must be https://host")
    return url.rstrip("/")


UPSTREAM = checked_upstream(os.environ.get("SIFT_UPSTREAM", "https://api3.siftscience.com"))
MAX_BYTES = 2_000_000

# The only values that go on to Sift, as paths inside each event.
NAMED_FIELDS = {
    "time", "mobile_event_type", "user_id", "installation_id",
    "ios_app_state.sdk_version", "ios_app_state.window_root_view_controller_titles",
    "android_app_state.sdk_version", "android_app_state.activity_class_name",
}
# Compared key by key, so a key that holds a dot or is empty never matches.
NAMED_PATHS = {tuple(name.split(".")) for name in NAMED_FIELDS}
SCALARS = (str, int, float, bool)


def keep_named(value, path=()):
    """Copy only named values. Objects are walked; anything unnamed is dropped."""
    if path in NAMED_PATHS:
        scalars = value if isinstance(value, list) else [value]
        # A named field carries only text, numbers or true/false, never an object.
        return value if all(isinstance(v, SCALARS) for v in scalars) else None
    if not isinstance(value, dict):
        return None
    kept = {}
    for name, item in value.items():
        copy = keep_named(item, path + (name,))
        if copy is not None:
            kept[name] = copy
    return kept or None


def finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("not a finite number")
    return value


def refuse_constant(name):
    raise ValueError(f"{name} is not JSON")


def filter_upload(body):
    events = json.loads(body, parse_float=finite, parse_constant=refuse_constant)["data"]
    if type(events) is not list:
        raise TypeError("data is not a list")
    return {"data": [kept for kept in map(keep_named, events) if kept]}


def read_body(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    if not 0 < length <= MAX_BYTES:
        raise ValueError("body size")
    raw = handler.rfile.read(length)
    if handler.headers.get("Content-Encoding", "").lower() != "gzip":
        return raw
    unpacked = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(raw, MAX_BYTES + 1)
    if len(unpacked) > MAX_BYTES:
        raise ValueError("body size")
    return unpacked


class Relay(BaseHTTPRequestHandler):
    path_allowed = f"/v3/accounts/{os.environ.get('SIFT_ACCOUNT_ID', '')}/mobile_events"

    def do_PUT(self):
        if self.path != self.path_allowed:
            return self.reply(404)
        try:
            body = gzip.compress(json.dumps(filter_upload(read_body(self)), allow_nan=False).encode())
        except (ValueError, KeyError, TypeError, AttributeError, zlib.error):
            return self.reply(400)  # fail closed: never forward what was not understood
        request = urllib.request.Request(UPSTREAM + self.path, data=body, method="PUT", headers={
            "Authorization": self.headers.get("Authorization", ""),
            "Content-Type": "application/json", "Content-Encoding": "gzip",
        })
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                self.reply(response.status)
        except urllib.error.HTTPError as error:
            self.reply(error.code)
        except OSError:
            self.reply(502)  # the SDK keeps its queue and tries again

    def reply(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *_):
        pass  # do not write account IDs or device data to logs


if __name__ == "__main__":
    if not os.environ.get("SIFT_ACCOUNT_ID"):
        raise SystemExit("set SIFT_ACCOUNT_ID")
    # Listen on loopback only and put your TLS proxy in front.
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8080"))), Relay).serve_forever()
# HTH Guide Excerpt: end mobile-relay-filter
