"""Calendars, unknown dates and kinds of parent links in check_tree.py and check_plausibility.py. Invented people only."""
import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import check_plausibility as timeline
import check_tree as tree

MOTHER, CHILD = "demo-great-grandmother", "demo-grandmother"
OTHER_KINDS = ("adoptive", "step", "foster", "guardian")


def day(date, calendar=None, **more):
    return {"date": date, **({"calendar": calendar} if calendar else {}), **more}


def family(mother_birth=None, mother_death=None, child_birth=None, child_death=None, sex="F", **link):
    """The project's demo mother and child with other dates."""
    data = json.loads((ROOT / "example/people.json").read_text(encoding="utf-8"))
    people = {p["id"]: p for p in data["persons"]}
    people[MOTHER].update(birth=mother_birth or {}, death=mother_death or {}, sex=sex)
    people[CHILD].update(birth=child_birth or {}, death=child_death or {})
    data["relations"][2].update(link)
    return data


def second_mother(data, **link):
    data = copy.deepcopy(data)
    data["persons"].append(dict(id="second", display="Second", sex="F", living=False, birth={"year": 1885}))
    data["relations"].append(dict(copy.deepcopy(data["relations"][2]), parent="second", **link))
    return data


def in_tree(data, lang="en"):
    return [(level, text) for level, text, _ in tree.Tree(data, ROOT / "example", tree.T[lang]).check()]


def errors(data):
    return [text for level, text in in_tree(data) if level == "error"]


def checks(data):
    return [text for level, text in in_tree(data) if level == "warning"]


def kinds(data):
    return [w["kind"] for w in timeline.check(data)]


def skipped(data, check):
    return [s["because"] for s in timeline.audit(data)["skipped"] if s["check"] == check]


class DayCount(unittest.TestCase):
    def test_known_pairs(self):
        for julian, gregorian in (((1582, 10, 5), (1582, 10, 15)), ((1700, 2, 29), (1700, 3, 11)),
                                  ((1800, 2, 29), (1800, 3, 12)), ((1900, 2, 28), (1900, 3, 12)),
                                  ((1900, 2, 29), (1900, 3, 13)), ((1899, 12, 26), (1900, 1, 7)), ((1918, 2, 1), (1918, 2, 14))):
            self.assertEqual(tree.day_number(julian, "julian"), tree.day_number(gregorian, "gregorian"), julian)

    def test_each_calendar_has_no_gaps(self):
        for style in tree.STYLES:
            last = tree.day_number((1, 1, 1), style) - 1
            for y in [*range(1, 5), *range(1579, 1585)]:
                if y == 1579:
                    last = tree.day_number((1578, 12, 31), style)
                for m in range(1, 13):
                    for d in range(1, tree.month_end(y, m, style) + 1):
                        self.assertEqual(tree.day_number((y, m, d), style), last + 1)
                        last += 1

    def test_the_stated_style_decides_not_the_year(self):
        for y in (1500, 1581, 1583, 1750, 1950):
            self.assertNotEqual(tree.day_number((y, 6, 1), "julian"), tree.day_number((y, 6, 1), "gregorian"))
        early = family(mother_death=day("1500-06-01", "julian"), child_birth=day("1500-06-08", "gregorian"))
        self.assertEqual((errors(early), kinds(early)), ([], []))      # 1 June julian is 10 June gregorian

    def test_impossible_days(self):
        for parts, style in (((1900, 2, 29), "gregorian"), ((1901, 2, 29), "julian"), ((1900, 13, 1), "julian"), ((1900, 4, 31), "julian"), ((0, 1, 1), "julian")):
            with self.assertRaises(ValueError):
                tree.day_number(parts, style)
        for text in ("1900-02-30", "1900-13-01", "1900-00-01", "1900-01-00", "0000-01-01"):
            self.assertIsNone(tree.span(day(text)), text)

    def test_edges_of_the_scale(self):
        for style in tree.STYLES:
            for year in (1, 9999):
                self.assertTrue(tree.days({"year": year, "calendar": style}))
        self.assertTrue(tree.age_between({"year": 1, "calendar": "julian"}, {"year": 9999, "calendar": "gregorian"}))


