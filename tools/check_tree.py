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
from calendar import monthrange
import datetime
import hashlib
import html
from itertools import product
import json
import pathlib
import re
import sys

T = {
    "en": dict(living="living person", unknown="no name", too_young="{c} was born when {p} was at most {n}: too young to be a parent",
               too_old="{c} was born when the mother, {p}, was at least {n}", old="{c} was born when {p} was at least {n}: possible, but check for a namesake",
               after_death="{c}: birth {y} or later, but {p} died by {d}", died_before="{p}: death ({d}) before birth ({b})",
               long="{p}: lived at least {n} years", never_met="{a} and {b} are a couple, but were never alive at the same time",
               cycle="{p} is their own ancestor", two="{p} has {n} {who}", mothers="mothers", fathers="fathers", missing="a link points to a person who is not in the file: {p}",
               patronymic="{c}: the patronymic does not come from the father's name, {p}", twin="same name and birth year, maybe one person twice: {p}",
               bad_date="{p}: a birth or death date was not used, check how it is written and its calendar",
               calendar="a calendar is not stated, and the answer depends on it: {what}",
               kind="unknown kind of parent link, so age and death were not checked: {c} - {p}", adoptive="adoptive", step="step", foster="foster", guardian="guardian",
               no_source="no source for: {c} - {p}", no_address="called a document, but there is no address to open: {c} - {p}", lost="the source is not in the findings file: {s}",
               error="Review first", warning="Check", ok="No contradictions found", title="Family tree review", age="{p} was {n} when {c} was born",
               age_unknown="The age cannot be checked: a birth year is missing", links="links", mother="mother", father="father", parent="parent",
               document="document", family="family story", hypothesis="hypothesis", none="no status", path="The whole chain to here", weakest="weakest link", sources="Sources",
               no="none", opened="I opened the source and it says this", done="checked by eye", gen="Generation", people="people", problems="What the code found",
               limit="The code finds the impossible. It does not prove kinship: a namesake of the right age passes. So open each source and compare. "
                     "This page skips the research log and earlier versions of the tree. "
                     "Run validate_method.py with --log to check corrections, and with --before to compare with an earlier version.",
               private="This page is about your family. It stays on your computer: think before you send it.", not_connected="Not connected to the root person",
               parents="birth parents", conflict="disputed", claimed="called a document, not confirmed", record="record", lead="lead", context="context", lost_tag="not found", indirect="indirect", unread="not read",
               disputed="something in the file speaks against this link: {c} - {p} ({why})", unconfirmed="called a document, but the file itself is not sure yet: {c} - {p} ({why})",
               r_marked="the file marks the link as disputed", r_source="a source or a finding disagrees", r_rival="a finding names another parent in the same role: {n}", r_hypothesis="it is part of an open hypothesis",
               r_overlap="the file gives these two people different roles, compare the records by hand: {what}", couple="couple", kin="relative of unknown degree",
               r_passage="verify both people, their roles and the exact passage in this record",
               r_identity="it is not settled that this is the same person", r_review="the reading is indirect or not done", r_no_record="no source here is a record that says it directly",
               disproven="the file calls this link disproven, so it was left out: {c} - {p}", one_sided="only one side of the file names this link, the person or the family: {c} - {p}",
               no_family="{c}: names a family that is not in the file", dates="{p}: several dates for one birth or death. Where they disagree, the widest limits were used: {what}",
               bad_sex="{p}: the sex is written in an unknown way, so mother and father cannot be told apart", two_kinds="one person is both a birth parent and another kind of parent: {c} - {p}",
               same_id="two people have one id, so only the last of them was checked: {p}", bad_root="the root person is not in the file, so no link is connected to them",
               absent="not in the file", absent_at="id hidden, parent or couple link no. {n}", hidden="hidden, a living person", age_hidden="The age is hidden: a living person",
               no_tick="Nothing to tick: a source is missing, hidden, disputed or only context, or the link is in doubt", and_more="and other ways", disputed_n="Disputed links", not_tickable="cannot be ticked",
               birth="birth", odd="unknown kind", not_blood="not a blood line", blood_open="blood line not established", role_open="role in doubt", doubt_n="Links in doubt",
               roles="one parent has different roles in the file: {c} - {p} ({what})", r_status="one passage has different statuses in the findings: {n}",
               adoption="{c}: an adoption is written, but no family in the file can be matched to it, so it was not used"),
    "ru": dict(living="ныне живущий", unknown="без имени", too_young="{c}: на момент рождения родителю ({p}) было не больше {n}. Так не бывает",
               too_old="{c}: на момент рождения матери ({p}) было не меньше {n}", old="{c}: на момент рождения родителю ({p}) было не меньше {n}. Бывает, но проверьте тёзку",
               after_death="{c}: рождение - {y} или позже, а смерть родителя ({p}) - не позже {d}", died_before="{p}: смерть ({d}) раньше рождения ({b})",
               long="{p}: прожито не меньше {n} лет", never_met="{a} и {b} записаны парой, но не жили в одно время",
               cycle="{p}: оказывается собственным предком", two="{p}: {who} - {n}", mothers="матерей", fathers="отцов", missing="связь ведёт к человеку, которого нет в файле: {p}",
               patronymic="{c}: отчество не от имени отца ({p})", twin="одно имя и один год рождения, возможно, это один человек дважды: {p}",
               bad_date="{p}: дата рождения или смерти не использована, проверьте её запись и календарь",
               calendar="календарь не указан, а вывод зависит от него: {what}",
               kind="неизвестный вид связи с родителем, возраст и смерть не проверены: {c} - {p}", adoptive="усыновление", step="отчим или мачеха", foster="приёмная семья", guardian="опека",
               no_source="нет источника: {c} - {p}", no_address="назван документ, но нет адреса, который можно открыть: {c} - {p}", lost="источника нет в файле находок: {s}",
               error="В первую очередь", warning="Проверить", ok="Противоречий не найдено", title="Проверка дерева", age="{p}: возраст при рождении ребёнка ({c}) - {n}",
               age_unknown="Возраст не проверить: нет года рождения", links="связей", mother="мать", father="отец", parent="родитель",
               document="документ", family="рассказ семьи", hypothesis="гипотеза", none="без пометки", path="Вся цепочка досюда", weakest="самое слабое звено", sources="Источники",
               no="нет", opened="Я открыл источник, там так и написано", done="проверено глазами", gen="Поколение", people="чел.", problems="Что нашёл код",
               limit="Код ловит невозможное. Родства он не доказывает: тёзка подходящего возраста пройдёт. Поэтому откройте каждый источник и сравните. "
                     "Страница не читает журнал поиска и не сравнивает дерево с прошлыми версиями. "
                     "Для проверки исправлений запустите validate_method.py с --log, для сравнения с прошлой версией добавьте --before.",
               private="Эта страница о вашей семье. Она лежит только у вас: подумайте, прежде чем пересылать.", not_connected="Не связаны с вами",
               parents="кровных родителей", conflict="спорно", claimed="назван документом, не подтверждено", record="запись", lead="зацепка", context="контекст", lost_tag="не найдено", indirect="косвенно", unread="не прочитано",
               disputed="в файле есть довод против этой связи: {c} - {p} ({why})", unconfirmed="связь названа документом, но сам файл в ней пока не уверен: {c} - {p} ({why})",
               r_marked="файл помечает связь как спорную", r_source="источник или находка говорит другое", r_rival="находка называет другого родителя в той же роли: {n}", r_hypothesis="связь входит в открытую гипотезу",
               r_overlap="у этих двух людей в файле разные роли, сверьте записи вручную: {what}", couple="пара", kin="родня неясной степени",
               r_passage="проверьте обоих людей, их роли и точный отрывок в этой записи",
               r_identity="не решено, что это один и тот же человек", r_review="прочитано косвенно или не прочитано", r_no_record="здесь нет записи, где это сказано прямо",
               disproven="файл называет связь опровергнутой, она не учтена: {c} - {p}", one_sided="связь записана только с одной стороны, у человека или у семьи: {c} - {p}",
               no_family="{c}: указана семья, которой нет в файле", dates="{p}: несколько дат одного рождения или смерти. Где они расходятся, взяты самые широкие границы: {what}",
               bad_sex="{p}: пол записан непонятно, мать и отца не различить", two_kinds="один человек записан и кровным родителем, и другим: {c} - {p}",
               same_id="у двух людей один id, проверен только последний: {p}", bad_root="главного человека нет в файле, поэтому с ним не связана ни одна связь",
               absent="нет в файле", absent_at="id скрыт, связь с родителем или пара № {n}", hidden="скрыто, ныне живущий", age_hidden="Возраст скрыт: ныне живущий",
               no_tick="Отмечать нечего: источник потерян, скрыт, спорный, это только контекст или сама связь под вопросом", and_more="и другие пути", disputed_n="Спорных связей", not_tickable="нельзя отметить",
               birth="кровное родство", odd="неизвестный вид связи", not_blood="не кровная линия", blood_open="кровная линия не установлена", role_open="роль под вопросом", doubt_n="Связей под вопросом",
               roles="у одного родителя в файле разные роли: {c} - {p} ({what})", r_status="у одного и того же отрывка в находках разный статус: {n}",
               adoption="{c}: записано усыновление, но в файле нет семьи, к которой его можно отнести, поэтому оно не учтено"),
}
WEAK = ["conflict", "none", "hypothesis", "claimed", "family", "document"]      # from the weakest. "claimed": called a document, not confirmed
BIRTH = ("birth", "biological")      # a parent link without parent_kind means birth
OTHER_KINDS = ("adoptive", "step", "foster", "guardian")


