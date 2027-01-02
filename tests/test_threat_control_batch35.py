# hth-covers: packs/hackerone/monitoring packs/humanlayer/monitoring packs/idrive/monitoring packs/informatica-address-verification/monitoring
# hth-covers: packs/inspect/monitoring packs/jupiterone/monitoring packs/kanban-tool/monitoring packs/kernel/monitoring
"""Exercise batch 35's captured observations without connecting to any product."""
import json
import subprocess
import sys

import test_threat_control_batch19 as contract


class Batch35Observations(contract.SecurityPlatformObservations):
    guides = ("hackerone", "humanlayer", "idrive", "informatica-address-verification",
              "inspect", "jupiterone", "kanban-tool", "kernel")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        approval = fixture["approval"]
        capture = fixture["capture"]
        observed = capture["observed"]

        def verdict(record, baseline=approval, expected="UNKNOWN"):
            baseline_path.write_text(json.dumps(baseline))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), text=True,
                                    capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (contract.EXIT[expected], expected + "\n", ""))

        common = {"tenant", "parent", "subject", "case", "source", "custodian",
                  "complete", "captured_at", "observed", "window_start", "window_end"}
        for key in capture.keys() - common:
            with self.subTest(prerequisite=key):
                verdict({**capture, key: None})

        if "period_from" in capture:
            verdict({**capture, "period_from": capture["period_until"]})
        if "agent_repositories" in observed:
            verdict(capture, {**approval, "expected": {"agent_repositories": []}})
        if "checksum" in observed:
            verdict({**capture, "observed": {"checksum": "a" * 40}})
        if "expires_at" in observed:
            for expiry in ("never", "2025-12-01T00:00:00Z"):
                verdict(capture, {**approval, "expected": {"expires_at": expiry}})

        if "hard_usd_cents" in observed:
            verdict(capture, {**approval, "expected": {**observed, "hard_usd_cents": 0}})
            verdict({**capture, "observed": {**observed, "soft_usd_cents": observed["hard_usd_cents"]}})
        if capture.get("stream") == "audit-events":
            verdict({**capture, "captured_at": capture["window_end"]})

        if "project_binding" in observed:
            org_wide = {**capture, "observed": {"project_binding": []}}
            verdict(org_wide, expected="FAIL")
            verdict({**org_wide, "binding_resolved": False})
            verdict(org_wide, {**approval, "expected": {"project_binding": []}})
