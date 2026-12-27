#!/usr/bin/env python3
"""Check a family tree with arithmetic instead of trust, and build a page where a person reads every link.

    python3 tools/check_tree.py people.json                      this repository's format
    python3 tools/check_tree.py tree.ged --root I1 --lang ru     a GEDCOM export from MyHeritage, Ancestry, Geni, Gramps...
    ... --html review.html                                       also write the review page (one file, works offline)

Exit code: 0 no contradictions, 1 contradictions found, 2 the file cannot be read.
The code finds what is IMPOSSIBLE. It cannot prove kinship: a namesake of the right age passes. That is what the page is for.
Only the standard library, no network. Living people are hidden unless you pass --show-living.
"""
import argparse
import datetime
import html
import json
import pathlib
import re
import sys

T = {
    "en": dict(living="living person", unknown="no name", too_young="{c} was born when {p} was at most {n}: too young to be a parent",
               too_old="{c} was born when the mother, {p}, was at least {n}", old="{c} was born when {p} was at least {n}: possible, but check for a namesake",
               after_death="{c} was born in {y} or later, but {p} died by {d}", died_before="{p}: death ({d}) before birth ({b})",
               long="{p}: lived at least {n} years", never_met="{a} and {b} are a couple, but were never alive at the same time",
               cycle="{p} is their own ancestor", two="{p} has {n} {who}", mothers="mothers", fathers="fathers", missing="a link points to a person who is not in the file: {p}",
               patronymic="{c}: the patronymic does not come from the father's name, {p}", twin="same name and birth year, maybe one person twice: {p}",
               no_source="no source for: {c} - {p}", no_address="called a document, but there is no address to open: {c} - {p}", lost="the source is not in the findings file: {s}",
               error="Impossible", warning="Check", ok="No contradictions found", title="Family tree review", age="{p} was {n} when {c} was born",
               age_unknown="The age cannot be checked: a birth year is missing", links="links", mother="mother", father="father", parent="parent",
               document="document", family="family story", hypothesis="hypothesis", none="no status", path="The whole chain to here", weakest="weakest link", sources="Sources",
               no="none", opened="I opened the source and it says this", done="checked by eye", gen="Generation", people="people", problems="What the code found",
               limit="The code finds the impossible. It does not prove kinship: a namesake of the right age passes. So open each source and compare.",
               private="This page is about your family. It stays on your computer: think before you send it.", not_connected="Not connected to the root person"),
    "ru": dict(living="ныне живущий", unknown="без имени", too_young="{c}: на момент рождения родителю ({p}) было не больше {n}. Так не бывает",
               too_old="{c}: на момент рождения матери ({p}) было не меньше {n}", old="{c}: на момент рождения родителю ({p}) было не меньше {n}. Бывает, но проверьте тёзку",
               after_death="{c}: год рождения {y} или позже, а смерть родителя ({p}) - не позже {d}", died_before="{p}: смерть ({d}) раньше рождения ({b})",
               long="{p}: прожито не меньше {n} лет", never_met="{a} и {b} записаны парой, но не жили в одно время",
               cycle="{p}: оказывается собственным предком", two="{p}: {who} - {n}", mothers="матерей", fathers="отцов", missing="связь ведёт к человеку, которого нет в файле: {p}",
               patronymic="{c}: отчество не от имени отца ({p})", twin="одно имя и один год рождения, возможно, это один человек дважды: {p}",
               no_source="нет источника: {c} - {p}", no_address="назван документ, но нет адреса, который можно открыть: {c} - {p}", lost="источника нет в файле находок: {s}",
               error="Невозможно", warning="Проверить", ok="Противоречий не найдено", title="Проверка дерева", age="{p}: возраст при рождении ребёнка ({c}) - {n}",
               age_unknown="Возраст не проверить: нет года рождения", links="связей", mother="мать", father="отец", parent="родитель",
               document="документ", family="рассказ семьи", hypothesis="гипотеза", none="без пометки", path="Вся цепочка досюда", weakest="самое слабое звено", sources="Источники",
               no="нет", opened="Я открыл источник, там так и написано", done="проверено глазами", gen="Поколение", people="чел.", problems="Что нашёл код",
               limit="Код ловит невозможное. Родства он не доказывает: тёзка подходящего возраста пройдёт. Поэтому откройте каждый источник и сравните.",
               private="Эта страница о вашей семье. Она лежит только у вас: подумайте, прежде чем пересылать.", not_connected="Не связаны с вами"),
}
WEAK = ["none", "hypothesis", "family", "document"]      # from the weakest


