"""Try to break a direct chain by changing one assertion in the synthetic example."""
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_scans
from check_tree import Tree
import evidence_audit as evidence
from validate_method import crosscheck, main, validate_log, validate_registry


class Counterexamples(unittest.TestCase):
    def setUp(self):
        self.example = ROOT / "example"
        self.tree = json.loads((self.example / "people.json").read_text())
        self.facts = json.loads((self.example / "findings_demo.json").read_text())
        self.log = (self.example / "research_log/log_demo.jsonl").read_text().splitlines()
        self.mother = self.tree["relations"][2]

    def check(self):
        return crosscheck(self.tree, self.facts, "findings_demo.json")

    def test_tree_shows_only_the_relevant_finding(self):
        tree = Tree(self.tree, folder=self.example)
        sources = tree.sources(self.mother)
        self.assertEqual([s["text"] for s in sources], [self.mother["quote"]])
        family = tree.sources(self.tree["relations"][1])
        self.assertEqual([s["status"] for s in family], ["family"])
        self.mother["quote"] = "unmatched"
        self.assertEqual(tree.sources(self.mother)[0]["status"], "lost")

    def test_tree_does_not_load_findings_outside_the_case_directory(self):
        with TemporaryDirectory() as folder:
            sub = Path(folder) / "case"
            sub.mkdir()
            (sub.parent / "findings_demo.json").write_text(json.dumps(self.facts))
            self.mother["source"] = "../" + self.mother["source"]
            self.assertEqual(Tree(self.tree, folder=sub).sources(self.mother)[0]["status"], "lost")

    def test_copying_mother_quote_cannot_prove_another_generation(self):
        wrong = self.tree["relations"][1]
        wrong.update({k: v for k, v in self.mother.items() if k not in ("parent", "child", "type")})
        self.assertTrue(validate_registry(self.tree))
        self.assertFalse(evidence.supported(wrong))
        # Even if the editor rewrites the assertion, the cited source must agree.
        wrong["claim"] = ["parent", wrong["parent"], wrong["child"]]
        self.assertTrue(self.check())

    def test_orientation_and_anchor(self):
        for link in ("line1", "demo-dna-match", "", "demo-grandmother#extra"):
            self.mother["source"] = "findings_demo.json#" + link
            self.assertTrue(self.check(), link)
        self.mother["source"] = "findings_demo.json#demo-grandmother"
        self.mother["claim"][1:] = self.mother["claim"][:0:-1]
        self.assertTrue(validate_registry(self.tree))

    def test_source_aliases_and_missing_files(self):
        self.mother["quote"] = "Wrong reading"
        source = self.mother.pop("source")
        for field in ("url", "source", "ref"):
            self.mother[field] = source
            self.assertTrue(self.check())
            del self.mother[field]
        self.mother["source"] = "book"
        self.mother["ref"] = source
        self.assertTrue(self.check())
        self.assertTrue(validate_registry(self.tree))
        del self.mother["ref"]
        for ref in ("findings_demo.json", "second/" + source):
            self.mother["source"] = ref
            self.assertTrue(self.check())
        with redirect_stdout(StringIO()) as result:
            self.assertEqual(main(["--registry", str(self.example / "people.json")]), 1)
        self.assertEqual(json.loads(result.getvalue())["report"], {})

    def test_conflict_in_another_source_or_in_fact(self):
        self.mother["sources"] = [dict(self.mother, support="conflict", quote="Another mother")]
        self.assertFalse(evidence.supported(self.mother))
        self.assertTrue(validate_registry(self.tree))
        self.mother.pop("sources")
        self.facts["people"]["demo-grandmother"]["facts"][2]["claim"] = self.mother["claim"]
        self.assertTrue(self.check())

    def test_contested_document_does_not_count(self):
        self.mother["hypothesis"] = self.tree["hypotheses"][1]["id"]
        self.assertFalse(evidence.supported(self.mother))
        self.assertTrue(validate_registry(self.tree))

    def test_birth_roles_and_other_parent_kinds(self):
        child = self.mother["child"]
        self.tree["persons"].append(dict(id="another", sex="F", generation=-3))
        r = dict(type="parent", child=child, parent="another", evidence="family")
        self.tree["relations"].append(r)
        for kind in ("birth", "biological", "unknown", ""):
            r["parent_kind"] = kind
            self.assertTrue(evidence.structural(self.tree))
        r["parent_kind"] = "adoptive"
        self.assertFalse(evidence.structural(self.tree))
        self.assertNotIn("another", evidence.ancestors(self.tree))
        for i in range(2):
            self.tree["persons"].append(dict(id=f"p{i}", sex="U"))
            self.tree["relations"].append(dict(r, parent=f"p{i}", parent_kind="biological"))
        self.assertTrue(any("competing birth" in e for e in evidence.structural(self.tree)))

    def test_supersedes_is_an_actual_earlier_row(self):
        earlier = json.loads(self.log[0])
        row = json.loads(self.log[1])
        self.assertFalse(validate_log(self.log))
        self.assertTrue(validate_log(self.log[1:]))
        self.assertTrue(validate_log([self.log[0]] * 2))
        for change in ({"id": row["id"]}, {"id": "unknown"}, {"who": "nobody"},
                       {"date": "1900-01-01"}):
            old = dict(row["supersedes"], **change)
            self.assertTrue(validate_log([self.log[0], json.dumps(dict(row, supersedes=old))]))
        previous = {}
        self.assertFalse(validate_log(self.log[:1], previous=previous))
        self.assertIn(earlier["id"], previous)
        self.assertFalse(validate_log(self.log[1:], previous=previous))

    def test_deletion_is_visible_and_rejected_variants_are_retained(self):
        old = deepcopy(self.tree)
        self.tree["hypotheses"].pop()
        self.tree["persons"].pop()
        self.mother["quote"] += "!"
        report = evidence.compare(old, self.tree)
        self.assertEqual(len(report["removed_variants"]), 2)
        self.assertEqual(len(report["changes"]), 3)
        self.assertIn("quote", report["changes"][0]["fields"])
        self.assertNotIn(self.mother["quote"], json.dumps(report))
        with TemporaryDirectory() as td:
            folder = Path(td)
            (folder / "before.json").write_text(json.dumps(old))
            old["hypotheses"].pop()
            (folder / "people.json").write_text(json.dumps(old))
            (folder / "findings_demo.json").write_text(json.dumps(self.facts))
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["--registry", str(folder / "people.json"), "--findings",
                                       str(folder / "findings_demo.json"), "--before",
                                       str(folder / "before.json")]), 1)
            self.assertTrue(json.loads(out.getvalue())["report"]["comparison"]["removed_variants"])

    def test_withdrawn_reading_stays_in_history_but_does_not_count(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            (d / "page").write_bytes(b"page")
            old = dict(id="r1", reader="A", text="unclear", blind=True, withdrawn=True)
            new = dict(id="r2", reader="A", text="revised", blind=False,
                       supersedes="r1", correction="wider view includes both columns")
            entry = dict(locator="entry", independence_group="act", coverage="leaf", decision="use r2",
                         readings=[old, new])
            data = dict(expected=["a"], frames=[dict(id="a", file="page", frame="12", archive="book",
                        sha256=sha256(b"page").hexdigest(), entries=[entry])])
            self.assertFalse(check_scans.check(data, d))
            result = check_scans.report(data)
            self.assertEqual((result["readings"], result["withdrawn"]), (2, 1))
            for key in ("with_blind_read", "multiple_readers", "different_transcriptions"):
                self.assertEqual(result[key], 0)
            for change in ({"supersedes": "r2"}, {"correction": ""}, {"blind": True}, {"supersedes": []}):
                entry["readings"] = [old, dict(new, **change)]
                self.assertTrue(check_scans.check(data, d), change)
            entry["readings"] = [old]
            self.assertTrue(check_scans.check(data, d))

    def test_frame_id_and_reading_id_do_not_create_independence(self):
        with TemporaryDirectory() as td:
            d = Path(td)
            entry = dict(locator="entry", independence_group="act", coverage="leaf", decision="open",
                         readings=[dict(id="r1", reader="A", text="unclear", blind=True)])
            manifest = dict(expected=["a", "b"], frames=[])
            for name in manifest["expected"]:
                (d / name).write_bytes(name.encode())
                e = deepcopy(entry)
                e["readings"][0]["id"] = name
                manifest["frames"].append(dict(id=name, file=name, frame="12", archive="book",
                                               sha256=sha256(name.encode()).hexdigest(), entries=[e]))
            self.assertTrue(check_scans.check(manifest, d))
            manifest["frames"][1]["frame"] = "13"
            self.assertFalse(check_scans.check(manifest, d))
            e["readings"] += entry["readings"]
            self.assertTrue(check_scans.check(manifest, d))
            e["readings"][-1].update(reader="B", text="alternative")
            self.assertFalse(check_scans.check(manifest, d))
            self.assertEqual(check_scans.report(manifest)["different_transcriptions"], 1)
            self.assertEqual(check_scans.report(manifest)["reported_origins"], 1)
            e["status"] = "unread"
            self.assertTrue(check_scans.check(manifest, d))
            e["readings"] = []
            self.assertFalse(check_scans.check(manifest, d))
            self.assertEqual(check_scans.report(manifest)["unread"], 1)


if __name__ == "__main__":
    unittest.main()
