"""check_tree.py: the kind of a parent, a rival parent, one passage with two statuses, adoption in GEDCOM. Invented people only."""
import contextlib
import copy
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_tree as tree

FATHER, G, GG, ANNA = "demo-father", "demo-grandmother", "demo-great-grandmother", "demo-anna"


def says(t, key, level="warning"):
    """The messages made from one template."""
    parts = [p for p in re.split(r"\{\w+\}", t.w[key]) if p.strip(" -:()")]
    return [text for lv, text, _ in t.found if lv == level and all(p in text for p in parts)]


def card(html, parent):
    """One link on the page, found by the parent in its summary line."""
    return next(c for c in re.findall(r"<details>.*?</details>", html, re.S) if f"<b>{parent}" in c.split("</summary>")[0])


def green(text):
    """Everything green on a card, except the mark "checked by eye", which is hidden until the box is ticked."""
    return re.findall(r"<span class='(?:t )?(?:document|good)'>[^<]*", text)


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def person(pid, sex="F", **more):
    return {"id": pid, "display": pid.upper(), "sex": sex, "living": False, **more}


def documented(parent, child, kind="birth", **more):
    """A link with everything a green label needs."""
    return {"type": "parent", "parent": parent, "child": child, "evidence": "document", "review": "direct", "identity": "resolved",
            "source": "register, page 41", "claim": ["parent" if kind == "birth" else kind, parent, child], "independence_group": f"{parent}-{child}",
            "locator": "entry 1", "coverage": "both people", "quote": f"{parent}, {child}", **({} if kind == "birth" else {"parent_kind": kind}), **more}


def build(ids, *relations, **more):
    t = tree.Tree({"meta": {"root": ids[0]}, "persons": [person(x) for x in ids], "relations": list(relations)}, **more)
    t.check()
    return t


class Example(unittest.TestCase):
    """The public example with one change."""
    def setUp(self):
        self.data = json.loads((ROOT / "example/people.json").read_text(encoding="utf-8"))
        self.findings = json.loads((ROOT / "example/findings_demo.json").read_text(encoding="utf-8"))
        self.link = self.data["relations"][2]
        self.record = self.findings["people"][G]["facts"][0]

    def facts(self, pid=G):
        return self.findings["people"][pid]["facts"]

    def tree(self, **more):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        (Path(d.name) / "findings_demo.json").write_text(json.dumps(self.findings), encoding="utf-8")
        t = tree.Tree(copy.deepcopy(self.data), Path(d.name), **more)
        t.check()
        return t

    def maria(self, t):
        return next(r for r in t.parents if r["parent"] == GG)

    def assert_not_trusted(self, t, tick=False):
        html = tree.page(t, "en")
        c = card(html, "Maria")
        self.assertEqual(green(c), [], c)
        self.assertNotIn(t.w["ok"], html)
        self.assertEqual("<input" in c, tick)
        return c


