import contextlib
import io
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_tree import T, Tree, main, page, read_gedcom, span, stem


def person(pid, born=None, died=None, sex="M", **k):
    return {"id": pid, "display": pid, "sex": sex, "birth": {"year": born}, "death": {"year": died}, **k}


def link(parent, child, **k):
    return {"type": "parent", "parent": parent, "child": child, "source": "register, page 41", "evidence": "document", **k}


def found(persons, *relations):
    """The keys of what the code says, found by the fixed part of each message."""
    t = Tree({"persons": persons, "relations": list(relations)})
    out = set()
    for level, text, _ in t.check():
        key = next(k for k, v in T["en"].items() if "{" in v and all(part in text for part in re.split(r"\{\w+\}", v) if part))
        out.add((level, key))
    return out


class Arithmetic(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(found([person("a", 1880, 1950), person("b", 1905)], link("a", "b")), set())

    def test_age_of_a_parent(self):
        self.assertEqual(found([person("a", 1900), person("b", 1908)], link("a", "b")), {("error", "too_young")})
        self.assertEqual(found([person("a", 1840, sex="F"), person("b", 1908)], link("a", "b")), {("error", "too_old")})
        self.assertEqual(found([person("a", 1838), person("b", 1908)], link("a", "b")), {("warning", "old")})

    def test_about_gives_the_benefit_of_the_doubt(self):
        a = person("a", 1900)
        a["birth"]["approx"] = True
        self.assertEqual(found([a, person("b", 1908)], link("a", "b")), set())
        self.assertEqual(found([person("a"), person("b", 1908)], link("a", "b")), set())

    def test_death(self):
        self.assertEqual(found([person("a", 1880, 1912), person("b", 1913)], link("a", "b")), set())      # a father may die before the birth
        self.assertEqual(found([person("a", 1880, 1912), person("b", 1914)], link("a", "b")), {("error", "after_death")})
        self.assertEqual(found([person("a", 1880, 1912, "F"), person("b", 1913)], link("a", "b")), {("error", "after_death")})
        self.assertEqual(found([person("a", 1880, 1870)]), {("error", "died_before")})
        self.assertEqual(found([person("a", 1700, 1890)]), {("error", "long")})
        self.assertEqual(found([person("a", 1700, 1750), person("b", 1800)], {"type": "couple", "a": "a", "b": "b"}), {("error", "never_met")})

    def test_shape(self):
        self.assertIn(("error", "cycle"), found([person("a"), person("b")], link("a", "b"), link("b", "a")))
        self.assertIn(("error", "two"), found([person("a"), person("b"), person("c")], link("a", "c"), link("b", "c")))
        self.assertEqual(found([person("a")], link("nobody", "a")), {("error", "missing")})

    def test_sources(self):
        ab = [person("a"), person("b")]
        self.assertEqual(found(ab, link("a", "b", source="")), {("warning", "no_source")})
        self.assertEqual(found(ab, link("a", "b", source="", evidence="family")), set())
        self.assertEqual(found(ab, link("a", "b", source="some old book")), {("warning", "no_address")})
        self.assertEqual(found(ab, link("a", "b", source="some old book", locator="fund 173, file 1005, page 41", quote="son of A")), set())
        self.assertEqual(found(ab, link("a", "b", source="nowhere.json#a")), {("error", "lost")})

    def test_patronymic(self):
        for father, child in (("Пётр", "Петровна"), ("Лев", "Львович"), ("Павел", "Павловна"), ("Семён", "Семенович"), ("Егор", "Георгиевич"), ("Pyotr", "Petrovna"), ("Lev", "Lvovich")):
            self.assertEqual(stem(father), stem(child), father)
        self.assertNotEqual(stem("Степан"), stem("Ильич"))


class Files(unittest.TestCase):
    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            return main([str(a) for a in args]), out.getvalue()

    def test_example_is_clean(self):
        self.assertEqual(self.run_main(ROOT / "example/people.json")[0], 0)

    def test_broken_example(self):
        code, out = self.run_main(ROOT / "example/broken_tree.ged", "--root", "I1")
        self.assertEqual(code, 1)
        for words in ("died by 1912", "does not come from the father", "too young", "one person twice", "no source for"):
            self.assertIn(words, out)

    def test_unreadable(self):
        self.assertEqual(self.run_main(ROOT / "README.md")[0], 2)
        self.assertEqual(self.run_main(ROOT / "nothing.ged")[0], 2)

    def test_gedcom_dates(self):
        ged = "0 @I1@ INDI\n1 NAME A /B/\n1 BIRT\n2 DATE %s"
        for text, want in (("12 MAR 1890", (1890, 1890)), ("ABT 1890", (1885, 1895)), ("BET 1890 AND 1893", (1890, 1893)), ("BEF 1890", (-9999, 1890)), ("AFT 1890", (1890, 9999)), ("", None)):
            self.assertEqual(span(read_gedcom(ged % text)["persons"][0]["birth"]), want, text)

    def test_page(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "p.html"
            self.run_main(ROOT / "example/people.json", "--html", f)
            text = f.read_text(encoding="utf-8")
        self.assertIn("https://example-archive.org/case/abc/frame/41", text)
        self.assertNotIn("Demo Sokolov", text)      # living people are hidden

    def test_page_escapes_what_it_reads(self):
        t = Tree({"persons": [person("a"), person("b")], "relations": [link("a", "b", sources=[{"ref": "1", "url": "javascript:alert(1)"}])]})
        t.persons["a"]["display"] = "<script>x</script>"
        t.check()
        text = page(t, "en")
        self.assertNotIn("<script>x", text)
        self.assertNotIn("href='javascript", text)


if __name__ == "__main__":
    unittest.main()
