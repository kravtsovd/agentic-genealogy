"""check_tree.py: one pair of people in two roles that need a reader: parent, relative of unknown degree, couple. Invented people only."""
import contextlib
import copy
import io
from itertools import permutations
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_tree as tree

FATHER, G, GG = "demo-father", "demo-grandmother", "demo-great-grandmother"
REASON = "the file gives these two people different roles"
UNIONS = ("marriage", "partner", "co_parents")


def parent(a="p", b="c", **more):
    return dict(type="parent", parent=a, child=b, **more)


def kin(a="p", b="c", **more):
    return dict(type="kin", a=a, b=b, label="aunt or mother", hypothesis="h", evidence="hypothesis", **more)


def couple(a="p", b="c", union="marriage", **more):
    return dict(type="couple", a=a, b=b, union=union, **more)


def card(html, name):
    return next(c for c in re.findall(r"<details>.*?</details>", html, re.S) if f"<b>{name}" in c.split("</summary>")[0])


def green(text):
    return re.findall(r"<span class='(?:t )?(?:document|good)'>[^<]*", text)


class RoleOverlaps(unittest.TestCase):
    def test_every_clash_in_any_order_of_rows_and_people(self):
        for first, second in permutations((parent(), kin(), couple()), 2):
            self.assertEqual(tree.role_overlaps([first, second]), {0, 1})
        for other in (kin("c", "p"), *(couple("c", "p", u) for u in UNIONS)):
            self.assertEqual(tree.role_overlaps([parent(), other]), {0, 1})
        self.assertEqual(tree.role_overlaps([kin(), couple("c", "p")]), {0, 1})
        self.assertEqual(tree.role_overlaps([parent(), kin(), couple()]), {0, 1, 2})

    def test_indices_point_into_the_whole_list(self):
        rows = [parent("x", "y"), kin("c", "p"), dict(type="other", a="p", b="c"), couple("x", "z"), parent()]
        self.assertEqual(tree.role_overlaps(rows), {1, 4})

    def test_the_status_of_the_second_row_does_not_matter(self):
        for status in ({}, dict(review="conflict", identity="conflict"), dict(review="direct", identity="resolved")):
            self.assertEqual(tree.role_overlaps([parent(), kin(**status)]), {0, 1})

    def test_several_parent_kinds_are_not_a_clash(self):
        for kind in tree.OTHER_KINDS:
            self.assertEqual(tree.role_overlaps([parent(parent_kind="birth"), parent(parent_kind=kind)]), set())
        self.assertEqual(tree.role_overlaps([parent(parent_kind="step"), parent(parent_kind="adoptive")]), set())

    def test_a_relative_can_adopt_but_a_spouse_needs_a_reader(self):
        for kind in tree.OTHER_KINDS:
            self.assertEqual(tree.role_overlaps([parent(parent_kind=kind), kin()]), set())
            self.assertEqual(tree.role_overlaps([parent(parent_kind=kind), couple()]), {0, 1})
            self.assertEqual(tree.role_overlaps([parent(), parent(parent_kind=kind), kin()]), {0, 2})
        for kind in (None, "birth", "biological", "odd word"):      # an unknown kind may still mean birth
            self.assertEqual(tree.role_overlaps([parent(parent_kind=kind), kin()]), {0, 1})

    def test_one_type_twice_and_other_pairs_are_fine(self):
        for rows in ([], [parent(), parent()], [kin(), kin("c", "p")], [couple(), couple("c", "p", "co_parents")],
                     [parent(), kin("p", "x"), couple("p", "y"), kin("c", "z")],
                     [parent("m", "c"), parent("f", "c"), couple("m", "f")]):
            self.assertEqual(tree.role_overlaps(rows), set())

    def test_input_is_unchanged_and_broken_rows_are_skipped(self):
        rows = [parent(), couple(), None, "row", {}, dict(type="kin"), dict(type="kin", a=["p"], b="c"), dict(type="couple", a=None, b=None)]
        before = copy.deepcopy(rows)
        self.assertEqual(tree.role_overlaps(rows), {0, 1})
        self.assertEqual(rows, before)