class ReportedCases(unittest.TestCase):
    def test_death_before_birth_in_two_calendars(self):
        data = family(day("1916-03-01", "julian"), day("1850-03-01", "gregorian"))
        self.assertEqual(kinds(data), ["death_before_birth"])
        self.assertTrue(any("before birth" in e for e in errors(data)))
        unstated = family(day("1916-03-01", "julian"), day("1850-03-01"))
        self.assertEqual(kinds(unstated), ["death_before_birth"])      # no calendar can explain 66 years

    def test_mother_died_after_the_birth(self):
        dead = day("1899-12-26", "julian")      # 7 January 1900, new style
        good = family(day("1875-05-01", "julian"), dead, day("1900-01-05", "gregorian"))
        self.assertEqual((errors(good), checks(good), kinds(good)), ([], [], []))
        self.assertEqual(timeline.audit(good)["coverage"]["parent_death"], {"eligible": 3, "checked": 1})
        self.assertEqual(kinds(family(None, dead, day("1900-01-07", "gregorian"))), [])      # the same day
        late = family(None, dead, day("1900-01-08", "gregorian"))
        self.assertEqual(kinds(late), ["check_posthumous_birth"])
        self.assertIn("birth 1900-01-08 gregorian or later", errors(late)[0])
        self.assertIn("died by 1899-12-26 julian", errors(late)[0])

    def test_posthumous_review_is_specific_to_the_parent(self):
        dead = day("2022-01-01", "gregorian")
        for birth, sex, flag in (("2022-01-02", "F", True), ("2022-01-02", "M", False),
                                 ("2022-12-02", "M", False), ("2022-12-03", "M", True)):
            data = family(None, dead, day(birth, "gregorian"), sex=sex)
            self.assertEqual("check_posthumous_birth" in kinds(data), flag)
            self.assertEqual(any("died by" in e for e in errors(data)), flag)
            self.assertEqual(timeline.audit(data)["coverage"]["parent_death"]["checked"], 1)

    def test_iso_date_without_year(self):
        data = family(day("1950-01-01"), None, day("1916-01-01"))
        self.assertTrue(any("too young" in e for e in errors(data)))
        self.assertEqual(kinds(data), ["parent_age"])
        self.assertEqual(tree.span(day("1916-03")), (1916, 1916))
        self.assertEqual(tree.span(day("1 марта 1916")), (1916, 1916))


class Kinship(unittest.TestCase):
    young = dict(mother_birth={"year": 1910}, child_birth={"year": 1916})

    def test_birth_and_biological_are_the_same(self):
        plain, reports = family(**self.young), []
        for kind in (None, "", "birth", "biological"):
            data = family(**self.young, **({} if kind is None else {"parent_kind": kind}))
            reports.append(timeline.audit(data))
            self.assertEqual(in_tree(data), in_tree(plain))
        self.assertEqual(reports[0]["warnings"][0]["years"], [5, 6])
        self.assertTrue(all(r == reports[0] for r in reports))

    def test_other_kinds_have_no_biological_limits(self):
        for kind in OTHER_KINDS:
            data = family(**self.young, mother_death={"year": 1911}, parent_kind=kind)
            self.assertEqual((errors(data), kinds(data)), ([], []), kind)
            self.assertEqual(timeline.audit(data)["coverage"]["parent_age"]["eligible"], 2)

    def test_two_mothers(self):
        base = family({"year": 1890}, None, {"year": 1916})
        for link in ({}, {"parent_kind": "birth"}, {"parent_kind": "biological"}):
            self.assertTrue(any("2 mothers" in e for e in errors(second_mother(base, **link))), link)
        for kind in OTHER_KINDS:
            self.assertEqual(errors(second_mother(base, parent_kind=kind)), [], kind)

    def test_siblings_by_adoption_need_no_spacing(self):
        base = family({"year": 1890}, None, day("1916-01-01"))
        base["persons"].append(dict(id="sibling", display="Sibling", sex="M", living=False, birth=day("1916-04-01")))
        base["relations"].append(dict(base["relations"][2], child="sibling"))
        self.assertEqual(kinds(base), ["birth_spacing"])
        base["relations"][-1]["parent_kind"] = "adoptive"
        self.assertEqual(kinds(base), [])

    def test_a_typing_error_is_not_silent(self):
        data = family(**self.young, parent_kind="biologcal")
        self.assertEqual(kinds(data), ["unknown_parent_kind"])
        self.assertTrue(any("unknown kind" in c for c in checks(data)))

    def test_page_names_the_kind(self):
        t = tree.Tree(family({"year": 1890}, None, {"year": 1916}, parent_kind="adoptive"), ROOT / "example")
        t.check()
        self.assertIn("mother (adoptive)", tree.page(t, "en"))


