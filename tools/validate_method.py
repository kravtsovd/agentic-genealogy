#!/usr/bin/env python3
"""Check a research pass locally. No downloads, writes or historical verdicts."""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_tree import SingleInput, loads_unique, role_overlaps
    from evidence_audit import by_origin, journal_targets, valid_targets
    from evidence_audit import address, audit, citations, claim_matches, compare, complete, key, structural, text
else:
    from .check_tree import SingleInput, loads_unique, role_overlaps
    from .evidence_audit import by_origin, journal_targets, valid_targets
    from .evidence_audit import address, audit, citations, claim_matches, compare, complete, key, structural, text

STATUSES = ("record", "lead", "context", "family", "conflict")
OUTCOMES = ("found", "lead", "asked", "nothing", "blocked")


def required(row, fields, where):
    return [f"{where}: {field} is required" for field in fields if not text(row.get(field))]


def iso(value):
    try:
        return text(value) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def validate_registry(data, path="people.json"):
    problems = structural(data)
    if problems:
        return [f"{path}: {e}" for e in problems]
    errors, hypotheses, origin_by_location = [], set(), {}
    if not isinstance(data.get("hypotheses", []), list):
        return [f"{path}: hypotheses must be a list"]
    for i, h in enumerate(data.get("hypotheses", [])):
        where = f"{path}: hypotheses[{i}]"
        if not isinstance(h, dict) or not text(h.get("id")) or h["id"] in hypotheses:
            errors.append(f"{where}: missing or duplicate id")
            continue
        hypotheses.add(h["id"])
        errors += required(h, ["question", "would_settle"], where)
        if not isinstance(h.get("variants"), list) or not h["variants"]:
            errors.append(f"{where}: give at least one variant")
            continue
        variants = set()
        for j, variant in enumerate(h["variants"]):
            v = f"{where}.variants[{j}]"
            if not isinstance(variant, dict) or variant.get("status") not in ("open", "rejected"):
                errors.append(f"{v}: invalid status")
                continue
            errors += required(variant, ["claim"], v)
            name = variant.get("id", variant.get("claim"))
            if not text(name) or name in variants:
                errors.append(f"{v}: missing or duplicate variant identifier")
            else:
                variants.add(name)
            if not all(isinstance(variant.get(k), list) and all(map(text, variant[k]))
                       for k in ("for", "against")):
                errors.append(f"{v}: for and against must be lists of reasons")
            elif variant["status"] == "rejected" and not variant["against"]:
                errors.append(f"{v}: explain the rejection")
    overlaps = role_overlaps(data["relations"])
    for i, r in enumerate(data["relations"]):
        where = f"{path}: relations[{i}]"
        h = r.get("hypothesis")
        if h is not None or r["type"] == "kin" or r["evidence"] == "hypothesis" or r.get("identity") in ("open", "conflict"):
            if not text(h) or h not in hypotheses:
                errors.append(f"{where}: name a registered hypothesis")
        observations = list(citations(r))
        if not observations:
            errors.append(f"{where}: source is required")
        if r["type"] == "couple" and r.get("union") not in ("marriage", "partner", "co_parents"):
            errors.append(f"{where}: union must be marriage, partner or co_parents")
        if r["type"] == "kin" and not text(r.get("label")):
            errors.append(f"{where}: label is required")
        for j, s in enumerate(observations):
            loc = f"{where}.source[{j}]"
            ref = address(s)
            if not ref:
                errors.append(f"{loc}: use one unambiguous source address")
            errors += required(s, ("independence_group", "coverage"), loc)
            if s.get("support", "direct") not in ("direct", "indirect", "conflict", "unread"):
                errors.append(f"{loc}: invalid support")
            if s.get("kind", "document") not in ("document", "family", "context", "lead"):
                errors.append(f"{loc}: invalid kind")
            if "claim" in s and not claim_matches(s["claim"], r):
                errors.append(f"{loc}: claim is for a different relation")
            if r["evidence"] == "document" and s.get("support", "direct") == "direct" and s.get("kind", "document") == "document":
                errors += required(s, ("locator", "quote"), loc)
                if "claim" not in s:
                    errors.append(f"{loc}: a direct citation must name the relation in claim")
            # One observation cannot turn into two independent acts by changing a label.
            if text(s.get("locator")) and text(s.get("independence_group")) and ref:
                place = (ref.split("#", 1)[0], s["locator"].strip())
                group = s["independence_group"].strip()
                if origin_by_location.setdefault(place, group) != group:
                    errors.append(f"{loc}: conflicting origin for the same source and locator")
        if r["evidence"] == "document":
            if i in overlaps:
                errors.append(f"{where}: review different roles for the same two people")
            if h is not None or any(s.get("support") == "conflict" for s in observations):
                errors.append(f"{where}: unresolved alternative or conflict on document link")
            if not any(map(complete, observations)) or r.get("review") != "direct":
                errors.append(f"{where}: document needs one complete direct citation")
            if r.get("identity") != "resolved":
                errors.append(f"{where}: document requires a resolved identity")
    return errors


