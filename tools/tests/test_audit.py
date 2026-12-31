import copy
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_plausibility as timeline
import check_scans
from evidence_audit import ancestors, audit, by_origin, compare, origins, structural
from validate_method import crosscheck, main, validate_findings, validate_log, validate_registry


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tree = json.loads((ROOT / "example/people.json").read_text())
        self.findings = json.loads((ROOT / "example/findings_demo.json").read_text())
        self.link = self.tree["relations"][2]

    def test_example_invocation(self):
        f = ROOT / "example"
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["--registry", str(f / "people.json"), "--findings", str(f / "findings_demo.json"),
                         "--log", str(f / "research_log/log_demo.jsonl"), "--before", str(f / "people.json")])
        self.assertEqual(code, 0)
        report = json.loads(out.getvalue())["report"]
        self.assertEqual(report["comparison"]["changes"], [])
        self.assertEqual(report["ancestry"]["possible"], 3)
        self.assertEqual(report["ancestry"]["cited_chain"], 1)
        self.assertEqual(report["usable"], 2)

    def test_passage_must_be_in_corresponding_finding(self):
        for field in ("locator", "quote", "independence_group", "source"):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.tree)
                changed["relations"][2][field] = "missing.json#person" if field == "source" else "wrong"
                self.assertTrue(crosscheck(changed, self.findings, "findings_demo.json"))

    def test_conflicting_accounts_and_leads_stay_separate(self):
        cards = self.findings["people"]
        cards["demo-grandmother"]["facts"][2].pop("conflicts_with")
        cards["demo-dna-match"]["facts"][0].pop("would_settle")
        self.assertEqual(len(validate_findings(self.findings)), 2)

    def test_origin_is_not_the_number_of_urls(self):
        self.link["sources"] = [dict(self.link, source="copy")]
        self.assertEqual(validate_registry(self.tree), [])
        self.assertEqual(len(origins(self.link)), 1)
        self.link["sources"][0].update(source=self.link["source"], independence_group="another")
        self.assertTrue(any("conflicting origin" in e for e in validate_registry(self.tree)))

    def test_one_citation_must_stand_on_its_own(self):
        self.link["sources"] = [dict(self.link, quote=" ")]
        self.link["locator"] = ""
        self.assertFalse(origins(self.link))
        self.assertTrue(validate_registry(self.tree))

    def test_identity_and_review_cannot_default_to_accepted(self):
        for field in ("review", "identity"):
            tree = copy.deepcopy(self.tree)
            tree["relations"][0].pop(field)
            self.assertTrue(validate_registry(tree))
            self.assertEqual(audit(tree)["ancestry"]["cited_chain"], 0)
        self.link.update(identity="open", hypothesis=self.tree["hypotheses"][0]["id"])
        self.assertTrue(validate_registry(self.tree))
        self.link.update(evidence="hypothesis")
        self.assertFalse(validate_registry(self.tree))

    def test_legacy_before_is_not_a_verified_link(self):
        old = copy.deepcopy(self.tree)
        old["relations"][0].pop("locator")
        delta = compare(old, self.tree)
        self.assertEqual(delta["cited_chain"]["gained"], ["demo-father"])
        self.assertEqual(delta["possible"]["lost"], [])
        self.assertEqual(compare(self.tree, old)["cited_chain"]["lost"], ["demo-father"])

    def test_unknown_endpoint_and_duplicate_people(self):
        self.tree["persons"].append(self.tree["persons"][0])
        self.link["child"] = "unknown"
        self.assertEqual(len(structural(self.tree)), 2)

    def test_reverse_couple_is_one_relation(self):
        pair = dict(type="couple", a="demo-father", b="demo-you", evidence="family")
        self.tree["relations"] += [pair, dict(pair, a=pair["b"], b=pair["a"])]
        self.assertTrue(any("duplicate link" in e for e in structural(self.tree)))

    def test_cycle_and_bad_hypothesis(self):
        self.tree["hypotheses"][0]["variants"][0].update(status="rejected", against=[])
        self.assertTrue(any("rejection" in s for s in validate_registry(self.tree)))
        self.tree["relations"].append(dict(self.link, parent="demo-you", child="demo-great-grandmother"))
        self.assertTrue(any("cycle" in s for s in structural(self.tree)))

    def test_alternate_paths_do_not_lose_a_shared_ancestor(self):
        tree = {"meta": {"root": "a"}, "persons": [{"id": k} for k in "abcd"],
                "relations": [dict(type="parent", parent=p, child=c, evidence="family")
                              for p, c in ("ba", "ca", "db", "dc")]}
        self.assertFalse(structural(tree))
        self.assertEqual(ancestors(tree, omit=("parent", "b", "a")), {"c", "d"})
        self.assertEqual([e["loss"] for e in audit(tree)["ancestry"]["edges"]], [1, 1])

    def test_bad_log_rows_and_negative_coverage(self):
        row = json.loads((ROOT / "example/research_log/log_demo.jsonl").read_text().splitlines()[0])
        for change in (dict(expected=" "), dict(line=True), dict(date="1910-02-30"), dict(people="id"),
                       dict(supersedes=dict(who="A", why="B", date="2099-01-01"))):
            self.assertTrue(validate_log([json.dumps(dict(row, **change))]))
        self.assertTrue(validate_log([json.dumps(row)], known=set()))
        self.assertTrue(validate_log(["null", "{"]))


class OriginImpactTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "example/people.json").read_text())

    @staticmethod
    def edge(parent, child, group, role="birth"):
        claim = "parent" if role == "birth" else role
        return dict(type="parent", parent=parent, child=child, parent_kind=role,
                    evidence="document", review="direct", identity="resolved",
                    independence_group=group, claim=[claim, parent, child],
                    source="private address", locator="private location", quote="private quote",
                    coverage="private scope")

    def test_read_only_and_anonymous(self):
        original = copy.deepcopy(self.data)
        result = by_origin(self.data)
        self.assertEqual(self.data, original)
        self.assertEqual(result["ungrouped"], [])
        self.assertEqual(len(result["groups"]), 3)
        for link in self.data["relations"]:
            for field in ("parent", "child", "independence_group", "source"):
                self.assertNotIn(link[field], json.dumps(result))
        child, parent, distant = result["groups"]
        self.assertEqual(child["at"], [0, 0])
        self.assertEqual(child["cited_chain_loss"], [1])
        self.assertEqual(child["if_dependent_wrong"], [1, 2, 3])
        self.assertEqual(parent["lose_support"], [])
        self.assertEqual(parent["if_all_mentioned_wrong"], [2, 3])
        self.assertEqual(distant["lose_support"], [2])
        self.assertEqual(distant["cited_chain_loss"], [])

    def test_hold_both_sides_of_a_diamond_together(self):
        data = dict(meta={"root": "a"}, persons=[{"id": c} for c in "abcd"],
                    relations=[self.edge("b", "a", " shared "), self.edge("c", "a", "shared"),
                               self.edge("d", "b", "other"), self.edge("d", "c", "other")])
        self.assertEqual(structural(data), [])
        for r in data["relations"][:2]:
            self.assertIn("d", ancestors(data, omit=(r["type"], r["parent"], r["child"])))
        first, second = by_origin(data)["groups"]
        self.assertEqual(first["mentioned"], [0, 1])
        self.assertEqual(first["lose_support"], [0, 1])
        self.assertEqual(first["cited_chain_loss"], [1, 2, 3])
        self.assertEqual(second["cited_chain_loss"], [3])
        # Another full citation keeps the route through b.
        data["relations"][0]["sources"] = [self.edge("b", "a", "extra")]
        first, extra, second = by_origin(data)["groups"]
        self.assertEqual(first["keep_support"], [0])
        self.assertEqual(first["lose_support"], [1])
        self.assertEqual(first["cited_chain_loss"], [2])
        self.assertEqual(first["if_dependent_wrong"], [2])
        self.assertEqual(first["if_all_mentioned_wrong"], [1, 2, 3])
        self.assertEqual(extra["at"], [0, 1])
        self.assertEqual(extra["cited_chain_loss"], [])
        self.assertEqual(second["at"], [2, 0])

    def test_multiple_copies_do_not_hold_a_link_up(self):
        row = self.data["relations"][0]
        row["sources"] = [dict(row, source="second copy"), dict(row, source="another copy")]
        result = by_origin(self.data)
        self.assertEqual(len(result["groups"]), 3)
        self.assertEqual(result["groups"][0]["mentioned"], [0])
        self.assertEqual(result["groups"][0]["keep_support"], [])
        self.assertEqual(result["groups"][0]["lose_support"], [0])

    def test_only_complete_direct_backup_keeps_support(self):
        row = self.data["relations"][0]
        for change in (dict(kind="family"), dict(support="indirect"), dict(quote=" ")):
            source = {**row, **change, "independence_group": "other"}
            source.pop("sources", None)
            row["sources"] = [source]
            current, other = by_origin(self.data)["groups"][:2]
            self.assertEqual(current["lose_support"], [0])
            self.assertEqual(other["keep_support"], [0])
            self.assertEqual(other["if_all_mentioned_wrong"], [1, 2, 3])

    def test_no_promotion_after_holding_out_conflict_or_open_identity(self):
        row = self.data["relations"][0]
        row["sources"] = [dict(row, support="conflict", independence_group="adverse")]
        for group in by_origin(self.data)["groups"][:2]:
            self.assertEqual(group["mentioned"], [0])
            self.assertEqual(group["lose_support"], [])
            self.assertEqual(group["keep_support"], [])
            self.assertEqual(group["cited_chain_loss"], [])
        del row["sources"]
        row.update(identity="open")
        self.assertEqual(by_origin(self.data)["groups"][0]["lose_support"], [])

    def test_roles_and_nonreadings(self):
        data = dict(meta={"root": "a"}, persons=[{"id": c} for c in "abcd"],
                    relations=[self.edge("b", "a", "x", "step"),
                               self.edge("c", "a", "x"), self.edge("d", "c", "z")])
        data["relations"][1]["review"] = "unread"
        first = by_origin(data)["groups"][0]
        self.assertEqual(first["lose_support"], [0])
        self.assertEqual(first["if_all_mentioned_wrong"], [])
        self.assertEqual(by_origin(data)["ungrouped"], [1])
        for prop in (dict(claim=None), dict(claim=["parent", "c", "d"]), dict(kind="context"),
                     dict(kind="lead"), dict(independence_group=" "), dict(support="unread")):
            data["relations"][2] = {**self.edge("d", "c", "z"), **prop}
            self.assertEqual(by_origin(data)["ungrouped"], [1, 2])

    def test_citation_order_when_no_inline_entry(self):
        row = self.data["relations"][0]
        self.data["relations"][0] = {k: row[k] for k in
                                     ("type", "parent", "child", "review", "identity", "evidence")}
        self.data["relations"][0]["sources"] = [dict(row, kind="lead"), row]
        self.assertEqual(by_origin(self.data)["groups"][0]["at"], [0, 1])

    def test_no_links(self):
        self.data["relations"] = []
        self.assertEqual(by_origin(self.data), {"groups": [], "ungrouped": []})

    def test_cli_opt_in_and_failure(self):
        path = str(ROOT / "example/people.json")
        for flags in ([], ["--by-origin"]):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["--registry", path, "--findings", str(ROOT / "example/findings_demo.json")] + flags), 0)
            report = json.loads(out.getvalue())["report"]
            self.assertEqual("by_origin" in report, bool(flags))
            if flags:
                self.assertEqual(report["by_origin"], by_origin(self.data))
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["--by-origin", "--log", "no-log"])
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "wrong.json"
            self.data["relations"][0]["claim"].reverse()
            wrong.write_text(json.dumps(self.data), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["--by-origin", "--registry", str(wrong)]), 1)
            self.assertEqual(json.loads(out.getvalue())["report"], {})


