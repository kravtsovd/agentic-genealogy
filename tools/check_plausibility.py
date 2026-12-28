#!/usr/bin/env python3
"""Review the time line in a registry. Offline, read-only, standard library only.

The thresholds below select work for a reader. They never decide identity.
Use check_tree.py for GEDCOM, name checks and the interactive review.

Read these four parts of the report together:
  coverage   how many comparisons were possible ("eligible") and how many were made ("checked")
  skipped    every comparison that was not made, and why
  assumptions  a potential warning depends on differing calendars, but none were specified
  warnings   what to look at. "calendar": "assumed_same" means it holds only if both unstated calendars are the same
"""
import argparse
from collections import defaultdict, deque
from itertools import combinations
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_tree import FATHER_DAYS, STYLES, loads_unique, age_between, day_number, ends, judge, parent_kind, read_date, readings, stated
else:
    from .check_tree import FATHER_DAYS, STYLES, loads_unique, age_between, day_number, ends, judge, parent_kind, read_date, readings, stated


def normalized(event):
    """Keep the recorded date intact. Changing its spelling never converts its calendar."""
    raw = event.get("date") if isinstance(event, dict) else None
    parts = read_date(raw)
    if parts and not re.match(r"\d{4}", raw.strip()):
        return dict(event, date=f"{parts[0]:04d}-{parts[1]:02d}-{parts[2]:02d}")
    return event


def date_issue(event):
    if not isinstance(event, dict):
        return None if event is None else "invalid_event"
    if event.get("calendar") not in (None, "", "unspecified", *STYLES):
        return "check_calendar"
    lo, hi = event.get("year_min"), event.get("year_max")
    if lo is not None or hi is not None:
        if type(lo) is not int or type(hi) is not int or not 0 < lo <= hi <= 9999:
            return "invalid_range"
    year = event.get("year")
    if year is not None and (type(year) is not int or not 0 < year <= 9999):
        return "invalid_year"
    raw = event.get("date")
    if raw not in (None, ""):
        if not isinstance(raw, str) or not re.fullmatch(r"\d{4}(-\d{2}){0,2}", raw):
            return "check_calendar"
        if year is not None and year != int(raw[:4]):
            return "year_mismatch"
        try:
            day_number(ends(read_date(raw), event.get("calendar"))[0], event.get("calendar"))
        except ValueError:
            return "check_calendar"
        year = int(raw[:4])
    if lo is not None and year is not None and not lo <= year <= hi:
        return "year_mismatch"
    return None


def bounds(event):
    """Explicit limits beat a central estimate. An unbounded estimate stays unknown."""
    if not isinstance(event, dict) or date_issue(event):
        return None
    if event.get("year_min") is not None:
        return event["year_min"], event["year_max"]
    if event.get("approx"):
        return None
    year = event.get("year") or (read_date(event.get("date")) or (None,))[0]
    return (year, year) if year else None


def exact(event):
    b = bounds(event)
    parts = read_date(event.get("date")) if b else None
    return parts if parts and len(parts) == 3 and b[0] == b[1] and not event.get("approx") else None


def age_range(birth, event, widen=False):
    """(least, most) full years. A stated calendar against an unstated one gives None,
    or, with widen, limits that hold whichever calendar the unstated date used."""
    if not bounds(birth) or not bounds(event) or (not widen and stated(birth) != stated(event)):
        return None
    return age_between(birth, event)


def estimate(event):
    """Use an approximate year only for a second, explicitly provisional screen."""
    if (isinstance(event, dict) and event.get("approx") and not date_issue(event)
            and event.get("year_min") is None and event.get("year_max") is None):
        return dict(event, approx=False)
    return event


def why_not(event, need_day=False):
    """The reason this event cannot be compared, or an empty string."""
    if not isinstance(event, dict) or not any(event.get(k) for k in ("date", "year", "year_min", "year_max")):
        return "no_date"
    if date_issue(event):
        return date_issue(event)
    if not bounds(event):
        return "approximate"
    return "no_exact_day" if need_day and not exact(event) else ""


def marriage_overlap(start, end, other_start, other_end):
    """True only if neither marriage could end on or before the day the other starts."""
    if start[0] > end[1] or other_start[0] > other_end[1]:
        return False
    # Each start must precede or equal its own end. Use the earliest possible
    # finish of one marriage and the latest possible start of the other.
    return (max(start[0], end[0]) > min(other_start[1], other_end[1])
            and max(other_start[0], other_end[0]) > min(start[1], end[1]))


