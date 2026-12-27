import copy
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_plausibility import check
from validate_method import validate_findings, validate_log, validate_registry


class FormatChecks(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads((ROOT / "example/people.json").read_text())
        self.findings = json.loads((ROOT / "example/findings_demo.json").read_text())
        self.log = (ROOT / "example/research_log/log_demo.jsonl").read_text().splitlines()

    def test_examples_are_auditable(self):
        self.assertEqual(validate_registry(self.registry), [])
        self.assertEqual(validate_findings(self.findings), [])
        self.assertEqual(validate_log(self.log), [])

    def test_relation_without_passage_is_rejected(self):
        bad = copy.deepcopy(self.registry)
        del bad["relations"][0]["quote"]
        self.assertTrue(any("quote is required" in e for e in validate_registry(bad)))

    def test_fact_without_coverage_is_rejected(self):
        bad = copy.deepcopy(self.findings)
        del bad["people"]["demo-grandmother"]["facts"][0]["coverage"]
        self.assertTrue(any("coverage is required" in e for e in validate_findings(bad)))

    def test_lead_without_deciding_check_is_rejected(self):
        bad = copy.deepcopy(self.findings)
        fact = bad["people"]["line1"]["facts"][0]
        fact["certainty"] = "lead"
        fact.pop("would_settle", None)
        self.assertTrue(any("must state what would settle" in e for e in validate_findings(bad)))

    def test_log_without_origin_is_rejected(self):
        bad = json.loads(self.log[0])
        del bad["independence_group"]
        self.assertTrue(any("independence_group" in e for e in validate_log([json.dumps(bad)])))


class PlausibilityChecks(unittest.TestCase):
    def test_parent_age_warning(self):
        data = {"persons": [{"id": "p", "birth": {"year": 1900}}, {"id": "c", "birth": {"year": 1908}}],
                "relations": [{"type": "parent", "parent": "p", "child": "c"}]}
        warnings = check(data)
        self.assertEqual(warnings[0]["kind"], "parent_age")

    def test_close_births_warning(self):
        data = {"persons": [
            {"id": "p", "sex": "F", "birth": {"year": 1900}},
            {"id": "a", "birth": {"year": 1920, "date": "1920-01-01"}},
            {"id": "b", "birth": {"year": 1920, "date": "1920-05-01"}},
        ], "relations": [
            {"type": "parent", "parent": "p", "child": "a"},
            {"type": "parent", "parent": "p", "child": "b"},
        ]}
        self.assertTrue(any(w["kind"] == "birth_spacing" for w in check(data)))


if __name__ == "__main__":
    unittest.main()
