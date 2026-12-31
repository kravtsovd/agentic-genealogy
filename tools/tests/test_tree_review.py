"""check_tree.py: what the file says against its own links, and what the review page may show and tick. Invented people only."""
import contextlib
import copy
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_tree as tree

YOU, FATHER, G, GG = "demo-you", "demo-father", "demo-grandmother", "demo-great-grandmother"


def example():
    return (json.loads((ROOT / "example/people.json").read_text(encoding="utf-8")),
            json.loads((ROOT / "example/findings_demo.json").read_text(encoding="utf-8")))


def person(pid, born=None, died=None, sex="M", **more):
    return {"id": pid, "display": pid.upper(), "sex": sex, "birth": {"year": born}, "death": {"year": died}, **more}


def link(parent, child, **more):
    return {"type": "parent", "parent": parent, "child": child, "source": "register, page 41", "evidence": "document", **more}


def build(persons, *relations, root=None, **more):
    t = tree.Tree({"meta": {"root": root}, "persons": persons, "relations": list(relations)}, **more)
    t.check()
    return t


def says(t, key, level=None):
    """The messages made from one template."""
    parts = [p for p in re.split(r"\{\w+\}", t.w[key]) if p.strip(" -:()")]
    return [text for lv, text, _ in t.found if all(p in text for p in parts) and level in (None, lv)]


def keys(text):
    return re.findall(r"<input type='checkbox' id='([^']*)'", text)


def cards(text):
    return re.findall(r"<details>.*?</details>", text, re.S)


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def card(text, parent):
    """One link on the page, found by the parent in its summary line."""
    return next(c for c in cards(text) if f"<b>{parent}" in c.split("</summary>")[0])


class Case(unittest.TestCase):
    def folder(self, data, facts=None):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        folder = Path(d.name)
        (folder / "people.json").write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        if facts is not None:
            (folder / "findings_demo.json").write_text(facts if isinstance(facts, str) else json.dumps(facts), encoding="utf-8")
        return folder

    def tree(self, data, facts, **more):
        t = tree.Tree(copy.deepcopy(data), self.folder(data, facts), **more)
        t.check()
        return t

    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            return tree.main([str(a) for a in args]), out.getvalue(), err.getvalue()


# ------------------------------------------------------------------ GEDCOM
FAMILY = "0 @F1@ FAM\n1 HUSB @H@\n1 WIFE @W@\n1 CHIL @C@\n"


def ged(child="", families=FAMILY, sexes="MF", people=""):
    def one(pid, sex, born):
        return f"0 @{pid}@ INDI\n1 NAME {pid} /B/\n" + (f"1 SEX {sex}\n" if sex else "") + f"1 BIRT\n2 DATE {born}\n1 DEAT Y\n"
    return tree.read_gedcom("0 HEAD\n0 @C@ INDI\n1 NAME C /B/\n1 BIRT\n2 DATE 1916\n1 DEAT Y\n" + child
                            + one("H", sexes[0].strip(), 1885) + one("W", sexes[1].strip(), 1890) + people + families)


def parents(data):
    return {(r["parent"], r.get("parent_kind")) for r in data["relations"] if r["type"] == "parent"}


def checked(data, **more):
    t = tree.Tree(data, **more)
    t.check()
    return t