def parent_kind(relation):
    """birth, one of OTHER_KINDS, or unknown. Only birth links obey the arithmetic of age, death and "one mother"."""
    kind = relation.get("parent_kind") or "birth"
    return "birth" if kind in BIRTH else kind if kind in OTHER_KINDS else "unknown"


def ends_of(relation):
    fields = ("child", "parent") if relation.get("type") == "parent" else ("a", "b")
    return tuple(relation.get(k) for k in fields)


def role_overlaps(relations):
    """Flag differing roles for review. A relative may also be a guardian or adoptive parent."""
    clash = {"parent": {"kin", "couple"}, "care": {"couple"},
             "kin": {"parent", "couple"}, "couple": {"parent", "care", "kin"}}
    pairs = {}
    for n, r in enumerate(relations):
        if not isinstance(r, dict) or r.get("type") not in ("parent", "kin", "couple"):
            continue
        ends = ends_of(r)
        if all(isinstance(x, str) and x for x in ends):
            role = "care" if r["type"] == "parent" and parent_kind(r) in OTHER_KINDS else r["type"]
            pairs.setdefault(frozenset(ends), []).append((n, role))
    flagged = set()
    for rows in pairs.values():
        roles = {role for _, role in rows}
        flagged.update(n for n, role in rows if clash[role] & roles)
    return flagged


def sex_of(person, relation=None):
    """F, M or U. "f" and "Female" count. If the file does not say, the place in the family (WIFE, HUSB) decides."""
    word = str((person or {}).get("sex") or "").strip().lower()
    known = {"f": "F", "female": "F", "m": "M", "male": "M"}.get(word)
    return known or {"mother": "F", "father": "M"}.get((relation or {}).get("role"), "U")


class SingleInput(argparse.Action):
    """Repeated options silently discard the earlier value under argparse's default action."""
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise argparse.ArgumentError(self, "use this option only once")
        setattr(namespace, self.dest, values)


def loads_unique(text):
    """json.loads, but a key written twice in one object is an error: json.loads would silently drop the first block.
    The message names no key, because a key can be the name of a person."""
    def pairs(items):
        if len({k for k, _ in items}) != len(items):
            raise ValueError("a key is written twice in one JSON object, so a part of the file would be lost")
        return dict(items)
    return json.loads(text, object_pairs_hook=pairs)


# ---------------------------------------------------------------- dates
STYLES = ("gregorian", "julian")
MONTHS_RU = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
FOREVER = float("inf")
MAX_WAYS = 6      # so many ways from the root to one person are followed and shown
FATHER_DAYS = 335      # A review threshold for delayed births. Both date tools use this value.


def month_end(y, m, style):
    return 29 if style == "julian" and m == 2 and y % 4 == 0 else monthrange(y, m)[1]


def day_number(parts, style):
    """One count of days for both calendars: 1900-02-29 julian and 1900-03-13 gregorian are the same number.
    The stated style decides, never the year: 1582 plays no role. ValueError if the calendar has no such day."""
    y, m, d = parts
    if style != "julian":
        return datetime.date(y, m, d).toordinal()
    if not (1 <= y <= 9999 and 1 <= m <= 12 and 1 <= d <= month_end(y, m, style)):
        raise ValueError("no such Julian day")
    return (y - 1) * 365 + (y - 1) // 4 + sum(month_end(y, k, style) for k in range(1, m)) + d - 2


def read_date(text):
    """1916, 1916-03, 1916-03-01 or "1 марта 1916" -> (1916,), (1916, 3), (1916, 3, 1). Anything else -> None."""
    text = text.strip().lower() if isinstance(text, str) else ""
    m = re.fullmatch(r"(\d{1,2})\s+([а-яё]+)\s+(\d{4})", text)
    if m and m[2] in MONTHS_RU:
        return int(m[3]), MONTHS_RU.index(m[2]) + 1, int(m[1])
    return tuple(map(int, text.split("-"))) if re.fullmatch(r"\d{4}(-\d{2}){0,2}", text) else None


def ends(parts, style):
    """First and last day of a year, a month or a day, as written in that calendar."""
    y, m, d = (*parts, None, None)[:3]
    first, last = (1, 12) if m is None else (m, m)
    return (y, first, 1 if d is None else d), (y, last, month_end(y, last, style) if d is None else d)


def limits(event):
    """(earliest, latest, calendar) as written, with None for an open side. A single None: nothing here can be used.
    "About 1905" means five years either way. Explicit limits beat a central year."""
    e = event if isinstance(event, dict) else {}
    style = e.get("calendar") or "unspecified"
    lo, hi, year, parts = e.get("year_min") or None, e.get("year_max") or None, e.get("year") or None, read_date(e.get("date"))
    if style not in (*STYLES, "unspecified") or any(y is not None and (type(y) is not int or not 0 < y <= 9999) for y in (lo, hi, year)):
        return None      # another calendar is not converted, and its year is never read as a year AD
    if (year and parts and parts[0] != year) or (lo and hi and lo > hi):
        return None
    year = year or (parts and parts[0])
    if (lo or hi) and (e.get("approx") or lo != hi or year not in (None, lo)):
        inside = [year] if year else []      # a year outside its own limits widens them
        return (min([lo, *inside]),) if lo else None, (max([hi, *inside]),) if hi else None, style
    if e.get("approx") and year and not lo:
        return (max(1, year - 5),), (min(9999, year + 5),), style
    parts = parts or ((year or lo,) if year or lo else None)
    for s in ((style,) if style in STYLES else STYLES) if parts else ():
        try:
            day_number(ends(parts, s)[0], s)
            return parts, parts, style
        except ValueError:      # 30 February, or month 13
            pass
    return None


def unused(event):
    """A date is written, but the code cannot use it. Say so instead of staying silent."""
    return isinstance(event, dict) and any(event.get(k) for k in ("date", "year", "year_min", "year_max")) and not limits(event)


def span(event):
    """(earliest, latest) possible year as written, or None."""
    s = limits(event)
    return s and (s[0][0] if s[0] else -9999, s[1][0] if s[1] else 9999)


def days(event, style=None):
    """(earliest, latest) possible day_number, or None. A calendar nobody stated is read both ways: the answer gets wider, not wrong.
    Give a style to read an unstated calendar one way only."""
    s, out = limits(event), []
    if not s:
        return None
    for k in (s[2],) if s[2] in STYLES else (style,) if style else STYLES:
        try:
            out.append((day_number(ends(s[0], k)[0], k) if s[0] else -FOREVER, day_number(ends(s[1], k)[1], k) if s[1] else FOREVER))
        except ValueError:
            pass      # 1900-02-29 exists in one of the two calendars only
    return (min(a for a, _ in out), max(b for _, b in out)) if out else None


def stated(event):
    return event.get("calendar") in STYLES


def readings(*events):
    """Day intervals of the events, once for every way to read the unstated calendars. The first way: one calendar for all of them."""
    ways = sorted(product(*[(e["calendar"],) if stated(e) else STYLES for e in events]), key=lambda way: len({k for k, e in zip(way, events) if not stated(e)}))
    return [r for r in ([days(e, style) for e, style in zip(events, way)] for way in ways) if None not in r]


def judge(test, *events):
    """yes, no, assumed (yes only if the unstated calendars are the same) or unclear (an unstated calendar decides).
    Every event must have a usable date."""
    hits = [bool(test(*r)) for r in readings(*events)]
    if all(hits):
        return "yes"
    if not any(map(stated, events)):
        return "assumed" if hits[0] else "no"
    return "unclear" if any(hits) else "no"


