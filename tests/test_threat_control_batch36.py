# hth-covers: packs/knowbe4/monitoring packs/krisp/monitoring packs/langchain/monitoring packs/lokalise/monitoring
# hth-covers: packs/lovable/monitoring packs/make/monitoring packs/mentlio/monitoring packs/mulesoft-anypoint/monitoring
"""Exercise local evidence for all eight batch 36 guides."""
import json
import subprocess
import sys

import test_threat_control_batch19 as contract


class Batch36Observations(contract.SecurityPlatformObservations):
    guides = ("knowbe4", "krisp", "langchain", "lokalise",
              "lovable", "make", "mentlio", "mulesoft-anypoint")

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        record = fixture["capture"]
        baseline_path.write_text(json.dumps(fixture["approval"]))

        def unknown(changes):
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps({**record, **changes}), text=True,
                                    capture_output=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (contract.EXIT["UNKNOWN"], "UNKNOWN\n", ""))

        common = {"tenant", "parent", "subject", "case", "source", "custodian",
                  "complete", "captured_at", "observed", "window_start", "window_end"}
        for field in record.keys() - common:
            with self.subTest(prerequisite=field):
                unknown({field: None})

        if "export_rows" in record:
            unknown({"export_rows": 1000})
            unknown({"export_rows": record["observed"]["count"] - 1})
        if record.get("api_version"):
            unknown({"http_status": 403})
            unknown({"api_version": "unreviewed-version"})
        if "screen_days" in record["observed"]:
            unknown({"observed": {"screen_days": 91}})
        if record.get("event_class_uid"):
            unknown({"event_class_uid": 0})
        if "last_scan_at" in record:
            unknown({"last_scan_at": "2020-01-01T00:00:00Z"})
            unknown({"last_scan_at": fixture["approval"]["review_at"]})
