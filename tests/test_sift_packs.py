# hth-covers: packs/sift/api packs/sift/config packs/sift/sdk
"""Run the Sift code packs against local stand-ins. Nothing here contacts Sift."""
import base64
import contextlib
import gzip
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request
import zipfile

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
                # A list of pairs can repeat a header; a dict cannot.
                for name, value in (headers.items() if isinstance(headers, dict) else headers):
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


def recording_curl(folder):
    """A curl on PATH that writes its own arguments to a file, then runs the real one (T3)."""
    real, log = shutil.which("curl"), Path(folder, "curl-args")
    wrapper = Path(folder, "curl")
    wrapper.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{log}"\nexec "{real}" "$@"\n')
    wrapper.chmod(0o700)
    return log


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
// P2: every other Sift host is filtered too, and the beacon name must look random.
for (const [u, m] of [['https://cdn.sift.com/collect?t=Secret'], ['https://b.sift.com/images/a.gif?t=Secret'],
  ['https://api3.siftscience.com/v3/x?t=Secret'], ['https://cdn.sift.com/x', 'POST'], ['https://cdn.sift.com/js/s-122.js', 'POST'],
  ['https://cdn.sift.com/js/s-122.js?t=Secret'], ['https://cdn.sift.com/js/s.js'], ['https://eu.hexagon-analytics.com/images/ab.gif?bk=k'],
  ['https://hexagon-analytics.com/images/sam%40example.com.gif?bk=k']]) assert.equal(ask(u, m), 'blocked', u);
// COD-410: a trailing dot names the same host, so it is filtered too, and dropped.
for (const u of ['https://hexagon-analytics.com./images/ab.gif?bk=k&t=Secret', 'https://cdn.sift.com./js/s-122.js',
  'https://cdn.sift.com./js/s.js', 'https://api3.siftscience.com./v3/x?t=Secret']) assert.equal(ask(u), 'blocked', u);
for (const u of ['https://cdn.sift.com/js/s-122.js', 'https://nothexagon-analytics.com/images/a.gif?t=1', 'https://shop.example/x']) assert.equal(ask(u), 'untouched');
assert.equal(calls.length, 1);
// One-pass sweep (COD-365): other spellings of the same address, scheme, port, and ';' as a field separator.
for (const u of ['http://hexagon-analytics.com/images/ab.gif?bk=k', 'https://hexagon-analytics.com:8443/images/ab.gif?bk=k',
  'https://hexagon-analytics.com../images/ab.gif?bk=k&t=Secret', 'https://cdn.sift.com../js/s-122.js']) assert.equal(ask(u), 'blocked', u);
assert.equal(ask(beacon + '?bk=k;t=Secret%20title&ui=u;z=z'), 'sent');
assert.equal(calls[1][0], beacon + '?bk=k&ui=u&z=z');
// COD-417: a login in the beacon address is refused too.
for (const u of ['https://u:p@hexagon-analytics.com/images/ab.gif?bk=k&t=Secret', 'https://u@hexagon-analytics.com/images/ab.gif?bk=k'])
  assert.equal(ask(u), 'blocked', u);
