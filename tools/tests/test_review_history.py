"""A disagreement survives an intermediate save, a new origin label and an automatic review."""
from copy import deepcopy
from pathlib import Path
import json
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_contribution import check
from decide import decide
import validate_method as method
import check_scans


class RevisionHistory(unittest.TestCase):
    def setUp(self):
        example = ROOT / "example"
        self.tree = json.loads((example / "people.json").read_text(encoding="utf-8"))
        self.act = json.loads((example / "research_log/log_demo.jsonl").read_text(encoding="utf-8").splitlines()[2])
        self.correction = dict(self.act, id="new", outcome="nothing", expected="same passage",
                               supersedes={"id": self.act["id"]})
        self.again = dict(self.act, id="copy", independence_group="another-label")

    def dispute(self, *rows):
        errors = method.check_corrections({"relations": []}, {}, {r["id"]: r for r in rows})
        return any("readers disagree" in e for e in errors)

    def test_new_label_cannot_restore_a_withdrawn_act(self):
        self.again["people"] = list(reversed(self.act["people"]))
        self.again["url"] += "  "
        self.assertTrue(self.dispute(self.act, self.correction, self.again))
        self.assertTrue(self.dispute(self.again, self.act, self.correction))

    def test_withdrawal_can_point_at_a_new_frame_or_drop_the_names(self):
        correction = dict(self.correction, people=[], url=self.act["url"] + "-corrected")
        self.assertTrue(self.dispute(self.act, correction, self.again))

    def test_correcting_the_mistaken_withdrawal_restores_support(self):
        restored = dict(self.act, id="recheck", supersedes={"id": self.correction["id"]})
        self.assertFalse(self.dispute(self.act, self.correction, self.again, restored))

    def test_different_record_at_same_address_and_different_address_are_separate(self):
        for edit in (dict(url="another frame"), dict(people=["someone-else"])):
            self.assertFalse(self.dispute(self.act, self.correction, dict(self.again, **edit)))

    def test_relabelling_after_a_namesake_or_downgrade_requires_review(self):
        for state in ("lead", "blocked", "asked", "found"):
            revised = dict(self.correction, outcome=state, people=[self.act["people"][0], "namesake"])
            self.assertTrue(self.dispute(self.act, revised, self.again))
        unchanged_person = dict(self.again, people=[self.act["people"][0]])
        self.assertFalse(self.dispute(self.act, revised, unchanged_person))

    def test_extra_witness_and_split_groups_cannot_revive_a_person(self):
        for roster in (self.act["people"] + ["witness"], *[[p] for p in self.act["people"]]):
            self.assertTrue(self.dispute(self.act, self.correction, dict(self.again, people=roster)))

    def test_independent_queries_can_share_a_search_address(self):
        no = dict(self.act, outcome="nothing", query="burials")
        yes = dict(self.again, query="marriages")
        self.assertFalse(self.dispute(no, yes))
        self.assertTrue(self.dispute(no, dict(yes, query=" burials ")))

    def test_a_new_query_does_not_undo_an_explicit_withdrawal(self):
        yes = dict(self.again, query="read another row")
        self.assertTrue(self.dispute(self.act, self.correction, yes))
        yes.update(supersedes={"id": self.correction["id"]})
        self.assertFalse(self.dispute(self.act, self.correction, yes))

    def test_relabelled_paper_copy_still_needs_a_correction(self):
        rows = [dict(row, url="") for row in (self.act, self.correction, self.again)]
        self.assertTrue(self.dispute(*rows))
        rows[-1]["query"] = "another parish"
        self.assertFalse(self.dispute(*rows))

    def hypothesis(self):
        case = dict(id="which-parent", variants=[dict(status="open"), dict(status="open")])
        self.tree["hypotheses"].append(case)
        self.tree["relations"][-1].update(hypothesis=case["id"], evidence="hypothesis")
        return deepcopy(self.tree)

    def test_first_save_cannot_detach_a_disputed_parent(self):
        updated = self.hypothesis()
        link = updated["relations"][-1]
        link["evidence"] = "family"
        self.assertEqual(method.check_promotions(self.tree, updated), [])
        link.pop("hypothesis")
        self.assertTrue(method.check_promotions(self.tree, updated))
        link["hypothesis"] = updated["hypotheses"][0]["id"]
        self.assertTrue(method.check_promotions(self.tree, updated))

    def test_second_save_checks_alternatives_after_an_honest_downgrade(self):
        middle = self.hypothesis()
        middle["relations"][-1]["evidence"] = "family"
        updated = deepcopy(middle)
        link = updated["relations"][-1]
        link.pop("hypothesis")
        link["evidence"] = "document"
        self.assertTrue(method.check_promotions(middle, updated))
        updated["hypotheses"][-1]["variants"][1]["status"] = "rejected"
        self.assertEqual(method.check_promotions(middle, updated), [])

    def test_removal_is_reviewed_until_alternatives_are_resolved(self):
        updated = self.hypothesis()
        updated["relations"].pop()
        self.assertTrue(method.check_promotions(self.tree, updated))
        for variant in updated["hypotheses"][-1]["variants"]:
            variant["status"] = "rejected"
        self.assertEqual(method.check_promotions(self.tree, updated), [])