class DateTests(unittest.TestCase):
    def pair(self, birth, child, death=None, sex="F"):
        return {"persons": [dict(id="p", sex=sex, birth=birth, death=death), dict(id="c", birth=child)],
                "relations": [dict(type="parent", parent="p", child="c")]}

    def test_unknown_dates_are_counted(self):
        report = timeline.audit(self.pair({}, {}))
        self.assertEqual(report["coverage"]["parent_age"], {"eligible": 1, "checked": 0, "estimated_only": 0})

    def test_estimates_do_not_inflate_coverage(self):
        report = timeline.audit(self.pair({"year": 1900, "approx": True}, {"year": 1908}))
        self.assertEqual(report["coverage"]["parent_age"]["checked"], 0)
        self.assertEqual(report["coverage"]["parent_age"]["estimated_only"], 1)
        self.assertEqual(report["warnings"][0]["kind"], "estimated_parent_age")

    def test_range_and_birthday(self):
        self.assertEqual(timeline.age_range({"year_min": 1900, "year_max": 1902}, {"year": 1914}), (11, 14))
        self.assertEqual(timeline.age_range({"date": "1900-03-10"}, {"date": "1913-03-09"}), (12, 12))
        self.assertFalse(timeline.check(self.pair({"year": 1900}, {"year": 1913})))

    def test_calendars_and_invalid_dates(self):
        leap = {"date": "1900-02-29", "calendar": "julian"}
        self.assertTrue(timeline.exact(leap))
        self.assertIsNone(timeline.exact(dict(leap, calendar="gregorian")))
        self.assertIsNone(timeline.age_range(leap, {"date": "1913-02-28"}))
        self.assertEqual(timeline.date_issue({"date": "1900-02-29"}), "check_calendar")
        self.assertEqual(timeline.date_issue({"year": 1900, "date": "1911-04-01"}), "year_mismatch")
        self.assertEqual(timeline.date_issue({"year_min": 1910, "year_max": 1900}), "invalid_range")

    def test_month_in_words_preserves_original(self):
        tree = self.pair({"date": "5 апреля 1900"}, {"date": "1908-04-04"})
        original = copy.deepcopy(tree)
        self.assertEqual(timeline.check(tree)[0]["years"], [7, 7])
        self.assertEqual(tree, original)

    def test_adoptive_link_and_posthumous_birth(self):
        tree = self.pair({}, {"date": "1920-01-05"}, {"date": "1919-12-28"})
        self.assertEqual(timeline.check(tree)[0]["kind"], "check_posthumous_birth")
        tree["persons"][0]["sex"] = "M"
        self.assertFalse(timeline.check(tree))
        tree["relations"][0]["parent_kind"] = "adoptive"
        self.assertEqual(timeline.audit(tree)["coverage"]["parent_age"]["eligible"], 0)

    def test_same_day_and_different_mothers(self):
        for sex in ("M", "F"):
            tree = self.pair({}, {"date": "1910-01-01"}, sex=sex)
            tree["persons"].append(dict(id="d", birth={"date": "1910-01-01"}))
            tree["relations"].append(dict(type="parent", parent="p", child="d"))
            result = timeline.audit(tree)
            self.assertFalse(result["warnings"])
            self.assertEqual(result["coverage"]["maternal_pairs"].get("same_day", 0), int(sex == "F"))

    def test_overlap_needs_two_bounded_marriages(self):
        first = dict(type="couple", union="marriage", a="a", b="b", start={"year": 1900}, end={"year": 1909})
        second = dict(first, a="c", b="a", start={"year": 1907}, end={"year": 1914})
        tree = {"persons": [{"id": k} for k in "abc"], "relations": [first, second]}
        self.assertEqual(timeline.check(tree)[0]["kind"], "marriage_overlap")
        second["start"] = {"year": 1909}
        self.assertFalse(timeline.check(tree))
        del second["end"]
        self.assertEqual(timeline.audit(tree)["coverage"]["marriage_pairs"]["checked"], 0)


class ScanTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        frames = []
        for name in ("a", "b"):
            path = self.root / name
            path.write_bytes(name.encode())
            reading = dict(id=name, blind=True, reader="one", text="unclear")
            entry = dict(locator="row 1", coverage="one column", independence_group=name,
                         readings=[reading], decision="open")
            frames.append(dict(id=name, file=name, archive="book", frame=name,
                               sha256=sha256(path.read_bytes()).hexdigest(), entries=[entry]))
        self.data = dict(expected=["a", "b"], frames=frames)
        self.assertFalse(check_scans.check(self.data, self.root))

    def test_missing_or_replaced(self):
        (self.root / "b").unlink()
        self.assertTrue(check_scans.check(self.data, self.root))
        (self.root / "b").write_bytes(b"a")
        self.assertEqual(len(check_scans.check(self.data, self.root)), 2)
        self.data["frames"].pop()
        self.assertTrue(check_scans.check(self.data, self.root))

    def test_duplicate_reading_or_locator(self):
        frame = self.data["frames"][0]
        frame["entries"] *= 2
        self.assertEqual(len(check_scans.check(self.data, self.root)), 2)

    def test_paths_cannot_leave_image_root(self):
        first = self.data["frames"][0]
        for name in ("../x", str((self.root / "a").resolve())):
            first["file"] = name
            self.assertTrue(check_scans.check(self.data, self.root))
        link = self.root / "outside"
        try:
            link.symlink_to(Path(__file__).resolve())
        except OSError:
            self.skipTest("no local symlinks")
        first["file"] = "outside"
        self.assertTrue(check_scans.check(self.data, self.root))


if __name__ == "__main__":
    unittest.main()