assert.equal(calls.length, 2);
// Page half.
function page({path = '/signup', search = '', hash = '', title = 'Sign up', referrer = '', framed = false, names = [], href = null}) {
  const added = [], w = {location: {pathname: path, search, hash, href: href || 'https://shop.example' + path + search + hash}};
  w.window = w; w.top = framed ? {} : w;
  Object.assign(w, {URL, URLSearchParams, Map, Set, console: {warn() {}}, document: {title, referrer, createElement: () => ({}), body: {appendChild: (s) => added.push(s)}}});
  vm.runInNewContext(read('hth-sift-1.01-named-pages-loader.js') + read('hth-sift-1.02-clean-pageview.js') +
    "\nthis.loaded = loadSift({beaconKey: 'b', sessionId: 's'}); this.sent = this.loaded && sendCleanPageview(SIFT_PAGES.get(window.location.pathname), " + JSON.stringify(names) + ");", w);
  return {loaded: w.loaded, sent: w.sent, added, queue: JSON.parse(JSON.stringify(w._sift || []))};
}
let r = page({search: '?q=secret&x=1&q=2', referrer: 'https://shop.example/', names: ['q', 'x']});
assert.ok(r.loaded && r.sent && r.added[0].integrity.startsWith('sha256-'));
assert.deepEqual(r.queue.slice(-2), [['_setRedactedQueryParams', ['q', 'x']], ['_trackPageview']]);
// P4: a query name nobody approved withholds the page view.
for (const search of ['?reset-token-SECRET123', '?q=1&x=2', '?x=']) {
  r = page({search, names: ['q']}); assert.equal(r.sent, false, search); assert.ok(!r.queue.some((c) => c[0] === '_trackPageview'));
}
r = page({search: '?q=secret'}); assert.equal(r.sent, false);
r = page({path: '/chat'}); assert.deepEqual([r.loaded, r.added.length, r.queue.length], [false, 0, 0]);
for (const bad of [{title: 'Chat about a diagnosis'}, {hash: '#q=secret'}, {referrer: 'https://shop.example/chat/42'}, {referrer: 'https://shop.example/?q=1'}, {framed: true},
  // COD-417: ';' separates query names too; a referrer with a fragment, a login or an unreadable address.
  {search: '?q=1;secret-token=abc', names: ['q']}, {referrer: 'https://shop.example/#secret'},
  {referrer: 'https://user:pass@shop.example/'}, {referrer: 'not a url'},
  // COD-418: a login in the page address, an empty login or another scheme in the referrer, an encoded name.
  {href: 'https://sam:hunter2@shop.example/signup'}, {href: 'https://@shop.example/signup'},
  {referrer: 'https://@shop.example/'}, {referrer: 'file:///'}, {referrer: 'android-app://com.example/'},
  {search: '?%71=secret', names: ['q']},
  // COD-419: ';' in the query, a login hidden by a space or tab, and a bare '#'.
  {search: '?;q=SECRET', names: ['q']}, {search: '?q=1&;q=SECRET', names: ['q']},
  {href: ' https://@shop.example/signup'}, {href: 'ht\ttps://@shop.example/signup'},
  {referrer: ' https://@shop.example/'}, {href: 'https://shop.example/signup#'}, {referrer: 'https://shop.example/#'}]) {
  r = page(bad); assert.equal(r.sent, false, JSON.stringify(bad)); assert.ok(!r.queue.some((c) => c[0] === '_trackPageview'));
}
r = page({search: '?q=1&x=2', names: ['q', 'x']});
assert.ok(r.sent); assert.deepEqual(r.queue.slice(-2), [['_setRedactedQueryParams', ['q', 'x']], ['_trackPageview']]);
r = page({search: '?q=1;x=2', names: ['q', 'x']}); assert.equal(r.sent, false);
// Page half of 1.3 (P3, T1): ready only when the filter itself controls the page.
async function ready({controller = null, change = null, supported = true, timeoutMs = 20} = {}) {
  const listeners = new Set();
  const container = {controller, register: async () => {
      if (change) setTimeout(() => { container.controller = {scriptURL: change}; listeners.forEach((l) => l()); }, 1);
    },
    addEventListener: (_, l) => listeners.add(l), removeEventListener: (_, l) => listeners.delete(l)};
  const ctx = {URL, setTimeout, clearTimeout, window: {location: {href: 'https://shop.example/signup'}},
    navigator: supported ? {serviceWorker: container} : {}};
  vm.runInNewContext(read('hth-sift-1.03-beacon-field-filter.js') + '\nthis.ready = siftFilterReady;', ctx);
  return ctx.ready({timeoutMs});
}
const FILTER = 'https://shop.example/sift-filter.js';
(async () => {
  assert.equal(await ready({controller: {scriptURL: FILTER}}), true);
  assert.equal(await ready({controller: {scriptURL: 'https://shop.example/pwa-sw.js'}}), false);
  assert.equal(await ready({controller: {scriptURL: 'https://shop.example/pwa-sw.js'}, change: FILTER}), true);
  assert.equal(await ready({change: 'https://shop.example/pwa-sw.js'}), false);
  assert.equal(await ready(), false);  // no controller before the time-out
  assert.equal(await ready({supported: false}), false);
})().catch((e) => { console.error(e); process.exit(1); });
"""
        result = subprocess.run(["node", "-e", code, str(PACKS)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_react_native_setup(self):
        """T2: location stays off, and only approved screen names are sent."""
        code = r"""
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const source = fs.readFileSync(process.argv[1] + '/sdk/hth-sift-1.04-mobile-location-off.js', 'utf8')
  .replace(/^import .*$/gm, '').replace(/^export /gm, '');