class GedcomLinks(unittest.TestCase):
    def test_disproven_is_not_kinship(self):
        for word in ("disproven", "DISPROVEN"):
            data = ged(f"1 FAMC @F1@\n2 STAT {word}\n")
            self.assertEqual(parents(data), set())
            self.assertEqual(len(says(checked(data), "disproven", "warning")), 2)

    def test_challenged_is_kept_and_marked(self):
        t = checked(ged("1 FAMC @F1@\n2 STAT challenged\n"))
        self.assertEqual(len(t.parents), 2)
        self.assertEqual({t.view(r)["strength"] for r in t.parents}, {"conflict"})
        self.assertEqual(len(says(t, "disputed")), 2)
        self.assertNotIn(t.w["ok"], tree.page(t, "en"))

    def test_proven_changes_nothing(self):
        t = checked(ged("1 FAMC @F1@\n2 STAT proven\n"))
        self.assertEqual({t.view(r)["strength"] for r in t.parents}, {"none"})

    def test_disproven_in_one_family_leaves_the_other(self):
        two = "0 @F1@ FAM\n1 HUSB @H@\n1 CHIL @C@\n0 @F2@ FAM\n1 WIFE @W@\n1 CHIL @C@\n"
        self.assertEqual(parents(ged("1 FAMC @F1@\n2 STAT disproven\n1 FAMC @F2@\n", two)), {("W", None)})

    def test_link_written_only_by_the_child(self):
        name = "1 NAME Вера Петровна /Соколова/\n"
        broken = (ROOT / "example/broken_tree.ged").read_text(encoding="utf-8")
        broken = broken.replace("1 CHIL @I1@\n", "").replace(name, name + "1 FAMC @F1@\n")
        t = checked(tree.read_gedcom(broken))
        self.assertTrue(says(t, "after_death", "error"))      # the contradiction is not lost together with the CHIL line
        self.assertEqual(sum("Вера" in x for x in says(t, "one_sided", "warning")), 2)

    def test_link_written_only_by_the_family(self):
        self.assertFalse(says(checked(ged()), "one_sided"))      # a file without any FAMC simply does not use it
        other = "0 @D@ INDI\n1 NAME D /B/\n1 DEAT Y\n1 FAMC @F1@\n"
        t = checked(ged(people=other, families="0 @F1@ FAM\n1 HUSB @H@\n1 CHIL @C@\n1 CHIL @D@\n"))
        self.assertEqual(says(t, "one_sided"), [t.w["one_sided"].format(c="C B", p="H B")])

    def test_family_that_is_not_there(self):
        self.assertTrue(says(checked(ged("1 FAMC @F9@\n")), "no_family", "warning"))

    def test_birth_father_who_is_a_stepfather_in_another_family(self):
        text = "1 FAMC @F1@\n2 PEDI birth\n1 FAMC @F4@\n2 PEDI step\n"
        first, second = FAMILY, "0 @F4@ FAM\n1 HUSB @H@\n1 WIFE @S@\n1 CHIL @C@\n"
        step = "0 @S@ INDI\n1 NAME S /B/\n1 SEX F\n1 DEAT Y\n"
        for families in (first + second, second + first):      # the order in the file does not matter
            t = checked(ged(text, families, people=step))
            self.assertEqual([gen for gen, *_ in t.links()], [1, 1, 1, 1])
            self.assertEqual(tree.parent_kind(t.links()[0][3]), "birth")
            html = tree.page(t, "en")
            self.assertNotIn(t.w["not_connected"], html)
            self.assertIn("father: H B", plain(html))
            self.assertTrue(says(t, "two_kinds", "warning"))
            self.assertFalse(says(t, "two"))

    def test_the_same_couple_in_two_records_is_one_link(self):
        twice = "0 @F1@ FAM\n1 HUSB @H@\n1 CHIL @C@\n1 SOUR book, 1\n0 @F2@ FAM\n1 HUSB @H@\n1 CHIL @C@\n1 SOUR book, 2\n"
        rows = [r for r in ged(families=twice)["relations"] if r["type"] == "parent"]
        self.assertEqual([[s["ref"] for s in r["sources"]] for r in rows], [["book, 1", "book, 2"]])

    def test_role_comes_from_the_family_when_sex_is_missing(self):
        fams = "0 @F1@ FAM\n1 WIFE @H@\n1 CHIL @C@\n0 @F2@ FAM\n1 WIFE @W@\n1 CHIL @C@\n"
        for sexes in ("  ", "U ", "ff", "Ff"):
            t = checked(ged(families=fams, sexes=sexes))
            self.assertTrue(any("2 mothers" in x for x in says(t, "two", "error")), sexes)
            self.assertIn("mother: ", plain(tree.page(t, "en")))

    def test_age_of_a_mother_without_sex(self):
        old = "0 @O@ INDI\n1 NAME O /B/\n1 BIRT\n2 DATE 1855\n1 DEAT Y\n"
        for tag, error in (("WIFE", True), ("HUSB", False)):
            t = checked(ged(people=old, families=f"0 @F1@ FAM\n1 {tag} @O@\n1 CHIL @C@\n"))
            self.assertEqual(bool(says(t, "too_old", "error")), error, tag)


