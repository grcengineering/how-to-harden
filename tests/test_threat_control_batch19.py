# hth-covers: packs/aqua-security/monitoring packs/armis-centrix/monitoring packs/black-kite/monitoring packs/bright-security/monitoring
# hth-covers: packs/cisco-umbrella/monitoring packs/netskope/monitoring packs/qualys/monitoring packs/rapid7/monitoring
"""Evaluate batch 19 monitoring excerpts with synthetic local evidence."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
GUIDES = (
    "aqua-security", "armis-centrix", "black-kite", "bright-security",
    "cisco-umbrella", "netskope", "qualys", "rapid7",
)
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}


class SecurityPlatformObservations(unittest.TestCase):
    guides = GUIDES

    def test_local_evidence_and_reciprocal_ids(self):
        for slug in self.guides:
            model = yaml.safe_load((ROOT / f"docs/_data/threat_control_models/{slug}.yml").read_text())
            packs = yaml.safe_load((ROOT / f"docs/_data/packs/{slug}.yml").read_text())
            fixtures = json.loads((ROOT / f"tests/fixtures/threat-control-{slug}.json").read_text())
            linked = {n: c["monitoring"]["technique"] for n, c in model["controls"].items()
                      if c["monitoring"]["status"] == "pack"}
            self.assertEqual(set(linked.values()), set(fixtures))
            self.assertEqual(set(linked), {n for n, p in packs.items() if "monitoring" in p})
            for section, key in linked.items():
                with self.subTest(guide=slug, control=section), tempfile.TemporaryDirectory() as temp:
                    entry = packs[section]["monitoring"]
                    self.assertEqual(set(entry["excerpts"]), {key})
                    path = ROOT / "packs" / slug / "monitoring" / entry["filename"]
                    excerpt = path.read_text().split(f"# HTH Guide Excerpt: begin {key}\n")[1]
                    self.assertEqual(excerpt.split(f"# HTH Guide Excerpt: end {key}")[0].rstrip(),
                                     entry["excerpts"][key]["content"].rstrip())
                    self.check_observation(path, fixtures[key], Path(temp) / "baseline.json")

    def check_observation(self, path, fixture, baseline_path):
        capture, baseline = fixture["capture"], fixture["approval"]
        observed = capture["observed"]

        def verdict(record, expected, approval=baseline):
            baseline_path.write_text(json.dumps(approval))
            result = subprocess.run([sys.executable, str(path), str(baseline_path)],
                                    input=json.dumps(record), capture_output=True, text=True, timeout=5)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (EXIT[expected], expected + "\n", ""))

        verdict(capture, "PASS")
        self.assertEqual(set(fixture["mismatches"]), set(observed))
        for field, other in fixture["mismatches"].items():
            verdict({**capture, "observed": {**observed, field: other}}, "FAIL")
            verdict({**capture, "observed": {**observed, field: None}}, "UNKNOWN")
            verdict({**capture, "observed": {k: v for k, v in observed.items() if k != field}}, "UNKNOWN")
            if isinstance(other, list):
                verdict({**capture, "observed": {**observed, field: other + other}}, "UNKNOWN")
        for field in ("tenant", "parent", "subject", "case", "custodian", "source"):
            verdict({**capture, field: "other-case"}, "UNKNOWN")
        for when in ("1999-01-01T00:00:00Z", "2099-01-01T00:00:00Z", "2026-12-06"):
            verdict({**capture, "captured_at": when}, "UNKNOWN")
        verdict({**capture, "complete": False}, "UNKNOWN")
        verdict({**capture, "observed": {**observed, "unexpected": "redacted"}}, "UNKNOWN")
        verdict(capture, "UNKNOWN", {**baseline, "max_age_seconds": True})
        if "http_status" in capture:
            verdict({**capture, "http_status": 403}, "UNKNOWN")
        if "window_start" in capture:
            verdict({**capture, "window_end": capture["window_start"]}, "UNKNOWN")
            verdict(capture, "UNKNOWN", {**baseline, "expected": {"count": 0}})
            verdict({**capture, "observed": {"count": 0}}, "FAIL")
        if "platform_login_enabled" in capture:
            for mode in (True, None, 0):
                verdict({**capture, "platform_login_enabled": mode}, "UNKNOWN")
        if "order" in observed:
            verdict({**capture, "observed": {"order": list(reversed(observed["order"]))}}, "FAIL")
            for sequence in ([], ["only-rule"], [f"rule-{n}" for n in range(257)]):
                verdict({**capture, "observed": {"order": sequence}}, "UNKNOWN")
        for field in ("binding", "vault", "profile", "baseline", "assignment", "role", "source_alias"):
            if field in observed:
                for invalid in ([], ["aliasA", "aliasB"]):
                    fields = {**observed, field: invalid}
                    verdict({**capture, "observed": fields}, "UNKNOWN", {**baseline, "expected": fields})
