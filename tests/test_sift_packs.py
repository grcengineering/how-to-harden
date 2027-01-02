# hth-covers: packs/sift/api packs/sift/config packs/sift/sdk
"""Run the Sift code packs against local stand-ins. Nothing here contacts Sift."""
import base64
import gzip
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

PACKS = Path(__file__).resolve().parents[1] / "packs/sift"


def load(path):
    spec = importlib.util.spec_from_file_location("pack", PACKS / path)
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


class Server:
    """A local server that records requests and answers from a function."""

    def __init__(self, answer):
        self.seen = seen = []

        class Handler(BaseHTTPRequestHandler):
            def handle_one(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                seen.append((self.command, self.path, dict(self.headers), body))
                status, headers, data = answer(self.command, self.path, self.headers, body)
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            do_GET = do_POST = do_PUT = handle_one

            def log_message(self, *_):
                pass
        self.http = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.http.shutdown()
        self.http.server_close()


def bash(path, *args, **env):
    return subprocess.run(["bash", str(PACKS / path), *args], capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ["PATH"], "NO_PROXY": "127.0.0.1", **env})


class BrowserPacks(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_beacon_filter_and_page_checks(self):
        code = r"""
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const read = (f) => fs.readFileSync(process.argv[1] + '/sdk/' + f, 'utf8');
// Service worker half.
const calls = [];
class ServiceWorkerGlobalScope {}
const sw = {URL, Set, ServiceWorkerGlobalScope, Response: {error: () => 'blocked'},
  fetch: (u, o) => { calls.push([u, o]); return 'sent'; }, self: {addEventListener() {}}};
vm.runInNewContext(read('hth-sift-1.03-beacon-field-filter.js') + '\nthis.go = onFetch;', sw);
const ask = (url, method = 'GET') => { let out = 'untouched'; sw.go({request: {url, method}, respondWith: (r) => { out = r; }}); return out; };
const beacon = 'https://hexagon-analytics.com/images/ab.gif';
assert.equal(ask(beacon + '?bk=k&t=Secret%20title&u=https%3A%2F%2Fx%2F%3Fq%3D1&rf=r&ui=a%40b&uu=v&cf=1&bkx=2&z=z'), 'sent');
assert.equal(calls[0][0], beacon + '?bk=k&ui=a%40b&uu=v&z=z');
assert.equal(calls[0][1].referrerPolicy, 'no-referrer');
assert.equal(calls[0][1].credentials, 'omit');
for (const [u, m] of [[beacon, 'POST'], ['https://hexagon-analytics.com/v2/collect?t=x'], ['https://eu.hexagon-analytics.com/x']]) assert.equal(ask(u, m), 'blocked');
for (const u of ['https://cdn.sift.com/js/s-122.js', 'https://nothexagon-analytics.com/images/a.gif?t=1']) assert.equal(ask(u), 'untouched');
assert.equal(calls.length, 1);
// Page half.
function page({path = '/signup', search = '', hash = '', title = 'Sign up', referrer = '', framed = false}) {
  const added = [], w = {location: {pathname: path, search, hash}};
  w.window = w; w.top = framed ? {} : w;
  Object.assign(w, {URL, URLSearchParams, Map, Set, console: {warn() {}}, document: {title, referrer, createElement: () => ({}), body: {appendChild: (s) => added.push(s)}}});
  vm.runInNewContext(read('hth-sift-1.01-named-pages-loader.js') + read('hth-sift-1.02-clean-pageview.js') +
    "\nthis.loaded = loadSift({beaconKey: 'b', sessionId: 's'}); this.sent = this.loaded && sendCleanPageview(SIFT_PAGES.get(window.location.pathname));", w);
  return {loaded: w.loaded, sent: w.sent, added, queue: JSON.parse(JSON.stringify(w._sift || []))};
}
let r = page({search: '?q=secret&x=1&q=2', referrer: 'https://shop.example/'});
assert.ok(r.loaded && r.sent && r.added[0].integrity.startsWith('sha256-'));
assert.deepEqual(r.queue.slice(-2), [['_setRedactedQueryParams', ['q', 'x']], ['_trackPageview']]);
r = page({path: '/chat'}); assert.deepEqual([r.loaded, r.added.length, r.queue.length], [false, 0, 0]);
for (const bad of [{title: 'Chat about a diagnosis'}, {hash: '#q=secret'}, {referrer: 'https://shop.example/chat/42'}, {referrer: 'https://shop.example/?q=1'}, {framed: true}]) {
  r = page(bad); assert.equal(r.sent, false); assert.ok(!r.queue.some((c) => c[0] === '_trackPageview'));
}
"""
        result = subprocess.run(["node", "-e", code, str(PACKS)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_csp_audit(self):
        both = "default-src 'self'; script-src 'self' https://cdn.sift.com; img-src 'self' https://hexagon-analytics.com"
        policies = {"/signup": both, "/": "default-src 'self'", "/none": None, "/wide": "script-src 'self'; img-src *",
                    "/wild": "default-src 'self' https://*.sift.com", "/two": "default-src 'none'"}

        def answer(_, path, *__):
            policy = policies.get(path)
            return (404, {}, b"") if path not in policies else (200, {"Content-Security-Policy": policy} if policy else {}, b"ok")
        with Server(answer) as site:
            run = lambda named, others: bash("config/hth-sift-1.01-csp-by-page.sh", site.url, named, others).returncode
            self.assertEqual(run("/signup", "/ /two"), 0)
            for page in ("/none", "/wide", "/wild", "/signup"):
                self.assertEqual(run("/signup", page), 1, page)
            self.assertEqual(run("/two", "/"), 1)
            self.assertEqual(run("/signup", "/missing"), 2)

    def test_script_pin(self):
        with Server(lambda *_: (200, {}, b"code")) as cdn:
            pin = "sha256-" + base64.b64encode(hashlib.sha256(b"code").digest()).decode()
            check = lambda *a: bash("config/hth-sift-3.01-verify-script-pin.sh", *a).returncode
            self.assertEqual(check(cdn.url, pin), 0)
            self.assertEqual(check(cdn.url, pin[:-2] + "A="), 1)
        self.assertEqual(check("http://127.0.0.1:9/x", pin), 2)


class MobilePacks(unittest.TestCase):
    def test_location_source_check(self):
        good = {"A.m": "sift.beaconKey = @\"k\";\nsift.disallowCollectingLocationData = YES;",
                "B.kt": "Sift.Config.Builder()\n .withDisallowLocationCollection(true)",
                "c.ts": "SiftReactNative.setSiftConfig(\n 'a',\n 'b',\n true, // no location\n url)",
                "d.js": "const DISALLOW_LOCATION = true;\nSift.setSiftConfig(a, b, DISALLOW_LOCATION, url)"}
        bad = {"A.m": "sift.beaconKey = @\"k\";\n// sift.disallowCollectingLocationData = YES;",
               "B.kt": "Sift.Config.Builder().withAccountId(a)",
               "c.ts": "SiftReactNative.setSiftConfig(\n 'a',\n 'b',\n false, // Allow location collection\n url)"}

        def check(files):
            with tempfile.TemporaryDirectory() as temp:
                for name, text in files.items():
                    Path(temp, name).write_text(text)
                return bash("config/hth-sift-1.04-check-location-off.sh", temp).returncode
        self.assertEqual(check(good), 0)
        self.assertEqual(check({"x.swift": "let a = 1"}), 2)
        for name, text in bad.items():
            self.assertEqual(check({**good, name: text}), 1, name)

    def test_relay(self):
        account = "acct1"
        with Server(lambda *_: (200, {}, b"{}")) as upstream:
            env = {**os.environ, "SIFT_ACCOUNT_ID": account, "SIFT_UPSTREAM": upstream.url, "PORT": "0", "NO_PROXY": "127.0.0.1"}
            os.environ.update({k: env[k] for k in ("SIFT_ACCOUNT_ID", "SIFT_UPSTREAM", "NO_PROXY")})
            self.addCleanup(lambda: [os.environ.pop(k, None) for k in ("SIFT_ACCOUNT_ID", "SIFT_UPSTREAM")])
            relay = load("sdk/hth-sift-1.05-mobile-relay.py")
            server = relay.ThreadingHTTPServer(("127.0.0.1", 0), relay.Relay)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            def put(body, path=f"/v3/accounts/{account}/mobile_events", encoding="gzip"):
                request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", data=body, method="PUT",
                                                 headers={"Content-Encoding": encoding, "Authorization": "Basic a2V5"})
                try:
                    with opener.open(request, timeout=10) as response:
                        return response.status
                except urllib.error.HTTPError as error:
                    return error.code
            event = {"time": 5, "mobile_event_type": "ios_app_state", "user_id": "u", "installation_id": "i", "path": "secret",
                     "ios_app_state": {"sdk_version": "2.2.8", "window_root_view_controller_titles": ["signup"],
                                       "network_addresses": ["192.0.2.1"], "location": {"latitude": 1, "longitude": 2}},
                     "ios_device_properties": {"device_name": "Sam's phone"}}
            self.assertEqual(put(gzip.compress(json.dumps({"data": [event]}).encode())), 200)
            method, path, headers, body = upstream.seen[0]
            self.assertEqual((method, path, headers["Authorization"]), ("PUT", f"/v3/accounts/{account}/mobile_events", "Basic a2V5"))
            self.assertEqual(json.loads(gzip.decompress(body)), {"data": [{
                "time": 5, "mobile_event_type": "ios_app_state", "user_id": "u", "installation_id": "i",
                "ios_app_state": {"sdk_version": "2.2.8", "window_root_view_controller_titles": ["signup"]}}]})
            # Refused without being forwarded: bad gzip, bad shape, a bomb, another account.
            self.assertEqual(put(b"not gzip"), 400)
            self.assertEqual(put(b"[]", encoding="identity"), 400)
            self.assertEqual(put(gzip.compress(b" " * 5_000_000)), 400)
            self.assertEqual(put(b"{}", path="/v3/accounts/other/mobile_events"), 404)
            self.assertEqual(len(upstream.seen), 1)
            # An object hidden under a named field does not pass.
            self.assertIsNone(relay.keep_named({"user_id": {"email": "a@example.com"}}))


class ServerPacks(unittest.TestCase):
    def test_event_allowlist(self):
        pack = load("sdk/hth-sift-1.06-events-field-allowlist.py")
        sent = []

        class Client:
            def track(self, event, properties, **options):
                sent.append((event, properties, options))
                return "ok"
        order = {"$user_id": "u", "$order_id": "o", "$amount": 0, "$user_email": "a@example.com", "note": "private",
                 "$billing_address": {"$country": "US", "$name": "Sam"},
                 "$items": [{"$item_id": "1", "$quantity": 2, "$product_title": "private"}, {"$tags": ["private"]}]}
        with self.assertLogs("sift.allowlist", "WARNING") as logs:
            self.assertEqual(pack.track_named(Client(), "$create_order", order, return_score=True), "ok")
        self.assertEqual(sent, [("$create_order", {
            "$user_id": "u", "$order_id": "o", "$amount": 0, "$billing_address": {"$country": "US"},
            "$items": [{"$item_id": "1", "$quantity": 2}]}, {"return_score": True})])
        self.assertIn("$items.$product_title", logs.output[0])
        self.assertNotIn("private", logs.output[0])
        with self.assertRaises(ValueError):
            pack.track_named(Client(), "$send_message", {"$user_id": "u"})
        self.assertEqual(len(sent), 1)

    def test_webhook_signature_and_probe(self):
        pack = load("sdk/hth-sift-3.02-verify-webhook.py")
        body, key = b'{"a": 1}', "key"
        sign = lambda algorithm, k=key: f"{algorithm}=" + hmac.new(k.encode(), body, algorithm).hexdigest()
        self.assertTrue(pack.is_from_sift(body, sign("sha256"), key))
        for header in (None, "", sign("sha1"), sign("sha256", "other"), sign("sha256")[7:], "sha256=", "sha256=é"):
            self.assertFalse(pack.is_from_sift(body, header, key), header)
        self.assertFalse(pack.is_from_sift(body + b" ", sign("sha256"), key))
        self.assertFalse(pack.is_from_sift(body, sign("sha256", ""), ""))

        def strict(_, __, headers, raw):
            return (200 if pack.is_from_sift(raw, headers.get("X-Sift-Science-Signature"), key) else 401), {}, b""
        for answer, status in ((strict, 401), (lambda *_: (200, {}, b""), 200)):
            with Server(answer) as receiver:
                out = json.loads(bash("config/hth-sift-3.02-probe-webhook.sh", receiver.url).stdout)
            self.assertEqual([(p["probe"], p["http_status"]) for p in out["probes"]], [("unsigned", status), ("wrong-key", status)])
            self.assertRegex(receiver.seen[1][2]["X-Sift-Science-Signature"], r"^sha256=[0-9a-f]{64}$")


class ApiPacks(unittest.TestCase):
    env = {"SIFT_ACCOUNT_ID": "acct1", "SIFT_API_KEY": "test-key"}
    auth = "Basic " + base64.b64encode(b"test-key:").decode()

    def test_key_scope_probe(self):
        with Server(lambda *_: (403, {}, b"{}")) as api:
            result = bash("api/hth-sift-2.03-prove-key-scope.sh", "events-service", SIFT_API_BASE=api.url, **self.env)
            self.assertEqual(json.loads(result.stdout)["probes"], [{"key": "events-service", "http_status": 403}])
            self.assertEqual(api.seen[0][2]["Authorization"], self.auth)
            self.assertNotIn("test-key", result.stdout + result.stderr)

    def test_forget_is_a_preview_until_confirmed(self):
        def answer(_, path, __, raw):
            body = json.loads(raw)
            if path.endswith("/statuses"):
                rows = [{"request_id": i, "request_status": "ACCEPT"} for i in body["requests"]]
            else:
                rows = [{"user_id": u["user_id"], "request_id": "id-" + u["user_id"]} for u in body["users"]]
                rows[-1] = {"user_id": body["users"][-1]["user_id"], "request_status": "FAILED"}
            return 200, {}, json.dumps({"requests": rows}).encode()
        script = "api/hth-sift-4.01-forget-users.sh"
        with Server(answer) as api, tempfile.TemporaryDirectory() as temp:
            users = Path(temp, "users.txt")
            users.write_text('u1\n\nu2\nu1\n"odd" user\n')
            env = {**self.env, "SIFT_API_BASE": api.url}
            for extra in ({}, {"HTH_APPLY": "1"}, {"HTH_APPLY": "1", "HTH_CONFIRM_ACCOUNT": "other"}):
                result = bash(script, str(users), **env, **extra)
                self.assertEqual((result.returncode, result.stdout, api.seen), (0, "", []))
                self.assertIn("3 users", result.stderr)
            fast = {**env, "PATH": f"{temp}:{os.environ['PATH']}", "HTH_APPLY": "1", "HTH_CONFIRM_ACCOUNT": "acct1"}
            Path(temp, "sleep").write_text("#!/bin/sh\n")
            Path(temp, "sleep").chmod(0o700)
            result = bash(script, str(users), **fast)
            self.assertEqual(result.returncode, 0, result.stderr)
            sent = json.loads(api.seen[0][3])["users"]
            self.assertEqual({u["user_id"] for u in sent}, {"u1", "u2", '"odd" user'})
            self.assertEqual({u["request_type"] for u in sent}, {"FORGET"})
            self.assertEqual(api.seen[0][1:3][0], "/v3/accounts/acct1/privacyrights/requests")
            self.assertEqual(api.seen[0][2]["Authorization"], self.auth)
            requests = Path(temp, "requests.ndjson")
            requests.write_text(result.stdout)
            status = json.loads(bash(script, "--status", str(requests), **env).stdout)
            self.assertEqual(len(status["response"]["requests"]), 2)
            self.assertIn("captured_at", status)
            # More than 100 users go out in documented batch sizes.
            api.seen.clear()
            users.write_text("\n".join(f"user{i}" for i in range(250)))
            self.assertEqual(bash(script, str(users), **fast).returncode, 0)
            self.assertEqual([len(json.loads(s[3])["users"]) for s in api.seen], [100, 100, 50])

    def test_access_copy(self):
        script = "api/hth-sift-4.02-request-user-copy.sh"
        with Server(lambda method, path, *_: (200, {}, b"PK" if path.endswith("accessdata") else b"{}")) as api, \
                tempfile.TemporaryDirectory() as temp:
            env = {**self.env, "SIFT_API_BASE": api.url}
            self.assertEqual(bash(script, "request", "hth-test-user-1", **env).returncode, 0)
            self.assertEqual(json.loads(api.seen[0][3]), {"users": [{"user_id": "hth-test-user-1", "request_type": "ACCESS"}]})
            out = Path(temp, "copy.zip")
            self.assertEqual(bash(script, "download", "abc-1", str(out), **env).returncode, 0)
            self.assertEqual((out.read_bytes(), out.stat().st_mode & 0o77), (b"PK", 0))
            self.assertEqual(api.seen[1][1], "/v3/accounts/acct1/privacyrights/requests/abc-1/accessdata")
            self.assertNotEqual(bash(script, "status", "../../users", **env).returncode, 0)
            self.assertEqual(bash(script, "delete", "x", **env).returncode, 2)
            self.assertEqual(len(api.seen), 2)


if __name__ == "__main__":
    unittest.main()
