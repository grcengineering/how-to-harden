# hth-covers: packs/amazon-bedrock/monitoring packs/cisco-ai-defense/monitoring packs/coveo/monitoring packs/glean/monitoring
# hth-covers: packs/google-drive/monitoring packs/google-workspace/monitoring packs/microsoft-dynamics-365/monitoring packs/salesforce-agentforce/monitoring
"""Check the local observation contract and batch 30 product boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class WorkspaceAndAiObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "amazon-bedrock", "google-drive", "google-workspace", "microsoft-dynamics-365",
        "salesforce-agentforce", "cisco-ai-defense", "glean", "coveo",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        baseline = fixture["approval"]
        observed = capture["observed"]

        def check(record, expected_verdict, approval=baseline):
            baseline_path.write_text(json.dumps(approval))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (fixture_contract.EXIT[expected_verdict], expected_verdict + "\n", ""))

        other_scope = {
            "enforcement_scope": "organization", "guardrail_state": "draft",
            "service_plane": "bedrock", "endpoint_type": "Gateway",
            "sharing_policy": "trust-rules", "resolved_scope": False,
            "default_for": "existing-items", "resource_kind": "file",
            "assignment_target": "other-application", "ip_condition_verified": False,
            "assignment_kind": "inherited", "agent_type": "AgentforceEmployeeAgent",
            "identity_source": "channel-user", "inventory_kind": "last-run-results",
            "release_scope_verified": False, "terminal_page": False,
            "association_scope": "policy-only", "event_source": "inspection",
            "deployment_stage": "verified-setup", "datasource_type": "native",
            "explicit_decision": False, "index_current": False, "group_kind": "other",
            "truncated": True, "deduplicated": False,
        }
        for field in other_scope.keys() & capture.keys():
            check({**capture, field: other_scope[field]}, "UNKNOWN")
        for field in observed:
            if field.endswith("_alias"):
                for ambiguous in ([], ["one", "two"]):
                    check({**capture, "observed": {**observed, field: ambiguous}}, "UNKNOWN")
        for field in ("condition_aliases", "test_definitions"):
            if field in observed:
                empty = {**observed, field: []}
                check({**capture, "observed": empty}, "FAIL")
                check({**capture, "observed": empty}, "UNKNOWN", {**baseline, "expected": empty})
        if "connection_state" in observed:
            check({**capture, "observed": {**observed, "connection_state": "active"}}, "UNKNOWN")
        if "version" in observed:
            check({**capture, "observed": {**observed, "version": "DRAFT"}}, "UNKNOWN")
