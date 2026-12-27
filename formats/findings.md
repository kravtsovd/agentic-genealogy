# Format — findings

Where a researcher writes up what a pass actually established: the facts, each with a status and a
source; the places, with coordinates read from a source; the next steps; and the namesakes rejected
(so nobody checks them again).

File: `research_log/findings_<researcher-id>.json` — valid JSON. A runnable example is in
[`../example/findings_demo.json`](../example/findings_demo.json).

## Shape

```json
{
  "researcher": "line-1 researcher",
  "date": "2026-12-11",
  "summary": ["3 to 6 short sentences with the main results"],
  "people": {
    "demo-grandmother": {
      "facts": [
        {
          "text": "Daughter of Maria Ivanovna per the 1916 baptism.",
          "certainty": "record",
          "source": "digitized parish books, 1916",
          "url": "https://example-archive.org/case/abc/frame/41",
          "coverage": "frame 41 of 212, child and parents",
          "independence_group": "sokolov-1916-baptism",
          "locator": "frame 41, baptism entry, child and parents",
          "quote": "Vera, daughter of Maria Ivanovna Sokolova",
          "claim": [
            "parent",
            "demo-great-grandmother",
            "demo-grandmother"
          ]
        }
      ],
      "photos": [
        {"file": "candidates/<id>/name.jpg", "caption": "who or what it shows",
         "page_url": "https://...", "rights": "who published it and under what terms"}
      ]
    },
    "line1": {"facts": [], "photos": []}
  },
  "places": [
    {"name": "Verkhniy Log", "lat": 0.0, "lon": 0.0,
     "text": "why the place matters", "url": "https://..."}
  ],
  "next_steps": [
    {"text": "what to do next", "who": "the archive or office to ask",
     "cost": "price when known", "url": "https://..."}
  ],
  "rejected": [
    {"text": "the namesake and why it is not ours", "url": "https://..."}
  ]
}
```

## Rules

- Each fact needs its own `text`, `certainty`, `source`, `coverage` and `independence_group`.
  An extract and a scan of one act keep the same group. For a `conflict`, name the competing account
  in `conflicts_with`. A conflict about a date can leave the parents unchanged.
- Include the [relation's claim](registry.md#a-relation) for a kinship fact.
  A referenced `record` repeats the same literal `quote` and `locator` as the citation.
  Put a conflict about that link under the same claim. Keep the reader's interpretation in `text`.
  The role and both endpoints must match a registered link. Describe a competing parent
  in `conflicts_with` and keep that alternative in a hypothesis.
  Even a family account needs `review: "conflict"` and a hypothesis when a source disputes it.
  Do not register a second birth mother to record the disagreement.
- A single passage can appear on both people's cards. Use the same certainty for the same
  claim, origin and locator on each copy. If one copy says `lead` and another says `record`,
  check the image and resolve the disagreement. Keep the earlier reading in the journal.

- Keys under `people` are registry `id`s (see [registry.md](registry.md)); use `line1`...`lineN`
  for facts about a whole line.
- `certainty` is one of the five status words from
  [docs/03](../docs/03-evidence-and-coverage.md): `record`, `lead`, `context`, `family`, `conflict`.
- `coverage` is required for every fact. Say which frame, page, result set, tree depth, or family
  account was read. A `lead` also states one concrete `would_settle` check.
- A **family story and a document never merge** into one fact. They are two facts, side by side,
  each with its own `certainty`.
- Give coordinates only when you read them from a source. "Somewhere in the region" is a region,
  not a point.
- `photos`: save only openly published images; record the page, the image address, who published it,
  and the stated rights. Keep watermarks.
- `rejected` is not optional bookkeeping — a logged rejected namesake is what stops the next pass
  from re-checking it.