class GedcomDates(unittest.TestCase):
    def test_a_slash_between_years(self):
        for text, want in (("1912/18", (1912, 1918)), ("1912/1918", (1912, 1918)), ("1731/32", (1731, 1732)), ("1899/00", (1899, 1900)),
                           ("11 FEB 1731/32", (1731, 1732)), ("1912/05", (1907, 1917))):
            self.assertEqual(tree.span(tree.ged_date(text)), want, text)

    def test_death_in_1912_18_does_not_accuse(self):
        dead = "0 @X@ INDI\n1 NAME X /B/\n1 SEX M\n1 BIRT\n2 DATE 1885\n1 DEAT\n2 DATE {}\n"
        fam = "0 @F1@ FAM\n1 HUSB @X@\n1 CHIL @C@\n"
        self.assertFalse(says(checked(ged(people=dead.format("1912/18"), families=fam)), "after_death"))
        self.assertTrue(says(checked(ged(people=dead.format("1912/13"), families=fam)), "after_death", "error"))

    def one(self, *events, death="1 DEAT Y\n"):
        return tree.read_gedcom("0 @I1@ INDI\n1 NAME A /B/\n" + "".join(f"1 BIRT\n2 DATE {e}\n" for e in events) + death)

    def test_two_births_are_not_dropped(self):
        data = self.one("1890", "1850")
        self.assertEqual(tree.span(data["persons"][0]["birth"]), (1850, 1890))
        self.assertIn("1890; 1850", says(checked(data), "dates", "warning")[0])

    def test_the_more_exact_date_wins_without_a_warning(self):
        for events in (("1890", "12 MAR 1890"), ("ABT 1892", "12 MAR 1890"), ("12 MAR 1890", "12 MAR 1890"), ("", "12 MAR 1890")):
            data = self.one(*events)
            self.assertEqual(data["persons"][0]["birth"].get("date"), "1890-03-12", events)
            self.assertFalse(says(checked(data), "dates"), events)

    def test_one_day_in_two_calendars(self):
        self.assertFalse(says(checked(self.one("@#DJULIAN@ 1 JAN 1900", "@#DGREGORIAN@ 13 JAN 1900")), "dates"))
        self.assertTrue(says(checked(self.one("@#DJULIAN@ 1 JAN 1900", "@#DGREGORIAN@ 15 JAN 1900")), "dates"))

    def test_second_death(self):
        data = self.one("1890", death="1 DEAT\n2 DATE 1961\n1 DEAT\n2 DATE 1912\n")
        self.assertEqual(tree.span(data["persons"][0]["death"]), (1912, 1961))
        self.assertTrue(says(checked(data), "dates"))

    def test_dates_of_a_living_person_are_not_printed(self):
        t = checked(self.one("1990", "1991", death=""))
        self.assertEqual(len(says(t, "dates")), 1)
        self.assertNotRegex(says(t, "dates")[0], r"\d{4}")


class GedcomSources(unittest.TestCase):
    def test_a_death_record_does_not_confirm_parents(self):
        for tag, enough in (("DEAT", False), ("BIRT", True), ("BAPM", True)):
            t = checked(ged(f"1 {tag}\n2 SOUR register, page 9\n", "0 @F1@ FAM\n1 HUSB @H@\n1 CHIL @C@\n"))
            self.assertEqual(not says(t, "no_source"), enough, tag)
            html = tree.page(t, "en")
            self.assertIn("register, page 9", html)      # it stays visible, as context
            self.assertEqual(len(keys(html)), int(enough))

    def test_a_marriage_record_proves_the_couple_only(self):
        t = checked(ged(families=FAMILY + "1 MARR\n2 SOUR register, page 9\n"))
        self.assertEqual(len(says(t, "no_source")), 2)
        self.assertEqual([s["status"] for s in t.sources(t.couples[0])], [""])


