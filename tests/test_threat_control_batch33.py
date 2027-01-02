# hth-covers: packs/anodot/monitoring packs/assembled-ai/monitoring packs/assembled-wfm/monitoring packs/assembled/monitoring
# hth-covers: packs/automox/monitoring packs/blueshift/monitoring packs/businessmap/monitoring packs/celonis/monitoring
"""Offline monitoring of company, product, integration and tenant boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class Batch33Observations(fixture_contract.SecurityPlatformObservations):
    guides = ("anodot", "assembled", "assembled-ai", "assembled-wfm", "automox",
              "blueshift", "businessmap", "celonis")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture, approval = fixture["capture"], fixture["approval"]

        def verify(record, baseline, verdict):
            baseline_path.write_text(json.dumps(baseline))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), text=True,
                                    capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (fixture_contract.EXIT[verdict], verdict + "\n", ""))

        envelope = {"tenant", "parent", "subject", "case", "custodian", "source",
                    "captured_at", "complete", "observed", "window_start", "window_end"}
        for field in capture.keys() - envelope:
            with self.subTest(context=field):
                value = capture[field]
                wrong = not value if type(value) is bool else "different-source"
                verify({**capture, field: wrong}, approval, "UNKNOWN")

        observed = capture["observed"]
        if "sync_state" in observed:
            for timestamp in ("2020-01-01T00:00:00Z", approval["review_at"], None):
                verify({**capture, "last_success_at": timestamp}, approval, "UNKNOWN")
            verify({**capture, "observed": {"sync_state": "error"}, "last_success_at": None}, approval, "FAIL")
        if "paths" in observed:
            for projection, verdict in [
                ({"/users": {"get": {}, "post": {}}}, "PASS"),
                ({}, "FAIL"),
                ({"/users": {"get": []}}, "UNKNOWN"),
                ({"/users": {"get": {"description": "outside projection"}}}, "UNKNOWN"),
            ]:
                with self.subTest(projection=projection):
                    verify({**capture, "observed": {"paths": projection}}, approval, verdict)
            verify(capture, {**approval, "expected": {"paths": {}}}, "UNKNOWN")
        if "policy" in observed and "percentage" in observed:
            verify(capture, {**approval, "expected": {"policy": "none", "percentage": 100}}, "UNKNOWN")
            verify({**capture, "dmarc_records": 2}, approval, "UNKNOWN")
        if "client_scopes" in observed:
            broad = {**observed, "client_scopes": ["audit.log:read", "team.login-history:read"]}
            verify({**capture, "observed": broad}, {**approval, "expected": broad}, "UNKNOWN")
        for field in observed.keys() & {"restricted_sites", "client_scopes"}:
            verify(capture, {**approval, "expected": {**observed, field: []}}, "UNKNOWN")
