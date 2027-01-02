# hth-covers: packs/anaplan/monitoring packs/braze/monitoring packs/captivateiq/monitoring packs/customer-io/monitoring
# hth-covers: packs/gainsight-px/monitoring packs/google-ads/monitoring packs/klaviyo/monitoring packs/mailchimp/monitoring
"""Exercise batch 24's local observations and their evidence boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class MarketingPlanningObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "anaplan", "captivateiq", "braze", "customer-io",
        "klaviyo", "mailchimp", "google-ads", "gainsight-px",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        approval, capture = fixture["approval"], fixture["capture"]

        def unknown(observation, baseline=approval):
            baseline_path.write_text(json.dumps(baseline))
            result = subprocess.run(
                [sys.executable, str(path), str(baseline_path)],
                input=json.dumps(observation), capture_output=True, text=True, timeout=5,
            )
            self.assertEqual((result.returncode, result.stdout, result.stderr), (2, "UNKNOWN\n", ""))

        for field in ("tenant_kind", "role_family", "identity_scope", "client_type",
                      "routing_state", "user_level", "account_relationship", "access_kind"):
            if field in capture:
                unknown({**capture, field: "uncovered"}, {**approval, field: "uncovered"})
        if "effective_at" in capture:
            unknown({**capture, "effective_at": "2026-12-07T00:00:00Z"})
        if "query_limit" in capture:
            unknown({**capture, "query_limit": capture["returned_rows"]})
            unknown({**capture, "returned_rows": 0})
            unknown({**capture, "captured_at": capture["window_end"]})
        for field in ("networks", "domains", "patterns", "topics", "profile_alias", "role_alias"):
            if field in capture["observed"]:
                values = {**capture["observed"], field: []}
                unknown({**capture, "observed": values}, {**approval, "expected": values})