def age_between(birth, event):
    """(least, most) full years from a birth to an event, or None. Two dates in one calendar, or both without one, are compared as written."""
    a, b = limits(birth), limits(event)
    if not a or not b:
        return None
    if a[2] == b[2]:
        first, last = ([x and ends(x, s[2])[i] for i, x in enumerate(s[:2])] for s in (a, b))
    else:
        top = datetime.date.max.toordinal()
        first, last = ([None if abs(n) == FOREVER else datetime.date.fromordinal(min(max(n, 1), top)).timetuple()[:3] for n in days(e)] for e in (birth, event))

    def years(x, y):
        return y[0] - x[0] - (y[1:] < x[1:])
    return years(first[1], last[0]) if first[1] and last[0] else -FOREVER, years(first[0], last[1]) if first[0] and last[1] else FOREVER


def show(s):
    lo, hi = s
    return str(lo) if lo == hi else f"{lo}-{hi}" if lo > -9999 and hi < 9999 else f"<{hi}" if hi < 9999 else f">{lo}"


# ---------------------------------------------------------------- GEDCOM
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
KINDS = dict(birth="birth", biological="birth", natural="birth", adopted="adoptive", adoptive="adoptive", step="step", foster="foster", guardian="guardian")


def ged_day(text):
    """One date: "JULIAN 26 DEC 1899" -> (first year, last year, "1899-12-26", "julian"), or None."""
    style, _, rest = text.partition(" ")
    style, text = (style.lower(), rest) if style.lower() in STYLES else ("", text)
    m = re.fullmatch(r"(?:(?:(\d{1,2}) )?([A-Z]{3}) )?(\d{3,4})(/\d{2,4})?", text)
    if m and (not m[2] or m[2] in MONTHS):
        parts = [int(m[3])] + ([MONTHS.index(m[2]) + 1] if m[2] else []) + ([int(m[1])] if m[1] else [])
    else:
        m, parts = None, read_date(text)
    if not parts or parts[0] > datetime.date.today().year:      # 5 TSH 5660 without a calendar mark
        return None
    if m and m[4]:      # 1731/32: the year began in March, so it is one of the two. 1912/18: some year from 1912 to 1918
        first, tail = parts[0], m[4][1:]
        last = int(tail) if len(tail) == 4 else first - first % 100 + int(tail) if len(tail) == 2 else 0
        if last < first and (first + 1) % 100 == last % 100:      # 1899/00
            last = first + 1
        return (first, last, "", style) if first < last <= datetime.date.today().year else None
    return parts[0], parts[0], "-".join([f"{parts[0]:04d}"] + [f"{x:02d}" for x in parts[1:]]), style


def ged_date(text):
    """A calendar the file does not name stays "not stated": many trees hold old-style dates without a mark.
    Hebrew, French and BC dates are kept as text, so nothing reads them as a year AD."""
    text = " ".join(re.sub(r"@+#D([^@]*)@+", lambda m: f" {m[1].strip().replace(' ', '_')} ", text.upper()).split())
    if not text:
        return {}
    other = re.search(r"\b(HEBREW|FRENCH_R|ROMAN|UNKNOWN|_\w+)\b", text)
    if other or re.search(r"\bB\.? ?C\b|\bBCE\b", text):
        return {"date": text, "calendar": other[1].lower() if other else "bc"}
    text = re.sub(r"\s*\(.*\)$", "", text) or text.strip("()")
    m = re.match(r"(ABT|EST|CAL|INT|BEF|TO|AFT|FROM|BET)\b\.? ?(.*)", text)
    word, rest = (m[1], m[2]) if m else ("", text)
    found = [ged_day(x.strip()) for x in (re.split(r"\b(?:AND|TO)\b", rest) if word in ("BET", "FROM") else [rest])]
    free = None in found
    if free:      # free text: take the years, but one lonely year is only "about"
        found = [(int(y), int(y), "", "") for y in re.findall(r"\b([12]\d{3})\b", rest) if int(y) <= datetime.date.today().year]
        if not found:
            return {"date": text}
    lo, hi, styles = min(f[0] for f in found), max(f[1] for f in found), {f[3] for f in found}
    out = {"calendar": found[0][3]} if len(styles) == 1 and found[0][3] else {}
    if word in ("BEF", "TO"):
        return {"year_max": hi, **out}
    if word in ("AFT", "FROM") and len(found) == 1:
        return {"year_min": lo, **out}
    if len(found) == 1 and (free or word):
        return {"year": lo, "approx": True, **out}
    if lo != hi:
        return {"year_min": lo, "year_max": hi, **out}
    return {"year": lo, "approx": False, **({"date": found[0][2]} if len(found) == 1 else {}), **out}


