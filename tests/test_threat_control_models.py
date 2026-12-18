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

    def add_rows(self, count):
        """Give injected nodes empty layout rows so only the property under test fails."""
        rows = self.model["layout"]["rows"]
        self.rows = len(rows)
        rows.extend([rows[-1] + 88 * (i + 1) for i in range(count)])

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
        self.threat["path"][1] = "logs-siem"
        self.rejects("disconnected")

    def test_reversed_edge(self):
        edge = self.model["edges"]["users-login"]
        edge["from"], edge["to"] = edge["to"], edge["from"]
        self.rejects("reversed")

    def test_unknown_edge(self):
        self.threat["path"][1] = "absent"
        self.rejects("unknown path edge")

    def test_missing_origin(self):
        self.threat["path"] = self.threat["path"][2:]
        self.rejects("start at the threat actor")

    def test_unpublished_control(self):
        self.model["controls"]["6.1"] = self.model["controls"]["1.1"]
        self.rejects("no published guide control")

    def test_disconnected_component(self):
        self.add_rows(2)
        self.model["nodes"]["visitor"] = {**self.model["nodes"]["attacker"], "row": self.rows}
        self.model["nodes"]["other"] = {**self.model["nodes"]["sensitive"], "row": self.rows + 1}
        self.model["edges"]["isolated"] = ["visitor", "other", "reaches"]
        self.rejects("disconnected model components")

    def test_unreachable_node(self):
        self.add_rows(1)
        self.model["nodes"]["other"] = {**self.model["nodes"]["sensitive"], "row": self.rows}
        self.rejects("disconnected model nodes")

    def test_missing_control(self):
        del self.model["controls"]["2.1"]
        self.rejects("published controls missing")

    def test_placeholder(self):
        self.model["controls"]["1.1"]["basis"] = "TBD"
        self.rejects("missing coverage evidence")

    def test_unverified_id(self):
        self.threat["attack"] = [{"id": "T0000", "tactic": "Execution"}]
        self.rejects("unverified or retired")

    def test_missing_threat_design_field(self):
        for field in ("description", "marker", "stride", "pasta", "incidents", "phantom_b"):
            with self.subTest(field=field):
                model = yaml.safe_load((DOCS / "_data/threat_control_models/salesforce.yml").read_text())
                del model["threats"]["t2"][field]
                with self.assertRaises(ValueError):
                    validate(model, self.guide)

    def test_missing_control_design_field(self):
        for field in ("coverage_notes", "public_use"):
            with self.subTest(field=field):
                model = yaml.safe_load((DOCS / "_data/threat_control_models/salesforce.yml").read_text())
                del model["controls"]["1.1"][field]
                with self.assertRaises(ValueError):
                    validate(model, self.guide)

    def test_control_needs_d3fend_or_note(self):
        control = self.model["controls"]["1.1"]
        control["d3fend"] = []
        control.pop("d3fend_note", None)
        with self.assertRaises(ValueError):
            validate(self.model, self.guide)

    def test_incident_needs_known_source(self):
        self.threat["incidents"] = [{"source": "no-such-source", "summary": "Made up."}]
        with self.assertRaises(ValueError):
            validate(self.model, self.guide)

    def test_campaign_flag_needs_model_campaign(self):
        flagged = next(row for t in self.model["threats"].values() for row in t["attack"] if row.get("campaign"))
        assert flagged
        del self.model["campaign"]
        self.rejects("campaign")

    def test_guide_needs_attack_prevented(self):
        self.guide = self.guide.replace("**Attack Prevented:**", "**Attack text:**")
        with self.assertRaises(ValueError):
            validate(self.model, self.guide)

    def test_zone_box_for_unknown_zone(self):
        self.model["layout"]["zones"]["Nowhere"] = [0, 0, 10, 10]
        with self.assertRaises(ValueError):
            validate(self.model, self.guide)

    def test_zone_box_bad_length(self):
        zone = next(iter(self.model["layout"]["zones"]))
        self.model["layout"]["zones"][zone] = [0, 0, 10]
        with self.assertRaises(ValueError):
            validate(self.model, self.guide)

    def test_optional_labels_must_be_text(self):
        for key in ("parts_label", "diagram_description"):
            with self.subTest(key=key):
                self.model[key] = ["not text"]
                with self.assertRaisesRegex(ValueError, f"{key} must be text"):
                    validate(self.model, self.guide)
                del self.model[key]

    def test_flow_marker_on_path(self):
        self.assertEqual(self.model["threats"]["t5"]["marker"], "vendor-api")
        validate(self.model, self.guide)

    def test_flow_marker_off_path(self):
        threat = self.model["threats"]["t5"]
        threat["marker"] = next(e for e in self.model["edges"] if e not in threat["path"])
        self.rejects("is not a part or drawn flow on the attack path")

    def checked(self, result="none"):
        """A vendor check that read every source, with no change notes, so one property can be broken at a time."""
        for control in self.model["controls"].values():
            control.pop("changed_since_guide", None)
        self.model["vendor_check"] = {"checked_on": "2026-12-07", "baseline": "2026-08-03", "result": result,
                                      "sources": list(self.model["sources"])}
        return self.model["vendor_check"]

    def note(self, sources):
        control = next(iter(self.model["controls"].values()))
        control["changed_since_guide"] = [{"note": "The vendor moved this setting.", "date": "Nov 2026", "sources": sources}]
        return control

    def test_vendor_check_passes(self):
        self.checked()
        validate(self.model, self.guide)
        self.checked("changes")
        self.note([next(iter(self.model["sources"]))])
        validate(self.model, self.guide)

    def test_vendor_check_required(self):
        del self.model["vendor_check"]
        self.rejects("vendor_check")

    def test_vendor_check_dates(self):
        self.checked()["baseline"] = "2027-01-01"
        self.rejects("baseline first")

    def test_unchecked_needs_reason(self):
        self.checked("unchecked")
        self.rejects("give a reason exactly when the result is unchecked")

    def test_none_needs_pages_read(self):
        check = self.checked()
        self.model["sources"] = {}
        for threat in self.model["threats"].values():
            threat["incidents"] = []
        for control in self.model["controls"].values():
            control["public_use"] = []
        for node in self.model["nodes"].values():
            node.pop("sources", None)
        check["sources"] = []
        self.rejects("list the official vendor pages that were read")

    def test_change_note_needs_known_source(self):
        self.checked("changes")
        self.note(["no-such-source"])
        self.rejects("sources must be distinct keys")

    def test_change_note_needs_a_source(self):
        self.checked("changes")
        self.note([])
        self.rejects("needs text, a date with a year and an official source")

    def test_result_matches_change_notes(self):
        self.checked("changes")
        self.rejects("result is changes exactly when")
        self.checked("none")
        self.note([next(iter(self.model["sources"]))])
        self.rejects("result is changes exactly when")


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
        ends = set()
        for e in threat["path"]:
            edge = self.model["edges"][e]
            ends |= set(edge[:2]) if isinstance(edge, list) else {edge["from"], edge["to"]}
        threat["marker"] = next(n for n in self.model["nodes"] if n not in ends)
        self.rejects("is not a part or drawn flow on the attack path")

    def test_coverage_note_for_uncovered_threat(self):
        control = self.model["controls"]["1.1"]
        control["coverage_notes"]["t999"] = "Explains a threat this control does not cover."
        self.rejects("coverage_notes must explain every threat in coverage")

    def test_node_sources_count_as_cited(self):
        self.model["sources"]["arch-page"] = {"title": "Architecture page", "date": "Undated, read Dec 2026",
                                             "by": "Salesforce", "url": "https://help.salesforce.com/example"}
        self.rejects("sources not cited")
        next(iter(self.model["nodes"].values()))["sources"] = ["arch-page"]
        validate(self.model, self.guide)

    def test_node_source_must_be_a_model_source(self):
        next(iter(self.model["nodes"].values()))["sources"] = ["no-such-source"]
        self.rejects("sources must be distinct keys")

    def test_node_sources_not_empty(self):
        next(iter(self.model["nodes"].values()))["sources"] = []
        self.rejects("must name at least one source")

    def test_auth0_steps_and_outcomes_validate(self):
        model = yaml.safe_load((DOCS / "_data/threat_control_models/auth0.yml").read_text())
        validate(model, (DOCS / "_guides/auth0.md").read_text())
        self.assertTrue(all(len(t["steps"]) == len(t["path"]) and t["outcome"]["cell"] for t in model["threats"].values()))

    def first_threat(self):
        return next(iter(self.model["threats"].values()))

    def test_steps_match_path(self):
        self.tell_all()
        threat = self.first_threat()
        validate(self.model, self.guide)
        threat["steps"] = threat["steps"][1:]
        self.rejects("one action for each hop")

    def test_steps_are_short(self):
        threat = self.first_threat()
        threat["steps"] = ["A step that is far too long to sit beside a number"] * len(threat["path"])
        self.rejects("32 characters or fewer")

    def free_cell(self):
        used = {(n["col"], n["row"]) for n in self.model["nodes"].values()}
        layout = self.model["layout"]
        return next([c, r] for c in range(len(layout["columns"])) for r in range(len(layout["rows"])) if (c, r) not in used)

    def tell_all(self):
        for threat in self.model["threats"].values():
            threat["steps"] = ["One step"] * len(threat["path"])
            threat["outcome"] = {"label": "Data taken", "sub": "Records copied out", "cell": self.free_cell()}

    def test_outcome_in_free_cell(self):
        self.tell_all()
        validate(self.model, self.guide)

    def test_outcome_cell_taken(self):
        node = self.model["nodes"]["attacker"]
        self.first_threat()["outcome"] = {"label": "Data taken", "sub": "Records copied out", "cell": [node["col"], node["row"]]}
        self.rejects("already used by a part")

    def test_outcome_cell_needs_layout(self):
        for node in self.model["nodes"].values():
            del node["col"], node["row"]
        del self.model["layout"]
        self.first_threat()["outcome"] = {"label": "Data taken", "sub": "Records copied out", "cell": [0, 0]}
        self.rejects("a cell needs a layout")

    def test_outcome_points_need_cell(self):
        self.first_threat()["outcome"] = {"label": "Data taken", "sub": "Records copied out", "points": [[0, 0], [5, 0]]}
        self.rejects("with a cell")

    def test_steps_on_one_threat_need_all(self):
        for other in list(self.model["threats"].values())[1:]:
            other.pop("steps", None)
            other.pop("outcome", None)
        threat = self.first_threat()
        threat["steps"] = ["One step"] * len(threat["path"])
        threat["outcome"] = {"label": "Data taken", "sub": "Records copied out", "cell": self.free_cell()}
        if len(self.model["threats"]) > 1:
            self.rejects("every threat needs steps and an outcome")

    def test_environment_diagram(self):
        from validate_threat_control_models import environment_diagram
        model = yaml.safe_load((DOCS / "_data/threat_control_models/auth0.yml").read_text())
        self.assertTrue(environment_diagram(model))
        self.assertTrue(environment_diagram(self.model))
        for threat in self.model["threats"].values():
            threat.pop("steps", None)
            threat.pop("outcome", None)
        self.assertFalse(environment_diagram(self.model))

    def test_outcome_needs_cell_in_hand_layout(self):
        self.tell_all()
        del self.first_threat()["outcome"]["cell"]
        self.rejects("with a cell in a hand layout")

    def test_unknown_zone_style(self):
        self.model["zone_styles"]["Your systems"] = "purple"
        self.rejects("zone_styles must give every zone a known style")

    def test_zone_style_for_unknown_zone(self):
        self.model["zone_styles"]["Somewhere else"] = "tenant"
        self.rejects("zone_styles must give every zone a known style")
