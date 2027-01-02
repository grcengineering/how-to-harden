# hth-covers: packs/adobe-admin-console/monitoring packs/adobe-commerce/monitoring packs/adobe-creative-cloud/monitoring packs/adobe-workfront/monitoring
# hth-covers: packs/guidewire-cloud/monitoring packs/oracle-fusion-cloud-erp/monitoring packs/oracle-hcm/monitoring packs/veeva-vault/monitoring
"""Verify the eight batch 23 models and their offline evidence boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class EnterpriseApplicationObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "adobe-admin-console", "adobe-commerce", "adobe-creative-cloud", "adobe-workfront",
        "oracle-fusion-cloud-erp", "oracle-hcm", "veeva-vault", "guidewire-cloud",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        baseline, capture = fixture["approval"], fixture["capture"]

        def check(approval, observation, expected="UNKNOWN"):
            baseline_path.write_text(json.dumps(approval))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(observation), capture_output=True,
                                    text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (fixture_contract.EXIT[expected], expected + "\n", ""))

        for field in ("admin_route", "environment_type", "deployment", "context_kind",
                      "query_result", "entry_kind", "grant_authority"):
            if field in capture:
                with self.subTest(context=field):
                    check({**baseline, field: "unsupported"}, {**capture, field: "unsupported"})
        for field in ("level_alias", "role_alias", "unit_alias", "policy_alias", "profile_alias"):
            if field in capture["observed"]:
                for invalid in ([], ["one", "two"]):
                    with self.subTest(single_binding=field, invalid=invalid):
                        values = {**capture["observed"], field: invalid}
                        check({**baseline, "expected": values}, {**capture, "observed": values})
        for field in ("providers", "event_types", "attributes", "methods"):
            if field in capture["observed"]:
                empty_selection = {**capture["observed"], field: []}
                check({**baseline, "expected": empty_selection},
                      {**capture, "observed": empty_selection})
                check(baseline, {**capture, "observed": empty_selection}, "FAIL")
        if "approval_origin" in capture["observed"]:
            for threshold in ("approvals", "builds"):
                disabled = {**capture["observed"], threshold: 0}
                check(baseline, {**capture, "observed": disabled}, "FAIL")
                check({**baseline, "expected": disabled}, {**capture, "observed": disabled})
        if "submitted_at" in capture:
            check(baseline, {**capture, "submitted_at": "2026-12-06T10:45:00Z"}, "FAIL")
            check(baseline, {**capture, "submitted_at": "2026-12-06"})
            check(baseline, {**capture, "submitted_at": "2026-12-06T07:59:00Z"})
            check({**baseline, "due_at": "2026-12-07T00:00:00Z"}, capture)
            report = {"mode": "Report", "status": "Success"}
            check({**baseline, "expected": report}, {**capture, "observed": report})