def one_event(events):
    """(event, agree) from every date the file gives for one birth or death. A date inside all the others is just more exact.
    Dates that disagree give the widest limits: only what is impossible for each of them is an error."""
    events = [e for i, e in enumerate(events) if e and e not in events[:i]]
    if len(events) < 2:
        return (events or [{}])[0], True
    usable = [(e, days(e)) for e in events if days(e)]
    if not usable:
        return events[0], False
    if len(usable) == len(events):
        for e, (lo, hi) in usable:
            if all(a <= lo and hi <= b for _, (a, b) in usable):
                return e, True
    years, styles = [span(e) for e, _ in usable], {e.get("calendar") for e, _ in usable}
    lo, hi = min(y[0] for y in years), max(y[1] for y in years)
    return {**({"year_min": lo} if lo > -9999 else {}), **({"year_max": hi} if hi < 9999 else {}),
            **({"calendar": styles.pop()} if len(styles) == 1 and None not in styles else {})}, False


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

    def sources(node, about_parents=False):
        """A record of a death or a marriage need not name the parents of the child. For a parent link it is only context."""
        out, side_events = [], ("DEAT", "MARR")
        for s, tag in [(s, "") for s in get(node, "SOUR")] + [(s, e["tag"]) for e in get(node, "BIRT", "BAPM", "CHR", "ADOP", *side_events) for s in get(e, "SOUR")]:
            ref = s["value"].strip("@")
            page = " ".join(k["value"] for k in get(s, "PAGE"))
            url = (re.findall(r"https?://\S+", page) or [""])[0]
            out.append({"ref": ", ".join(x for x in (titles.get(ref, ref), page.replace(url, "").strip(" ,;")) if x), "url": url,
                        **({"kind": "context"} if about_parents and tag in side_events else {})})
        return out
    people = {r["id"]: r for r in records if r["tag"] == "INDI"}
    remarks = []      # what the reader of the file must hear about: the checks turn it into messages

    def date(node, tag):
        written = [" ".join(d["value"] for d in get(e, "DATE")[:1]) for e in get(node, tag)]
        event, agree = one_event([ged_date(text) for text in written])
        if not agree:
            remarks.append(dict(key="dates", p=node["id"], what="; ".join(dict.fromkeys(filter(None, written)))))
        return event

    def families(child):
        """The families this person names as their own: {id: the FAMC line}."""
        return {f["value"].strip("@"): f for f in get(people.get(child, {"kids": []}), "FAMC")}

    def doubt(child, family):
        """What the file itself says about this link: challenged, disproven or nothing."""
        lines = [f for f in get(people.get(child, {"kids": []}), "FAMC") if f["value"].strip("@") == family]
        return {k["value"].strip().lower() for f in lines for k in get(f, "STAT")} & {"challenged", "disproven"}

    def adoptions(child):
        """[(family or "", HUSB, WIFE, BOTH or "")] from the adoption events. "": the file does not say."""
        out = []
        for e in get(people.get(child, {"kids": []}), "ADOP"):
            for f in get(e, "FAMC") or [dict(value="", kids=[])]:
                who = [k["value"].upper() for k in get(f, "ADOP")]
                out += [(f["value"].strip("@"), x if x in ("HUSB", "WIFE", "BOTH") else "") for x in who or [""]]
        return out

    def roles(lines, child, family, side):
        """Every different role the file gives this parent: _FREL or _MREL beside the child, the adoption event, PEDI. [] if it does not say."""
        events = [who for f, who in adoptions(child) if f == family]

        def read(words):
            return [KINDS.get(x, x) for x in (word.strip().lower() for word in words) if x]

        def own(side):
            return read([k["value"] for line in lines for k in get(line, "_FREL" if side == "HUSB" else "_MREL")]
                        + ["adopted" for who in events if who in (side, "BOTH")])
        mine, other = own(side), own("WIFE" if side == "HUSB" else "HUSB")
        both = read(["adopted" for who in events if not who]
                    + [k["value"] for f in get(people.get(child, {"kids": []}), "FAMC") if f["value"].strip("@") == family for k in get(f, "PEDI")])
        # One word for the whole family is explained when it fits the other parent: a birth mother and a husband who adopted her child.
        return list(dict.fromkeys(mine + [k for k in both if not mine or k not in other]))
    this_year, persons, relations = datetime.date.today().year, [], []
    for r in records:
        if r["tag"] != "INDI":
            continue
        name = " ".join((get(r, "NAME") or [{"value": ""}])[0]["value"].split())
        given, _, rest = name.partition("/")
        words, birth = given.split(), date(r, "BIRT")
        born = span(birth)
        persons.append(dict(id=r["id"], display=" ".join(name.replace("/", " ").split()), sex=(get(r, "SEX") or [{"value": "U"}])[0]["value"].upper() or "U",
                            name=dict(given=words[0] if words else "", patronymic=next((x for x in words[1:] if re.search(r"(ич|вна|чна|ich|vna|chna)$", x)), ""), surname=rest.strip("/ ")),
                            birth=birth, death=date(r, "DEAT"), sources=sources(r),
                            living=not get(r, "DEAT") and (not born or born[1] > this_year - 100)))      # no dates at all: treat as living, hide
    uses_famc, links = any(families(p) for p in people), {}
    fams, named_by = {r["id"] for r in records if r["tag"] == "FAM"}, {}      # named_by: family -> people who name it as their own
    for child in people:
        for f in families(child):
            named_by.setdefault(f, []).append(child)
            if f not in fams:
                remarks.append(dict(key="no_family", c=child))
    placed, unsaid = {}, {}      # placed: (child, family) -> its HUSB and WIFE tags. unsaid: child -> links whose role is only assumed
    for r in records:
        if r["tag"] != "FAM":
            continue
        parents = [(k["tag"], k["value"].strip("@")) for k in get(r, "HUSB", "WIFE")]
        if len(parents) == 2:
            relations.append(dict(type="couple", a=parents[0][1], b=parents[1][1], sources=sources(r)))
        children = {}
        for k in get(r, "CHIL"):
            children.setdefault(k["value"].strip("@"), []).append(k)
        for child in dict.fromkeys([*children, *named_by.get(r["id"], [])]):
            listed, back = children.get(child, []), families(child).get(r["id"])
            placed[child, r["id"]] = [side for side, _ in parents]
            for side, parent in parents:
                if "disproven" in doubt(child, r["id"]):
                    remarks.append(dict(key="disproven", c=child, p=parent))
                    continue
                if not listed or (uses_famc and not back and child in people):      # keep the link, so that the arithmetic still sees it
                    remarks.append(dict(key="one_sided", c=child, p=parent))
                said = roles(listed, child, r["id"], side)
                named = min(said, key=lambda k: (k == "birth", k not in OTHER_KINDS), default="")      # in doubt, never pass an adoption off as blood
                disputed = "challenged" in doubt(child, r["id"])
                own = [s for node in (*listed, back) if node for s in sources(node)] + sources(r, True) + sources(people.get(child, {"kids": []}), True)
                link = links.setdefault((parent, child, named or "birth", disputed), dict(
                    type="parent", parent=parent, child=child, role="father" if side == "HUSB" else "mother", sources=[],
                    **({"parent_kind": named} if named else {}), **({"identity": "conflict"} if disputed else {})))
                link["sources"] += [x for x in own if x not in link["sources"]]
                if len(said) > 1:
                    link["role_doubt"] = said
                    remarks.append(dict(key="roles", c=child, p=parent, kinds=said))
                elif not said:
                    unsaid.setdefault(child, []).append(link)
    for child in people:
        for family, who in adoptions(child):
            if family and family not in fams:
                remarks.append(dict(key="no_family", c=child))
            elif not any(who in (side, "BOTH", "") for side in placed.get((child, family), [])):
                # No family is guessed. But if no other family is adoptive, a parent without a stated role may be the adoptive one.
                known = family or any(x["child"] == child and parent_kind(x) == "adoptive" for x in links.values())
                in_doubt = [] if known else unsaid.get(child, [])
                for link in in_doubt:
                    link["role_doubt"] = ["birth"]
                remarks.append(dict(key="adoption", c=child, about=[x["parent"] for x in in_doubt]))
    return dict(meta=dict(root=persons[0]["id"] if persons else None), persons=persons,      # the first person is usually the owner
                relations=relations + list(links.values()), remarks=remarks)