def validate_findings(data, path="findings.json"):
    if not isinstance(data, dict) or not isinstance(data.get("people"), dict):
        return [f"{path}: people must be an object"]
    errors = required(data, ["researcher"], path)
    if not iso(data.get("date")):
        errors.append(f"{path}: invalid date")
    for person, card in data["people"].items():
        facts = card.get("facts") if isinstance(card, dict) else None
        if not isinstance(facts, list):
            errors.append(f"{path}: people.{person}: facts must be a list")
            continue
        for i, fact in enumerate(facts):
            where = f"{path}: people.{person}.facts[{i}]"
            if not isinstance(fact, dict):
                errors.append(f"{where}: fact must be an object")
                continue
            errors += required(fact, ("text", "source", "coverage", "independence_group"), where)
            if fact.get("certainty") not in STATUSES:
                errors.append(f"{where}: invalid certainty")
            if fact.get("certainty") == "lead" and not text(fact.get("would_settle")):
                errors.append(f"{where}: a lead must state what would settle it (would_settle)")
            if fact.get("certainty") == "conflict" and not text(fact.get("conflicts_with")):
                errors.append(f"{where}: name the other account in conflicts_with")
    return errors


def validate_log(lines, path="research-log.jsonl", known=None, previous=None, history=None):
    errors = []
    previous = {} if previous is None else previous
    if not lines:
        return [f"{path}: empty log"]
    for i, line in enumerate(lines, 1):
        where = f"{path}:{i}"
        try:
            row = loads_unique(line)
        except (ValueError, TypeError):
            errors.append(f"{where}: invalid JSON")
            continue
        if not isinstance(row, dict):
            errors.append(f"{where}: expected an object")
            continue
        errors += required(row, ("id", "who", "source", "query", "coverage", "note", "independence_group"), where)
        if not iso(row.get("date")) or type(row.get("line")) is not int or row["line"] < 0:
            errors.append(f"{where}: invalid date or line number")
        if not isinstance(row.get("url"), str):
            errors.append(f"{where}: url must be a string")
        if not isinstance(row.get("people"), list) or not all(map(text, row["people"])):
            errors.append(f"{where}: people must be a list of ids")
        elif not valid_targets(row):
            errors.append(f"{where}: use distinct people and integer expected_generation values for listed people")
        elif known is not None and set(row["people"]) - known:
            errors.append(f"{where}: unregistered person")
        if row.get("outcome") not in OUTCOMES:
            errors.append(f"{where}: invalid outcome")
        if row.get("outcome") == "nothing" and not text(row.get("expected")):
            errors.append(f"{where}: say why the name was expected here")
        if "supersedes" in row:
            old = row["supersedes"]
            if (not isinstance(old, dict) or not iso(old.get("date"))
                    or not all(text(old.get(k)) for k in ("id", "who", "why"))
                    or old["id"] == row.get("id")
                    or previous.get(old["id"]) != (old["date"], old["who"])
                    or (iso(row.get("date")) and old["date"] > row["date"])):
                errors.append(f"{where}: invalid supersedes, cite an earlier id with its date and author")
        if text(row.get("id")):
            if row["id"] in previous:
                errors.append(f"{where}: duplicate log id")
            else:
                previous[row["id"]] = (row.get("date"), row.get("who"))
                if history is not None:
                    history[row["id"]] = row
    return errors


