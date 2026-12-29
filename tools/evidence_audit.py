"""Read-only evidence and impact checks. No files, prompts or network calls here."""
from collections import Counter, defaultdict

BIRTH = ("birth", "biological")
PARENT_KINDS = BIRTH + ("adoptive", "step", "foster", "guardian")


def text(value):
    return isinstance(value, str) and bool(value.strip())


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A valid id can still select the wrong namesake.
# A generation is an optional prediction made before choosing an id, never a date estimate.
def valid_targets(row):
    ids = row.get("people", [])
    if not isinstance(ids, list) or not all(map(text, ids)) or len(set(ids)) != len(ids):
        return False
    if "expected_generation" not in row:
        return True
    expected = row["expected_generation"]
    return (isinstance(expected, dict) and bool(expected)
            and all(pid in ids and type(value) is int for pid, value in expected.items()))


def journal_targets(persons, rows):
    """Compare the current journal targets to cards. Call after validating ids and pointers."""
    cards = {p["id"]: p for p in persons}
    # A later correction can retire the very first target in a streamed journal.
    rows = tuple(rows)
    retired = {r["supersedes"]["id"] for r in rows if "id" in (r.get("supersedes") or {})}
    counts = dict(active_rows=0, references=0, line_checked=0, line_unknown=0,
                  line_zero=0, outside_line=0, generation_requested=0, generation_checked=0)
    issues = []
    for number, row in enumerate(rows, 1):
        if row["id"] in retired:
            continue
        counts["active_rows"] += 1
        expected = row.get("expected_generation", {})
        linked = row.get("people", [])
        outside = 0
        for pid in linked:
            counts["references"] += 1
            card = cards.get(pid, {})
            if pid not in cards:
                issues.append((number, "unknown_person"))
            lines = card.get("lines")
            if not row["line"]:
                counts["line_zero"] += 1
            elif not (isinstance(lines, list) and lines and all(type(x) is int and x > 0 for x in lines)):
                counts["line_unknown"] += 1
            else:
                counts["line_checked"] += 1
                if row["line"] not in lines:
                    counts["outside_line"] += 1
                    outside += 1
            if pid in expected:
                counts["generation_requested"] += 1
                if type(card.get("generation")) is not int:
                    issues.append((number, "generation_unknown"))
                else:
                    counts["generation_checked"] += 1
                    if card["generation"] != expected[pid]:
                        issues.append((number, "generation_mismatch"))
        # A comparison can involve another branch. Flag a row only if every
        # named person has line data and all of them fall outside its scope.
        if linked and outside == len(linked):
            issues.append((number, "wrong_line"))
    return counts, issues


def key(rel):
    if rel["type"] == "parent":
        return ("parent", rel["parent"], rel["child"])
    return (rel["type"], *sorted([rel["a"], rel["b"]]))


def claim_matches(claim, rel):
    """A citation stays with the endpoints named by its reader, even when copied."""
    if not isinstance(claim, list) or len(claim) != 3 or not all(map(text, claim)):
        return False
    role, a, b = claim
    if rel["type"] == "parent":
        kind = rel.get("parent_kind", "birth")
        return (role == ("parent" if kind in BIRTH else kind)
                and (a, b) == (rel["parent"], rel["child"]))
    return (role, *sorted([a, b])) == key(rel)


def address(source):
    """Aliases must agree. A second address belongs in a separate citation."""
    values = {source[k].strip() for k in ("source", "ref", "url") if text(source.get(k))}
    return next(iter(values)) if len(values) == 1 else ""


def citations(rel):
    """Each locator, reading and origin must refer to the same observation."""
    if any(field in rel for field in ("source", "url", "ref", "locator", "quote", "independence_group")):
        yield rel
    sources = rel.get("sources")
    if isinstance(sources, list):
        yield from (s for s in sources if isinstance(s, dict))


def complete(source):
    if source.get("kind", "document") != "document":
        return False
    if source.get("support", "direct") != "direct":
        return False
    return bool(address(source)) and all(text(source.get(field)) for field in
                                         ("locator", "independence_group", "coverage", "quote"))


