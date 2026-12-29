"""Contradictions at the boundaries between a journal, findings, and a registry."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_plausibility as dates
import check_scans
import evidence_audit as evidence
import validate_method as method


class CrossChecks(unittest.TestCase):
    def setUp(self):
        example = ROOT / "example"
        self.tree = json.loads((example / "people.json").read_text())
        self.file = "findings_demo.json"
        self.findings = json.loads((example / self.file).read_text())
        self.log = (example / "research_log/log_demo.jsonl").read_text().splitlines()
        self.root, self.middle, self.last = self.tree["relations"]
        self.card = self.findings["people"][self.last["child"]]["facts"]
        self.people = {p["id"]: p for p in self.tree["persons"]}

    def check(self):
        return method.crosscheck(self.tree, self.findings, self.file)

    def run_case(self, change=None, extra_logs=(), before=None):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            files = {"people.json": json.dumps(self.tree), self.file: json.dumps(self.findings),
                     "log.jsonl": "\n".join(self.log)}
            for name, content in files.items():
                (base / name).write_text((change or {}).get(name, content), encoding="utf-8")
            args = []
            if before is not None:
                old = base / "old.json"
                old.write_text(json.dumps(before), encoding="utf-8")
                args.extend(["--before", str(old)])
            for n, line in enumerate(extra_logs):
                log = base / f"extra-{n}.jsonl"
                log.write_text(json.dumps(line) + "\n", encoding="utf-8")
                args.extend(["--log", str(log)])
            out = StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                code = method.main(["--registry", str(base / "people.json"),
                                    "--log", str(base / "log.jsonl"),
                                    "--findings", str(base / self.file), *args])
            return code, out.getvalue()

    def test_same_line_valid_id_wrong_generation(self):
        row = json.loads(self.log[1])
        pid = row["people"][0]
        row["expected_generation"] = {pid: self.people[pid]["generation"] - 1}
        self.log[1] = json.dumps(row)
        code, output = self.run_case()
        self.assertNotEqual(code, 0)
        self.assertIn("generation_mismatch", output)
        self.assertNotIn(pid, output)
        self.assertNotIn(row["note"], output)

    def test_targets_are_optional_and_counts_show_what_was_checked(self):
        first = json.loads(self.log[1])
        pid = first["people"][0]
        first["expected_generation"] = {pid: self.people[pid]["generation"]}
        self.log[1] = json.dumps(first)
        self.log[0] = json.dumps(dict(json.loads(self.log[0]), line=99, expected_generation={pid: 77}))
        code, output = self.run_case()
        self.assertEqual(code, 0)
        counts = json.loads(output)["report"]["journal_checks"]["targets"]
        self.assertEqual(counts["generation_checked"], 1)
        self.assertEqual(counts["references"], sum(len(json.loads(v)["people"]) for v in self.log[1:]))
        self.assertEqual(counts["active_rows"], len(self.log) - 1)

    def test_wrong_line_then_corrected(self):
        row = dict(json.loads(self.log[1]), line=99)
        self.log[1] = json.dumps(row)
        code, output = self.run_case()
        self.assertNotEqual(code, 0)
        self.assertIn("wrong_line", output)
        repair = dict(self.correction("scope", "2026-12-29", row["outcome"], row), line=1)
        self.assertEqual(self.run_case(extra_logs=(repair,))[0], 0)

    def test_both_corrected_branches_need_checks(self):
        a = self.correction("a", "2026-12-18", "found")
        b = dict(a, id="b", line=88)
        for pair in ((a, b), (b, a)):
            code, output = self.run_case(extra_logs=pair)
            self.assertNotEqual(code, 0)
            self.assertIn("wrong_line", output)

    def test_missing_and_mixed_lines_are_not_rejections(self):
        people = [dict(id="a", lines=[2, 3]), dict(id="b", lines=[1]), dict(id="c")]
        rows = [dict(id="x", people=["a", "b"], line=3),
                dict(id="y", people=["b", "c"], line=2),
                dict(id="z", people=["a"], line=0), dict(id="topic", people=[], line=99)]
        counts, issues = evidence.journal_targets(people, rows)
        self.assertEqual(issues, [])
        self.assertEqual([counts[k] for k in ("line_checked", "outside_line", "line_unknown", "line_zero")],
                         [3, 2, 1, 1])

    def test_expected_generation_requires_distinct_named_people_and_whole_numbers(self):
        row = json.loads(self.log[0])
        pid = row["people"][0]
        for value in ([], {}, None, {"other": -2}, {pid: True}, {pid: "-1"}, {pid: -1.5}):
            with self.subTest(value=value):
                errors = method.validate_log([json.dumps(dict(row, expected_generation=value))])
                self.assertTrue(errors)
        self.assertTrue(method.validate_log([json.dumps(dict(row, people=[pid, pid]))]))
        self.assertFalse(method.validate_log([json.dumps(dict(row, expected_generation={pid: 0}))]))

    def test_missing_generation_is_not_a_match_at_zero(self):
        rows = [dict(id="x", people=["a"], line=0, expected_generation={"a": 0})]
        for value in (False, "", None, 0.0):
            counts, issues = evidence.journal_targets([dict(id="a", generation=value)], rows)
            self.assertEqual(issues, [(1, "generation_unknown")])
            self.assertEqual(counts["generation_checked"], 0)
        self.assertFalse(evidence.journal_targets([dict(id="a", generation=0)], rows)[1])

    def test_streamed_history_checks_the_surviving_row_at_its_original_position(self):
        people = [dict(id="a", lines=[1], generation=-2)]
        rows = [dict(id="x", people=["a"], line=9, expected_generation={"a": -4}),
                dict(id="y", people=["a"], line=1, supersedes={"id": "x"}),
                dict(id="z", people=["a"], line=1, supersedes={"id": "x"},
                     expected_generation={"a": -3})]
        counts, issues = evidence.journal_targets(iter(people), iter(rows))
        self.assertEqual(issues, [(3, "generation_mismatch")])
        self.assertEqual(counts["active_rows"], 2)
        self.assertEqual(counts["generation_checked"], 1)

    def test_missing_card_cannot_look_like_an_unrelated_line(self):
        counts, issues = evidence.journal_targets([], [dict(id="x", line=1, people=["no-card"])])
        self.assertEqual(issues, [(1, "unknown_person")])
        self.assertEqual(counts["line_unknown"], 1)
        self.assertEqual(counts["outside_line"], 0)

    def test_rival_in_findings_alone(self):
        rival = dict(self.people[self.last["parent"]], id="rival")
        self.tree["persons"].append(rival)
        self.card.append(dict(self.card[0], claim=["parent", "rival", self.last["child"]]))
        self.assertTrue(self.check())
        code, data = self.run_case()
        self.assertEqual(code, 1)
        self.assertNotIn("usable", json.loads(data)["report"])

    def test_unrecognized_or_reversed_claim_does_not_hide_a_conflict(self):
        a, b = self.last["claim"][1:]
        for claim in (["mother", a, b], ["biological", a, b], ["parent", b, a], None):
            self.card[2]["claim"] = claim
            self.assertTrue(self.check(), claim)

    def test_family_account_also_needs_a_dispute_flag(self):
        self.card[2]["claim"] = self.middle["claim"]
        self.assertTrue(self.check())
        self.middle.update(review="conflict", hypothesis=self.tree["hypotheses"][0]["id"])
        self.assertFalse(self.check())

    def test_correction_withdraws_the_origin(self):
        prior = json.loads(self.log[2])
        correction = dict(prior, id="demo-7", outcome="nothing", expected="same register",
                          supersedes={k: prior[k] for k in ("date", "who", "id")})
        correction["supersedes"]["why"] = "Read the wrong column"
        self.log.append(json.dumps(correction))
        code, output = self.run_case()
        self.assertEqual(code, 1)
        self.assertIn("withdrawn", output)
        self.assertEqual(json.loads(output)["report"], {})
        self.log[-1] = json.dumps(dict(correction, outcome="found"))
        self.assertEqual(self.run_case()[0], 0)

    def test_a_second_card_cannot_downgrade_the_same_passage_silently(self):
        other = self.findings["people"][self.last["parent"]]["facts"][0]
        other.update(certainty="lead", would_settle="Read both fields on the image.")
        self.assertTrue(self.check())
        code, output = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(output)["report"], {})
        other["locator"] = "  ".join(other["locator"].split())
        self.assertTrue(self.check())
        other["locator"] = "a separate note on the back"
        self.assertFalse(self.check())

    def test_two_copies_in_one_card_or_in_different_files(self):
        extra = dict(self.card[0], certainty="lead", would_settle="Check the register.")
        self.card.append(extra)
        self.assertTrue(self.check())
        self.card.pop()
        files = {self.file: self.findings,
                 "another.json": {"people": {self.last["child"]: {"facts": [extra]}}}}
        self.assertTrue(method.crosscheck(self.tree, files=files))
        extra["certainty"] = "record"
        self.assertFalse(method.crosscheck(self.tree, files=files))

    def correction(self, uid, date, outcome, parent=None):
        parent = parent or json.loads(self.log[2])
        ref = {k: parent[k] for k in ("date", "who", "id")}
        return dict(parent, id=uid, date=date, outcome=outcome, expected="Original register",
                    supersedes=dict(ref, why="Checked the column again."))

    def test_parallel_corrections_must_agree_in_both_file_orders(self):
        found = self.correction("yes", "2026-12-16", "found")
        no = self.correction("no", "2026-12-20", "nothing")
        for logs in ((found, no), (no, found)):
            code, output = self.run_case(extra_logs=logs)
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(output)["report"], {})
        confirm = self.correction("later", "2026-12-22", "found", no)
        self.assertEqual(self.run_case(extra_logs=(no, found, confirm))[0], 0)

    def test_negative_search_or_lead_does_not_back_a_document(self):
        for outcome in ("lead", "nothing", "blocked", "asked"):
            row = dict(json.loads(self.log[2]), outcome=outcome, expected="Original register")
            self.log[2] = json.dumps(row)
            self.assertEqual(self.run_case()[0], 1, outcome)
            no = self.correction("no", "2026-12-16", "nothing")
            self.assertEqual(self.run_case(extra_logs=(no,))[0], 1, outcome)
            yes = self.correction("yes", "2026-12-17", "found", no)
            self.assertEqual(self.run_case(extra_logs=(no, yes))[0], 0, outcome)

    def test_positive_rereading_in_another_log_does_not_clear_a_withdrawal(self):
        no = self.correction("no", "2026-12-16", "nothing")
        unrelated = dict(json.loads(self.log[2]), id="parallel")
        for logs in ((unrelated, no), (no, unrelated)):
            self.assertEqual(self.run_case(extra_logs=logs)[0], 1)

    def test_logs_distinguish_uncovered_from_checked_direct_origins(self):
        code, output = self.run_case()
        self.assertEqual(code, 0)
        coverage = json.loads(output)["report"]["journal_checks"]
        self.assertEqual(coverage["direct_origins_checked"], 1)
        self.assertEqual(coverage["direct_origins_unlogged"], 1)

    def test_correction_reassigns_the_same_act_to_a_namesake(self):
        changed = self.correction("change", "2026-12-16", "found")
        pid = self.last["child"]
        self.tree["persons"].append(dict(self.people[pid], id="namesake"))
        changed["people"] = [self.last["parent"], "namesake"]
        code, output = self.run_case(extra_logs=(changed,))
        self.assertEqual(code, 1)
        self.assertIn("removed a participant", output)
        self.assertNotIn("namesake", output)
        self.assertEqual(json.loads(output)["report"], {})
        restored = self.correction("restore", "2026-12-17", "found", changed)
        restored["people"] = [pid, self.last["parent"]]
        self.assertEqual(self.run_case(extra_logs=(changed, restored))[0], 0)

    def test_another_reader_cannot_restore_a_dropped_person(self):
        edited = self.correction("edit", "2026-12-16", "found")
        independent = dict(json.loads(self.log[2]), id="parallel")
        for ids in ([self.last["parent"]], []):
            edited["people"] = ids
            self.assertEqual(self.run_case(extra_logs=(edited, independent))[0], 1)
            self.assertEqual(self.run_case(extra_logs=(independent, edited))[0], 1)

    def test_omitting_an_unrelated_witness_does_not_change_parentage(self):
        row = json.loads(self.log[2])
        self.log[2] = json.dumps(dict(row, people=row["people"] + [self.root["child"]]))
        edited = self.correction("edit", "2026-12-16", "found")
        edited["people"] = row["people"]
        self.assertEqual(self.run_case(extra_logs=(edited,))[0], 0)

    def test_parallel_found_readings_must_agree_on_identity_not_order(self):
        a = self.correction("a", "2026-12-16", "found")
        b = self.correction("b", "2026-12-17", "found")
        b["people"].reverse()
        self.assertEqual(self.run_case(extra_logs=(a, b))[0], 0)
        b["people"].append(self.root["child"])
        self.assertEqual(self.run_case(extra_logs=(a, b))[0], 1)

    def test_independent_reader_does_not_find_the_same_person(self):
        positive = json.loads(self.log[2])
        no = dict(positive, id="no", outcome="nothing", expected="same entry", who="another reader",
                  people=[self.last["child"]])
        code, output = self.run_case(extra_logs=(no,))
        self.assertEqual(code, 1)
        self.assertIn("readers disagree", output)
        self.assertEqual(self.run_case(extra_logs=(dict(no, url=no["url"] + "-other"),))[0], 0)
        self.assertEqual(self.run_case(extra_logs=(dict(no, people=[self.root["child"]]),))[0], 0)
        lead = dict(no, id="lead", outcome="lead")
        recheck = self.correction("redo", "2026-12-17", "nothing", lead)
        self.assertEqual(self.run_case(extra_logs=(lead, recheck))[0], 1)
        confirm = self.correction("confirm", "2026-12-18", "found", recheck)
        self.assertEqual(self.run_case(extra_logs=(lead, recheck, confirm))[0], 0)

    def test_paper_checks_share_the_same_source_and_query(self):
        paper = dict(json.loads(self.log[2]), url="")
        self.log[2] = json.dumps(paper)
        no = dict(paper, id="no", expected="same entry", outcome="nothing", who="second reader")
        self.assertEqual(self.run_case(extra_logs=(no,))[0], 1)
        self.assertEqual(self.run_case(extra_logs=(dict(no, query="different section"),))[0], 0)

    def test_detaching_an_open_hypothesis_does_not_settle_it(self):
        rival = dict(id="rival", status="open", claim="another mother",
                     **{"for": ["household list"], "against": []})
        chosen = dict(rival, id="chosen", claim="first reading")
        self.tree["hypotheses"].append(dict(id="choice", question="Which mother?",
                                            would_settle="a birth record", variants=[chosen, rival]))
        old = deepcopy(self.tree)
        old["relations"][2].update(hypothesis="choice", evidence="hypothesis", identity="open")
        old["relations"].reverse()
        code, output = self.run_case(before=old)
        self.assertEqual(code, 1)
        self.assertIn("previous hypothesis", output)
        self.assertIn("changes", json.loads(output)["report"]["comparison"])
        self.assertNotIn("cited_chain", output)
        rival.update(status="rejected", against=["wrong household"])
        self.assertEqual(self.run_case(before=old)[0], 0)
        chosen.update(status="rejected", against=["wrong entry"])
        self.assertEqual(self.run_case(before=old)[0], 1)

    def test_overlapping_pair_roles_stop_a_document_in_either_order(self):
        a, b = self.last["child"], self.last["parent"]
        for x, y in ((a, b), (b, a)):
            for role in ("couple", "kin"):
                alt = dict(type=role, a=x, b=y, label="unknown relative", union="marriage",
                           hypothesis=self.tree["hypotheses"][0]["id"], evidence="hypothesis",
                           review="conflict", identity="conflict", source="a second list",
                           coverage="one household", independence_group="another-list")
                self.tree["relations"].append(alt)
                code, output = self.run_case()
                self.tree["relations"].pop()
                self.assertEqual(code, 1)
                self.assertIn("different roles", output)
                self.assertNotIn("cited_chain", output)

    def test_passage_status_checked_even_with_a_direct_url(self):
        self.last["source"] = self.card[0]["url"]
        for card in self.findings["people"].values():
            for fact in card["facts"]:
                if fact.get("claim") == self.last["claim"]:
                    fact.update(certainty="lead", would_settle="Resolve the reading.")
        self.assertTrue(self.check())

    def test_uncorroborated_record_checked_without_a_registry(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / self.file
            path.write_text(json.dumps(self.findings), encoding="utf-8")
            journal = path.with_suffix(".jsonl")
            row = dict(json.loads(self.log[2]), outcome="lead")
            journal.write_text(json.dumps(row), encoding="utf-8")
            out = StringIO()
            with redirect_stdout(out):
                code = method.main(["--findings", str(path), "--log", str(journal)])
            self.assertEqual(code, 1)
            self.assertNotIn(folder, out.getvalue())
            self.assertEqual(json.loads(out.getvalue())["report"], {})

    def test_duplicate_json_keys_are_not_silently_collapsed(self):
        for name in ("people.json", self.file):
            data = json.dumps(self.tree if name == "people.json" else self.findings)
            change = '{"hidden":1,"hidden":2,' + data[1:]
            code, output = self.run_case({name: change})
            self.assertNotEqual(code, 0)
            self.assertNotIn("hidden", output)
        code, _ = self.run_case({"log.jsonl": '{"outcome":"blocked",' + self.log[0][1:]})
        self.assertNotEqual(code, 0)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "duplicate.json"
            path.write_text('{"frames":[],"frames":[]}')
            for tool in (dates, check_scans):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    tool.main([str(path)])

    def test_copy_of_one_act_under_a_url_and_a_pointer(self):
        self.last["sources"] = [dict(self.last, source=self.card[0]["url"], independence_group="another")]
        self.assertTrue(self.check())
        self.last["sources"][0]["independence_group"] = self.last["independence_group"]
        self.assertFalse(self.check())
        self.assertEqual(len(evidence.origins(self.last)), 1)

    def test_bad_json_pointer_is_not_an_external_document(self):
        for suffix in (" ", "\t", "?version=2", "/"):
            self.last["source"] = self.file + suffix + "#" + self.last["child"]
            self.last["quote"] = "Different child"
            self.assertTrue(self.check())

    def test_unknown_person_kind_or_sex(self):
        who = self.people[self.root["parent"]]
        for k, value in (("kind", "persn"), ("kind", "placeholder"), ("sex", "m")):
            original = who[k]
            who[k] = value
            self.assertTrue(method.validate_registry(self.tree))
            who[k] = original

    def test_guardian_can_be_a_grandparent(self):
        self.tree["relations"].append(dict(type="parent", parent_kind="guardian",
            parent=self.middle["parent"], child=self.root["child"], evidence="family"))
        self.assertFalse(evidence.structural(self.tree))

    def test_dna_and_alias_changes_are_visible_without_values(self):
        previous = deepcopy(self.tree)
        self.tree.update(dna_matches=[], aliases=[])
        delta = evidence.compare(previous, self.tree)
        self.assertEqual([v["key"] for v in delta["changes"]], [["aliases"], ["dna_matches"]])
        self.assertNotIn(previous["dna_matches"][0]["note"], json.dumps(delta))

    def test_assign_stable_ids_then_rephrase(self):
        old = deepcopy(self.tree)
        variant = self.tree["hypotheses"][0]["variants"][0]
        variant["id"] = "certificate"
        self.assertFalse(evidence.compare(old, self.tree)["removed_variants"])
        with_id = deepcopy(self.tree)
        variant["claim"] += "."
        self.assertFalse(evidence.compare(with_id, self.tree)["removed_variants"])
        self.assertTrue(evidence.compare(old, self.tree)["removed_variants"])

    def test_skip_an_undated_parent_but_check_grandparent(self):
        self.people[self.root["child"]]["birth"] = {"year": 1900}
        self.people[self.root["parent"]].pop("birth", None)
        report = dates.audit(self.tree)
        self.assertIn("descendant_before_ancestor", {v["kind"] for v in report["warnings"]})
        self.assertGreater(report["coverage"]["ancestry_gaps"]["checked"], 0)
        self.middle["parent_kind"] = "guardian"
        self.assertNotIn("descendant_before_ancestor", {v["kind"] for v in dates.check(self.tree)})

    def test_marriage_must_fit_both_lifetimes(self):
        pair = dict(type="couple", a=self.last["child"], b=self.root["parent"],
                    union="Marriage", start={"year": 1900}, end={"year": 1995}, evidence="family")
        self.tree["relations"].append(pair)
        self.people[pair["b"]]["death"] = {"year": 1970}
        warnings = dates.check(self.tree)
        self.assertTrue(any(w["kind"] == "marriage_before_birth" and w["person"] == pair["a"] for w in warnings))
        self.assertTrue(any(w["kind"] == "marriage_after_death" and w["person"] == pair["b"] for w in warnings))
        self.assertTrue(any("union" in m for m in method.validate_registry(self.tree)))
        pair["union"] = "marrige"
        self.assertIn("unknown_union", {w["kind"] for w in dates.check(self.tree)})


if __name__ == "__main__":
    unittest.main()