def span(event):
    """(earliest, latest) possible year of an event, or None. "About 1905" means five years either way."""
    e = event or {}
    if e.get("year"):
        pad = 5 if e.get("approx") else 0
        return e["year"] - pad, e["year"] + pad
    lo, hi = e.get("year_min"), e.get("year_max")
    return (lo or -9999, hi or 9999) if lo or hi else None


def show(s):
    lo, hi = s
    return str(lo) if lo == hi else f"{lo}-{hi}" if lo > -9999 and hi < 9999 else f"<{hi}" if hi < 9999 else f">{lo}"


# ---------------------------------------------------------------- GEDCOM
def ged_date(text):
    years = [int(y) for y in re.findall(r"\b(\d{4})\b", text)]
    if not years:
        return {}
    if re.match(r"(BEF|TO)\b", text):
        return {"year_max": years[0]}
    if re.match(r"(AFT|FROM)\b", text) and len(years) == 1:
        return {"year_min": years[0]}
    if len(years) > 1:
        return {"year_min": min(years), "year_max": max(years)}
    return {"year": years[0], "approx": bool(re.match(r"(ABT|EST|CAL|INT)\b", text))}


def read_gedcom(raw):
    records, stack = [], []
    for line in raw.splitlines():
        m = re.match(r"\s*(\d+)\s+(?:@([^@]+)@\s+)?(\w+)(?:\s(.*))?$", line)
        if not m:
            continue
        node = dict(id=m[2], tag=m[3], value=(m[4] or "").strip(), kids=[])
        level = int(m[1])
        (stack[level - 1]["kids"] if 0 < level <= len(stack) else records).append(node)
        stack[level:] = [node]

    def get(node, *tags):
        return [k for k in node["kids"] if k["tag"] in tags]
    titles = {r["id"]: " ".join(k["value"] for k in get(r, "TITL")) for r in records if r["tag"] == "SOUR"}

    def sources(node):
        out = []
        for s in get(node, "SOUR") + [s for e in get(node, "BIRT", "BAPM", "CHR", "DEAT", "MARR") for s in get(e, "SOUR")]:
            ref = s["value"].strip("@")
            page = " ".join(k["value"] for k in get(s, "PAGE"))
            url = (re.findall(r"https?://\S+", page) or [""])[0]
            out.append({"ref": ", ".join(x for x in (titles.get(ref, ref), page.replace(url, "").strip(" ,;")) if x), "url": url})
        return out

    def date(node, tag):
        return ged_date(" ".join(d["value"] for e in get(node, tag)[:1] for d in get(e, "DATE")[:1]))
    this_year, persons, relations = datetime.date.today().year, [], []
    for r in records:
        if r["tag"] != "INDI":
            continue
        name = " ".join((get(r, "NAME") or [{"value": ""}])[0]["value"].split())
        given, _, rest = name.partition("/")
        words, birth = given.split(), date(r, "BIRT")
        born = span(birth)
        persons.append(dict(id=r["id"], display=" ".join(name.replace("/", " ").split()), sex=(get(r, "SEX") or [{"value": "U"}])[0]["value"] or "U",
                            name=dict(given=words[0] if words else "", patronymic=next((x for x in words[1:] if re.search(r"(ич|вна|чна|ich|vna|chna)$", x)), ""), surname=rest.strip("/ ")),
                            birth=birth, death=date(r, "DEAT"), sources=sources(r),
                            living=not get(r, "DEAT") and (not born or born[1] > this_year - 100)))      # no dates at all: treat as living, hide
    known = {p["id"]: p for p in persons}
    for r in records:
        if r["tag"] != "FAM":
            continue
        parents, own = [k["value"].strip("@") for k in get(r, "HUSB", "WIFE")], sources(r)
        if len(parents) == 2:
            relations.append(dict(type="couple", a=parents[0], b=parents[1], sources=own))
        for child in (k["value"].strip("@") for k in get(r, "CHIL")):
            for parent in parents:
                relations.append(dict(type="parent", parent=parent, child=child, sources=own + known.get(child, {}).get("sources", [])))
    return dict(meta=dict(root=persons[0]["id"] if persons else None), persons=persons, relations=relations)      # the first person is usually the owner