def origins(rel):
    """Distinct *reported* origins. Their actual independence requires review."""
    return {s["independence_group"].strip() for s in citations(rel)
            if complete(s) and claim_matches(s.get("claim"), rel)}


def supported(rel):
    return (rel.get("evidence") == "document" and bool(origins(rel))
            and rel.get("hypothesis") is None
            and not any(s.get("support") == "conflict" for s in citations(rel))
            and rel.get("review") == "direct"
            and rel.get("identity") == "resolved")


def birth_link(rel):
    return rel["type"] == "parent" and rel.get("parent_kind", "birth") in BIRTH


def ancestors(data, predicate=lambda _: True, omit=None):
    # Do not drop an ancestor who can still be reached through a second branch.
    root = data["meta"]["root"]
    ids = {p["id"] for p in data["persons"] if p.get("kind", "person") == "person"}
    up = defaultdict(set)
    for r in data["relations"]:
        if (birth_link(r) and r["parent"] in ids and r["child"] in ids
                and key(r) != omit and predicate(r)):
            up[r["child"]].add(r["parent"])
    seen, todo = {root}, [root]
    while todo:
        for parent in up[todo.pop()]:
            if parent not in seen:
                seen.add(parent)
                todo.append(parent)
    return seen - {root}


def impact(data):
    """Hold one parent edge out of the calculation, never mutate the registry."""
    all_ids = ancestors(data)
    rows = []
    for i, r in enumerate(data["relations"]):
        if not birth_link(r) or r["child"] not in all_ids | {data["meta"]["root"]}:
            continue
        lost = len(all_ids - ancestors(data, omit=key(r)))
        if lost:
            rows.append({"row": i, "loss": lost, "evidence": r["evidence"],
                         "cited": bool(origins(r)), "identity": r.get("identity", "unspecified")})
    nonpeople = {p["id"] for p in data["persons"] if p.get("kind", "person") != "person"}
    return {"possible": len(all_ids),
            "excluded_nonperson_links": sum(birth_link(r) and bool(nonpeople & {r["parent"], r["child"]})
                                            for r in data["relations"]),
            "document_labels": len(ancestors(data, lambda r: r.get("evidence") == "document")),
            "cited_chain": len(ancestors(data, supported)),
            "edges": sorted(rows, key=lambda row: -row["loss"])}


# 01a2b7fc-8ab4-7fd0-b864-dd5da0bbec52. A single register entry may name both parents.
# Preserve other cited paths and keep the two counterfactuals separate from source loss.
def by_origin(data):
    """Hold out one reported group at a time. Return positions, never quotes or names."""
    members = defaultdict(set)
    first, accepted, positions = {}, {}, {}
    for row, rel in enumerate(data["relations"]):
        positions[key(rel)] = row
        if supported(rel):
            accepted[row] = origins(rel)
        for index, source in enumerate(citations(rel)):
            group = source.get("independence_group")
            if (not text(group) or not claim_matches(source.get("claim"), rel)
                    or source.get("kind", "document") not in ("document", "family")
                    or source.get("support", "direct") == "unread" or rel.get("review") == "unread"):
                continue
            name = group.strip()
            first.setdefault(name, [row, index])
            members[name].add(row)

    people = {p["id"]: i for i, p in enumerate(data["persons"])}
    possible, cited = ancestors(data), ancestors(data, supported)

    relevant = {i for i, rel in enumerate(data["relations"])
                if birth_link(rel) and rel["parent"] in possible}

    def lost(before, omitted, strict=False):
        if omitted.isdisjoint(relevant):
            return []

        def retain(rel):
            i = positions[key(rel)]
            return i not in omitted and (not strict or i in accepted)

        after = ancestors(data, retain)
        return sorted(people[uid] for uid in before - after)

    results = []
    for group, rows in members.items():
        direct = {i for i in rows if i in accepted}
        dependent = {i for i in direct if accepted[i] == {group}}
        results.append(dict(at=first[group], mentioned=sorted(rows),
                            lose_support=sorted(dependent), keep_support=sorted(direct - dependent),
                            cited_chain_loss=lost(cited, dependent, strict=True),
                            if_dependent_wrong=lost(possible, dependent),
                            if_all_mentioned_wrong=lost(possible, rows)))
    included = set().union(*members.values())
    return {"groups": results, "ungrouped": sorted(set(positions.values()) - included)}


