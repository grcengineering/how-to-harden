# hth-covers: packs/bito/monitoring packs/hermes/monitoring packs/oh-my-pi/monitoring packs/opencode/monitoring
# hth-covers: packs/pi/monitoring packs/qodo/monitoring packs/sourcegraph-cody/monitoring packs/tabnine/monitoring
"""Check synthetic observations across distinct agent and enterprise surfaces."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class CodingAssistantObservations(fixture_contract.SecurityPlatformObservations):
    guides = ("hermes", "oh-my-pi", "opencode", "pi", "qodo",
              "sourcegraph-cody", "tabnine", "bito")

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
                    "captured_at", "complete", "observed"}
        for field in capture.keys() - envelope:
            with self.subTest(context=field):
                wrong = not capture[field] if isinstance(capture[field], bool) else "unrelated-surface"
                verify({**capture, field: wrong}, approval, "UNKNOWN")

        for field, value in capture["observed"].items():
            with self.subTest(observation=field):
                if path.parents[1].name == "opencode" and value == ["ruleA", "ruleB"]:
                    verify({**capture, "observed": {field: list(reversed(value))}}, approval, "FAIL")
                    verify({**capture, "observed": {field: []}}, approval, "FAIL")
                    verify(capture, {**approval, "expected": {field: []}}, "UNKNOWN")
                if field == "duration_days":
                    invalid = {**capture["observed"], field: 8}
                    verify({**capture, "observed": invalid}, approval, "UNKNOWN")
                    verify(capture, {**approval, "expected": invalid}, "UNKNOWN")