# ---------------------------------------------------------------- the checks
class Tree:
    def __init__(self, data, folder=pathlib.Path("."), words=T["en"], show_living=False, root=None):
        self.w, self.folder, self.show_living, self.files = words, folder, show_living, {}
        self.persons = {p["id"]: p for p in data["persons"]}
        self.parents = [r for r in data["relations"] if r["type"] == "parent"]
        self.couples = [r for r in data["relations"] if r["type"] == "couple"]
        self.root = root or data.get("meta", {}).get("root")
        self.found = []      # (level, text, ids of the people it is about)

    def name(self, pid):
        p = self.persons.get(pid)
        if not p:
            return str(pid)
        if p.get("living") and not self.show_living:
            return self.w["living"]
        return p.get("display") or self.w["unknown"]

    def add(self, level, key, ids, **k):
        self.found.append((level, self.w[key].format(**k), frozenset(ids)))

    def sources(self, item):
        """Every source as {text, ref, url, status}. A string like "findings.json#anna" is looked up in that file."""
        out, place = [], item.get("locator") or ""
        if item.get("quote") or place:
            out.append(dict(text=item.get("quote") or "", ref=place, url=place if place.startswith("http") else "", status=""))
        for s in ([item["source"]] if item.get("source") else []) + list(item.get("sources") or []):
            if isinstance(s, dict):
                out.append(dict(text=s.get("quote") or "", ref=s.get("ref") or s.get("url") or "", url=s.get("url") or "", status=s.get("kind") or ""))
                continue
            file, _, key = s.partition("#")
            if not key or not file.endswith(".json"):
                out.append(dict(text="", ref=s, url=s if s.startswith("http") else "", status=""))
                continue
            if file not in self.files:
                path = self.folder / file
                self.files[file] = json.loads(path.read_text(encoding="utf-8")).get("people", {}) if path.is_file() else {}
            facts = self.files[file].get(key, {}).get("facts", [])
            if not facts:
                out.append(dict(text="", ref=s, url="", status="lost"))
            out += [dict(text=f.get("quote") or f["text"], ref=f.get("source") or "", url=f.get("url") or "", status=f.get("certainty") or "") for f in facts]
        return out

    def check(self):
        for p in self.persons.values():
            b, d, n = span(p.get("birth")), span(p.get("death")), self.name(p["id"])
            if b and d and d[1] < b[0]:
                self.add("error", "died_before", [p["id"]], p=n, d=show(d), b=show(b))
            elif b and d and d[0] > -9999 and b[1] < 9999 and d[0] - b[1] > 105:
                self.add("error" if d[0] - b[1] > 122 else "warning", "long", [p["id"]], p=n, n=d[0] - b[1])
        for r in self.parents + self.couples:
            for pid in (r.get("parent"), r.get("child"), r.get("a"), r.get("b")):
                if pid and pid not in self.persons:
                    self.add("error", "missing", [pid], p=pid)
        for r in self.parents:
            if r["parent"] in self.persons and r["child"] in self.persons:
                self.check_parent(r)
        for r in self.couples:
            a, b = self.persons.get(r["a"]), self.persons.get(r["b"])
            if a and b and any(born and died and born[0] > died[1] for born, died in ((span(a.get("birth")), span(b.get("death"))), (span(b.get("birth")), span(a.get("death"))))):
                self.add("error", "never_met", [a["id"], b["id"]], a=self.name(a["id"]), b=self.name(b["id"]))
        self.check_shape()
        self.found = sorted(dict.fromkeys(self.found), key=lambda f: f[0] != "error")
        return self.found

    def check_parent(self, r):
        p, c, ids = self.persons[r["parent"]], self.persons[r["child"]], [r["parent"], r["child"]]
        k = dict(p=self.name(p["id"]), c=self.name(c["id"]))
        born, child, died = span(p.get("birth")), span(c.get("birth")), span(p.get("death"))
        if born and child:
            if child[1] - born[0] < 13:
                self.add("error", "too_young", ids, n=child[1] - born[0], **k)
            elif p.get("sex") == "F" and child[0] - born[1] > 55:
                self.add("error", "too_old", ids, n=child[0] - born[1], **k)
            elif child[0] - born[1] > (48 if p.get("sex") == "F" else 65):
                self.add("warning", "old", ids, n=child[0] - born[1], **k)
        if child and died and child[0] > died[1] + (p.get("sex") != "F"):      # a father may die before the birth
            self.add("error", "after_death", ids, y=child[0], d=died[1], **k)
        own, father = (c.get("name") or {}).get("patronymic"), (p.get("name") or {}).get("given")
        if p.get("sex") == "M" and own and father and stem(own) != stem(father):
            self.add("warning", "patronymic", ids, **k)
        src = self.sources(r)
        if not src and r.get("evidence") not in ("family", "hypothesis"):      # those two already say "not proven"
            self.add("warning", "no_source", ids, **k)
        there = [s for s in src if s["status"] != "lost"]
        if there and r.get("evidence") == "document" and not any(s["url"] or re.search(r"\d", s["ref"]) for s in there):
            self.add("warning", "no_address", ids, **k)
        for s in src:
            if s["status"] == "lost":
                self.add("error", "lost", ids, s=s["ref"])

    def up(self):
        """child -> {parent: relation}"""
        out = {}
        for r in self.parents:
            out.setdefault(r["child"], {})[r["parent"]] = r
        return out

    def check_shape(self):
        up = self.up()
        for child, ps in up.items():
            for sex, who in (("F", "mothers"), ("M", "fathers")):
                n = sum(self.persons.get(p, {}).get("sex") == sex for p in ps)
                if n > 1:
                    self.add("error", "two", [child, *ps], p=self.name(child), n=n, who=self.w[who])
            seen, todo = set(), list(ps)
            while todo:
                x = todo.pop()
                if x not in seen:
                    seen.add(x)
                    todo += up.get(x, {})
            if child in seen:
                self.add("error", "cycle", [child], p=self.name(child))
        same = {}
        for p in self.persons.values():
            if (p.get("birth") or {}).get("year") and p.get("display") and not p.get("living"):
                same.setdefault((p["display"].lower(), p["birth"]["year"]), []).append(p["id"])
        for ids in same.values():
            if len(ids) > 1:
                self.add("warning", "twin", ids, p=self.name(ids[0]))

    def links(self):
        """Every parent link from the root upwards: (generation, path of ids, relation). Unconnected links come last, generation 0."""
        up, out, seen, gen = self.up(), [], set(), 0
        level = [[self.root]] if self.root in self.persons else []
        while level:
            gen, above = gen + 1, []
            for path in level:
                for parent, r in up.get(path[-1], {}).items():
                    if id(r) not in seen and parent not in path:
                        seen.add(id(r))
                        out.append((gen, path + [parent], r))
                        above.append(path + [parent])
            level = above
        return out + [(0, [r["child"], r["parent"]], r) for r in self.parents if id(r) not in seen]


