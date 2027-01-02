# hth-covers: packs/coda/monitoring packs/dochub/monitoring packs/document360/monitoring packs/front/monitoring
# hth-covers: packs/gong/monitoring packs/goto-meeting/monitoring packs/ringcentral-ringex/monitoring packs/webex/monitoring
"""Check batch 25's linked monitoring sources against synthetic observations."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class CollaborationObservations(fixture_contract.SecurityPlatformObservations):
    guides = ("coda", "document360", "dochub", "front", "ringcentral-ringex",
              "webex", "goto-meeting", "gong")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture, approval = fixture["capture"], fixture["approval"]

        def unknown(record, baseline=approval):
            baseline_path.write_text(json.dumps(baseline))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (2, "UNKNOWN\n", ""))

        for field in ("organization_type", "extension_type", "sync_mode", "identity_route",
                      "password_authority", "timer", "setting", "record_kind", "client", "region"):
            if field in capture:
                unknown({**capture, field: "unsupported"}, {**approval, field: "unsupported"})
        if "region" in capture:
            unknown({**capture, "region": "CA"})
        if "terminal_page" in capture:
            unknown({**capture, "terminal_page": False})
        if "matched_rows_before_projection" in capture:
            for total in (True, 1, 10000):
                unknown({**capture, "matched_rows_before_projection": total})
        if "host_can_change" in capture["observed"]:
            unknown({**capture, "observed": {**capture["observed"], "minutes": 7}})
        if "host_can_change" in capture["observed"] or "setting" in capture:
            timer = "minutes" if "host_can_change" in capture["observed"] else "days"
            disabled = {**capture["observed"], "enabled": False, timer: None}
            baseline_path.write_text(json.dumps(approval))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps({**capture, "observed": disabled}),
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (1, "FAIL\n", ""))
        for field in ("regions", "profile_alias", "role_alias", "methods", "event_types", "networks"):
            if field in capture["observed"]:
                empty = {**capture["observed"], field: []}
                unknown({**capture, "observed": empty}, {**approval, "expected": empty})