def changed_fields(a, b, path=""):
    """Report where text changed without printing private quotes or family accounts."""
    if isinstance(a, dict) and isinstance(b, dict):
        for name in sorted(set(a) | set(b)):
            field = f"{path}.{name}" if path else name
            if name not in a or name not in b:
                yield field
            else:
                yield from changed_fields(a[name], b[name], field)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield path
        for index, (old, new) in enumerate(zip(a, b)):
            yield from changed_fields(old, new, f"{path}[{index}]")
    elif a != b:
        yield path or "*"


def compare(before, after):
    if before["meta"]["root"] != after["meta"]["root"]:
        raise ValueError("different roots")
    def index(data):
        rows = {key(r): r for r in data["relations"]}
        if len(rows) != len(data["relations"]):
            raise ValueError("duplicate link")
        return rows
    a, b = index(before), index(after)
    endpoints = set(a) | set(b)
    def summary(row):
        if row is not None:
            return {"evidence": row.get("evidence"), "review": row.get("review"),
                    "identity": row.get("identity"), "origins": len(origins(row))}
    changes = [{"key": list(k), "before": summary(a.get(k)), "after": summary(b.get(k)),
                "fields": list(changed_fields(a.get(k), b.get(k)))}
               for k in sorted(endpoints) if a.get(k) != b.get(k)]
    result = {"changes": changes, "removed_variants": []}
    for collection in ("persons", "hypotheses"):
        prior, current = ({item["id"]: item for item in tree.get(collection, [])}
                          for tree in (before, after))
        for uid in sorted(set(prior) | set(current)):
            old, new = prior.get(uid), current.get(uid)
            if old == new:
                continue
            changes.append({"key": [collection, uid],
                            "action": "added" if old is None else "removed" if new is None else "changed",
                            "fields": list(changed_fields(old, new))})
            if collection == "hypotheses" and old:
                # An edit to a variant's wording is reviewable too. Give it an id to preserve continuity.
                alternatives = (new or {}).get("variants", [])
                remaining = {v["id"] for v in alternatives if text(v.get("id"))}
                unchanged = {v["claim"] for v in alternatives if text(v.get("claim"))}
                for pos, variant in enumerate(old.get("variants", [])):
                    # A first migration can assign ids to the same claims without losing history.
                    kept = (variant["id"] in remaining if text(variant.get("id"))
                            else variant.get("claim") in unchanged)
                    if not kept:
                        result["removed_variants"].append({"hypothesis": uid, "previous_index": pos})
    for name in ("aliases", "dna_matches"):
        prior, current = before.get(name, []), after.get(name, [])
        if prior != current:
            # Alias maps can contain personal names as keys. Do not include them in a diff.
            fields = (list(changed_fields(prior, current))
                      if isinstance(prior, list) and isinstance(current, list) else ["*"])
            changes.append({"key": [name], "fields": fields, "before_count": len(prior),
                            "after_count": len(current)})
    for label, predicate in [("possible", lambda _: True),
                             ("document_labels", lambda r: r.get("evidence") == "document"),
                             ("cited_chain", supported)]:
        old, new = ancestors(before, predicate), ancestors(after, predicate)
        result[label] = {"before": len(old), "after": len(new),
                         "gained": sorted(new - old), "lost": sorted(old - new)}
    return result