# ---------------------------------------------------------------- the checks
class Tree:
    def __init__(self, data, folder=pathlib.Path("."), words=T["en"], show_living=False, root=None):
        self.w, self.folder, self.show_living, self.files, self.views = words, folder, show_living, {}, {}
        self.persons, self.repeated = {}, []
        for p in data["persons"]:
            if p["id"] in self.persons:
                self.repeated.append(p["id"])
            self.persons[p["id"]] = p
        self.parents = [r for r in data["relations"] if r["type"] == "parent"]
        self.couples = [r for r in data["relations"] if r["type"] == "couple"]
        self.overlaps = {}      # two people -> their relations in clashing roles
        for n in sorted(role_overlaps(data["relations"])):
            self.overlaps.setdefault(frozenset(ends_of(data["relations"][n])), []).append(data["relations"][n])
        self.birth_parents, self.kinds, self.claims = {}, {}, None
        for r in self.parents:
            self.kinds.setdefault((r["parent"], r["child"]), set()).add(parent_kind(r))
            if parent_kind(r) == "birth":
                self.birth_parents.setdefault(r["child"], set()).add(r["parent"])
        self.root = root or (data.get("meta") or {}).get("root")
        self.remarks = data.get("remarks") or []      # written by read_gedcom
        self.hypotheses = {h["id"]: h for h in data.get("hypotheses") or [] if isinstance(h, dict) and h.get("id")}
        cited = [x for item in [*data["relations"], *data["persons"]] for x in [item, *(item.get("sources") or [])]]
        self.cited = sorted({self.split(self.address(x))[0] for x in cited} - {""})      # every findings file the tree refers to
        self.found = []      # (level, text, ids of the people it is about)

    def private(self, *ids):
        """True if a detail about these people must stay out. Nobody knows whether a person who is not in the file is alive."""
        return not self.show_living and any(pid not in self.persons or self.persons[pid].get("living") for pid in ids)

    def name(self, pid):
        p = self.persons.get(pid)
        if not p:
            return str(pid) if self.show_living else self.w["absent"]
        if self.private(pid):
            return self.w["living"]
        return p.get("display") or self.w["unknown"]

    def when(self, person, field, side=None):
        """A date for a message: the day if it is known, else the year or the limits. A date of a living person stays out."""
        if not limits(person.get(field)):
            return ""
        if self.private(person["id"]):
            return f"({self.w['hidden']})"
        (lo, hi, style), years = limits(person[field]), span(person[field])
        if lo == hi and len(lo) > 1:
            return "-".join(f"{x:02d}" for x in lo) + ("" if style == "unspecified" else f" {style}")
        return show(years) if side is None else str(years[side])

    def add(self, level, key, ids, **k):
        self.found.append((level, self.w[key].format(**k), frozenset(ids)))

    @staticmethod
    def address(obs):
        """Where one observation points. It is a string, or an object with source, ref or url."""
        ref = obs if isinstance(obs, str) else next((obs[k] for k in ("source", "ref", "url") if obs.get(k)), "") if isinstance(obs, dict) else ""
        return ref.strip() if isinstance(ref, str) else ""

    @staticmethod
    def split(ref):
        """(findings file, person in it), or two empty strings for a book or a web page."""
        file, _, anchor = ref.partition("#")
        file = file.strip()
        return ("", "") if "://" in file or not file.lower().endswith(".json") else (file, anchor.strip())

    def facts(self, file):
        """{person: facts} from a findings file in the folder of the tree. A file outside that folder is never opened."""
        if file not in self.files:
            folder = pathlib.Path(self.folder).resolve()
            path = (folder / file).resolve()
            local = folder in path.parents and not pathlib.Path(file).is_absolute()
            people = loads_unique(path.read_text(encoding="utf-8")).get("people") if local and path.is_file() else {}
            self.files[file] = {pid: [f for f in card.get("facts") or [] if isinstance(f, dict)]
                                for pid, card in (people or {}).items() if isinstance(card, dict)}
        return self.files[file]

    @staticmethod
    def shown(fact, status=None):
        text = fact.get("quote") or " / ".join(x for x in (fact.get("text"), fact.get("conflicts_with")) if x)
        return dict(text=text, literal=bool(fact.get("quote")), ref=", ".join(x for x in (fact.get("source"), fact.get("locator")) if x),
                    url=fact.get("url") or "", status=status or fact.get("certainty") or "", support="")

    @staticmethod
    def can_open(s):
        return bool(s["url"] or re.search(r"\d", s["ref"]))

    def sources(self, item):
        """Every source as {text, literal, ref, url, status, support}. A string like "findings.json#anna" is looked up in that file."""
        out, pair = [], [item[k] for k in ("parent", "child", "a", "b") if item.get(k)]
        for obs in [item] + list(item.get("sources") or []):
            ref = self.address(obs)
            obs = {"source": obs} if isinstance(obs, str) else obs
            file, anchor = self.split(ref)
            support = obs.get("support") or ""
            if not file:
                where = ", ".join(x for x in (ref, obs.get("locator")) if x)
                if where or obs.get("quote"):
                    out.append(dict(text=obs.get("quote") or "", literal=True, ref=where, url=obs.get("url") or (ref if ref.startswith("http") else ""),
                                    status=obs.get("kind") or "", support=support))
                continue
            # A pasted anchor must never expose a third person's private finding.
            facts = self.facts(file).get(anchor, []) if anchor in pair else []
            group, claim = obs.get("independence_group"), obs.get("claim")
            if group:
                facts = [f for f in facts if f.get("independence_group") == group]
            if claim:
                facts = [f for f in facts if f.get("claim") == claim]
            if obs.get("quote"):
                facts = [f for f in facts if f.get("quote") == obs["quote"] and f.get("locator") == obs.get("locator")]
            if not facts:      # the address itself can hold the name of a living person
                safe = self.w["hidden"] if self.private(*pair) else ref if self.show_living or anchor in pair or not anchor else f"{file}#..."
                out.append(dict(text="", literal=False, ref=safe, url="", status="lost", support=support))
            out += [dict(self.shown(f), support=support) for f in facts]
        return out

    def kind_words(self, kinds):
        return ", ".join(self.w[k if k in ("birth", *OTHER_KINDS) else "odd"] for k in kinds)

    def claimed(self, r):
        """Every finding with a parent claim about this child, in any card: (kind of parent, the two ids, card, finding).
        A word like "mother" does not name the kind, so it is read as the kind of this link."""
        if self.claims is None:      # person -> findings with a claim about them
            self.claims = {}
            for owner, f in ((pid, f) for file in self.cited for pid, facts in self.facts(file).items() for f in facts):
                claim = f.get("claim")
                if isinstance(claim, list) and len(claim) == 3 and all(isinstance(x, str) for x in claim) and claim[0] not in ("couple", "kin"):
                    for pid in set(claim[1:]):
                        self.claims.setdefault(pid, []).append((owner, f))
        for owner, f in self.claims.get(r["child"], []):
            role, a, b = f["claim"]
            yield role if role in OTHER_KINDS else "birth" if role in (*BIRTH, "parent") else parent_kind(r), a, b, owner, f

    def row(self, fact, owner, *people, status=None):
        """A finding for the card of a link. It stays closed if it is about a living person, or stands in the card of one."""
        s, about = self.shown(fact, status), [*people, *([owner] if owner in self.persons else [])]      # a card can also be a whole line
        return dict(s, text=self.w["hidden"], literal=False, ref="", url="") if self.private(*about) else s

    def against(self, r):
        """What the findings files say against this link, wherever it is written: a conflict about the same two people,
        another parent in the same role, or another role for the same parent.
        The order of the two names and the word for the role do not matter here."""
        out, kind, linked = [], parent_kind(r), self.birth_parents.get(r["child"], ())
        for about, a, b, owner, f in self.claimed(r):
            status = f.get("certainty")
            if status not in ("record", "family", "conflict"):
                continue
            if {a, b} == {r["parent"], r["child"]}:
                if about == kind and status == "conflict":
                    out.append(self.row(f, owner))
                elif (kind != "unknown" and about not in self.kinds[r["parent"], r["child"]]
                      and ("birth" in (kind, about) or status == "conflict")):      # a stepfather can adopt the child later: no contradiction
                    out.append(dict(self.row(f, owner), role=about))
            elif about == kind == "birth" and b == r["child"] and a not in linked:
                here, other = sex_of(self.persons.get(r["parent"]), r), sex_of(self.persons.get(a), {"role": f["claim"][0]})
                # An open conflict already says that a parent is disputed: only a parent of the other sex is no rival.
                if other == here != "U" or (other == "U" and len(linked) > 1) or (status == "conflict" and "U" in (here, other)):
                    out.append(dict(self.row(f, owner, a, status="conflict"), rival=self.name(a)))
        return [x for i, x in enumerate(out) if x not in out[:i]]

    def mixed_status(self, r):
        """(statuses, rows to show) if one passage about this link is a record in one place and, say, a lead in another.
        Two readers may transcribe the same claim at the same location differently."""
        def field(f, key):
            return " ".join(f[key].split()) if isinstance(f.get(key), str) else ""

        known = ("record", "lead", "context", "family", "conflict")
        statuses, same = {}, []
        # A paper citation may have no record in the cards, only a later downgrade.
        for obs in (r, *(r.get("sources") or [])):
            if (isinstance(obs, dict) and obs.get("kind", "document") == "document"
                    and obs.get("support", "direct") == "direct" and self.address(obs) and field(obs, "quote")):
                passage = field(obs, "independence_group"), field(obs, "locator")
                if all(passage):
                    statuses[passage] = {"record"}
        for about, a, b, owner, f in self.claimed(r):
            if about != parent_kind(r) or {a, b} != {r["parent"], r["child"]}:
                continue
            passage = field(f, "independence_group"), field(f, "locator")
            if all(passage):
                statuses.setdefault(passage, set()).add(f.get("certainty") if f.get("certainty") in known else "none")
                same.append((passage, owner, f))
        mixed = [(owner, f) for passage, owner, f in same if len(statuses[passage]) > 1]
        words = [word for word in (*known, "none") if any(len(v) > 1 and word in v for v in statuses.values())]
        return words, [self.row(f, owner) for owner, f in mixed if f.get("certainty") != "record"]

    def cites_pair(self, r):
        """The standalone page must also catch a passage copied from a different link."""
        role = parent_kind(r)
        claim = ["parent" if role == "birth" else role, r["parent"], r["child"]]
        if role == "unknown" or r.get("review") != "direct" or r.get("identity") != "resolved":
            return False
        matched = False
        for obs in [r, *(r.get("sources") or [])]:
            if not isinstance(obs, dict) or not any(k in obs for k in ("source", "ref", "url", "quote", "locator")):
                continue
            if "claim" in obs and obs["claim"] != claim:
                return False
            if obs.get("kind", "document") != "document" or obs.get("support", "direct") != "direct":
                continue
            refs = {str(obs.get(k) or "").strip() for k in ("source", "ref", "url")} - {""}
            if (len(refs) != 1 or obs.get("claim") != claim or
                    not all(isinstance(obs.get(k), str) and obs[k].strip()
                            for k in ("independence_group", "coverage", "locator", "quote"))):
                return False
            ref = refs.pop()
            file, anchor = self.split(ref)
            if file:
                if anchor not in claim[1:] or ref != f"{file}#{anchor}":
                    return False
                if not any(f.get("certainty") == "record" and all(f.get(k) == obs[k] for k in
                           ("claim", "independence_group", "locator", "quote"))
                           for f in self.facts(file).get(anchor, [])):
                    return False
            matched = True
        return matched

    def overlap(self, rows):
        """Why the relations of one pair need a reader. The roles of a living person stay out."""
        roles = [self.w[x] for x in ("parent", "couple", "kin") if any(r["type"] == x for r in rows)]
        return self.w["r_overlap"].format(what=self.w["hidden"] if self.private(*ends_of(rows[0])) else ", ".join(roles))

    def view(self, r):
        """How far this link can be trusted: {strength, disputed, doubt, mixed, locked, roles, reasons, sources}. The label in the file is only the upper limit.
        doubt: the file contradicts itself about the role or the status, so the link is not green. locked: opening the source cannot settle it, so no tick."""
        if id(r) in self.views:
            return self.views[id(r)]
        own, src, w = r.get("evidence") if r.get("evidence") in ("hypothesis", "family", "document") else "none", self.sources(r), self.w
        against, (statuses, copies) = self.against(r), self.mixed_status(r) if own == "document" else ([], [])
        roles = list(dict.fromkeys(s["role"] for s in against if "role" in s))
        extra = [s for s in against if s not in src]
        extra += [s for i, s in enumerate(copies) if s not in copies[:i] + extra + [dict(x, support="") for x in src]]
        bad, open_, weak = [], [], []
        if "conflict" in (r.get("review"), r.get("identity")):
            bad.append(w["r_marked"])
        rows = self.overlaps.get(frozenset(ends_of(r)), [])
        if any(x is r for x in rows):
            bad.append(self.overlap(rows))
        if any("conflict" in (s["status"], s["support"]) and "rival" not in s and "role" not in s for s in src + extra):
            bad.append(w["r_source"])
        bad += dict.fromkeys(w["r_rival"].format(n=s["rival"]) for s in extra if "rival" in s)
        if r.get("hypothesis") is not None:
            open_.append(w["r_hypothesis"])
        if r.get("identity") not in (None, "", "resolved", "conflict"):
            open_.append(w["r_identity"])
        there = [s for s in src if s["status"] != "lost"]
        direct = [s for s in there if s["status"] in ("", "record", "document") and s["support"] in ("", "direct")]
        if own == "document":
            if r.get("review") not in (None, "", "direct", "conflict"):
                weak.append(w["r_review"])
            if there and not direct:
                weak.append(w["r_no_record"])
            elif direct and not self.cites_pair(r):
                weak.append(w["r_passage"])
            if statuses:
                weak.append(w["r_status"].format(n=", ".join(w[x] for x in statuses)))
        if bad:
            strength = "conflict"
        elif own == "none":
            strength = own
        elif open_:
            strength = "hypothesis"
        else:
            strength = "claimed" if own == "document" and (weak or not any(map(self.can_open, direct))) else own
        self.views[id(r)] = dict(strength=strength, disputed=bool(bad), doubt=bool(roles or statuses or r.get("role_doubt")), roles=roles,
                                    mixed=bool(statuses), locked=bool(statuses) or any("role" in s and s["status"] == "conflict" for s in against),
                                    reasons=bad + open_ + weak, sources=src + extra)
        return self.views[id(r)]

    def order(self, key, ids, test, *events, **k):
        """An impossible order of days. If an unstated calendar decides it, ask a person instead."""
        if not all(map(limits, events)):
            return False
        verdict = judge(test, *events)
        if verdict == "yes" or (verdict == "assumed" and all(len(x) == 1 for e in events for x in limits(e)[:2] if x)):
            self.add("error", key, ids, **k)      # years without a calendar are compared as written
        elif verdict != "no":
            self.add("warning", "calendar", ids, what=self.w[key].format(**k))
        return verdict != "no"

    def check(self):
        self.found = []
        for m in self.remarks:
            who = {k: m[k] for k in ("c", "p") if k in m}
            self.add("warning", m["key"], [*who.values(), *m.get("about", [])], **{k: self.name(pid) for k, pid in who.items()},
                     what=self.w["hidden"] if self.private(*who.values()) else self.kind_words(m["kinds"]) if "kinds" in m else m.get("what"))
        if self.root and self.root not in self.persons:
            self.add("error", "bad_root", [])
        for pid in self.repeated:
            self.add("error", "same_id", [pid], p=self.name(pid))
        for p in self.persons.values():
            if sex_of(p) == "U" and str(p.get("sex") or "U").strip().lower() not in ("", "u", "x", "n", "unknown", "other"):
                self.add("warning", "bad_sex", [p["id"]], p=self.name(p["id"]))
            b, d, n = p.get("birth"), p.get("death"), self.name(p["id"])
            if unused(b) or unused(d):
                self.add("warning", "bad_date", [p["id"]], p=n)
            lived = age_between(b, d)
            wrong = self.order("died_before", [p["id"]], lambda x, y: y[1] < x[0], b, d, p=n, d=self.when(p, "death"), b=self.when(p, "birth"))
            if not wrong and lived and lived[0] > 105:
                self.add("error" if lived[0] > 122 else "warning", "long", [p["id"]], p=n, n=lived[0])
        for n, r in enumerate(self.parents + self.couples, 1):
            for pid in (r.get("parent"), r.get("child"), r.get("a"), r.get("b")):
                if pid and pid not in self.persons:      # the id can be a name, and nobody knows if this person is alive
                    self.add("error", "missing", [pid], p=pid if self.show_living else self.w["absent_at"].format(n=n))
        for r in self.parents:
            if r["parent"] in self.persons and r["child"] in self.persons:
                self.check_parent(r)
        for r in self.couples:
            a, b = self.persons.get(r["a"]), self.persons.get(r["b"])
            for x, y in ((a, b), (b, a)) if a and b else ():
                self.order("never_met", [a["id"], b["id"]], lambda born, died: born[0] > died[1], x.get("birth"), y.get("death"), a=self.name(a["id"]), b=self.name(b["id"]))
        for rows in self.overlaps.values():
            links, papers = [r for r in rows if r["type"] == "parent"], [r for r in rows if r.get("evidence") == "document"]
            if not links or (papers and not any(r["type"] == "parent" for r in papers)):      # else check_parent has said it at this level
                c, p = ends_of((links or rows)[0])
                self.add("error" if papers else "warning", "disputed", [c, p], c=self.name(c), p=self.name(p), why=self.overlap(rows))
        self.check_shape()
        self.found = sorted(dict.fromkeys(self.found), key=lambda f: f[0] != "error")
        return self.found

    def check_parent(self, r):
        p, c, ids = self.persons[r["parent"]], self.persons[r["child"]], [r["parent"], r["child"]]
        k = dict(p=self.name(p["id"]), c=self.name(c["id"]))
        if parent_kind(r) == "birth" or "birth" in (r.get("role_doubt") or []):      # an impossible birth helps to settle the role
            self.check_birth(p, c, ids, k, sex_of(p, r))
        elif parent_kind(r) == "unknown":
            self.add("warning", "kind", ids, **k)
        view, src = self.view(r), self.sources(r)
        if view["roles"]:
            self.add("warning", "roles", ids, what=self.w["hidden"] if self.private(*ids) else self.kind_words([parent_kind(r), *view["roles"]]), **k)
        there = [s for s in src if s["status"] != "lost"]
        said = [s for s in src if s["status"] not in ("context", "lead")]      # a record of the death alone does not name the parents
        if view["mixed"] and not view["disputed"]:      # the exact reason, not a general "no source"
            self.add("warning", "unconfirmed", ids, why="; ".join(view["reasons"]), **k)
        elif not said and r.get("evidence") not in ("family", "hypothesis"):      # those two already say "not proven"
            self.add("warning", "no_source", ids, **k)
        elif there and r.get("evidence") == "document" and not any(map(self.can_open, there)):
            self.add("warning", "no_address", ids, **k)
        elif (r.get("evidence") == "document" and view["reasons"] and not view["disputed"]
              and (view["reasons"] != [self.w["r_passage"]]
                   or any(k in r for k in ("review", "identity", "claim", "independence_group", "coverage")))):
            self.add("warning", "unconfirmed", ids, why="; ".join(view["reasons"]), **k)
        if view["disputed"]:      # a document link with an open conflict contradicts itself. A family story may simply be disputed
            self.add("error" if r.get("evidence") == "document" else "warning", "disputed", ids, why="; ".join(view["reasons"]), **k)
        for s in src:
            if s["status"] == "lost":
                self.add("error", "lost", ids, s=s["ref"])

    def check_birth(self, p, c, ids, k, sex):
        age, after = age_between(p.get("birth"), c.get("birth")), 0 if sex == "F" else FATHER_DAYS
        if age:
            if age[1] < 13:
                self.add("error", "too_young", ids, n=age[1], **k)
            elif sex == "F" and age[0] > 55:
                self.add("error", "too_old", ids, n=age[0], **k)
            elif age[0] > (48 if sex == "F" else 65):
                self.add("warning", "old", ids, n=age[0], **k)
        self.order("after_death", ids, lambda born, died: born[0] > died[1] + after, c.get("birth"), p.get("death"), y=self.when(c, "birth", 0), d=self.when(p, "death", 1), **k)
        own, father = (c.get("name") or {}).get("patronymic"), p.get("name") or {}
        if sex == "M" and own and father.get("given") and not patronymic_fits(own, father["given"], *(father.get("aka") or [])):
            self.add("warning", "patronymic", ids, **k)

    def up(self, birth_only=False):
        """child -> its parent links, birth links first. One person can be there twice: a birth father in one family, a stepfather in another."""
        out = {}
        for r in sorted(self.parents, key=lambda r: parent_kind(r) != "birth"):
            if not birth_only or parent_kind(r) == "birth":
                out.setdefault(r["child"], []).append(r)
        return out

    def check_shape(self):
        for child, rels in self.up().items():
            kinds = {}
            for r in rels:
                kinds.setdefault(r["parent"], set()).add(parent_kind(r))
            for parent, named in kinds.items():
                if "birth" in named and len(named) > 1:
                    self.add("warning", "two_kinds", [child, parent], c=self.name(child), p=self.name(parent))
        links = self.up(birth_only=True)      # a birth mother and an adoptive mother do not contradict each other
        up = {child: dict.fromkeys(r["parent"] for r in rels) for child, rels in links.items()}
        for child, ps in up.items():
            too_many = False
            for sex, who in (("F", "mothers"), ("M", "fathers")):
                n = len({r["parent"] for r in links[child] if sex_of(self.persons.get(r["parent"]), r) == sex})
                if n > 1:
                    too_many = True
                    self.add("error", "two", [child, *ps], p=self.name(child), n=n, who=self.w[who])
            if len(ps) > 2 and not too_many:
                self.add("error", "two", [child, *ps], p=self.name(child), n=len(ps), who=self.w["parents"])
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
            years = span(p.get("birth"))
            year = years and (p["birth"].get("year") or (years[0] if years[0] == years[1] else None))
            if year and p.get("display") and not p.get("living"):
                same.setdefault((p["display"].lower(), year), []).append(p["id"])
        for ids in same.values():
            if len(ids) > 1:
                self.add("warning", "twin", ids, p=self.name(ids[0]))

    def links(self):
        """Every parent link from the root upwards: (generation, ways, more, relation). A way is (ids from the root, the links between them).
        Branches can meet in one ancestor, so a link can have several ways, and each has its own weakest link.
        Unconnected links come last, generation 0."""
        up, out, used, cut = self.up(), {}, {}, set()
        todo = [([self.root], [])] if self.root in self.persons else []
        for ids, rels in todo:      # grows while it runs
            went = set()
            for r in up.get(ids[-1], []):
                parent = r["parent"]
                way = (ids + [parent], rels + [r])
                out.setdefault(id(r), dict(gen=len(ids), ways=[], r=r))["ways"].append(way)
                if parent in ids or parent in went:      # a cycle, or a second link to the same person
                    continue
                went.add(parent)
                used[parent] = used.get(parent, 0) + 1
                if used[parent] <= MAX_WAYS:
                    todo.append(way)
                else:
                    cut.add(parent)
        above = list(cut)      # everybody above a person whose ways were cut has more ways than the page shows
        for person in above:
            above += [r["parent"] for r in up.get(person, []) if r["parent"] not in cut]
            cut.update(above)
        return ([(x["gen"], x["ways"], x["r"]["child"] in cut, x["r"]) for x in out.values()]
                + [(0, [([r["child"], r["parent"]], [r])], False, r) for r in self.parents if id(r) not in out])

    def reach(self, *kinds):
        """Everybody whom links of these kinds alone reach from the root. The ways on the page are cut at MAX_WAYS, this is not."""
        seen, todo, up = set(), [self.root], self.up()
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                todo += [r["parent"] for r in up.get(x, []) if parent_kind(r) in kinds]
        return seen

    def not_blood(self, rels):
        """"" for a chain of birth links only, else the words that say what it is instead."""
        kinds = {parent_kind(r) for r in rels}
        return "" if kinds <= {"birth"} else self.w["not_blood" if kinds & set(OTHER_KINDS) else "blood_open"]

    def weakest(self, rels):
        return min((self.view(r)["strength"] for r in rels), key=WEAK.index)

    def can_tick(self, r):
        """A tick means "I opened it and it says this". So every source must be on the page, and nothing may speak against the link."""
        src = self.view(r)["sources"]
        there = r["parent"] in self.persons and r["child"] in self.persons
        return (there and not self.private(r["parent"], r["child"]) and not self.view(r)["disputed"] and not self.view(r)["locked"] and all(s["status"] != "lost" for s in src)
                and any(s["status"] not in ("context", "lead") for s in src))

    def tick_key(self, r):
        """The tick belongs to the content, not to the names of the two people: change the quote, the source, a date or the role, and it is gone.
        A hash of everything the reader compares, so no id is written into the page. Only for links whose sources are shown."""
        people = [{k: self.persons[pid].get(k) for k in ("id", "display", "name", "sex", "birth", "death")} for pid in (r["parent"], r["child"])]
        content = [r, people, self.view(r)["sources"], self.hypotheses.get(r.get("hypothesis"))]
        return hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()


