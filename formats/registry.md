# Format — the registry (`people.json`)

One file holds every known relative, who is whose parent or spouse (with the evidence for it), and
the open kinship questions. Everything else — the research log, the findings, the map, the exported
tree — points to a person by their `id`. This is the single source of truth.

Why one file: without it, a person ends up spread across tree cards, side cards, a people table, map
lists, photo lists, and journals — and who-is-whose-parent exists only as lines drawn by hand. A
relative named only in a letter gets lost. One file fixes all of that.

A runnable synthetic example is in [`../example/people.json`](../example/people.json).

## Top-level shape

```json
{
  "meta":       { "version": "1.0", "updated": "2026-12-25", "root": "demo-you" },
  "persons":    [ ... ],
  "relations":  [ ... ],
  "hypotheses": [ ... ],
  "dna_matches":[ ... ],
  "aliases":    [ ... ]
}
```

## A person

```json
{
  "id": "demo-great-grandmother",
  "name": {"surname": "Sokolova", "given": "Maria", "patronymic": "Ivanovna", "birth_surname": "", "aka": []},
  "sex": "F",
  "display": "Maria Ivanovna Sokolova",
  "role": "great-grandmother",
  "generation": -3,
  "lines": [1],
  "side": "ours",
  "kind": "person",
  "confidence": "probable",
  "living": false,
  "birth": {"year": null, "year_min": 1890, "year_max": 1900, "approx": true, "place": "verkhniy-log"},
  "death": {"year": 1961, "place": "verkhniy-log"},
  "places": ["verkhniy-log"],
  "sources": ["findings_demo.json#demo-great-grandmother"],
  "note": ""
}
```

- `id` never changes. Logs, photos, map, and page cards all use it.
- Use `M`, `F` or `U` for `sex`. Leave it out when unknown.
- `generation`: `0` is you, `-1` your parents, `-2` grandparents, `+1` your children.
- `confidence`: `documented` (a record exists), `probable` (family words or a strong match),
  `hypothesis` (a worked-out conclusion).
- `side`: `ours`; `shared` (relatives shared with the other side of an exchange); `partner`
  (their relatives, kept only for the link).
- `kind`: `person`; `family_group` (a family kept as one card); `placeholder` (a person with no
  name yet).
  A missing kind means `person`. The root and both ends of a documented link must be people.
  `excluded_nonperson_links` counts birth links left outside the ancestry calculation.
- **`living: true`** tells the exporter to hide the name, dates, places and note. Check the actual output.
  The local review page includes private data even when this flag is set.
- **`mask`**: on a living person named in others' notes, e.g.
  `{"words": ["Serge"], "as": "S."}` — each word a name stem of four letters or more.

## Dates and review thresholds

Keep `birth` and `death` separate from baptism and burial. Use a numeric `year`, or a `date` string
such as `"1916-03-01"`, `"1916-03"` or `"1916"`. When you supply both, the years must agree.
Record the calendar as `julian` or `gregorian` when the source establishes it.
A stated range uses both `year_min` and `year_max`. Use `approx: true` on an estimate.
Give a marriage its own `start` and `end` event objects when known.

The [chronology checker](../tools/check_plausibility.py) compares known calendars on one day scale.
A partial date covers an interval. When one calendar is missing the comparison can be skipped.
With both missing, a warning marked `assumed_same` depends on using the same calendar for both.
When no calendar is given, `assumptions` lists comparisons that passed only because the
checker treated the dates as sharing one calendar. These count as checked and do not
trigger `--strict`. Review them alongside `coverage`, `skipped` and `estimated_only`.
For an approximate day, even two equal year limits cover the whole year.

The defaults flag parent ages outside 13-48 for mothers or 13-65 for other birth parents.
They also flag births after the mother's death or over 335 days after the father's death.
Separate births to one mother less than 210 days apart merit review. Same-day births may be twins.
An overlap check needs the limits of both marriages. The checker tries both orders.
One marriage may end on the day the next starts. A short marriage entirely inside
another still triggers a warning. A reversed period skips the overlap comparison.
The checker still compares both dates to each spouse's lifetime.
These thresholds help choose records to reread.
They cannot settle parentage.