class UnstatedCalendars(unittest.TestCase):
    def test_close_days_ask_instead_of_accusing(self):
        data = family(None, day("1899-12-26"), day("1900-01-05"))
        self.assertEqual(errors(data), [])
        self.assertTrue(any("calendar is not stated" in c for c in checks(data)))
        self.assertTrue(any("календарь не указан" in text for _, text in in_tree(data, "ru")))
        warning = timeline.check(data)[0]
        self.assertEqual((warning["kind"], warning["calendar"]), ("check_posthumous_birth", "assumed_same"))

    def test_distant_days_need_no_calendar(self):
        data = family(None, day("1899-11-26"), day("1900-01-05"))
        self.assertEqual(len(errors(data)), 1)
        self.assertNotIn("calendar", timeline.check(data)[0])

    def test_one_stated_calendar(self):
        data = family(None, day("1899-12-26", "julian"), day("1900-01-05"))
        self.assertEqual((errors(data), kinds(data)), ([], []))
        self.assertIn({"child_birth": "calendar_not_stated"}, skipped(data, "parent_death"))
        self.assertTrue(any("calendar is not stated" in c for c in checks(data)))
        self.assertIsNone(timeline.age_range(day("1900-01-01", "julian"), day("1920-01-01")))
        self.assertEqual(timeline.age_range(day("1900-01-01", "julian"), day("1920-01-10"), widen=True), (19, 20))

    def test_whole_years_in_two_calendars(self):
        data = family(None, {"year": 1899, "calendar": "julian"}, {"year": 1900, "calendar": "gregorian"})
        self.assertEqual((errors(data), kinds(data)), ([], []))      # julian 1899 lasts until 12 January 1900
        data = family(None, {"year": 1899, "calendar": "julian"}, day("1900-02", "gregorian"))
        self.assertEqual((len(errors(data)), kinds(data)), (1, ["check_posthumous_birth"]))

    def test_limits_that_touch_are_not_a_contradiction(self):
        data = family({"year_min": 1890, "year_max": 1900}, {"year_min": 1895, "year_max": 1899})
        self.assertEqual((errors(data), kinds(data)), ([], []))
        self.assertEqual(tree.span({"year": 1916, "year_min": 1915, "year_max": 1918}), (1915, 1918))
        self.assertEqual(tree.age_between({"year": 1900}, {"year": 1913}), (12, 13))

    def test_unknown_calendar_is_never_compared(self):
        data = family({"year": 5660, "calendar": "hebrew"}, {"year": 1950})
        self.assertEqual(errors(data), [])
        self.assertTrue(any("was not used" in c for c in checks(data)))
        self.assertEqual(kinds(data), ["check_calendar"])
        self.assertIn({"birth": "check_calendar"}, skipped(data, "birth_death"))

    def test_spacing_of_births(self):
        def two(first, second):
            data = family({"year": 1890}, None, first)
            data["persons"].append(dict(id="sibling", display="Sibling", sex="M", living=False, birth=second))
            data["relations"].append(dict(data["relations"][2], child="sibling"))
            return data
        twins = two(day("1916-03-01", "julian"), day("1916-03-14", "gregorian"))
        self.assertEqual(kinds(twins), [])
        self.assertEqual(timeline.audit(twins)["coverage"]["maternal_pairs"], {"eligible": 1, "checked": 1, "same_day": 1})
        self.assertEqual(timeline.check(two(day("1916-03-01", "julian"), day("1916-06-14", "gregorian")))[0]["days"], 92)
        unsure = two(day("1916-03-01", "julian"), day("1916-03-14"))
        self.assertEqual(kinds(unsure), [])
        self.assertEqual(skipped(unsure, "maternal_pairs"), [{"sibling": "calendar_not_stated"}])

    def test_marriage_in_two_calendars(self):
        data = family()
        data["relations"].append(dict(type="couple", union="marriage", a=MOTHER, b=CHILD,
                                      start=day("1899-12-26", "julian"), end=day("1900-01-05", "gregorian")))
        self.assertEqual(kinds(data), ["marriage_order"])