def stem(name):
    """Pyotr and Petrovna, Lev and Lvovich, Pavel and Pavlovna: the first three letters decide, with the odd cases spelled out."""
    s = name.lower().replace("ё", "е").replace("pyotr", "petr").replace("peter", "petr")
    s = re.sub(r"^льв", "лев", re.sub(r"^lv", "lev", s))
    return re.sub(r"^(егор|георг|юрий|юрьев).*", "георг", s)[:3]      # Yegor, Georgy and Yury are one name in old records


# ---------------------------------------------------------------- the page
CSS = """:root{--bg:#fff;--fg:#1c1c1e;--dim:#66666b;--line:#e2e2e6;--card:#f7f7f9;--bad:#b3261e;--mid:#8a5a00;--good:#1b7a3d}
@media(prefers-color-scheme:dark){:root{--bg:#17171a;--fg:#ececf0;--dim:#a0a0a8;--line:#33333a;--card:#202024;--bad:#ff8a80;--mid:#f0b95a;--good:#6fd08c}}
*{box-sizing:border-box}body{margin:0;padding:20px 24px;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif}h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:20px 0 8px}
p{margin:4px 0;max-width:110ch}.dim{color:var(--dim)}.big{font-size:19px;font-weight:600}a{color:inherit}ul{margin:6px 0;padding-left:20px}
details{border:1px solid var(--line);border-radius:8px;margin:6px 0;background:var(--card)}summary{padding:8px 12px;cursor:pointer;display:flex;gap:10px;flex-wrap:wrap;align-items:baseline}details>div{padding:2px 14px 12px}
.t{font-size:12px;border:1px solid;border-radius:5px;padding:0 6px;white-space:nowrap}.error,.none{color:var(--bad)}.warning,.hypothesis,.family{color:var(--mid)}.document,.good{color:var(--good)}
.src{border-left:3px solid var(--line);padding:2px 10px;margin:6px 0}label{display:inline-block;margin-top:8px;cursor:pointer}summary .seen{display:none}.ok summary .seen{display:inline}"""
JS = """(()=>{const n=document.getElementById('n'),b=[...document.querySelectorAll('input')];const show=()=>{n.textContent=b.filter(x=>x.checked).length;b.forEach(x=>x.closest('details').classList.toggle('ok',x.checked))};
b.forEach(x=>{const k='tree-review:'+location.pathname+x.id;try{x.checked=localStorage.getItem(k)=='1'}catch(e){}x.onchange=()=>{try{localStorage.setItem(k,x.checked?'1':'')}catch(e){}show()}});show()})()"""