## A relation

| Type | Fields | Meaning |
|---|---|---|
| `parent` | `parent`, `child`, optional `parent_kind` | Only birth links require adjacent generation numbers |
| `couple` | `a`, `b`, `union` | Use `marriage`, `partner` or `co_parents` |
| `kin` | `a`, `b`, `label`, `hypothesis` | A proposed relative whose degree is unknown |

Check the roles if one pair appears under different types in either order.
The validator stops a document claim for a couple also listed as parent and child,
or for a couple or birth pair also marked as relatives of uncertain degree.
Record the competing explanations under a hypothesis until you resolve the roles.
A relative can adopt a child. A separate `kin` entry can coexist with an adoptive,
step, foster or guardian role. These checks flag questions for a reader to settle.

An omitted `parent_kind`, `birth` and `biological` all count in birth ancestry.
Use `adoptive`, `step`, `foster` or `guardian` to describe other roles. Keep competing birth
parents in a hypothesis. A separate entry for a parent by adoption can coexist with birth parents.
Use `co_parents` when the source only names two parents. Check marriage dates separately
against each spouse's lifetime. A later marriage can explain a change of surname.

This is the third link in the [example registry](../example/people.json).

```json
{
  "type": "parent",
  "parent": "demo-great-grandmother",
  "child": "demo-grandmother",
  "evidence": "document",
  "independence_group": "sokolov-1916-baptism",
  "claim": [
    "parent",
    "demo-great-grandmother",
    "demo-grandmother"
  ],
  "source": "findings_demo.json#demo-grandmother",
  "coverage": "frame 41 of 212, child and parents",
  "locator": "frame 41, baptism entry, child and parents",
  "quote": "Vera, daughter of Maria Ivanovna Sokolova",
  "review": "direct",
  "identity": "resolved",
  "note": "The entry names the mother of the child on this page. The father's own birth record is missing."
}
```

1. Give every relation an `evidence` value. Use `family` for family testimony,
   `hypothesis` for a proposed link and `document` for a direct, reviewed statement.
   Review the reading (`direct`, `indirect`, `unread`, `conflict`) and identity
   (`resolved`, `open`, `conflict`) separately. Give an open or disputed identity a registered
   `hypothesis`. Proposed links and `kin` links also require a hypothesis id.
2. Give every source its own `independence_group`, `coverage` and one address in `source`
   (aliases `ref` and `url` must agree). For multiple observations, use `sources`, a list of objects.
   Keep fields for one observation together. Mark its `kind` as `document`, `family`, `context` or
   `lead`, and its `support` as `direct`, `indirect`, `unread` or `conflict`.
   The defaults are `document` and `direct`.
3. Every direct document citation needs a `locator`, literal `quote` and `claim`.
   For birth parentage use `["parent", parent_id, child_id]`. For other parents use the exact
   `parent_kind` as the first item. For `couple` or `kin`, either endpoint can come first.
   A `document` link needs at least one such citation, `review: "direct"` and `identity: "resolved"`.
   A conflicting source or an attached hypothesis prevents admission as a document link.
4. For a local finding use a relative path such as `findings_demo.json#demo-grandmother`.
   The key after `#` must name an endpoint. Supply each linked JSON file under the registry directory
   with its own `--findings`. The [finding](findings.md) must match the claim and origin.
   A direct citation also needs a matching `record` passage and locator. A family account needs
   a matching `family` fact. Keep any actual family testimony in its own words.
5. Inspect `source_checks.not_crosschecked`. Paper and external addresses require a separate read.
   An editorial mistake copied into both files can pass. Open the original to confirm the wording.

```sh
python3 tools/validate_method.py --registry example/people.json --findings example/findings_demo.json
```

## Testing a shared source