def audit(data):
    """Count eligible comparisons even when no warning fires."""
    people = {p["id"]: dict(p, birth=normalized(p.get("birth")), death=normalized(p.get("death")))
              for p in data["persons"]}
    if len(people) != len(data["persons"]) or not people:
        raise ValueError("missing or duplicate people")
    findings, skipped, assumptions = [], [], []
    counts = {key: {"eligible": 0, "checked": 0} for key in
              ("birth_death", "parent_age", "parent_death", "ancestry_gaps", "maternal_pairs",
               "marriages", "marriage_lifetime", "marriage_pairs")}
    births, parents, marriages = defaultdict(set), defaultdict(set), defaultdict(list)
    counts["parent_age"]["estimated_only"] = 0

    def warn(kind, **kw):
        findings.append(dict(kind=kind, **kw))

    def ready(key, events, need_day=False, **who):
        """Count the comparison. If a date is missing, write down which one and why."""
        counts[key]["eligible"] += 1
        because = {name: why for name, e in events.items() if (why := why_not(e, need_day))}
        if because:
            skipped.append(dict(check=key, **who, because=because))
        else:
            counts[key]["checked"] += 1
        return not because

    def ask(key, kind, test, events, who, need_day=False, **extra):
        """Compare days and warn. Returns the verdict, or None when the comparison was not made."""
        if not ready(key, events, need_day, **who):
            return None
        verdict = judge(test, *events.values())
        if verdict == "unclear":
            counts[key]["checked"] -= 1
            skipped.append(dict(check=key, **who, because={k: "calendar_not_stated" for k, e in events.items() if not stated(e)}))
        elif verdict != "no":
            warn(kind, **who, **extra, **({"calendar": "assumed_same"} if verdict == "assumed" else {}))
        elif not any(map(stated, events.values())) and any(test(*way) for way in readings(*events.values())):
            assumptions.append(dict(check=key, kind=kind, calendar="assumed_same", **who))
        return verdict

    for key, person in people.items():
        if person.get("sex", "U") not in ("M", "F", "U"):
            warn("unknown_sex", person=key)
        for field in ("birth", "death"):
            issue = date_issue(person.get(field))
            if issue:
                warn(issue, person=key, field=field)
        birth, death = person.get("birth"), person.get("death")
        if person.get("living") is False or why_not(death) != "no_date":
            ask("birth_death", "death_before_birth", lambda b, d: d[1] < b[0],
                {"birth": birth, "death": death}, {"person": key})

    for rel in data["relations"]:
        if rel["type"] == "couple":
            pair = [rel["a"], rel["b"]]
            union = rel.get("union")
            if not isinstance(union, str) or union.strip().lower() not in ("marriage", "partner", "co_parents"):
                warn("unknown_union", pair=pair)
                continue
            if union.strip().lower() != "marriage":
                continue
            period = {"start": normalized(rel.get("start")), "end": normalized(rel.get("end"))}
            for field, event in period.items():
                issue = date_issue(event)
                if issue:
                    warn(issue, pair=pair, field=field)
            verdict = ask("marriages", "marriage_order", lambda s, e: e[1] < s[0], period, {"pair": pair})
            for a, b in (pair, pair[::-1]):
                marriages[a].append((b, period, verdict in ("yes", "assumed")))
                if a not in people:
                    warn("unknown_endpoint", pair=pair)
                    continue
                # Even a reversed interval has two dates to check against each person's life.
                for field, event in period.items():
                    who = {"person": a, "partner": b, "event": field}
                    ask("marriage_lifetime", "marriage_before_birth", lambda when, born: when[1] < born[0],
                        {"marriage": event, "birth": people[a].get("birth")}, who)
                    ask("marriage_lifetime", "marriage_after_death", lambda when, died: when[0] > died[1],
                        {"marriage": event, "death": people[a].get("death")}, who)
        if rel["type"] != "parent":
            continue
        a, b = rel["parent"], rel["child"]
        kind = parent_kind(rel)
        if kind == "unknown":
            warn("unknown_parent_kind", parent=a, child=b)
        if kind != "birth":      # an adoptive, step or foster parent or a guardian has no biological limits
            continue
        parent, child = people.get(a), people.get(b)
        if not parent or not child:
            warn("unknown_endpoint", parent=a, child=b)
            continue
        parents[b].add(a)
        mother = str(parent.get("sex", "U")).strip().upper() == "F"
        if mother:
            births[a].add(b)
        born, died, baby = parent.get("birth"), parent.get("death"), child.get("birth")
        made = ready("parent_age", {"parent_birth": born, "child_birth": baby}, parent=a, child=b)
        age = age_range(born if made else estimate(born), baby if made else estimate(baby), widen=True)
        if age:
            counts["parent_age"]["estimated_only"] += int(not made)
            if age[1] < 13 or age[0] > (48 if mother else 65):
                warn("parent_age" if made else "estimated_parent_age", parent=a, child=b, years=list(age))
        after = 0 if mother else FATHER_DAYS
        ask("parent_death", "check_posthumous_birth", lambda d, c: c[0] - d[1] > after,
            {"parent_death": died, "child_birth": baby}, {"parent": a, "child": b})

    # A missing middle date can conceal a grandchild born before a grandparent.
    # Compare the nearest dated endpoints on each branch. Visit a shared ancestor only once.
    for child in sorted(parents):
        baby = people[child].get("birth")
        if why_not(baby):
            continue
        seen, queue = {child}, deque([(child, 0)])
        while queue:
            person, depth = queue.popleft()
            for ancestor in sorted(parents.get(person, ())):
                if ancestor in seen:
                    continue
                seen.add(ancestor)
                event = people[ancestor].get("birth")
                if why_not(event):
                    queue.append((ancestor, depth + 1))
                elif depth:
                    ask("ancestry_gaps", "descendant_before_ancestor", lambda c, a: c[1] < a[0],
                        {"descendant_birth": baby, "ancestor_birth": event},
                        {"ancestor": ancestor, "descendant": child, "generations": depth + 1})

    for mother, ids in births.items():
        for a, b in combinations(sorted(ids), 2):
            pair = {a: people[a].get("birth"), b: people[b].get("birth")}
            gaps = []
            if not any(why_not(e, True) for e in pair.values()):
                gaps = [abs(right[0] - left[0]) for left, right in readings(*pair.values())]
                gaps = gaps[:1] if not any(map(stated, pair.values())) else sorted({min(gaps), max(gaps)})
            verdict = ask("maternal_pairs", "birth_spacing", lambda x, y: 0 < abs(x[0] - y[0]) < 210, pair,
                          {"mother": mother, "children": [a, b]}, need_day=True, days=gaps[0] if len(gaps) == 1 else gaps)
            if verdict == "no" and gaps == [0]:
                counts["maternal_pairs"]["same_day"] = counts["maternal_pairs"].get("same_day", 0) + 1
    for who, periods in marriages.items():
        for (first, left, bad_left), (second, right, bad_right) in combinations(periods, 2):
            names = {"person": who, "partners": [first, second]}
            if bad_left or bad_right:      # a marriage that ends before it starts has no period to compare
                counts["marriage_pairs"]["eligible"] += 1
                skipped.append(dict(check="marriage_pairs", **names, because={
                    n: "marriage_order" for n, bad in (("first", bad_left), ("second", bad_right)) if bad}))
                continue
            # Only a guaranteed intersection counts. Same-year succession may be valid.
            ask("marriage_pairs", "marriage_overlap", marriage_overlap,
                {"first_start": left["start"], "first_end": left["end"],
                 "second_start": right["start"], "second_end": right["end"]}, names)
    return {"coverage": counts, "skipped": skipped, "assumptions": assumptions,
            "warnings": findings, "count": len(findings)}


def check(data):
    return audit(data)["warnings"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("registry", type=Path)
    parser.add_argument("--strict", action="store_true",
                        help="return 1 on warnings. Skipped comparisons are listed, but do not change the code")
    args = parser.parse_args(argv)
    try:
        result = audit(loads_unique(args.registry.read_text(encoding="utf-8")))
    except (OSError, KeyError, AttributeError, IndexError, TypeError, ValueError, OverflowError):
        parser.error("unreadable registry or invalid fields, run validate_method.py")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(args.strict and result["warnings"]))


if __name__ == "__main__":
    raise SystemExit(main())