class Example(unittest.TestCase):
    """The public example: the link to the great-grandmother is a green document until the same pair gets a second role."""
    def setUp(self):
        self.data = json.loads((ROOT / "example/people.json").read_text(encoding="utf-8"))
        self.link = self.data["relations"][2]

    def add(self, *rows):
        self.data["relations"] += rows

    def paper(self, row):
        return dict(row, evidence="document", review="direct", identity="resolved", source="marriage book, p. 7", locator="entry 7",
                    coverage="one entry", quote="Maria and Vera", independence_group="book-7", claim=[row["type"], row["a"], row["b"]])

    def run_all(self, lang="en"):
        """(exit code, console text, the page, the tree) from the real command."""
        with tempfile.TemporaryDirectory() as d:
            folder, out = Path(d), io.StringIO()
            (folder / "people.json").write_text(json.dumps(self.data), encoding="utf-8")
            (folder / "findings_demo.json").write_bytes((ROOT / "example/findings_demo.json").read_bytes())
            with contextlib.redirect_stdout(out):
                code = tree.main([str(folder / "people.json"), "--lang", lang, "--html", str(folder / "p.html")])
            t = tree.Tree(self.data, folder, tree.T[lang])
            t.check()
            return code, out.getvalue(), (folder / "p.html").read_text(encoding="utf-8"), t

    def assert_disputed(self, roles):
        code, text, html, t = self.run_all()
        c = card(html, "Maria")
        self.assertEqual((code, t.view(self.link)["strength"], t.can_tick(self.link)), (1, "conflict", False))
        self.assertEqual(text.count(REASON), 1, text)      # one reason, said once
        self.assertRegex(text, rf"Review first: .*{REASON}, compare the records by hand: {roles}\)")
        self.assertIn(REASON, c)
        self.assertEqual(green(c), [])
        self.assertNotIn("<input", c)
        self.assertIn("Weakest link: <span class='conflict'>", c)
        self.assertNotIn(t.w["ok"], html)

    def assert_clean(self):
        code, text, html, t = self.run_all()
        self.assertEqual((code, t.view(self.link)["strength"], t.can_tick(self.link)), (0, "document", True))
        self.assertNotIn(REASON, text + html)
        self.assertIn(t.w["ok"], html)

    def test_kin_beside_a_documented_mother(self):
        for ends in ((GG, G), (G, GG)):
            for status in ({}, dict(review="conflict", identity="conflict")):
                self.setUp()
                self.add(kin(*ends, **status))
                self.assert_disputed("parent, relative of unknown degree")

    def test_every_union_beside_a_documented_mother(self):
        for union in UNIONS:
            for ends in ((GG, G), (G, GG)):
                self.setUp()
                self.add(self.paper(couple(*ends, union)))
                self.assert_disputed("parent, couple")

    def test_all_three_roles(self):
        self.add(kin(GG, G), couple(GG, G, evidence="family"))
        self.assert_disputed("parent, couple, relative of unknown degree")

    def test_controls_stay_green(self):
        adoptive = dict(self.link, parent_kind="adoptive", claim=["adoptive", GG, G], source="court file 5, p. 2", independence_group="court-5")
        for rows in ([], [kin(GG, "demo-dna-match")], [couple(GG, "demo-dna-match", evidence="family")], [adoptive]):
            self.setUp()
            self.add(*rows)
            self.assert_clean()

    def test_birth_and_adoptive_keep_their_old_warning(self):
        self.add(dict(self.link, parent_kind="adoptive", claim=["adoptive", GG, G]))
        t = self.run_all()[3]
        self.assertIn("another kind of parent", str(t.found))

    def test_a_documented_couple_against_a_family_story(self):
        self.link["evidence"] = "family"
        self.add(self.paper(couple(GG, G)))
        code, text, html, _ = self.run_all()
        self.assertEqual(code, 1)
        self.assertRegex(text, f"Review first: .*{REASON}")
        self.assertIn(REASON, card(html, "Maria"))

    def test_kin_and_a_documented_couple_without_a_parent_link(self):
        self.add(kin(GG, "demo-dna-match"), self.paper(couple("demo-dna-match", GG)))
        code, text, html, _ = self.run_all()
        self.assertEqual((code, text.count(REASON)), (1, 1))
        self.assertIn(REASON, html)
        self.assertNotIn(tree.T["en"]["ok"], html)
        self.assertEqual(self.link["evidence"], "document")
        self.assertIn("<input", card(html, "Maria"))      # another pair is not touched

    def test_without_a_document_it_is_a_warning(self):
        self.link["evidence"] = "family"
        self.add(kin(GG, G))
        code, text, _, t = self.run_all()
        self.assertEqual((code, t.view(self.link)["disputed"]), (0, True))
        self.assertRegex(text, f"Check: .*{REASON}")

    def test_a_living_pair_does_not_show_the_roles(self):
        self.add(kin(FATHER, G))
        self.data["relations"][1]["evidence"] = "document"
        _, text, html, _ = self.run_all()
        line = next(x for x in text.splitlines() if REASON in x)
        self.assertIn("by hand: hidden, a living person", line)
        self.assertNotIn("relative of unknown degree", text + html)

    def test_russian(self):
        self.add(kin(GG, G))
        code, text, html, _ = self.run_all("ru")
        self.assertEqual(code, 1)
        for place in (text, card(html, "Maria")):
            self.assertIn("разные роли, сверьте записи вручную: родитель, родня неясной степени", place)

    def test_the_page_says_it_does_not_know_earlier_versions(self):
        for lang, words in (("en", "earlier versions"), ("ru", "с прошлыми версиями")):
            html = self.run_all(lang)[2]
            self.assertIn(words, html)
            self.assertRegex(html, r"validate_method\.py[^<]*--log[^<]*--before")


class Gedcom(unittest.TestCase):
    PEOPLE = "0 @A@ INDI\n1 NAME A /X/\n1 SEX F\n1 DEAT Y\n0 @B@ INDI\n1 NAME B /X/\n1 SEX M\n1 DEAT Y\n"
    CHILD = "0 @F1@ FAM\n1 WIFE @A@\n1 CHIL @B@\n"

    def tree(self, text):
        t = tree.Tree(tree.read_gedcom(text), root="B")
        t.check()
        return t

    def test_mother_and_wife_is_a_warning(self):
        t = self.tree(self.PEOPLE + self.CHILD + "0 @F2@ FAM\n1 HUSB @B@\n1 WIFE @A@\n")
        self.assertEqual([level for level, text, _ in t.found if REASON in text], ["warning"])
        self.assertTrue(t.view(t.parents[0])["disputed"])
        self.assertNotIn(t.w["ok"], tree.page(t, "en"))

    def test_an_ordinary_family_is_quiet(self):
        t = self.tree(self.PEOPLE + self.CHILD)
        self.assertNotIn(REASON, str(t.found))


if __name__ == "__main__":
    unittest.main()
