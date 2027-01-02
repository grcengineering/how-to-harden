# hth-covers: packs/convo/monitoring packs/crowdin-enterprise/monitoring packs/deepwiki/monitoring packs/drata/monitoring
# hth-covers: packs/expiration-reminder/monitoring packs/featureos/monitoring packs/fenic/monitoring packs/grammarly/monitoring
"""Check offline observations across the eight batch 34 product boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as contract


class Batch34Observations(contract.SecurityPlatformObservations):
    guides = ("convo", "crowdin-enterprise", "deepwiki", "drata",
              "expiration-reminder", "featureos", "fenic", "grammarly")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        approval = fixture["approval"]

        def check(record, baseline, verdict):
            baseline_path.write_text(json.dumps(baseline))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), text=True,
                                    capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (contract.EXIT[verdict], verdict + "\n", ""))

        envelope = {"tenant", "parent", "subject", "case", "source", "custodian",
                    "complete", "captured_at", "observed", "window_start", "window_end"}
        for key in capture.keys() - envelope:
            with self.subTest(prerequisite=key):
                check({**capture, key: None}, approval, "UNKNOWN")

        observed = capture["observed"]
        if "maximum_days" in observed:
            # Zero is the local encoding for the vendor's Never expires option.
            check({**capture, "observed": {**observed, "maximum_days": 0}}, approval, "FAIL")
            check(capture, {**approval, "expected": {**observed, "maximum_days": 0}}, "UNKNOWN")
        if "remote_url" in observed:
            foreign = {**observed, "remote_url": "https://mcp.devin.ai/mcp"}
            check({**capture, "observed": foreign}, {**approval, "expected": foreign}, "UNKNOWN")
        if "methods" in observed:
            for methods in ([], ["undocumented"]):
                check({**capture, "observed": {"methods": methods}}, approval, "UNKNOWN")
        if "ready_percent" in observed:
            check({**capture, "framework_displayed": False}, approval, "UNKNOWN")
        if "cache_form" in observed:
            enabled = {"cache_form": "cache_object"}
            check({**capture, "observed": enabled}, {**approval, "expected": enabled}, "UNKNOWN")
        if "token_shape" in observed:
            missing = {"token_shape": "missing"}
            check({**capture, "observed": missing}, {**approval, "expected": missing}, "UNKNOWN")
        if "unreconciled_users" in observed:
            check({**capture, "report_complete": False}, approval, "UNKNOWN")