# One name in old records. Only the odd cases: the rest follows from the rule in stem().
SAME_NAMES = """георгий егор юрий|иван иоанн|яков иаков яковл|осип иосиф|семен симеон|матвей матфей|степан стефан|прокофий прокопий|сидор исидор
аким иоаким яким|ефим евфимий|фрол флор|ларион иларион|еремей иеремия|евстафий остап астафий|устин юстин|родион иродион|онуфрий ануфрий|федор теодор
george georgy egor yegor yuri iurii|ivan ioann john|yakov iakov jacob yakovl iakovl|osip iosif joseph|semen simeon simon|matvei matfei matthew|stepan stefan stephen
fedor theodore|mikhail michael|nikolai nicholas nicolas|andrei andrew|vasily basil|ilya elijah|evgeny yevgeny eugene|lev leo|alexei alexis"""
STRONG = r"(инична|ична|[оеі]вна|ївна|[оеё]вич|ич|inichna|ichna|[oei]vna|[oe]v[iy]t?ch|[iy]t?ch)$"      # endings only a patronymic has
OLD = r"(ов|ев|ин|ов сын|ев сын|ин сын|(ов|ев|ин)а( дочь)?)$"      # "Иванов сын", "Кузьмина дочь"


def bones(word):
    """The first letter and the consonants: Pavel and Pavl-ovna, Lev and Lv-ovich, Mikhail and Mikhajl-ovich give the same."""
    word = re.sub(r"[^a-zа-яіїєґ]", "", word.lower().replace("ё", "е").replace("x", "ks").replace("w", "v"))
    return re.sub(r"(.)\1+", r"\1", word[:1] + re.sub(r"[аеиоуыэюяьъйіїєaeiouyj]", "", word[1:]))