class MarriageDates(unittest.TestCase):
    def audit(self, *periods, death=True):
        people = [dict(id=key, birth={"year": 1880}, death={"year": 1950} if death else {})
                  for key in ("a", "b", "c")]
        couples = [dict(type="couple", union="marriage", a="a", b=key, start=start, end=end)
                   for key, (start, end) in zip(("b", "c"), periods)]
        return timeline.audit({"persons": people, "relations": couples})

    def test_reversed_period_still_checks_each_date(self):
        report = self.audit((day("1851"), day("1850")))
        self.assertEqual(report["coverage"]["marriage_lifetime"], {"eligible": 8, "checked": 8})
        kinds = [w["kind"] for w in report["warnings"]]
        self.assertEqual(kinds.count("marriage_order"), 1)
        self.assertEqual(kinds.count("marriage_before_birth"), 4)

    def test_assumed_reversal_keeps_missing_dates_visible(self):
        report = self.audit((day("1900-01-05"), day("1899-12-30")), death=False)
        self.assertEqual(report["coverage"]["marriage_lifetime"], {"eligible": 8, "checked": 4})
        skips = [s for s in report["skipped"] if s["check"] == "marriage_lifetime"]
        self.assertEqual([s["because"] for s in skips], [{"death": "no_date"}] * 4)
        self.assertEqual(report["warnings"][0]["calendar"], "assumed_same")

    def test_nested_marriage_even_when_shorter_than_recorded_precision(self):
        outer = (day("1900"), day("1920"))
        for date in ("1910", "1910-07", "1910-07-03"):
            inner = (day(date), day(date))
            for periods in ((outer, inner), (inner, outer)):
                with self.subTest(periods=periods):
                    report = self.audit(*periods)
                    self.assertEqual([w["kind"] for w in report["warnings"]], ["marriage_overlap"])

    def test_succession_at_a_boundary_is_possible(self):
        for date in ("1910", "1910-07", "1910-07-03"):
            report = self.audit((day("1900"), day(date)), (day(date), day(date)))
            self.assertEqual(report["warnings"], [])

    def test_possible_start_cannot_be_later_than_its_own_end(self):
        broad = {"year_min": 1900, "year_max": 1930}
        for inner in ((broad, day("1910")), (day("1910"), broad)):
            report = self.audit((day("1905"), day("1920")), inner)
            self.assertEqual([w["kind"] for w in report["warnings"]], ["marriage_overlap"])

    def test_equal_year_bounds_do_not_make_an_estimate_exact(self):
        start = day("1905-06-15", year_min=1905, year_max=1905)
        end = day("1905-03-01")
        self.assertEqual(self.audit((start, end))["warnings"][0]["kind"], "marriage_order")
        estimated = dict(start, approx=True)
        self.assertEqual(self.audit((estimated, end))["warnings"], [])
        self.assertEqual(tree.days(estimated), tree.days(day("1905")))

    def test_mixed_calendars_could_reverse_an_apparently_clean_order(self):
        report = self.audit((day("1900-01-01"), day("1900-01-04")))
        self.assertFalse(report["warnings"])
        self.assertEqual(report["assumptions"], [dict(check="marriages", kind="marriage_order",
                                                      pair=["a", "b"], calendar="assumed_same")])
        self.assertFalse(self.audit((day("1900"), day("1901"))).get("assumptions"))