# ------------------------------------------------------------------ names and sex
class Names(unittest.TestCase):
    good = ("Николай Николаевна|Никита Никитична|Алексей Алексеевич|Александр Александровна|Фёдор Федорович|Федот Федотовна|Илья Ильич|Илья Ильинична|"
            "Лука Лукич|Лука Лукинична|Кузьма Кузьминична|Фома Фомич|Савва Саввич|Яков Яковлевна|Михаил Михайлович|Гавриил Гаврилович|Даниил Данилович|"
            "Дмитрий Дмитриевич|Василий Васильевна|Юрий Юрьевич|Егор Георгиевна|Иоанн Иванович|Лев Львовна|Павел Павлович|Иосиф Осипович|Семён Симеонович|"
            "Константин Константиновна|Игнатий Игнатьевич|Иван Иванов|Иван Иванова дочь|Nikolai Nikolaevich|Nikita Nikitichna|Ilya Ilyinichna|"
            "Yakov Yakovlevich|Alexander Aleksandrovna|Mikhail Mikhailovna|Fyodor Fedorovna|Олексій Олексійович")
    bad = ("Николай Никитична|Алексей Александровна|Фёдор Федотовна|Пётр Ивановна|Степан Ильич|Егор Григорьевич|Лука Лукьянович|Иван Ильин сын|"
           "Nikolai Nikitichna|Alexei Alexandrovna|Fedor Fedotovna")

    def test_rule(self):
        for pairs, fits in ((self.good, True), (self.bad, False)):
            for pair in pairs.split("|"):
                father, _, own = pair.partition(" ")
                self.assertEqual(tree.patronymic_fits(own, father), fits, pair)

    def test_what_cannot_be_judged_is_not_accused(self):
        for father, own in (("И.", "Петрович"), ("Иван", "П."), ("Иван", "Petrovich"), ("John", "Ann"), ("", "Петрович")):
            self.assertTrue(tree.patronymic_fits(own, father), (father, own))

    def warned(self, given, patronymic, **more):
        t = build([person("a", name={"given": given, **more}), person("b", name={"given": "X", "patronymic": patronymic})], link("a", "b"))
        return bool(says(t, "patronymic", "warning"))

    def test_in_a_tree(self):
        for given, own in (("Николай", "Никитична"), ("Алексей", "Александровна"), ("Фёдор", "Федотовна")):
            self.assertTrue(self.warned(given, own))
        self.assertFalse(self.warned("Николай", "Николаевна"))
        self.assertFalse(self.warned("Николай", "Никитична", aka=["Никита"]))

    def test_sex_in_any_case(self):
        for sex in ("f", "F ", "female", "Female"):
            t = build([person("a", sex=sex), person("b", sex=sex), person("c")], link("a", "c"), link("b", "c"))
            self.assertTrue(any("2 mothers" in x for x in says(t, "two", "error")), sex)
        self.assertTrue(says(build([person("a", sex="Q")]), "bad_sex", "warning"))
        for sex in ("U", "", None, "X"):
            self.assertFalse(build([person("a", sex=sex)]).found, sex)

    def test_three_birth_parents_of_unknown_sex(self):
        people = [person(x, sex="U") for x in "abcd"]
        self.assertTrue(says(build(people, *(link(x, "d") for x in "abc")), "two", "error"))
        self.assertFalse(says(build(people, link("a", "d"), link("b", "d"), link("c", "d", parent_kind="step")), "two"))


