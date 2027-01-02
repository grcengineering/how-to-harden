# hth-covers: packs/copilot-studio/monitoring packs/google-gemini-enterprise/monitoring packs/google-vertex-ai/monitoring packs/microsoft-365-copilot/monitoring
# hth-covers: packs/microsoft-365/monitoring packs/microsoft-defender-for-office-365/monitoring packs/microsoft-foundry/monitoring packs/microsoft-power-platform/monitoring
"""Verify offline observations across tenant, agent, resource and policy boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class MicrosoftGoogleObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "microsoft-365", "microsoft-365-copilot", "copilot-studio",
        "microsoft-defender-for-office-365", "microsoft-foundry",
        "microsoft-power-platform", "google-gemini-enterprise", "google-vertex-ai",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        baseline = fixture["approval"]
        capture = fixture["capture"]
        observed = capture["observed"]
        cases = []
        other_context = {
            "resource_kind": "other-resource", "assistant_scope": "other-assistant",
            "policy_version_requested": 1, "conditional_bindings_present": True,
            "policy_view": "proposed", "rule_form": "conditional",
            "config_view": "spec", "perimeter_type": "bridge",
            "network_type": "customer-managed", "rule_family": "EOPProtectionPolicyRule",
            "legacy_client_block_grant_confirmed": False, "revision_state": "draft",
            "truncated": True, "deduplicated": False,
        }
        for key in other_context.keys() & capture.keys():
            cases.append((baseline, {**capture, key: other_context[key]}, "UNKNOWN"))
        for field in observed:
            if field.endswith("_alias"):
                for invalid in ([], ["aliasA", "aliasB"]):
                    cases.append((baseline, {**capture, "observed": {**observed, field: invalid}}, "UNKNOWN"))
        if "model_actions" in observed:
            invalid = {"model_actions": ["modelA:unknown"]}
            cases.append(({**baseline, "expected": invalid}, {**capture, "observed": invalid}, "UNKNOWN"))
        if "labels" in observed:
            empty = {**observed, "labels": []}
            cases.append(({**baseline, "expected": empty}, {**capture, "observed": empty}, "UNKNOWN"))
            cases.append((baseline, {**capture, "observed": empty}, "FAIL"))
        if "inbound_exceptions" in observed:
            reversed_lists = {**observed, "inbound_exceptions": observed["outbound_exceptions"],
                              "outbound_exceptions": observed["inbound_exceptions"]}
            cases.append((baseline, {**capture, "observed": reversed_lists}, "FAIL"))
            cases.append((baseline, {**capture, "observed": {**observed, "inbound_exceptions": ["ALL_TENANTS"]}}, "FAIL"))
        for approved, record, verdict in cases:
            baseline_path.write_text(json.dumps(approved))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (fixture_contract.EXIT[verdict], verdict + "\n", ""))