def source_html(s):
    e = html.escape
    quote = f"«{e(s['text'])}»<br>" if s["text"] else ""
    link = f" <a href='{e(s['url'])}' target='_blank' rel='noopener noreferrer'>{e(s['url'][:70])}</a>" if re.match(r"https?://", s["url"]) else ""
    return f"<div class='src'>{quote}<span class='dim'>{e(s['ref'])}</span>{link}</div>"


def link_html(tree, path, r, weakest):
    w, e = tree.w, html.escape
    own = r.get("evidence") if r.get("evidence") in WEAK else "none"
    p, c = tree.persons.get(path[-1], {}), tree.persons.get(path[-2], {})
    born, child, age = span(p.get("birth")), span(c.get("birth")), w["age_unknown"]
    if born and child and min(born[0], child[0]) > -9999 and max(born[1], child[1]) < 9999:
        age = w["age"].format(p=tree.name(path[-1]), c=tree.name(path[-2]), n=show((child[0] - born[1], child[1] - born[0])))
    about = [f for f in tree.found if {path[-1], path[-2]} <= f[2] or f[2] == {path[-1]}]
    hidden = not tree.show_living and (p.get("living") or c.get("living"))      # a note or a quote may name a living person
    src = tree.sources(r)
    inside = "".join(f"<p class='{f[0]}'>{e(f[1])}</p>" for f in about)
    if r.get("note") and not hidden:
        inside += f"<p>{e(r['note'])}</p>"
    inside += f"<p class='dim'>{e(w['sources'])}: {'' if src else e(w['no'])}</p>" + ("" if hidden else "".join(map(source_html, src)))
    flag = f"<span class='t {about[0][0]}'>{e(w[about[0][0]])}</span>" if about else ""
    role = {"F": w["mother"], "M": w["father"]}.get(p.get("sex"), w["parent"])
    return f"""<details><summary><span class='t {own}'>{e(w[own])}</span><span>{e(tree.name(path[-2]))} - {e(role)}: <b>{e(tree.name(path[-1]))}</b></span>{flag}<span class='seen t good'>{e(w['done'])}</span></summary>
<div><p class='dim'>{e(w['path'])}: {e(' → '.join(map(tree.name, path)))}. {e(w['weakest'].capitalize())}: <span class='{weakest}'>{e(w[weakest])}</span></p><p>{e(age)}</p>{inside}
<label><input type='checkbox' id='{e(re.sub(chr(92) + 'W', '-', path[-2] + '-' + path[-1]))}'> {e(w['opened'])}</label></div></details>"""