# ------------------------------------------------------------------ JSON
class Reading(Case):
    def test_loads_unique(self):
        self.assertEqual(tree.loads_unique('{"a": [{"b": 1}, {"b": 2}]}'), {"a": [{"b": 1}, {"b": 2}]})
        for text in ('{"Secret Name": 1, "Secret Name": 1}', '[{"x": {"Secret Name": 1, "Secret Name": 2}}]'):
            with self.assertRaises(ValueError) as caught:
                tree.loads_unique(text)
            self.assertNotIn("Secret", str(caught.exception))
        with self.assertRaises(ValueError):
            tree.loads_unique("{")

    def test_repeated_key_in_either_file(self):
        data, facts = example()
        raw = json.dumps(facts)
        twice = raw.replace(f'"{G}": {{"facts"', f'"{G}": {{"facts": []}}, "{G}": {{"facts"', 1)
        self.assertNotEqual(raw, twice)
        code, out, err = self.run_main(self.folder(data, twice) / "people.json")
        self.assertEqual(code, 2)
        self.assertNotIn(G, out + err)
        text = json.dumps(data)[:-1] + ', "relations": []}'
        self.assertEqual(self.run_main(self.folder(text, facts) / "people.json")[0], 2)

    def test_unknown_root(self):
        data, facts = example()
        folder = self.folder(data, facts)
        code, out, err = self.run_main(folder / "people.json", "--root", "nobody", "--html", folder / "page.html")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--root", err)
        self.assertFalse((folder / "page.html").exists())
        self.assertEqual(self.run_main(folder / "people.json", "--root", G)[0], 0)
        self.assertEqual(self.run_main(ROOT / "example/broken_tree.ged", "--root", "I99")[0], 2)
        data["meta"]["root"] = "nobody"
        code, out, _ = self.run_main(self.folder(data, facts) / "people.json")
        self.assertEqual(code, 1)
        self.assertNotIn("nobody", out)

    def test_two_people_with_one_id(self):
        self.assertTrue(says(build([person("a", 1880), person("a", 1900)]), "same_id", "error"))

    def test_broken_shape_is_unreadable_not_a_crash(self):
        bad_source = {"persons": [person("a")], "relations": [link("a", "a", sources=[5])]}
        for data in ({"persons": [1], "relations": []}, bad_source):
            self.assertEqual(self.run_main(self.folder(data) / "people.json")[0], 2)