class PathKinds(unittest.TestCase):
    def test_a_documented_step_parent_is_not_an_ordinary_chain(self):
        for kind in tree.OTHER_KINDS:
            t = build("abc", documented("b", "a"), documented("c", "b", kind))
            self.assertEqual((t.found, t.view(t.parents[1])["strength"]), ([], "document"))      # a good document about a step link
            c = card(tree.page(t, "en"), "C")
            self.assertIn(f"The whole chain to here (not a blood line): A → B → C ({kind}). Weakest link: document", plain(c))
            self.assertIn("<span class='t warning'>not a blood line</span>", c.split("</summary>")[0])
            self.assertEqual(green(c), [])
            self.assertIn("<input", c)
            self.assertNotIn("not a blood line", card(tree.page(t, "en"), "B"))

    def test_ancestors_of_a_step_parent_are_marked_too(self):
        t = build("abcd", documented("b", "a"), documented("c", "b", "step"), documented("d", "c"))
        c = card(tree.page(t, "en"), "D")
        self.assertIn("(not a blood line): A → B → C (step) → D. Weakest link: document", plain(c))
        self.assertIn("not a blood line", c.split("</summary>")[0])
        self.assertEqual(green(c), [])

    def test_two_ways_to_one_person_keep_their_own_words(self):
        t = build("abcd", documented("b", "a"), documented("c", "a", "adoptive"), documented("d", "b"), documented("d", "c"))
        html = tree.page(t, "en")
        for c in re.findall(r"<details>.*?</details>", html, re.S):
            if "<b>D" in c and "A → B → D" in plain(c):
                self.assertIn("The whole chain to here: A → B → D. Weakest link: document", plain(c))
                self.assertNotIn("not a blood line", c)
            elif "<b>D" in c:
                self.assertIn("(not a blood line): A → C (adoptive) → D", plain(c))

    def test_one_link_on_a_blood_way_and_on_another_way(self):
        t = build("abcde", documented("b", "a"), documented("c", "a", "step"), documented("d", "b"), documented("d", "c"), documented("e", "d"))
        c = card(tree.page(t, "en"), "E")
        self.assertIn("The whole chain to here: A → B → D → E.", plain(c))
        self.assertIn("The whole chain to here (not a blood line): A → C (step) → D → E.", plain(c))
        self.assertNotIn("not a blood line", c.split("</summary>")[0])      # one blood way is enough for the link itself
        self.assertEqual(c.count("Weakest link: <span class='document'>"), 1)

    def test_a_cut_blood_way_is_not_denied(self):
        ids = ["a", "f", "m", *(f"s{i}" for i in range(tree.MAX_WAYS + 2)), "x", "y"]
        steps = [r for i in range(tree.MAX_WAYS + 2) for r in (documented(f"s{i}", "a", "step"), documented("x", f"s{i}"))]
        t = build(ids, *steps, documented("f", "a"), documented("m", "f"), documented("x", "m"), documented("y", "x"))
        c = card(tree.page(t, "en"), "Y")
        self.assertIn("and other ways", c)
        self.assertNotIn("not a blood line", c.split("</summary>")[0])

    def test_unknown_kind_claims_nothing(self):
        t = build("abc", documented("b", "a", "odd word"), documented("c", "b"))
        c = card(tree.page(t, "en"), "C")
        self.assertIn("(blood line not established): A → B (unknown kind) → C", plain(c))
        self.assertNotIn("odd word", c)

    def test_russian(self):
        t = build("ab", documented("b", "a", "step"), words=tree.T["ru"])
        self.assertIn("Вся цепочка досюда (не кровная линия): A → B (отчим или мачеха)", plain(tree.page(t, "ru")))


class Rivals(Example):
    def rival(self, sex="F", status="conflict", claim=None, card_of=G, **more):
        self.data["persons"].append(dict(person(ANNA, sex), display="Anna Petrova", **more))
        self.findings["people"].setdefault(card_of, {"facts": []})["facts"].append(
            dict(text="Another entry", certainty=status, quote="Vera, daughter of Anna", conflicts_with="Maria", claim=claim or ["parent", ANNA, G]))
        return self.tree()

    def test_a_conflict_that_names_another_mother(self):
        for card_of in (G, ANNA, "line1"):
            self.setUp()
            t = self.rival(card_of=card_of)
            self.assertEqual(t.view(self.maria(t))["strength"], "conflict")
            self.assertIn("Anna Petrova", says(t, "disputed", "error")[0])
            self.assertIn("Vera, daughter of Anna", self.assert_not_trusted(t))

    def test_unknown_sex_does_not_hide_an_open_conflict(self):
        self.assertTrue(says(self.rival("U"), "disputed", "error"))

    def test_mother_and_father_do_not_compete(self):
        t = self.rival("M")
        self.assertEqual((t.view(self.maria(t))["strength"], t.found), ("document", []))

    def test_an_adoptive_family_beside_the_birth_family_is_fine(self):
        self.data["relations"].append(documented(ANNA, G, "adoptive"))
        t = self.rival(status="record", claim=["adoptive", ANNA, G])
        self.assertEqual((t.view(self.maria(t))["strength"], t.found), ("document", []))
        self.assertIn(t.w["ok"], tree.page(t, "en"))

    def test_a_dispute_inside_the_adoptive_family_stays_there(self):
        self.data["relations"].append(documented(ANNA, G, "adoptive"))
        t = self.rival(claim=["adoptive", ANNA, G])
        self.assertEqual([t.view(r)["strength"] for r in t.parents if r["child"] == G], ["document", "conflict"])

    def test_a_living_rival_is_not_named(self):
        t = self.rival(living=True)
        self.assertEqual(t.view(self.maria(t))["strength"], "conflict")
        text = tree.page(t, "en") + str(t.found)
        self.assertNotIn("Anna", text)
        self.assertNotIn(ANNA, text)