ONE_NAME = {bones(w): group.split()[0] for group in re.split(r"[|\n]", SAME_NAMES) for w in group.split()}


def stem(name):
    """Pyotr and Petrovna, Lev and Lvovich, Yegor and Georgievich give one answer. Nikolai and Nikitichna do not."""
    word = bones(re.sub(STRONG, "", name.strip().lower()))
    return ONE_NAME.get(word, word)


def patronymic_fits(patronymic, *names):
    """False only when the patronymic clearly comes from another name. An initial, another alphabet or an unusual ending proves nothing."""
    own = patronymic.strip().lower()
    if not re.search(STRONG, own):
        if not re.search(OLD, own):
            return True
        own = re.sub(OLD, "", own)
    firsts = [n.split()[0] for n in names if isinstance(n, str) and n.split()]

    def unclear(name):
        return len(re.sub(r"\W", "", name)) < 3 or "." in name or bool(re.search("[a-z]", name.lower())) != bool(re.search("[a-z]", own))
    return not firsts or any(unclear(n) or stem(n) == stem(own) for n in firsts)


# ---------------------------------------------------------------- the page
CSS = """:root{--bg:#fff;--fg:#1c1c1e;--dim:#66666b;--line:#e2e2e6;--card:#f7f7f9;--bad:#b3261e;--mid:#8a5a00;--good:#1b7a3d}
@media(prefers-color-scheme:dark){:root{--bg:#17171a;--fg:#ececf0;--dim:#a0a0a8;--line:#33333a;--card:#202024;--bad:#ff8a80;--mid:#f0b95a;--good:#6fd08c}}
*{box-sizing:border-box}body{overflow-wrap:anywhere;margin:0;padding:20px 24px;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif}h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:20px 0 8px}
p{margin:4px 0;max-width:110ch}.dim{color:var(--dim)}.big{font-size:19px;font-weight:600}a{color:inherit}ul{margin:6px 0;padding-left:20px}
details{border:1px solid var(--line);border-radius:8px;margin:6px 0;background:var(--card)}summary{padding:8px 12px;cursor:pointer;display:flex;gap:10px;flex-wrap:wrap;align-items:baseline}details>div{padding:2px 14px 12px}
.t{font-size:12px;border:1px solid;border-radius:5px;padding:0 6px;white-space:nowrap}.error,.none,.conflict,.lost{color:var(--bad)}.warning,.hypothesis,.family,.claimed,.unread,.indirect{color:var(--mid)}.document,.record,.good{color:var(--good)}.context,.lead{color:var(--dim)}
.src{border-left:3px solid var(--line);padding:2px 10px;margin:6px 0}.src.against{border-color:var(--bad)}label{display:inline-block;margin-top:8px;cursor:pointer}summary .seen{display:none}.ok summary .seen{display:inline}"""
JS = """(()=>{const n=document.getElementById('n'),b=[...document.querySelectorAll('input')];const show=()=>{n.textContent=b.filter(x=>x.checked).length;b.forEach(x=>x.closest('details').classList.toggle('ok',x.checked))};
b.forEach(x=>{const k='tree-review:'+location.pathname+x.id;try{x.checked=localStorage.getItem(k)=='1'}catch(e){}x.onchange=()=>{try{localStorage.setItem(k,x.checked?'1':'')}catch(e){}show()}});show()})()"""


