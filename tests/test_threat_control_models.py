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


class DiagramLayoutValidation(unittest.TestCase):
    """The optional drawing fields that let a model reproduce the reviewed diagram layout."""

    def setUp(self):
        self.model = yaml.safe_load((DOCS / "_data/threat_control_models/claude-tag.yml").read_text())
        self.guide = (DOCS / "_guides/claude-tag.md").read_text()
        validate(self.model, self.guide)

    def rejects(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.model, self.guide)

    def test_column_outside_layout(self):
        self.model["nodes"]["attacker"]["col"] = len(self.model["layout"]["columns"])
        self.rejects("col and row inside it")

    def test_missing_row(self):
        del self.model["nodes"]["attacker"]["row"]
        self.rejects("col and row inside it")

    def test_shared_cell(self):
        poison = self.model["nodes"]["poison"]
        self.model["nodes"]["attacker"].update(col=poison["col"], row=poison["row"])
        self.rejects("share one layout cell")

    def test_position_without_layout(self):
        del self.model["layout"]
        self.rejects("need a layout")

    def test_unknown_layout_key(self):
        self.model["layout"]["zoom"] = 2
        self.rejects("expected fields columns rows")

    def test_drawn_must_be_boolean(self):
        self.model["edges"]["att-poison"]["drawn"] = "no"
        self.rejects("drawn must be true or false")

    def test_hidden_hop_still_validates_path(self):
        self.model["edges"]["att-poison"]["drawn"] = False
        validate(self.model, self.guide)

    def test_bad_points(self):
        self.model["edges"]["att-server"]["points"] = [[36, 89]]
        self.rejects("points must be a list")

    def test_bad_label_anchor(self):
        self.model["edges"]["att-server"]["label_at"][2] = "left"
        self.rejects("label_at must be")

    def test_unknown_edge_key(self):
        self.model["edges"]["att-poison"]["colour"] = "red"
        self.rejects("expected fields from to")

    def test_marker_off_path(self):
        threat = self.model["threats"]["t2"]
        ends = {self.model["edges"][e]["from"] for e in threat["path"]} | {self.model["edges"][e]["to"] for e in threat["path"]}
        threat["marker"] = next(n for n in self.model["nodes"] if n not in ends)
        self.rejects("is not on the attack path")

    def test_coverage_note_for_uncovered_threat(self):
        control = self.model["controls"]["1.1"]
        control["coverage_notes"]["t999"] = "Explains a threat this control does not cover."
        self.rejects("coverage_notes must explain threats in coverage")

    def test_unknown_zone_style(self):
        self.model["zone_styles"]["Your systems"] = "purple"
        self.rejects("invalid zone_styles")

    def test_zone_style_for_unknown_zone(self):
        self.model["zone_styles"]["Somewhere else"] = "tenant"
        self.rejects("invalid zone_styles")