class Conflicts(Case):
    def setUp(self):
        self.data, self.facts = example()
        self.link = self.data["relations"][2]

    def strength(self, t, i=2):
        return t.view(t.parents[i])["strength"]

    def test_the_clean_example_keeps_its_labels(self):
        t = self.tree(self.data, self.facts)
        self.assertEqual(([self.strength(t, i) for i in range(3)], t.found), (["document", "family", "document"], []))
        self.assertIn(t.w["ok"], tree.page(t, "en"))

    def test_disputed_link_with_a_document_label(self):
        other = dict(self.link, source="parish book, page 7", support="conflict", quote="Vera, daughter of Anna Petrova")
        self.link.update(identity="conflict", review="conflict", hypothesis="hyp-sokolov-bridge", sources=[other])
        t = self.tree(self.data, self.facts)
        self.assertEqual(self.strength(t), "conflict")
        self.assertTrue(says(t, "disputed", "error"))
        html = tree.page(t, "en")
        self.assertNotIn(t.w["ok"], html)
        c = card(html, "Maria")
        self.assertEqual((c.count("class='src against'"), c.count("class='src'")), (1, 1))      # the two citations do not look the same
        self.assertIn("How does the DNA match connect", c)
        self.assertNotIn("<span class='t document'>", c)
        self.assertFalse(keys(c))

    def test_conflict_written_in_the_findings(self):
        fact = self.facts["people"][G]["facts"][2]
        for claim in (["parent", GG, G], ["mother", GG, G], ["biological", GG, G], ["parent", G, GG]):
            fact["claim"] = claim
            t = self.tree(self.data, self.facts)
            self.assertEqual(self.strength(t), "conflict", claim)
            self.assertIn("The certificate carries 1915.", card(tree.page(t, "en"), "Maria"))

    def test_conflict_about_a_family_story_is_a_warning(self):
        next(p for p in self.data["persons"] if p["id"] == FATHER)["living"] = False
        self.facts["people"][GG]["facts"].append(dict(text="Another account", certainty="conflict", conflicts_with="the family story", claim=["parent", G, FATHER]))
        t = self.tree(self.data, self.facts)
        self.assertEqual((self.strength(t, 1), len(says(t, "disputed", "warning"))), ("conflict", 1))
        self.assertFalse([f for f in t.found if f[0] == "error"])
        html = tree.page(t, "en")
        self.assertIn("Disputed links: 1", html)
        self.assertNotIn(t.w["ok"], html)
        self.assertIn("Another account / the family story", card(html, "Vera"))

    def test_conflict_about_something_else_changes_nothing(self):
        fact = self.facts["people"][G]["facts"][2]
        for claim in (None, ["parent", GG, G, "x"], ["couple", GG, G], ["adoptive", GG, G], ["parent", GG, FATHER]):
            fact["claim"] = claim
            self.assertEqual(self.strength(self.tree(self.data, self.facts)), "document", claim)

    def rival(self, **more):
        self.data["persons"].append(dict(person("rival", sex="F", **more), display="Anna Petrova"))
        self.facts["people"][G]["facts"].append(dict(text="x", certainty="record", quote="Vera, daughter of Anna Petrova", claim=["parent", "rival", G]))
        return self.tree(self.data, self.facts)

    def test_another_mother_in_the_findings(self):
        t = self.rival(living=False)
        self.assertIn("Anna Petrova", says(t, "disputed", "error")[0])
        self.assertIn("Vera, daughter of Anna Petrova", card(tree.page(t, "en"), "Maria"))

    def test_another_mother_who_is_alive_is_not_named(self):
        t = self.rival(living=True)
        self.assertEqual(self.strength(t), "conflict")
        self.assertNotIn("Anna Petrova", tree.page(t, "en") + str(t.found))

    def test_a_father_in_the_findings_is_not_a_rival_of_the_mother(self):
        self.data["persons"].append(person("husband", living=False))
        self.facts["people"][G]["facts"].append(dict(text="x", certainty="record", quote="x", claim=["parent", "husband", G]))
        self.assertEqual(self.strength(self.tree(self.data, self.facts)), "document")

    def test_the_label_document_is_only_the_upper_limit(self):
        for change, want in (({"review": "unread"}, "claimed"), ({"review": "indirect"}, "claimed"), ({"support": "unread"}, "claimed"),
                             ({"identity": "open"}, "hypothesis"), ({"hypothesis": "hyp-sokolov-bridge"}, "hypothesis")):
            data = copy.deepcopy(self.data)
            data["relations"][2].update(change)
            t = self.tree(data, self.facts)
            self.assertEqual(self.strength(t), want, change)
            self.assertTrue(says(t, "unconfirmed", "warning"), change)
        self.facts["people"][G]["facts"][0]["certainty"] = "lead"
        self.assertEqual(self.strength(self.tree(self.data, self.facts)), "claimed")

    def test_an_address_alone_does_not_turn_a_claim_green(self):
        t = build([person("a"), person("b")], link("a", "b"))
        self.assertEqual(t.view(t.parents[0])["strength"], "claimed")

    def test_copied_passage_fails_on_page_even_if_the_anchor_is_shared(self):
        wrong = dict(self.link, parent=G, child=FATHER)
        self.data["relations"][1] = wrong
        t = self.tree(self.data, self.facts)
        self.assertEqual(self.strength(t, 1), "claimed")
        self.assertTrue(says(t, "unconfirmed", "warning"))

    def test_every_part_of_the_passage_matters_on_the_page(self):
        for field in ("review", "identity", "locator", "quote", "coverage", "claim", "independence_group"):
            data = copy.deepcopy(self.data)
            data["relations"][2].pop(field)
            self.assertNotEqual(self.strength(self.tree(data, self.facts)), "document", field)

    def test_a_space_in_the_address_does_not_skip_the_check(self):
        self.link.update(source=f"findings_demo.json #{G}", quote="an invented quote")
        self.assertTrue(says(self.tree(self.data, self.facts), "lost", "error"))