def page(tree, lang):
    w, e, links = tree.w, html.escape, tree.links()
    errors = sum(f[0] == "error" for f in tree.found)
    body, last, chain = [], None, {}
    for gen, path, r in links:
        own = r.get("evidence") if r.get("evidence") in WEAK else "none"
        chain[path[-1]] = min(own, chain.get(path[-2], "document"), key=WEAK.index) if gen else own
        if gen != last:
            body.append(f"<h2>{e(w['gen'] + ' ' + str(gen) if gen else w['not_connected'])}</h2>")
            last = gen
        body.append(link_html(tree, path, r, chain[path[-1]]))
    rows = "".join(f"<li><span class='t {f[0]}'>{e(w[f[0]])}</span> {e(f[1])}</li>" for f in tree.found)
    top = f"{w['error']}: {errors}" if errors else w["ok"]
    return f"""<!doctype html><html lang='{lang}'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><meta name='color-scheme' content='light dark'>
<title>{e(w['title'])}</title><style>{CSS}</style><h1>{e(w['title'])}</h1>
<p class='big'><span class='{'error' if errors else 'good'}'>{e(top)}</span> · {e(w['warning'])}: {len(tree.found) - errors} · {e(w['done'])}: <span id='n'>0</span> / {len(links)}</p>
<p class='dim'>{e(w['limit'])}</p><p class='dim'>{e(w['private'])}</p>{f"<h2>{e(w['problems'])}</h2><ul>{rows}</ul>" if rows else ''}{''.join(body)}<script>{JS}</script></html>"""


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("file", type=pathlib.Path)
    a.add_argument("--root", help="id of the person the tree starts from")
    a.add_argument("--html", type=pathlib.Path, help="write the review page here")
    a.add_argument("--lang", choices=T, default="en")
    a.add_argument("--show-living", action="store_true")
    a = a.parse_args(argv)
    try:
        raw = a.file.read_bytes()
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        data = json.loads(text) if text.lstrip().startswith("{") else read_gedcom(text)
        tree = Tree(data, a.file.resolve().parent, T[a.lang], a.show_living, a.root)
        if not tree.persons:
            raise ValueError("no people in the file")
        found = tree.check()
    except (OSError, ValueError, KeyError) as e:
        print(f"cannot read {a.file}: {type(e).__name__} {e}", file=sys.stderr)
        return 2
    for level, line, _ in found:
        print(f"{tree.w[level]}: {line}")
    errors = sum(f[0] == "error" for f in found)
    print(f"\n{len(tree.persons)} {tree.w['people']} · {len(tree.parents)} {tree.w['links']} · {tree.w['error']}: {errors} · {tree.w['warning']}: {len(found) - errors}")
    if a.html:
        a.html.write_text(page(tree, a.lang), encoding="utf-8")
        print(a.html)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