def log_target(row):
    return row["url"].strip() or (row["source"].strip(), row["query"].strip())


def check_corrections(registry, files, history, stats=None):
    """Only the active conclusions in a correction chain can support a record."""
    roots, seen, positive = {}, set(), defaultdict(set)
    active = defaultdict(dict)
    named, passages = defaultdict(set), defaultdict(set)
    for uid, row in history.items():
        replaces = row.get("supersedes", {}).get("id")
        root = roots[uid] = roots[replaces] if replaces else uid
        origin = row["independence_group"].strip()
        seen.add(origin)
        if row["outcome"] == "found":
            positive[root].add(origin)
            named[root, origin].update(row["people"])
            if row["people"]:
                passages[root].add((log_target(row), frozenset(row["people"])))
        # Two readers may correct the same line. Neither file order nor a later
        # date resolves that disagreement. A further correction must cite a tip.
        active[root].pop(replaces, None)
        active[root][uid] = (origin, row["outcome"], frozenset(row["people"]))
    confirmed, withdrawn, errors = set(), set(), []
    removed, at_location, by_query = defaultdict(set), defaultdict(set), defaultdict(set)
    lost, found = set(), set()
    for root, tips in active.items():
        answers = set(tips.values())
        if len(answers) != 1:
            errors.append("competing corrections in the log, reconcile the outstanding readings")
            continue
        origin, outcome, people = answers.pop()
        if outcome == "found":
            # Correcting a namesake can leave both the source and outcome unchanged.
            removed[origin].update(named[root, origin] - people)
        if outcome in ("found", "nothing"):
            for uid in tips:
                row = history[uid]
                target = log_target(row)
                query = " ".join(row["query"].split())
                for pid in people:
                    at_location[origin, target, pid].add(outcome)
                    by_query[target, query, pid].add(outcome)
                    if outcome == "found":
                        found.add((target, pid))
        # A withdrawal may point to a different image. Keep the original passage
        # in scope even if another reader gives the same act a different label.
        for target, prior_people in passages[root]:
            remaining = people if outcome == "found" else frozenset()
            lost.update((target, pid) for pid in prior_people - remaining)
        kept = {origin} if outcome == "found" else set()
        confirmed.update(kept)
        withdrawn.update(positive[root] - kept)
    unavailable = (seen - confirmed) | withdrawn
    if lost & found or any(len(results) > 1 for table in (at_location, by_query) for results in table.values()):
        errors.append("readers disagree about a person at the same location, correct the mistaken reading")
    direct = set()
    for i, r in enumerate(registry.get("relations", [])):
        if r["evidence"] != "document":
            continue
        sources = {s["independence_group"].strip() for s in citations(r) if complete(s)}
        direct.update(sources)
        if sources & withdrawn:
            errors.append(f"relations[{i}]: a direct source was withdrawn in the log")
        elif sources & unavailable:
            errors.append(f"relations[{i}]: no current found reading for a logged direct source")
        if any(removed[g].intersection(key(r)[1:]) for g in sources):
            errors.append(f"relations[{i}]: a correction removed a participant from the cited record")
    for name, data in files.items():
        if any(f["certainty"] == "record" and f["independence_group"].strip() in unavailable
               for card in data["people"].values() for f in card["facts"]):
            errors.append(f"{Path(name).name}: a record relies on a withdrawn or unconfirmed reading")
        for pid, card in data["people"].items():
            for fact in card["facts"]:
                if fact["certainty"] != "record":
                    continue
                group = fact["independence_group"].strip()
                claim = fact.get("claim")
                parties = claim[1:] if isinstance(claim, list) else ()
                if pid in removed[group] or removed[group].intersection(parties):
                    errors.append(f"{Path(name).name}: a correction removed a person named in a record")
    if stats is not None:
        stats.update(direct_origins_checked=len(direct & seen), direct_origins_unlogged=len(direct - seen))
    return errors