Add `--by-origin` to a registry check to get `report.by_origin`. It groups by
`independence_group` after trimming spaces. Each citation needs a matching `claim`.
A family account can mention a link. Only a complete direct citation can keep it supported.
A conflict counts as a mention. Holding it out never resolves a dispute.

Positions start at zero, in the order of the input.

- `ungrouped` lists relations with no qualifying mention. The check skips leads, context,
  unread citations and unread links.
- Each item in `groups` starts with `at`, the first pair of relation and citation positions.
  Count the inline citation first if present, then the entries in `sources`, including skipped ones.
- `mentioned` lists relation positions. Of the supported links on that list, `lose_support`
  need this group. Those in `keep_support` have another complete origin.
- `cited_chain_loss` lists positions in `persons` no longer reachable by supported birth links.
- `if_dependent_wrong` lists positions lost from the full birth tree if the links in
  `lose_support` are wrong. `if_all_mentioned_wrong` rejects every mentioned link,
  even one with other support. Both tests keep any route through links outside the removed set.

The group report omits names and labels. Other sections, including comparisons, may show ids.
Keep the whole output private. [How to read the result](../docs/03-evidence-and-coverage.md).

## A hypothesis (two versions never become two relations)

Competing versions live inside one hypothesis as `variants`, each with a status. A rejected variant
**stays in the file** with its reason, so nobody proposes it again.

Pass the last accepted registry with `--before` on each save. Do not use a failed save as the baseline.
Keep the same hypothesis attached to the link while alternatives compete. This includes a
middle step such as changing `hypothesis` to `family`. Detaching or replacing that pointer,
or promoting the link to `document`, requires exactly one surviving variant.
When every variant was rejected, you can remove the link and keep the rejected variants.
Explain each rejection. Verify that the surviving text actually identifies this pair.
The checker compares ids and counts. It cannot interpret a claim written in prose or
recover a pointer that was already missing in both versions.

```json
{
  "id": "hyp-grandmother-birth-year",
  "question": "Was the grandmother born 1915 (certificate) or ~1918 (family)?",
  "variants": [
    {
      "status": "open",
      "claim": "1915 per the certificate",
      "for": [
        "the certificate carries this date"
      ],
      "against": [
        "three relatives say she was younger"
      ]
    },
    {
      "status": "open",
      "claim": "~1918 per family",
      "for": [
        "three relatives agree"
      ],
      "against": [
        "a 1916 baptism predates this birth year if the child is the same Vera"
      ]
    }
  ],
  "would_settle": "the earliest document predating the certificate that carries an age and a parent's name"
}
```

Give each variant a stable `id` if you plan to revise its wording. Without an id, the exact claim
identifies the variant. Keep the `for` and `against` lists. A rejected variant must have a reason
in `against`. With `--before previous.json`, the checker reports changed fields and lost paths,
and fails if a previous variant disappears. It cannot compare the actual images behind a link.
Assign ids to existing variants before editing their text. Keep the original claim unchanged
in the first update. The comparison also reports changes to people, aliases and DNA matches.

## DNA matches

```json
{"id": "dna-demo-1", "cm": 45, "largest_segment": 18, "tree": "partial",
 "state": "letter sent", "note": "tree holds surname Sokolov near the right region"}
```

See [docs/04 — DNA](../docs/04-dna.md). A DNA-named link is `family`, not `record`.

## Rules for every session that touches the registry

1. Before writing about a person, find their `id` here. A new person gets a record **first**, then
   the id is used. Never invent an id inside a log line.
2. A new kinship fact is a **relation** with evidence and a source, not a sentence in a note.
3. A version that is not proven is a **hypothesis** with arguments on both sides and a way to check.
4. After a change: raise `meta.version`, add a line to a `CHANGELOG`, run your checker, rebuild the
   views.
5. Name a living person by role in notes, or give them a `mask`. Review exported text yourself.
6. Exports use **neutral numbers**, never internal ids. Keep the only crosswalk private.