# ------------------------------------------------------------------ the page
class Branches(unittest.TestCase):
    people = [person("y"), person("f"), person("m", sex="F"), person("g", sex="F"), person("gg", sex="F")]

    def test_every_way_has_its_own_weakest_link(self):
        def documented(parent, child):
            return link(parent, child, review="direct", identity="resolved", claim=["parent", parent, child],
                        independence_group=child, locator="entry 1", coverage="parent and child",
                        quote=f"{parent} is the parent of {child}")
        links = {"yf": documented("f", "y"), "ym": link("m", "y", evidence="hypothesis"), "fg": documented("g", "f"),
                 "mg": link("g", "m", evidence="hypothesis"), "ggg": documented("gg", "g")}
        for order in (("ym", "yf", "mg", "fg", "ggg"), ("yf", "ym", "fg", "mg", "ggg")):
            t = build(self.people, *(links[k] for k in order), root="y")
            _, ways, more, _ = next(x for x in t.links() if x[3]["parent"] == "gg")
            self.assertEqual({tuple(ids): t.weakest(rels) for ids, rels in ways},
                             {("y", "m", "g", "gg"): "hypothesis", ("y", "f", "g", "gg"): "document"})
            self.assertFalse(more)
            c = card(tree.page(t, "en"), "GG")
            self.assertRegex(c, r"Y → M → G → GG\. Weakest link: <span class='hypothesis'>")
            self.assertRegex(c, r"Y → F → G → GG\. Weakest link: <span class='document'>")

    def test_a_disputed_link_weakens_everything_above_it(self):
        t = build(self.people, link("f", "y", identity="conflict"), link("g", "f"), root="y")
        self.assertEqual([t.weakest(ways[0][1]) for _, ways, _, _ in t.links()], ["conflict", "conflict"])

    def test_many_crossings_stay_short(self):
        people, links = [person("r0")], []
        for n in range(1, 25):      # both parents of a couple have the same two parents, 24 times: 8 million ways
            people += [person(f"r{n}"), person(f"s{n}", sex="F")]
            links += [link(p, c) for p in (f"r{n}", f"s{n}") for c in ([f"r{n - 1}", f"s{n - 1}"] if n > 1 else ["r0"])]
        rows = build(people, *links, root="r0").links()
        self.assertEqual((len(rows), max(len(ways) for _, ways, _, _ in rows)), (len(links), tree.MAX_WAYS))
        self.assertTrue(all(gen for gen, *_ in rows))
        self.assertEqual((rows[0][2], rows[-1][2]), (False, True))

    def test_cycle(self):
        t = build([person("a"), person("b")], link("a", "b"), link("b", "a"), root="a")
        self.assertEqual([gen for gen, *_ in t.links()], [1, 2])
        self.assertIn("A → B → A", tree.page(t, "en"))


class Ticks(Case):
    def setUp(self):
        self.data, self.facts = example()

    def keys(self, data=None, facts=None, **more):
        return keys(tree.page(self.tree(data or self.data, facts or self.facts, **more), "en"))

    def test_same_content_same_key(self):
        first = self.keys()
        self.assertEqual((len(first), first), (1, self.keys()))
        self.assertRegex(first[0], r"^t[0-9a-f]{64}$")
        self.data["persons"].append(person("somebody", living=False))
        self.data["meta"]["version"] = "2.0"
        self.assertEqual(first, self.keys())

    def test_new_content_new_key(self):
        def quote(d, f):
            for item in (d["relations"][2], f["people"][G]["facts"][0]):
                item["quote"] = "Vera, daughter of Maria"

        def locator(d, f):
            for item in (d["relations"][2], f["people"][G]["facts"][0]):
                item["locator"] = "frame 42"

        def url(d, f):
            f["people"][G]["facts"][0]["url"] = "https://example-archive.org/case/abc/frame/42"

        def other_kind(d, f):
            d["relations"][2].update(parent_kind="adoptive", claim=None)
        changes = [quote, locator, url, other_kind,
                   lambda d, f: d["persons"][3].update(sex="M"), lambda d, f: d["persons"][3].update(display="Anna"),
                   lambda d, f: d["persons"][2]["birth"].update(year_max=1917),
                   lambda d, f: d["relations"][2].update(evidence="family"), lambda d, f: d["relations"][2].update(coverage="one line")]
        first, seen = self.keys()[0], set()
        for change in changes:
            data, facts = copy.deepcopy(self.data), copy.deepcopy(self.facts)
            change(data, facts)
            new = self.keys(data, facts)
            self.assertEqual(len(new), 1)
            seen.add(new[0])
        self.assertEqual(len(seen - {first}), len(changes))

    def test_ids_that_look_alike(self):
        people = [dict(person(x), display="Same") for x in ("a", "b-c", "a-b", "c")]
        found = keys(tree.page(build(people, link("b-c", "a"), link("c", "a-b")), "en"))
        self.assertEqual(len(set(found)), 2)

    def test_one_link_written_twice_has_two_boxes(self):
        found = keys(tree.page(build([person("a"), person("b")], link("a", "b"), link("a", "b")), "en"))
        self.assertEqual(len(set(found)), 2)

    def test_nothing_to_tick_when_the_source_is_not_shown(self):
        t = self.tree(self.data, self.facts)
        html = tree.page(t, "en")
        self.assertEqual(sum(t.w["no_tick"] in c for c in cards(html)), 2)      # two links of living people
        self.assertIn("/ 1 (cannot be ticked: 2)", html)
        self.data["relations"][2]["quote"] = "not in the findings"
        self.assertEqual(self.keys(), [])
        for more in ({"source": ""}, {"kind": "context"}, {"kind": "lead"}):
            self.assertEqual(keys(tree.page(build([person("a"), person("b")], link("a", "b", **more)), "en")), [], more)

    def test_show_living_opens_them(self):
        self.assertEqual(len(self.keys(show_living=True)), 3)

    def test_an_interpretation_is_not_shown_as_a_quote(self):
        for p in self.data["persons"]:
            p["living"] = False
        html = tree.page(self.tree(self.data, self.facts), "en")
        self.assertIn("«Vera, daughter of Maria Ivanovna Sokolova»", html)
        self.assertIn("The family names Vera", html)
        self.assertNotIn("«The family names Vera", html)