def structural(data):
    """Keep the portable rules independent of the private registry's vocabulary."""
    if not isinstance(data, dict):
        return ["registry must be an object"]
    persons, links = data.get("persons"), data.get("relations")
    if not isinstance(persons, list) or not persons or not isinstance(links, list):
        return ["expected a nonempty persons list and a relations list"]
    errors, persons_by_id, seen, graph = [], {}, set(), defaultdict(set)
    birth_parents, birth_roles = Counter(), Counter()
    for i, person in enumerate(persons):
        if not isinstance(person, dict) or not text(person.get("id")):
            errors.append(f"persons[{i}]: id is required")
            continue
        if person["id"] in persons_by_id:
            errors.append(f"persons[{i}]: duplicate id")
        if person.get("sex", "U") not in ("M", "F", "U"):
            errors.append(f"persons[{i}]: use M, F or U for sex")
        if person.get("kind", "person") not in ("person", "family_group", "placeholder"):
            errors.append(f"persons[{i}]: unknown kind")
        persons_by_id[person["id"]] = person
    meta = data.get("meta")
    if (not isinstance(meta, dict) or not text(meta.get("root"))
            or persons_by_id.get(meta["root"], {}).get("kind", "person") != "person"
            or meta["root"] not in persons_by_id):
        errors.append("meta.root must name a registered person")
    for i, rel in enumerate(links):
        where = f"relations[{i}]"
        if not isinstance(rel, dict) or rel.get("type") not in ("parent", "kin", "couple"):
            errors.append(f"{where}: invalid type")
            continue
        if rel.get("evidence") not in ("document", "family", "hypothesis"):
            errors.append(f"{where}: invalid evidence")
        ends = ("parent", "child") if rel["type"] == "parent" else ("a", "b")
        if not all(text(rel.get(k)) and rel[k] in persons_by_id for k in ends):
            errors.append(f"{where}: missing or unknown endpoint")
            continue
        identity = key(rel)
        if identity[1] == identity[2] or identity in seen:
            errors.append(f"{where}: self link or duplicate link")
        if rel["evidence"] == "document" and any(persons_by_id[rel[k]].get("kind", "person") != "person"
                                                  for k in ends):
            errors.append(f"{where}: document endpoints must be identified people")
        seen.add(identity)
        if rel["type"] == "parent":
            graph[rel["child"]].add(rel["parent"])
            if rel.get("parent_kind", "birth") not in PARENT_KINDS:
                errors.append(f"{where}: unknown parent_kind")
            if birth_link(rel):
                birth_parents[rel["child"]] += 1
                if birth_parents[rel["child"]] > 2:
                    errors.append(f"{where}: use variants for competing birth parents")
                sex = persons_by_id[rel["parent"]].get("sex")
                if sex in ("F", "M"):
                    birth_roles[rel["child"], sex] += 1
                    if birth_roles[rel["child"], sex] > 1:
                        errors.append(f"{where}: competing birth parents in the same role")
            parent, child = (persons_by_id[rel[k]].get("generation") for k in ends)
            if birth_link(rel) and type(parent) is int and type(child) is int and child - parent != 1:
                errors.append(f"{where}: parent and child must be one generation apart")
        if "sources" in rel and (not isinstance(rel["sources"], list)
                                 or any(not isinstance(s, dict) for s in rel["sources"])):
            errors.append(f"{where}: sources must be a list of objects")
        if rel.get("review", "direct") not in ("direct", "indirect", "unread", "conflict"):
            errors.append(f"{where}: invalid review")
        if rel.get("identity", "resolved") not in ("resolved", "open", "conflict"):
            errors.append(f"{where}: invalid identity")
    # Kahn's algorithm tolerates pedigree collapse and arbitrarily deep trees.
    incoming = Counter(p for parents in graph.values() for p in parents)
    todo = [p for p in persons_by_id if not incoming[p]]
    n = 0
    while todo:
        n += 1
        for p in graph.get(todo.pop(), ()):
            incoming[p] -= 1
            if incoming[p] == 0:
                todo.append(p)
    if n != len(persons_by_id):
        errors.append("cycle in parent links")
    return errors


def audit(data):
    rows = [r for r in data["relations"] if r.get("evidence") == "document"]
    tally = Counter(r.get("review", "unreviewed") for r in rows)
    groups = set().union(*(origins(r) for r in rows))
    return {"document_labels": len(rows), "review": dict(tally),
            "with_passage": sum(bool(origins(r)) for r in rows),
            "usable": sum(supported(r) for r in rows),
            "reported_origins": len(groups), "ancestry": impact(data)}