class Roles(Example):
    def role(self, status, kind="adoptive", **more):
        self.facts().append(dict(text="She adopted Vera", certainty=status, conflicts_with="the baptism", claim=[kind, GG, G], **more))
        return self.tree()

    def test_another_role_for_the_same_pair(self):
        for status in ("record", "family", "conflict"):
            self.setUp()
            t = self.role(status)
            self.assertEqual(len(says(t, "roles")), 1, status)
            self.assertIn("(birth, adoptive)", says(t, "roles")[0])
            c = self.assert_not_trusted(t, tick=status != "conflict")
            self.assertIn("She adopted Vera", c)
            self.assertIn("role in doubt: adoptive", plain(c))
            self.assertIn("(role in doubt). Weakest link: <span class='family'>", c)
            self.assertIn("Links in doubt: 1", tree.page(t, "en"))

    def test_a_birth_claim_against_an_adoptive_link(self):
        self.link.update(parent_kind="adoptive", claim=["adoptive", GG, G])
        self.record["claim"] = ["adoptive", GG, G]      # the card of the mother still says "parent"
        self.assertIn("(adoptive, birth)", says(self.tree(), "roles")[0])

    def test_both_roles_registered_is_the_old_warning_only(self):
        self.data["relations"].append(documented(GG, G, "adoptive"))
        t = self.role("record")
        self.assertFalse(says(t, "roles"))
        self.assertTrue(says(t, "two_kinds"))

    def test_words_that_are_not_another_role(self):
        for kind in ("mother", "biological", "couple"):
            self.setUp()
            self.assertFalse(says(self.role("record", kind), "roles"), kind)
        self.setUp()
        self.assertFalse(says(self.role("lead"), "roles"))      # a hint is not a statement

    def test_a_stepmother_who_adopted_later_is_not_a_contradiction(self):
        self.link.update(parent_kind="step", claim=["step", GG, G])
        for pid in (G, GG):
            self.facts(pid)[0]["claim"] = ["step", GG, G]
        self.assertFalse(says(self.role("record"), "roles"))
        self.assertTrue(says(self.role("conflict"), "roles"))

    def test_a_living_pair_does_not_show_the_role(self):
        self.facts().append(dict(text="secret", certainty="record", claim=["adoptive", G, FATHER]))      # the father is alive
        t = self.tree()
        self.assertEqual(len(says(t, "roles")), 1)
        self.assertNotIn("adoptive", str(t.found) + tree.page(t, "en"))
        self.assertNotIn("secret", tree.page(t, "en"))

    def test_the_card_of_a_living_person_stays_closed(self):
        self.findings["people"]["demo-dna-match"]["facts"].append(dict(text="secret", certainty="record", claim=["adoptive", GG, G]))
        t = self.tree()
        self.assertTrue(says(t, "roles"))
        self.assertNotIn("secret", tree.page(t, "en"))


class Statuses(Example):
    def assert_mixed(self, t, words="record, lead"):
        self.assertEqual(t.view(self.maria(t))["strength"], "claimed")
        self.assertIn(set(words.split(", ")), [set(x.rstrip(")").split("findings: ")[1].split(", ")) for x in says(t, "unconfirmed")])
        return self.assert_not_trusted(t)

    def test_the_other_card_was_lowered(self):
        self.facts(GG)[0].update(certainty="lead", would_settle="open the scan")
        self.assertIn("<span class='t lead'>", self.assert_mixed(self.tree()))      # the lowered copy is on the page

    def test_the_cited_card_was_lowered(self):
        self.record["certainty"] = "lead"
        self.assert_mixed(self.tree())

    def test_paper_record_was_lowered_in_every_card(self):
        self.link["source"] = "Parish book, page 41"
        for pid in (G, GG):
            self.facts(pid)[0].update(certainty="lead", would_settle="reread the line")
        self.assert_mixed(self.tree())

    def test_both_statuses_in_one_card(self):
        for pid in (G, GG):
            self.setUp()
            self.facts(pid).append(dict(self.record, certainty="lead", would_settle="open the scan"))
            self.assert_mixed(self.tree())

    def test_every_other_status_counts(self):
        for status, word in (("context", "context"), ("family", "family story"), (None, "no status"), ("Ivan Secret", "no status")):
            self.setUp()
            self.facts(GG)[0]["certainty"] = status
            t = self.tree()
            self.assert_mixed(t, f"record, {word}")
            self.assertNotIn("Ivan Secret", str(t.found))

    def test_copies_with_different_quotes_spaces_and_role_spellings(self):
        for change in ({"quote": None}, {"quote": "Vera, a child of the parish"},
                       {"locator": "frame 41,  baptism entry, child and parents "}, {"claim": ["mother", GG, G]}):
            self.setUp()
            self.facts(GG)[0].update(certainty="lead", **change)
            self.assert_mixed(self.tree())

    def test_another_passage_changes_nothing(self):
        for change in ({"locator": "frame 42"}, {"independence_group": "another act"}, {"claim": ["adoptive", GG, G]}):
            self.setUp()
            self.facts().append(dict(self.record, certainty="lead", **change))
            t = self.tree()
            self.assertEqual((t.view(self.maria(t))["strength"], t.found), ("document", []), change)

    def test_the_same_status_twice_is_fine(self):
        self.facts().append(dict(self.record, text="Read again"))
        t = self.tree()
        self.assertEqual((t.view(self.maria(t))["strength"], t.found), ("document", []))
        self.assertIn("<input", card(tree.page(t, "en"), "Maria"))