def source_html(s, w):
    e = html.escape
    against = "conflict" in (s["status"], s["support"]) and "role" not in s
    tags = ["conflict"] if against else [x for x in (s["status"], s["support"]) if x in ("record", "document", "family", "lead", "context", "lost", "indirect", "unread")]
    tag = "".join(f"<span class='t {x}'>{e(w['lost_tag' if x == 'lost' else x])}</span> " for x in tags)
    if "role" in s:      # it speaks about the role of this parent, not against the link itself
        tag = f"<span class='t warning'>{e(w['role_open'])}: {e(w[s['role']])}</span> "
    quote = (f"«{e(s['text'])}»<br>" if s["literal"] else f"{e(s['text'])}<br>") if s["text"] else ""
    link = f" <a href='{e(s['url'])}' target='_blank' rel='noopener noreferrer'>{e(s['url'][:70])}</a>" if re.match(r"https?://", s["url"]) else ""
    return f"<div class='src{' against' if against else ''}'>{tag}{quote}<span class='dim'>{e(s['ref'])}</span>{link}</div>"


def path_html(tree, ids, rels):
    """One way from the root. Every parent who is not a birth parent is marked, and only an undoubted chain of birth links may be green."""
    w, e, weak, other = tree.w, html.escape, tree.weakest(rels), tree.not_blood(rels)
    names = [tree.name(ids[0])]
    for pid, r in zip(ids[1:], rels):
        marks = [tree.kind_words([parent_kind(r)])] if parent_kind(r) != "birth" else []
        marks += [w["role_open"]] if r.get("role_doubt") or tree.view(r)["roles"] else []
        names.append(tree.name(pid) + (f" ({', '.join(marks)})" if marks else ""))
    kind = f" (<span class='warning'>{e(other)}</span>)" if other else ""
    color = "warning" if weak == "document" and (other or any(tree.view(r)["doubt"] for r in rels)) else weak
    return f"<p class='dim'>{e(w['path'])}{kind}: {e(' → '.join(names))}. {e(w['weakest'].capitalize())}: <span class='{color}'>{e(w[weak])}</span></p>"


def link_html(tree, ways, more, r, key, other=""):
    w, e, view = tree.w, html.escape, tree.view(r)
    parent, child = r["parent"], r["child"]
    p, c, own, src = tree.persons.get(parent, {}), tree.persons.get(child, {}), view["strength"], view["sources"]
    hidden = tree.private(parent, child)      # a note, a quote or an age may tell about a living person
    years, age = age_between(p.get("birth"), c.get("birth")), w["age_unknown"]
    if hidden:
        age = w["age_hidden"]
    elif years and FOREVER not in map(abs, years):
        age = w["age"].format(p=tree.name(parent), c=tree.name(child), n=show(years))
    about = [f for f in tree.found if {parent, child} <= f[2] or f[2] == {parent}]
    inside = "".join(f"<p class='{f[0]}'>{e(f[1])}</p>" for f in about)
    reasons = "; ".join(view["reasons"])
    if reasons and not any(reasons in text for _, text, _ in about):
        inside += f"<p><span class='t {own}'>{e(w[own])}</span> {e(reasons)}</p>"
    question = (tree.hypotheses.get(r.get("hypothesis")) or {}).get("question")
    if question and not hidden:
        inside += f"<p>{e(w['hypothesis'].capitalize())}: {e(str(question))}</p>"
    if r.get("note") and not hidden:
        inside += f"<p>{e(r['note'])}</p>"
    inside += f"<p class='dim'>{e(w['sources'])}: {e(w['no'] if not src else w['hidden'] if hidden else '')}</p>" + ("" if hidden else "".join(source_html(s, w) for s in src))
    flag = f"<span class='t {about[0][0]}'>{e(w[about[0][0]])}</span>" if about else ""
    role = {"F": w["mother"], "M": w["father"]}.get(sex_of(p, r), w["parent"])
    if parent_kind(r) in OTHER_KINDS:
        role += f" ({w[parent_kind(r)]})"
    if other:
        flag += f"<span class='t warning'>{e(other)}</span>"
    color = "warning" if own == "document" and (other or view["doubt"]) else own
    chains = "".join(path_html(tree, *way) for way in ways)
    chains += f"<p class='dim'>{e(w['and_more'])}</p>" if more else ""
    tick = f"<label><input type='checkbox' id='{key}'> {e(w['opened'])}</label>" if key else f"<p class='dim'>{e(w['no_tick'])}</p>"
    return f"""<details><summary><span class='t {color}'>{e(w[own])}</span><span>{e(tree.name(child))} - {e(role)}: <b>{e(tree.name(parent))}</b></span>{flag}<span class='seen t good'>{e(w['done'])}</span></summary>
<div>{chains}<p>{e(age)}</p>{inside}
{tick}</div></details>"""


def page(tree, lang):
    w, e, links = tree.w, html.escape, tree.links()
    errors = sum(f[0] == "error" for f in tree.found)
    disputed, doubt = (sum(tree.view(r)[k] for r in tree.parents) for k in ("disputed", "doubt"))
    by_birth, perhaps = tree.reach("birth"), tree.reach("birth", "unknown")
    body, last, keys = [], None, {}
    for gen, ways, more, r in links:
        key = ""
        if tree.can_tick(r):
            digest = tree.tick_key(r)
            keys[digest] = keys.get(digest, 0) + 1
            key = f"t{digest}" + (f"-{keys[digest]}" if keys[digest] > 1 else "")      # the same link written twice in the file
        if gen != last:
            body.append(f"<h2>{e(w['gen'] + ' ' + str(gen) if gen else w['not_connected'])}</h2>")
            last = gen
        other = tree.not_blood([r])      # an ancestor of a stepmother is marked too, unless a chain of birth links leads there as well
        if gen and r["child"] not in by_birth:
            other = w["not_blood"] if r["child"] not in perhaps else other or w["blood_open"]
        body.append(link_html(tree, ways, more, r, key, other))
    rows = "".join(f"<li><span class='t {f[0]}'>{e(w[f[0]])}</span> {e(f[1])}</li>" for f in tree.found)
    top, color = (f"{w['error']}: {errors}", "error") if errors else (f"{w['disputed_n']}: {disputed}", "warning") if disputed else (f"{w['doubt_n']}: {doubt}", "warning") if doubt else (w["ok"], "good")
    ticks = sum(keys.values())
    left = f" ({e(w['not_tickable'])}: {len(links) - ticks})" if ticks < len(links) else ""
    return f"""<!doctype html><html lang='{lang}'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><meta name='color-scheme' content='light dark'>
<title>{e(w['title'])}</title><style>{CSS}</style><h1>{e(w['title'])}</h1>
<p class='big'><span class='{color}'>{e(top)}</span> · {e(w['warning'])}: {len(tree.found) - errors} · {e(w['done'])}: <span id='n'>0</span> / {ticks}{left}</p>
<p class='dim'>{e(w['limit'])}</p><p class='dim'>{e(w['private'])}</p>{f"<h2>{e(w['problems'])}</h2><ul>{rows}</ul>" if rows else ''}{''.join(body)}<script>{JS}</script></html>"""


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("file", type=pathlib.Path)
    a.add_argument("--root", action=SingleInput, help="id of the person the tree starts from")
    a.add_argument("--html", action=SingleInput, type=pathlib.Path, help="write the review page here")
    a.add_argument("--lang", choices=T, default="en")
    a.add_argument("--show-living", action="store_true")
    a = a.parse_args(argv)
    try:
        raw = a.file.read_bytes()
        text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        data = loads_unique(text) if text.lstrip().startswith("{") else read_gedcom(text)
        tree = Tree(data, a.file.resolve().parent, T[a.lang], a.show_living, a.root)
        if not tree.persons:
            raise ValueError("no people in the file")
        if a.root is not None and a.root not in tree.persons:
            raise ValueError("--root names a person who is not in the file")
        found = tree.check()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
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