class Privacy(Case):
    def setUp(self):
        self.data, self.facts = example()

    def everything(self, data, facts, *options):
        """All that a run gives: both output streams and the page."""
        folder = self.folder(data, facts)
        out = "".join(self.run_main(folder / "people.json", "--html", folder / "page.html", *options)[1:])
        return out.replace(str(folder), "") + (folder / "page.html").read_text(encoding="utf-8")

    def test_no_id_on_the_page(self):
        text = self.everything(self.data, self.facts)
        for p in self.data["persons"]:
            self.assertNotIn(p["id"], text)

    def test_missing_person(self):
        for field in ("parent", "child"):
            data = copy.deepcopy(self.data)
            data["relations"][2][field] = "ivan-secret-1990"
            for lang in tree.T:
                text = self.everything(data, self.facts, "--lang", lang)
                self.assertNotIn("ivan-secret", text)
                self.assertIn(tree.T[lang]["absent"], text)
                self.assertIn(tree.T[lang]["absent_at"].format(n=3), text)
            self.assertIn("ivan-secret-1990", self.everything(data, self.facts, "--show-living"))

    def test_lost_address(self):
        self.data["relations"][0]["source"] = "ivan-secret.json#ivan-secret-1990"      # both ends are alive
        self.assertNotIn("ivan-secret", self.everything(self.data, self.facts))
        data, facts = example()
        data["relations"][2]["source"] = "findings_demo.json#ivan-secret-1990"
        text = self.everything(data, facts)
        self.assertNotIn("ivan-secret", text)
        self.assertIn("findings_demo.json#...", text)
        self.assertIn("ivan-secret-1990", self.everything(data, facts, "--show-living"))

    def test_dates_of_the_living(self):
        people = [person("a", 1985, sex="F", living=True), person("b", 1991, living=True), person("c", 1900, 1950, living=False)]
        t = build(people, link("a", "b"), link("c", "b"), root="b")
        self.assertTrue(says(t, "after_death", "error"))
        html = tree.page(t, "en")
        for year in ("1985", "1991"):
            self.assertNotIn(year, str(t.found) + html)
        self.assertEqual(html.count(t.w["age_hidden"]), 2)

    def test_both_languages_have_the_same_words(self):
        self.assertEqual(set(tree.T["en"]), set(tree.T["ru"]))
        for key, text in tree.T["en"].items():
            self.assertEqual(set(re.findall(r"\{\w+\}", text)), set(re.findall(r"\{\w+\}", tree.T["ru"][key])), key)


if __name__ == "__main__":
    unittest.main()