class Adoption(unittest.TestCase):
    """example/broken_tree.ged with an adoption of I1 into F1."""
    BOTH = "1 ADOP\n2 DATE 1920\n2 FAMC @F1@\n3 ADOP BOTH\n"

    def tree(self, child="", beside="", more=""):
        text = (ROOT / "example/broken_tree.ged").read_text(encoding="utf-8")
        name = "1 NAME Вера Петровна /Соколова/\n"
        text = text.replace(name, name + child).replace("1 CHIL @I1@\n", "1 CHIL @I1@\n" + beside).replace("0 TRLR", more + "0 TRLR")
        t = tree.Tree(tree.read_gedcom(text), root="I1")
        t.check()
        return t

    def kinds(self, t):
        return {r["parent"]: tree.parent_kind(r) for r in t.parents if r["child"] == "I1"}

    NATURAL = "2 _FREL Natural\n2 _MREL Natural\n"

    def test_natural_does_not_silence_an_adoption(self):
        for child in ("1 FAMC @F1@\n" + self.BOTH, "1 FAMC @F1@\n2 PEDI adopted\n", "1 FAMC @F1@\n2 PEDI adopted\n" + self.BOTH, self.BOTH,
                      "1 FAMC @F1@\n1 ADOP\n2 FAMC @F1@\n"):
            t = self.tree(child, self.NATURAL)
            self.assertEqual(self.kinds(t), {"I2": "adoptive", "I3": "adoptive"}, child)
            self.assertEqual(sum("(birth, adoptive)" in x for x in says(t, "roles")), 2, child)
            self.assertTrue(says(t, "after_death", "error"))      # he died in 1912, she was born in 1916: the doubt does not hide it
            c = card(tree.page(t, "en"), "Мария")
            self.assertIn("(not a blood line): Вера Петровна Соколова → Мария Ивановна Соколова (adoptive, role in doubt)", plain(c))
            self.assertIn("not a blood line", card(tree.page(t, "en"), "Иван").split("</summary>")[0])      # her father

    def test_roles_that_agree_are_quiet(self):
        for child, beside, want in (("1 FAMC @F1@\n" + self.BOTH, "", ("adoptive", "adoptive")),
                                    ("1 FAMC @F1@\n2 PEDI adopted\n" + self.BOTH, "2 _FREL Adopted\n2 _MREL Adopted\n", ("adoptive", "adoptive")),
                                    ("1 FAMC @F1@\n2 PEDI birth\n", self.NATURAL, ("birth", "birth"))):
            t = self.tree(child, beside)
            self.assertEqual(self.kinds(t), dict(zip(("I2", "I3"), want)))
            self.assertFalse(says(t, "roles") + says(t, "adoption"), child)

    def test_a_stepfather_who_adopted_and_a_birth_mother(self):
        for child in ("1 FAMC @F1@\n2 PEDI adopted\n", "1 FAMC @F1@\n" + self.BOTH.replace("BOTH", "HUSB")):
            t = self.tree(child, "2 _FREL Adopted\n2 _MREL Natural\n")
            self.assertEqual(self.kinds(t), {"I2": "adoptive", "I3": "birth"})
            self.assertFalse(says(t, "roles"), child)
        t = self.tree("1 FAMC @F1@\n" + self.BOTH, "2 _FREL Adopted\n2 _MREL Natural\n")      # here the event names both of them
        self.assertEqual(len(says(t, "roles")), 1)

    def test_a_second_line_about_the_same_child_is_read(self):
        t = self.tree(beside="2 _FREL Adopted\n1 CHIL @I1@\n2 _FREL Natural\n")
        self.assertEqual((self.kinds(t)["I2"], len(says(t, "roles"))), ("adoptive", 1))

    def test_an_adoption_without_a_family_is_a_gap(self):
        for event in ("1 ADOP\n2 DATE 1920\n", "1 ADOP Y\n2 FAMC\n"):
            t = self.tree("1 FAMC @F1@\n" + event)
            self.assertEqual(self.kinds(t), {"I2": "birth", "I3": "birth"})      # nothing is guessed, the arithmetic still works
            self.assertTrue(says(t, "after_death", "error"))
            self.assertEqual(len(says(t, "adoption")), 1)
            c = card(tree.page(t, "en"), "Мария")
            self.assertIn("an adoption is written", c)
            self.assertIn("Мария Ивановна Соколова (role in doubt)", plain(c))

    def test_a_stated_role_is_not_in_doubt_because_of_the_gap(self):
        t = self.tree("1 FAMC @F1@\n1 ADOP\n", self.NATURAL)
        self.assertEqual(len(says(t, "adoption")), 1)
        self.assertFalse(any(r.get("role_doubt") for r in t.parents))

    def test_birth_family_and_adoptive_family_side_by_side(self):
        other = "0 @F9@ FAM\n1 HUSB @I5@\n1 CHIL @I1@\n"
        t = self.tree("1 FAMC @F1@\n1 FAMC @F9@\n1 ADOP\n2 FAMC @F9@\n", more=other)
        self.assertEqual(self.kinds(t), {"I2": "birth", "I3": "birth", "I5": "adoptive"})
        self.assertFalse(says(t, "roles") + says(t, "adoption"))
        self.assertFalse(any(r.get("role_doubt") for r in t.parents))

    def test_an_adoption_that_fits_no_link(self):
        self.assertTrue(says(self.tree("1 ADOP\n2 FAMC @F77@\n"), "no_family"))
        t = self.tree("1 ADOP\n2 FAMC @F3@\n")      # F3 is there, but it does not have this child
        self.assertEqual((self.kinds(t), len(says(t, "adoption"))), ({"I2": "birth", "I3": "birth"}, 1))
        self.assertEqual(len(says(self.tree("1 FAMC @F2@\n1 ADOP\n2 FAMC @F2@\n3 ADOP WIFE\n"), "adoption")), 1)      # F2 has no wife

    def test_a_living_child(self):
        text = "0 @C@ INDI\n1 NAME Secret /Name/\n" + self.BOTH + "0 @H@ INDI\n1 NAME H /B/\n1 DEAT Y\n0 @F1@ FAM\n1 HUSB @H@\n1 CHIL @C@\n2 _FREL Natural\n"
        t = tree.Tree(tree.read_gedcom(text))
        t.check()
        self.assertIn(t.w["hidden"], says(t, "roles")[0])
        self.assertNotIn("Secret", str(t.found) + tree.page(t, "en"))


class Command(unittest.TestCase):
    def test_the_limit_names_the_log_in_both_languages(self):
        with tempfile.TemporaryDirectory() as d:
            for lang in tree.T:
                page = Path(d) / "p.html"
                with contextlib.redirect_stdout(io.StringIO()):
                    code = tree.main([str(ROOT / "example/people.json"), "--lang", lang, "--html", str(page)])
                self.assertEqual(code, 0)
                self.assertRegex(page.read_text(encoding="utf-8"), r"validate_method\.py[^<]*--log")

    def test_the_script_works_alone(self):
        with tempfile.TemporaryDirectory() as d:      # one copied file: no neighbours, no installed packages
            alone = Path(d) / "check_tree.py"
            alone.write_bytes((ROOT / "tools/check_tree.py").read_bytes())
            done = subprocess.run([sys.executable, "-I", "-S", str(alone), str(ROOT / "example/people.json")], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
