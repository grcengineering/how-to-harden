# hth-covers: packs/arcgis-online/monitoring packs/aws/monitoring packs/claude-tag/monitoring packs/salesforce/monitoring
"""Offline pack checks and corpus/linkage regression fixtures."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_threat_control_models import DOCS, check_linkage, inventory, load_yaml


class PackLinks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.docs = Path(temp.name) / "docs"
        files = ["_guides/salesforce.md", "_guides/aws.md", "_data/packs/salesforce.yml",
                 "_data/threat_control_taxonomy.yml", "_data/threat_control_models/salesforce.yml"]
        for name in files:
            (self.docs / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(DOCS / name, self.docs / name)
        self.src = self.docs.parent / "packs/salesforce/monitoring"
        shutil.copytree(DOCS.parent / "packs/salesforce/monitoring", self.src)
        self.file = next(self.src.iterdir())
        self.model_file = self.docs / files[-1]
        self.model = load_yaml(self.model_file.read_text())
        self.data = load_yaml((self.docs / files[2]).read_text())
        self.guide = (self.docs / files[0]).read_text()

    def check(self):
        return check_linkage("salesforce", self.model, self.guide, self.src, self.data)

    def rejects(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            self.check()

    def test_round_trip(self):
        self.assertEqual(self.check(), 1)

    def test_missing_source(self):
        self.file.unlink()
        self.rejects("monitoring source")

    def test_orphan_source(self):
        self.model["controls"]["5.1"]["monitoring"]["status"] = "gap"
        self.rejects("orphan")

    def test_duplicate_source(self):
        shutil.copy(self.file, self.src / "hth-salesforce-5.01-second.py")
        self.rejects("duplicate source")

    def test_wrong_guide_id(self):
        self.model["controls"]["5.1"]["monitoring"]["technique"] = "monitor-other-5-1-api-file"
        self.rejects("mismatched monitoring ID")

    def test_missing_generated_entry(self):
        del self.data["5.1"]["monitoring"]
        self.rejects("generated monitoring entry")

    def test_wrong_pack_backlink(self):
        self.file.write_text(self.file.read_text().replace("/#salesforce/", "/#aws/"))
        self.rejects("mismatched monitoring backlink")

    def test_separate_heading_and_model_links(self):
        code = self.file.read_text()
        guide = "#   guide: https://howtoharden.com/guides/salesforce/#51-enable-event-monitoring-for-api-anomalies"
        dual = code.replace("#   guide:", guide + "\n#   model:")
        self.file.write_text(dual)
        self.assertEqual(self.check(), 1)
        self.file.write_text(dual.replace(guide, guide + "-wrong"))
        self.rejects("mismatched guide heading backlink")
        self.file.write_text(dual.replace("/#salesforce/", "/#aws/"))
        self.rejects("mismatched monitoring backlink")

    def test_wrong_evidence_source(self):
        self.model["controls"]["5.1"]["monitoring"]["source"] = "https://example.invalid/"
        self.rejects("mismatched vendor evidence source")

    def test_orphan_generated_guide(self):
        (self.docs / "_data/packs/other.yml").write_text("'1.1': {'monitoring': {}}")
        with self.assertRaisesRegex(ValueError, "orphan generated monitoring pack other"):
            inventory(self.docs)

    def test_orphan_generated_entry(self):
        self.data["1.1"]["monitoring"] = dict(self.data["5.1"]["monitoring"])
        self.data["1.1"]["monitoring"]["excerpts"] = {"monitor-salesforce-1-1-unused": {"content": "unused"}}
        self.rejects("orphan or mismatched generated")

    def test_duplicate_generated_entry(self):
        self.data["1.1"]["monitoring"] = self.data["5.1"]["monitoring"]
        self.rejects("duplicate generated")

    def test_stale_excerpt(self):
        next(iter(self.data["5.1"]["monitoring"]["excerpts"].values()))["content"] = "stale"
        self.rejects("generated monitoring entry")

    def test_wrong_section_include(self):
        self.guide = self.guide.replace('vendor="salesforce" section="5.1"', 'vendor="salesforce" section="3.1"')
        self.rejects("missing monitoring Code Pack include")

    def test_modes(self):
        self.assertEqual(inventory(self.docs), ["aws"])
        with self.assertRaisesRegex(ValueError, "full coverage failed; missing: aws"):
            inventory(self.docs, full=True)
        (self.docs / "_guides/aws.md").unlink()
        self.assertEqual(inventory(self.docs, full=True), [])

    def test_duplicate_slug(self):
        shutil.copy(self.docs / "_guides/aws.md", self.docs / "_guides/other.md")
        with self.assertRaisesRegex(ValueError, "duplicate guide slug"):
            inventory(self.docs)

    def test_orphan_model(self):
        self.model_file.with_name("other.yml").touch()
        with self.assertRaisesRegex(ValueError, "orphan model"):
            inventory(self.docs)

    def test_duplicate_model(self):
        self.model_file.with_suffix(".yaml").touch()
        with self.assertRaisesRegex(ValueError, "duplicate model"):
            inventory(self.docs)

    def test_duplicate_yaml_id(self):
        with self.assertRaisesRegex(ValueError, "duplicate YAML key"):
            load_yaml("controls: {abc: 1, abc: 2}")


class OfflineSignals(unittest.TestCase):
    def verdict(self, slug, args, capture, wanted):
        script, = (DOCS.parent / "packs" / slug / "monitoring").glob("*.py")
        result = subprocess.run([sys.executable, str(script), *args], input=json.dumps(capture),
                                capture_output=True, text=True, check=False)
        self.assertEqual((result.stdout.strip(), result.stderr, result.returncode),
                         (wanted, "", {"PASS": 0, "FAIL": 1, "UNKNOWN": 2}[wanted]))

    def test_channel(self):
        ident = "slch_01test"
        row = {"type": "slack_channel", "id": ident, "settings": {"enabled": False},
               "sources": {"enabled": {"type": "slack_default"}}, "secret": "redaction-canary"}
        self.verdict("claude-tag", [ident], row, "PASS")
        row["settings"]["enabled"] = True
        self.verdict("claude-tag", [ident], row, "FAIL")
        self.verdict("claude-tag", ["slch_other"], row, "UNKNOWN")
        del row["sources"]
        self.verdict("claude-tag", [ident], row, "UNKNOWN")

    def test_event_file(self):
        day, org = "2020-01-31", "00D000000000001"
        row = {"attributes": {"type": "EventLogFile"}, "LogDate": day + "T00:00:00Z",
               "EventType": "API", "Interval": "Daily", "LogFile": "redaction-canary"}
        capture = {"org_id": org, "day": day, "query_covers_day": True, "delivery_window_closed": True, "within_retention": True,
                   "licensed_activity_expected": True, "result": {"records": [row], "done": True, "totalSize": 1}}
        self.verdict("salesforce", [org, day], capture, "PASS")
        row["Interval"] = "Hourly"
        self.verdict("salesforce", [org, day], capture, "FAIL")
        capture["result"]["done"] = False
        self.verdict("salesforce", [org, day], capture, "UNKNOWN")
        capture["result"]["done"] = True
        self.verdict("salesforce", ["00D000000000002", day], capture, "UNKNOWN")
        self.verdict("salesforce", [org, day], {**capture, "within_retention": False}, "UNKNOWN")
        del capture["query_covers_day"]
        self.verdict("salesforce", [org, day], capture, "UNKNOWN")

    def test_organization_features(self):
        org = "o-abcdefghij"
        capture = {"Organization": {"Id": org, "FeatureSet": "ALL", "MasterAccountEmail": "redaction-canary"}}
        self.verdict("aws", [org], capture, "PASS")
        capture["Organization"]["FeatureSet"] = "CONSOLIDATED_BILLING"
        self.verdict("aws", [org], capture, "FAIL")
        self.verdict("aws", ["o-0123456789"], capture, "UNKNOWN")
        del capture["Organization"]["FeatureSet"]
        self.verdict("aws", [org], capture, "UNKNOWN")

    def test_internal_portal(self):
        org = "0123456789ABCDEF"
        portal = {"id": org, "user": {"orgId": org, "username": "redaction-canary"}, "access": "private",
                  "canSharePublic": False, "isPortal": False, "isVerified": False}
        self.verdict("arcgis-online", [org], portal, "PASS")
        for changed, wanted in [({"access": "public"}, "FAIL"), ({"canSharePublic": True}, "FAIL"),
                                ({"canSharePublic": "false"}, "UNKNOWN"), ({"user": {}}, "UNKNOWN"),
                                ({"isVerified": True}, "UNKNOWN"), ({"id": "other"}, "UNKNOWN")]:
            self.verdict("arcgis-online", [org], {**portal, **changed}, wanted)
