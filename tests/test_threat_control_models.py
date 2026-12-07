"""Mutate one valid model at a time so failures exercise the production validator."""
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_threat_control_models import DOCS, validate


class ModelValidation(unittest.TestCase):
    def setUp(self):
        self.model = yaml.safe_load((DOCS / "_data/threat_control_models/salesforce.yml").read_text())
        self.guide = (DOCS / "_guides/salesforce.md").read_text()
        self.threat = self.model["threats"]["t2"]
        validate(self.model, self.guide)

    def rejects(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.model, self.guide)

    def test_missing_path(self):
        del self.threat["path"]
        self.rejects("expected fields")

    def test_empty_path(self):
        self.threat["path"] = []
        self.rejects("missing path edges")

    def test_missing_final_edge(self):
        self.threat["path"].pop()
        self.rejects("does not reach")

    def test_disconnected_known_edge(self):
        self.threat["path"][1] = "delegated"
        self.rejects("disconnected")

    def test_reversed_edge(self):
        self.model["edges"]["sign-in"].reverse()
        self.rejects("reversed")

    def test_unknown_edge(self):
        self.threat["path"][1] = "absent"
        self.rejects("unknown path edge")

    def test_missing_origin(self):
        self.threat["path"].pop(0)
        self.rejects("start at the threat actor")

    def test_unpublished_control(self):
        self.model["controls"]["6.1"] = self.model["controls"]["1.1"]
        self.rejects("no published guide control")

    def test_disconnected_component(self):
        self.model["nodes"]["visitor"] = dict(self.model["nodes"]["actor"])
        self.model["nodes"]["other"] = dict(self.model["nodes"]["storage"])
        self.model["edges"]["isolated"] = ["visitor", "other"]
        self.rejects("disconnected model components")

    def test_unreachable_node(self):
        self.model["nodes"]["other"] = dict(self.model["nodes"]["storage"])
        self.rejects("disconnected model nodes")

    def test_missing_control(self):
        del self.model["controls"]["2.1"]
        self.rejects("published controls missing")

    def test_placeholder(self):
        self.model["controls"]["1.1"]["basis"] = "TBD"
        self.rejects("missing coverage evidence")

    def test_unverified_id(self):
        self.threat["mappings"] = ["T0000"]
        self.rejects("unverified or retired")