def check_promotions(before, after):
    """Check the first edit that detaches the alternatives, including an intermediate downgrade."""
    current = {key(r): r for r in after["relations"]}
    open_counts = {h["id"]: sum(v["status"] == "open" for v in h["variants"])
                   for h in after.get("hypotheses", [])}
    errors = []
    for i, old in enumerate(before["relations"]):
        prior = old.get("hypothesis")
        if not text(prior):
            continue
        link = current.get(key(old))
        remaining = open_counts.get(prior)
        if link is None and remaining == 0:
            continue
        if link and link.get("hypothesis") == prior and link["evidence"] != "document":
            continue
        if remaining != 1:
            errors.append(f"before.relations[{i}]: previous hypothesis still needs one surviving alternative")
    return errors


def claim_key(claim):
    role, a, b = claim
    return (role, *sorted((a, b))) if role in ("couple", "kin") else (role, a, b)


def relation_claim(r):
    if r["type"] == "parent":
        kind = r.get("parent_kind", "birth")
        return ("parent" if kind in ("birth", "biological") else kind, r["parent"], r["child"])
    return claim_key((r["type"], r["a"], r["b"]))


def check_passages(files, relations=()):
    """A claim repeated across cards or files still has one current reading at a given location."""
    states = defaultdict(set)
    for rel in relations:
        if rel["evidence"] == "document":
            for source in citations(rel):
                if complete(source):
                    position = (relation_claim(rel), source["independence_group"].strip(),
                                " ".join(source["locator"].split()))
                    states[position].add("record")
    for data in files.values():
        for card in data["people"].values():
            for fact in card["facts"]:
                claim = fact.get("claim")
                if (not isinstance(claim, list) or len(claim) != 3 or not all(map(text, claim))
                        or not text(fact.get("locator")) or not text(fact.get("independence_group"))):
                    continue
                position = (claim_key(claim), fact["independence_group"].strip(), " ".join(fact["locator"].split()))
                states[position].add(fact["certainty"])
    if any("record" in values and len(values) > 1 for values in states.values()):
        return ["inconsistent certainty for the same claim, origin and locator in findings"]
    return []