for (const os of ['ios', 'android']) {
  const calls = [];
  const Sift = {setSiftConfig: (...a) => calls.push(['config', ...a]), setPageName: (n) => calls.push(['page', n])};
  const ctx = {Sift, Platform: {OS: os}};
  vm.runInNewContext(source + '\nthis.start = startSift; this.screen = reportScreen;', ctx);
  ctx.start('acct', 'beacon');
  ctx.screen('signup'); ctx.screen('chat/42: Sam'); ctx.screen('');
  assert.deepEqual(calls[0].slice(0, 4), ['config', 'acct', 'beacon', true]);
  assert.ok(calls[0][4].endsWith(os === 'ios' ? '/%@/mobile_events' : '/%s/mobile_events'));
  assert.deepEqual(calls.slice(1), [['page', 'signup'], ['page', 'other'], ['page', 'other']]);
}
"""
        result = subprocess.run(["node", "-e", code, str(PACKS)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_csp_audit(self):
        both = "default-src 'self'; script-src 'self' https://cdn.sift.com; img-src 'self' https://hexagon-analytics.com"
        policies = {"/signup": both, "/": "default-src 'self'", "/none": None, "/wide": "script-src 'self'; img-src *",
                    "/wild": "default-src 'self' https://*.sift.com", "/two": "default-src 'none'",
                    # P8: each of these can load Sift.
                    "/dynamic": "script-src 'nonce-abc' 'strict-dynamic'; img-src 'none'",
                    "/http": "default-src http://cdn.sift.com", "/port": "default-src https://cdn.sift.com:443",
                    "/upper": "default-src https://CDN.SIFT.COM", "/deep": "default-src *.com",
                    "/elem": "script-src 'self'; script-src-elem https://cdn.sift.com; img-src 'none'",
                    "/beacon": "script-src 'none'; img-src HTTP://hexagon-analytics.com:443",
                    # Two policies: Sift loads only if both allow it.
                    "/pair": [both, "default-src 'self'"], "/pair-open": [both, both],
                    "/comma": both + ", default-src 'self'",
                    "/empty": "script-src; img-src 'none'",
                    # COD-417: a trailing dot names the same host in CSP too.
                    "/dot": "default-src 'none'; script-src https://cdn.sift.com.",
                    "/dot-beacon": "default-src 'none'; img-src https://hexagon-analytics.com.",
                    "/dot-wild": "default-src 'none'; script-src https://*.sift.com.",
                    # COD-418: a port is a number (0443 is 443), and :80 does not admit https.
                    "/port0443": "default-src 'none'; script-src https://cdn.sift.com:0443",
                    "/https80": "default-src 'none'; script-src https://cdn.sift.com:80; img-src https://hexagon-analytics.com",
                    # COD-419: a port too large for shell arithmetic must not wrap round to 443.
                    "/overflow": "default-src 'none'; script-src https://cdn.sift.com:18446744073709552059; img-src https://hexagon-analytics.com"}

        def answer(_, path, *__):
            if path == "/moved":
                return 302, {"Location": "/"}, b""
            policy = policies.get(path)
            if path not in policies:
                return 404, {}, b""
            listed = policy if isinstance(policy, list) else [policy] if policy else []
            return 200, [("Content-Security-Policy", p) for p in listed], b"ok"
        with Server(answer) as site:
            run = lambda named, others: bash("config/hth-sift-1.01-csp-by-page.sh", site.url, named, others).returncode
            self.assertEqual(run("/signup", "/ /two"), 0)
            for page in ("/none", "/wide", "/wild", "/signup"):
                self.assertEqual(run("/signup", page), 1, page)
            self.assertEqual(run("/two", "/"), 1)
            self.assertEqual(run("/signup", "/missing"), 2)
            for page in ("/dynamic", "/http", "/port", "/upper", "/deep", "/elem", "/beacon", "/pair-open",
                         "/dot", "/dot-beacon", "/dot-wild", "/port0443"):
                self.assertEqual(run("/signup", page), 1, page)
            self.assertEqual(run("/signup", "/pair /comma /empty"), 0)
            for page in ("/pair", "/comma"):
                self.assertEqual(run(page, "/"), 1, page)
            self.assertEqual(run("/signup /pair-open", "/"), 0)
            self.assertEqual(run("/signup", "/moved"), 2)
            self.assertEqual(run("/https80", "/"), 1)
            self.assertEqual(run("/overflow", "/"), 1)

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
        # P11, T4: a block comment, a second builder that turns location on, "true" only
        # inside a string, and an explicit false.
        also_bad = [{"A.m": "sift.beaconKey = @\"k\";\n/* sift.disallowCollectingLocationData = YES; */"},
                    {"A.m": "sift.beaconKey = @\"k\";\nsift.disallowCollectingLocationData = YES;\nsift.disallowCollectingLocationData = NO;"},
                    {"B.kt": "Sift.Config.Builder().withDisallowLocationCollection(true)\nSift.Config.Builder().withDisallowLocationCollection(false)"},
                    {"B.kt": "Sift.Config.Builder()\n .withDisallowLocationCollection( false )"},
                    {"c.ts": "const note = 'setSiftConfig(a, b, true, u)';\nSift.setSiftConfig(a, b, false, u)"},
                    {"d.js": "const DISALLOW_LOCATION = false;\nSift.setSiftConfig(a, b, DISALLOW_LOCATION, url)"}]

        def check(files):
            with tempfile.TemporaryDirectory() as temp:
                for name, text in files.items():
                    Path(temp, name).write_text(text)
                return bash("config/hth-sift-1.04-check-location-off.sh", temp).returncode
        self.assertEqual(check(good), 0)
        self.assertEqual(check({"x.swift": "let a = 1"}), 2)
        for name, text in bad.items():
            self.assertEqual(check({**good, name: text}), 1, name)
        for files in also_bad:
            self.assertEqual(check({**good, **files}), 1, files)
        # A URL in a string is not a comment, and a comment's apostrophe is not a string.
        self.assertEqual(check({**good, "e.kt": "val u = \"https://x\" // don't\nSift.Config.Builder().withDisallowLocationCollection(true)"}), 0)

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
            # P1: a key that spells a nested name, or an empty key, is not that name.
            self.assertEqual(relay.keep_named({"ios_app_state.sdk_version": "Sam's secret", "time": 1}), {"time": 1})
            self.assertIsNone(relay.keep_named({"": {"user_id": "x"}}))
            self.assertIsNone(relay.keep_named({"ios_app_state": {"": {"sdk_version": "x"}}}))
            # P15: only text, numbers and true/false under a named field; no NaN or Infinity.
            self.assertIsNone(relay.keep_named({"user_id": None}))
            self.assertIsNone(relay.keep_named({"ios_app_state": {"window_root_view_controller_titles": ["a", None]}}))
            # The whole upload is refused, even when NaN sits in a field that would be dropped.
            with self.assertRaises(ValueError):
                relay.filter_upload(b'{"data": [{"note": NaN, "time": 1}]}')
            self.assertEqual(relay.keep_named({"time": 5, "user_id": True}), {"time": 5, "user_id": True})
            for raw in (b'{"data": [{"time": NaN}]}', b'{"data": [{"time": Infinity}]}', b'{"data": [{"time": 1e999}]}',
                        b'{"data": {"time": 1}}'):
                self.assertEqual(put(gzip.compress(raw)), 400, raw)
            # T5: a body whose first 2 MB are valid JSON is still refused when it unpacks larger.
            self.assertEqual(put(gzip.compress(b'{"data": [{"time": 1}]}' + b" " * 3_000_000)), 400)
            self.assertEqual(len(upstream.seen), 1)
            # T5: the relay writes no access log, so device data and account IDs stay out of logs.
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(put(gzip.compress(json.dumps({"data": [event]}).encode())), 200)
                self.assertEqual(put(b"not gzip"), 400)
            self.assertEqual(stderr.getvalue(), "")
            # P18: the upstream must be HTTPS, except a loopback address for tests.
            for bad in ("http://api3.siftscience.com", "ftp://x", "https://", "https://u:p@x", "https://x/path", "x",
                        # COD-417: a password or empty login, and a port that is not a number.
                        "https://:secret@api3.siftscience.com", "https://@api3.siftscience.com",
                        "https://api3.siftscience.com:badport", "https://x?q", "https://x#f"):
                with self.assertRaises(ValueError, msg=bad):
                    relay.checked_upstream(bad)
            self.assertEqual(relay.checked_upstream("https://api3.siftscience.com/"), "https://api3.siftscience.com")
            self.assertEqual(relay.checked_upstream("http://127.0.0.1:8"), "http://127.0.0.1:8")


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
        # P1: dotted or empty keys do not match nested names.
        sent.clear()
        with self.assertLogs("sift.allowlist", "WARNING") as logs:
            pack.track_named(Client(), "$create_order", {"$user_id": "u", "$billing_address.$country": "Sam Smith, 1 Main St",
                                                          "": {"$user_id": "sam@example.com"}})
        self.assertEqual(sent[0][1], {"$user_id": "u"})
        # P13: a removed name that could hold personal data or a line break is not logged.
        with self.assertLogs("sift.allowlist", "WARNING") as logs:
            pack.track_named(Client(), "$login", {"$user_id": "u", "sam@example.com": 1, "x\nINFO forged line": 2, "note": 3})
        self.assertEqual(len(logs.output), 1)
        self.assertNotIn("sam@", logs.output[0])
        self.assertNotIn("forged", logs.output[0])
        self.assertIn("note", logs.output[0])
        self.assertIn("<other> x2", logs.output[0])

    def test_webhook_signature_and_probe(self):
        pack = load("sdk/hth-sift-3.02-verify-webhook.py")
        body, key = b'{"a": 1}', "key"
        sign = lambda algorithm, k=key: f"{algorithm}=" + hmac.new(k.encode(), body, algorithm).hexdigest()
        self.assertTrue(pack.is_from_sift(body, sign("sha256"), key))
        for header in (None, "", sign("sha1"), sign("sha256", "other"), sign("sha256")[7:], "sha256=", "sha256=é"):
            self.assertFalse(pack.is_from_sift(body, header, key), header)
        self.assertFalse(pack.is_from_sift(body + b" ", sign("sha256"), key))
        self.assertFalse(pack.is_from_sift(body, sign("sha256", ""), ""))
        # T6: the comparison is constant time.
        with mock.patch.object(pack.hmac, "compare_digest", wraps=hmac.compare_digest) as compare:
            self.assertTrue(pack.is_from_sift(body, sign("sha256"), key))
        compare.assert_called_once()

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
        with Server(lambda *_: (403, {}, b"{}")) as api, tempfile.TemporaryDirectory() as temp:
            args = recording_curl(temp)
            result = bash("api/hth-sift-2.03-prove-key-scope.sh", "events-service", SIFT_API_BASE=api.url, **self.env,
                          PATH=f"{temp}:{os.environ['PATH']}")
            self.assertEqual(json.loads(result.stdout)["probes"], [{"key": "events-service", "http_status": 403}])
            self.assertEqual(api.seen[0][2]["Authorization"], self.auth)
            self.assertNotIn("test-key", result.stdout + result.stderr)
            # T3: the key never appears on curl's command line.
            self.assertIn("-K", args.read_text().split("\n"))
            self.assertNotIn("test-key", args.read_text())

    def test_https_only(self):
        """P18: a plain-http or odd API base is refused before the key is used."""
        for base in ("http://api.sift.com", "https://api.sift.com/x", "https://u:p@api.sift.com", "ftp://x"):
            for script, args in (("api/hth-sift-2.03-prove-key-scope.sh", ["k"]),
                                 ("api/hth-sift-4.02-request-user-copy.sh", ["status", "abc-1"]),
                                 ("api/hth-sift-4.01-forget-users.sh", ["--status", "/dev/null"])):
                result = bash(script, *args, **self.env, SIFT_API_BASE=base)
                self.assertEqual(result.returncode, 2, (script, base))
                self.assertIn("https", result.stderr)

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
            # More than 100 users go out in documented batch sizes, with the rate-limit pause (T7).
            api.seen.clear()
            Path(temp, "sleep").write_text(f'#!/bin/sh\necho "$@" >> "{temp}/slept"\n')
            users.write_text("\n".join(f"user{i}" for i in range(250)))
            self.assertEqual(bash(script, str(users), **fast).returncode, 0)
            self.assertEqual([len(json.loads(s[3])["users"]) for s in api.seen], [100, 100, 50])
            self.assertEqual(Path(temp, "slept").read_text().split(), ["19", "19", "19"])
            # P9: Windows line endings and spaces around an ID are removed.
            api.seen.clear()
            users.write_bytes(b"user-1\r\n  user-2 \r\n\r\nuser-1\n")
            self.assertEqual(bash(script, str(users), **fast).returncode, 0)
            self.assertEqual([u["user_id"] for u in json.loads(api.seen[0][3])["users"]], ["user-1", "user-2"])
            # P9: a control character inside an ID stops the run before anything is sent.
            api.seen.clear()
            users.write_bytes(b"user-1\nuser\x07-2\n")
            result = bash(script, str(users), **fast)
            self.assertEqual((result.returncode, api.seen), (2, []))
            # P9: the preview needs no key, because it sends nothing.
            users.write_text("u1\n")
            result = bash(script, str(users), SIFT_ACCOUNT_ID="acct1", SIFT_API_BASE=api.url)
            self.assertEqual((result.returncode, api.seen), (0, []))
            self.assertIn("1 users", result.stderr)
            # T3: the key never appears on curl's command line.
            args = recording_curl(temp)
            self.assertEqual(bash(script, str(users), **fast).returncode, 0)
            self.assertEqual(bash(script, "--status", str(requests), **{**env, "PATH": fast["PATH"]}).returncode, 0)
            self.assertIn("-K", args.read_text().split("\n"))
            self.assertNotIn("test-key", args.read_text())

    def test_access_copy(self):
        script = "api/hth-sift-4.02-request-user-copy.sh"
        with Server(lambda method, path, *_: (200, {}, b"PK" if path.endswith("accessdata") else b"{}")) as api, \
                tempfile.TemporaryDirectory() as temp:
            args = recording_curl(temp)
            env = {**self.env, "SIFT_API_BASE": api.url, "PATH": f"{temp}:{os.environ['PATH']}"}
            self.assertEqual(bash(script, "request", "hth-test-user-1", **env).returncode, 0)
            self.assertEqual(json.loads(api.seen[0][3]), {"users": [{"user_id": "hth-test-user-1", "request_type": "ACCESS"}]})
            out = Path(temp, "copy.zip")
            self.assertEqual(bash(script, "download", "abc-1", str(out), **env).returncode, 0)
            self.assertEqual((out.read_bytes(), out.stat().st_mode & 0o77), (b"PK", 0))
            self.assertEqual(api.seen[1][1], "/v3/accounts/acct1/privacyrights/requests/abc-1/accessdata")
            self.assertNotEqual(bash(script, "status", "../../users", **env).returncode, 0)
            self.assertEqual(bash(script, "delete", "x", **env).returncode, 2)
            self.assertEqual(len(api.seen), 2)
            # T3: the key never appears on curl's command line.
            self.assertIn("-K", args.read_text().split("\n"))
            self.assertNotIn("test-key", args.read_text())


if __name__ == "__main__":
    unittest.main()