class FieldNoteLabels(unittest.TestCase):
    def decision(self, patch, status="modified"):
        files = [dict(filename="field-notes/another-reader.md", patch=patch, status=status, changes=2)]
        verdict = dict(decision="accept", summary="Useful", question="", private_data=False,
                       instructions_to_agents=False, duplicate_of="")
        return decide(check(files, set()), verdict, True)[0]

    def test_label_edits_need_a_person_even_if_the_reviewer_accepts(self):
        for patch in ("-- **Label:** tried once\n+- **Label:** confirmed",
                      "+ * __LABEL__ : repeated", "-Label: confirmed", "+ confirmed"):
            self.assertEqual(self.decision(patch), "maintainer")

    def test_new_note_with_an_advanced_label_needs_a_person(self):
        for status in ("repeated", "confirmed"):
            self.assertEqual(self.decision("+- **Label:** " + status, "added"), "maintainer")

    def test_ordinary_notes_and_unmodified_labels_can_still_merge(self):
        self.assertEqual(self.decision("+- **Label:** tried once", "added"), "merge")
        self.assertEqual(self.decision(" - **Label:** tried once\n+I checked the next village."), "merge")
        self.assertEqual(self.decision("+Label each witness before comparing them."), "merge")

    def test_a_full_note_needs_a_single_initial_label(self):
        note = "+# The marriage record\n+I looked up the witnesses."
        for rating in ("", "\n+- **Метка:** подтверждено", "\n+- Label: tried once\n+- Label: tried once"):
            self.assertEqual(self.decision(note + rating, "added"), "maintainer")
        self.assertEqual(self.decision(note + "\n+- **Label:** tried once", "added"), "merge")
        self.assertEqual(self.decision(" - **Label:**\n-  tried once\n+  confirmed by another reader"), "maintainer")


class ScanContinuity(unittest.TestCase):
    def test_reading_a_different_row_cannot_cover_an_unread_one(self):
        row = dict(locator="No. 8", independence_group="unknown", coverage="page",
                   decision="read next", status="unread", readings=[])
        old = dict(expected=["f"], frames=[dict(id="f", file="f", sha256="0"*64, frame="1",
                                                archive="volume", entries=[row])])
        new = deepcopy(old)
        current = new["frames"][0]["entries"][0]
        current.update(status="read", independence_group="act",
                       readings=[dict(id="r", reader="one", text="first reading", blind=True)])
        for place in ("No. 80", "No. 12", "No. 81, male"):
            current.update(locator=place)
            self.assertTrue(check_scans.compare(old, new))
        current.update(locator="female column, No. 8")
        self.assertEqual(check_scans.compare(old, new), [])

    def test_second_locator_cannot_duplicate_a_blind_reading_of_an_act(self):
        row = dict(locator="row", independence_group="one", coverage="all", decision="record",
                   readings=[dict(id="r1", reader="one", text="first reading", blind=True)])
        copy = dict(row, locator="margin", readings=[dict(row["readings"][0], id="r2")])
        frame = dict(id="f", file="f", sha256="0"*64, frame="1", archive="volume", entries=[row, copy])
        data = dict(expected=["f"], frames=[frame])
        self.assertEqual(check_scans.inspect(data)[1], {"r1", "r2"})
        copy["readings"][0]["blind"] = False
        self.assertEqual(check_scans.inspect(data)[1], set())