def crosscheck(registry, findings=None, name=None, *, files=None, stats=None):
    """Resolve only findings explicitly supplied by the caller, relative to the registry."""
    if files is None:
        files = {name: findings} if name is not None else {}
    errors = check_passages(files, registry["relations"])
    counts = {"matched": 0, "not_crosschecked": 0}
    by_id = {p["id"] for p in registry["persons"]}
    registered = {relation_claim(r) for r in registry["relations"]}
    conflicts, origins = set(), defaultdict(set)

    def identify(address, row):
        # A direct URL and a findings pointer may refer to the very same line.
        if text(address) and text(row.get("locator")) and text(row.get("independence_group")):
            location = (address.strip(), " ".join(row["locator"].split()))
            origins[location].add(row["independence_group"].strip())

    for filename, data in files.items():
        for person, card in data["people"].items():
            if person not in by_id and not re.fullmatch(r"line[1-9][0-9]*", person):
                errors.append(f"{filename}: unregistered person")
            for fact in card["facts"]:
                identify(fact.get("url"), fact)
                claim = fact.get("claim")
                if "claim" not in fact:
                    continue
                if (not isinstance(claim, list) or len(claim) != 3
                        or not all(map(text, claim)) or set(claim[1:]) - by_id):
                    errors.append(f"{filename}: invalid claim or unregistered endpoint")
                    continue
                if claim_key(claim) not in registered or (person in by_id and person not in claim[1:]):
                    errors.append(f"{filename}: claim does not match a registered relation and its roles")
                if fact["certainty"] == "conflict":
                    conflicts.add(claim_key(claim))
    for i, r in enumerate(registry["relations"]):
        label = f"relations[{i}]"
        for s in citations(r):
            ref = address(s)
            if not ref:
                errors.append(f"{label}: ambiguous or missing address")
                continue
            file, _, anchor = ref.partition("#")
            if "://" not in file and re.search(r"\.json\b", file, re.I) and not file.lower().endswith(".json"):
                errors.append(f"{label}: invalid local findings address")
                continue
            if "://" in file or not file.lower().endswith(".json"):
                identify(ref, s)
                counts["not_crosschecked"] += 1
                continue
            if not anchor or anchor not in (r.get("parent"), r.get("child"), r.get("a"), r.get("b")):
                errors.append(f"{label}: findings anchor must be a relation endpoint")
                continue
            if file not in files:
                errors.append(f"{label}: referenced findings file was not supplied")
                continue
            facts = files[file]["people"].get(anchor, {}).get("facts", [])
            matches = [f for f in facts if f["independence_group"] == s["independence_group"]
                       and claim_matches(f.get("claim"), r)]
            if not matches:
                errors.append(f"{label}: missing finding for this relation and origin")
            elif r["evidence"] == "document" and complete(s) and not any(
                    f["certainty"] == "record" and f.get("quote") == s["quote"]
                    and f.get("locator") == s["locator"] for f in matches):
                errors.append(f"{label}: no matching record passage in findings")
            elif r["evidence"] == "family" and not any(f["certainty"] == "family" for f in matches):
                errors.append(f"{label}: no matching family account")
            else:
                counts["matched"] += 1
        contested = relation_claim(r) in conflicts or any(s.get("support") == "conflict" for s in citations(r))
        if contested and (r["evidence"] == "document" or not r.get("hypothesis") or r.get("review") != "conflict"):
            errors.append(f"{label}: unresolved conflict, flag the review and keep a hypothesis")
    if any(len(groups) > 1 for groups in origins.values()):
        errors.append("conflicting origins for the same source and locator in findings or citations")
    if stats is not None:
        stats.update(counts)
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    for opt in ("registry", "before"):
        ap.add_argument("--" + opt, type=Path, action=SingleInput)
    for opt in ("findings", "log"):
        ap.add_argument("--" + opt, type=Path, action="append", default=[])
    ap.add_argument("--by-origin", action="store_true",
                    help="hold out one reported source group at a time (requires --registry)")
    args = ap.parse_args(argv)
    if args.by_origin and not args.registry:
        ap.error("--by-origin requires --registry")
    if not any((args.registry, args.findings, args.log)) or (args.before and not args.registry):
        ap.error("give --registry, --findings or --log. --before requires --registry")
    errors, result, registry = [], {}, {}
    known = None
    try:
        if args.registry:
            registry = loads_unique(args.registry.read_text(encoding="utf-8"))
            errors += validate_registry(registry)
            if not errors:
                known = {p["id"] for p in registry["persons"]}
                result = audit(registry)
        files = {}
        for path in args.findings:
            findings = loads_unique(path.read_text(encoding="utf-8"))
            errors += validate_findings(findings, path.name)
            if args.registry:
                try:
                    name = path.resolve().relative_to(args.registry.resolve().parent).as_posix()
                except ValueError:
                    errors.append("findings must be in the registry directory or a subdirectory")
                    continue
            else:
                name = str(path.resolve())
            if name in files:
                errors.append("duplicate findings file")
            files[name] = findings
        if args.registry and not errors:
            result["source_checks"] = {}
            errors += crosscheck(registry, files=files, stats=result["source_checks"])
        elif not errors:
            errors += check_passages(files)
        previous, history = {}, {}
        for path in args.log:
            errors += validate_log(path.read_text(encoding="utf-8").splitlines(),
                                   path.name, known=known, previous=previous, history=history)
        if not errors:
            result["journal_checks"] = {"supplied": bool(args.log), "rows": len(history)}
            if args.registry and history:
                counts, issues = journal_targets(registry["persons"], history.values())
                result["journal_checks"]["targets"] = counts
                errors += [f"log row {n} across input files: {reason}" for n, reason in issues]
            errors += check_corrections(registry, files, history, result["journal_checks"])
        if args.before and not errors:
            old = loads_unique(args.before.read_text(encoding="utf-8"))
            errors += structural(old)
            if not errors:
                result["comparison"] = compare(old, registry)
                errors += check_promotions(old, registry)
                if result["comparison"]["removed_variants"]:
                    errors.append("comparison: a previous variant disappeared, keep rejected alternatives")
        if args.by_origin and not errors:
            result["by_origin"] = by_origin(registry)
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError) as exc:
        print(f"cannot read or compare inputs ({type(exc).__name__})", file=sys.stderr)
        return 2
    if errors:
        # Keep the diff available for repair, never show a failed tree as verified.
        result = ({"comparison": {k: result["comparison"][k] for k in ("changes", "removed_variants")}}
                  if "comparison" in result else {})
    print(json.dumps({"errors": errors, "report": result}, indent=2))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