class Coverage(unittest.TestCase):
    def test_birth_and_death_are_counted(self):
        data = family({"year": 1890}, {"year": 1961}, None, {"year": 1989})
        self.assertEqual(timeline.audit(data)["coverage"]["birth_death"], {"eligible": 2, "checked": 1})
        self.assertEqual(skipped(data, "birth_death"), [{"birth": "no_date"}])

    def test_reasons(self):
        about = {"year": 1890, "approx": True}
        self.assertEqual(skipped(family(about, {"year": 1961}, {"year": 1916}, {"year": 1989}), "birth_death"), [{"birth": "approximate"}])
        self.assertEqual(skipped(family(day("1890-02-30"), {"year": 1961}, {"year": 1916}, {"year": 1989}), "birth_death"), [{"birth": "check_calendar"}])

    def test_every_gap_is_listed(self):
        for data in (family(), family({"year": 1890}, None, {"year": 1916}), second_mother(family()),
                     family(None, day("1899-12-26", "julian"), day("1900-01-05"))):
            report = timeline.audit(data)
            for check, count in report["coverage"].items():
                self.assertEqual(count["eligible"] - count["checked"], sum(s["check"] == check for s in report["skipped"]), check)

    def test_input_is_not_changed(self):
        data = family(day("5 апреля 1900"), None, day("1916-01-01"))
        before = copy.deepcopy(data)
        timeline.audit(data)
        in_tree(data)
        self.assertEqual(data, before)


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_timeline(self, data, *options):
        path = self.folder / "people.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = timeline.main([str(path), *options])
        return code, json.loads(out.getvalue())

    def test_strict(self):
        bad = family(day("1916-03-01", "julian"), day("1850-03-01", "gregorian"))
        self.assertEqual(self.run_timeline(bad)[0], 0)
        self.assertEqual(self.run_timeline(bad, "--strict")[0], 1)
        code, report = self.run_timeline(family(), "--strict")
        self.assertEqual((code, report["count"]), (0, 0))      # gaps alone do not fail, but they are in the report
        self.assertTrue(report["skipped"])

    def test_check_tree_works_as_one_copied_file(self):
        shutil.copy(ROOT / "tools/check_tree.py", self.folder)
        shutil.copy(ROOT / "example/broken_tree.ged", self.folder)
        done = subprocess.run([sys.executable, "-I", str(self.folder / "check_tree.py"), str(self.folder / "broken_tree.ged")],
                              capture_output=True, text=True, encoding="utf-8", env={"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        self.assertEqual((done.returncode, done.stderr), (1, ""))


class Gedcom(unittest.TestCase):
    def birth(self, text):
        return tree.read_gedcom(f"0 @I1@ INDI\n1 NAME A /B/\n1 BIRT\n2 DATE {text}")["persons"][0]["birth"]

    def test_dates(self):
        for text, want, calendar in (
                ("@#DJULIAN@ 26 DEC 1899", ("1899-12-26", (1899, 1899)), "julian"),
                ("JULIAN 26 DEC 1899", ("1899-12-26", (1899, 1899)), "julian"),
                ("@#DGREGORIAN@ MAR 1900", ("1900-03", (1900, 1900)), "gregorian"),
                ("7 SEP 1916", ("1916-09-07", (1916, 1916)), None),
                ("ABT @#DJULIAN@ 1890", (None, (1885, 1895)), "julian"),
                ("BET @#DJULIAN@ 1890 AND @#DJULIAN@ 1893", (None, (1890, 1893)), "julian"),
                ("BET @#DJULIAN@ 1890 AND @#DGREGORIAN@ 1893", (None, (1890, 1893)), None),
                ("FROM 1890 TO 1893", (None, (1890, 1893)), None),
                ("INT 1890 (says 1888)", (None, (1885, 1895)), None),
                ("11 FEB 1731/32", (None, (1731, 1732)), None),
                ("around 1890", (None, (1885, 1895)), None)):
            event = self.birth(text)
            self.assertEqual((event.get("date"), tree.span(event)), want, text)
            self.assertEqual(event.get("calendar"), calendar, text)

    def test_other_calendars_are_not_years_ad(self):
        for text in ("@#DHEBREW@ 5 TSH 5660", "HEBREW 5 TSH 5660", "5 TSH 5660", "@#DHEBREW@ 5660", "BET @#DHEBREW@ 5650 AND @#DHEBREW@ 5660",
                     "@#DFRENCH R@ 3 VEND 0012", "@#DUNKNOWN@ 1890", "44 B.C.", "1200 BCE"):
            event = self.birth(text)
            self.assertIsNone(tree.span(event), text)
            self.assertTrue(tree.unused(event), text)

    def test_hebrew_mother_is_reported_not_compared(self):
        data = tree.read_gedcom("0 @M@ INDI\n1 NAME M /B/\n1 SEX F\n1 BIRT\n2 DATE @#DHEBREW@ 5 TSH 5660\n1 DEAT Y\n0 @C@ INDI\n1 NAME C /B/\n"
                                "1 BIRT\n2 DATE 1920\n1 DEAT Y\n0 @F@ FAM\n1 WIFE @M@\n1 CHIL @C@")
        self.assertEqual(errors(data), [])
        self.assertTrue(any("was not used" in c for c in checks(data)))

    def test_julian_death_and_gregorian_birth(self):
        ged = ("0 @M@ INDI\n1 NAME M /B/\n1 SEX F\n1 DEAT\n2 DATE @#DJULIAN@ 26 DEC 1899\n0 @C@ INDI\n1 NAME C /B/\n"
               "1 BIRT\n2 DATE @#DGREGORIAN@ {} JAN 1900\n1 DEAT Y\n0 @F@ FAM\n1 WIFE @M@\n1 CHIL @C@")
        self.assertEqual(errors(tree.read_gedcom(ged.format(5))), [])
        self.assertEqual(len(errors(tree.read_gedcom(ged.format(8)))), 1)

    def test_kinds_of_parents(self):
        head = "".join(f"0 @{i}@ INDI\n1 NAME {i} /B/\n1 SEX {s}\n1 DEAT Y\n" for i, s in (("H", "M"), ("W", "F"), ("W2", "F")))
        child = "0 @C@ INDI\n1 NAME C /B/\n1 DEAT Y\n1 FAMC @F1@\n1 FAMC @F2@\n"
        families = "0 @F1@ FAM\n1 WIFE @W@\n1 CHIL @C@\n0 @F2@ FAM\n1 HUSB @H@\n1 WIFE @W2@\n1 CHIL @C@\n"

        def got(text):
            data = tree.read_gedcom(text)
            return {r["parent"]: r.get("parent_kind") for r in data["relations"] if r["type"] == "parent"}, errors(data)
        named, found = got(head + child + families)
        self.assertEqual(named, {"W": None, "H": None, "W2": None})
        self.assertEqual(len(found), 1)      # two mothers, nobody says why
        for text, want in (
                (child + "2 PEDI adopted\n" + families, {"W": None, "H": "adoptive", "W2": "adoptive"}),
                (child + "2 PEDI FOSTER\n" + families, {"W": None, "H": "foster", "W2": "foster"}),
                (child + "1 ADOP\n2 FAMC @F2@\n3 ADOP WIFE\n" + families, {"W": None, "H": None, "W2": "adoptive"}),
                (child + families + "2 _FREL Natural\n2 _MREL Step\n", {"W": None, "H": "birth", "W2": "step"})):
            self.assertEqual(got(head + text), (want, []), text)


class Privacy(unittest.TestCase):
    def test_the_day_of_a_living_person_is_not_printed(self):
        data = family(None, day("1999-01-01", "gregorian"), day("2001-02-03", "gregorian"))
        next(p for p in data["persons"] if p["id"] == CHILD)["living"] = True
        self.assertEqual(len(errors(data)), 1)
        self.assertNotIn("2001-02-03", errors(data)[0])


if __name__ == "__main__":
    unittest.main()
