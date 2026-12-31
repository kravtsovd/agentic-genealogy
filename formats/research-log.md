# Format — the research log

One shared log of every check anyone ran: finds, leads, empty results, and blocked sources alike.
It exists so that nothing is searched twice and nothing is lost, and so that every conclusion can be
traced to the check that produced it.

File: `research_log/log_<researcher-id>.jsonl` — one JSON object per line, UTF-8. A runnable example
is in [`../example/research_log/log_demo.jsonl`](../example/research_log/log_demo.jsonl).

Append one complete line after each check. Give each writer a separate log.
Keep the first reading even when it changes. See [the failure modes](../docs/02-how-an-agent-misleads-you.md).

## One entry

Shown with line breaks for reading. Write it as one line in the file.

```json
{
  "id": "demo-1",
  "date": "2026-12-11",
  "who": "line-1 researcher",
  "line": 1,
  "people": [
    "demo-grandmother"
  ],
  "source": "a WWII loss database",
  "url": "https://example-archive.org/search?q=Sokolov",
  "query": "Sokolov, born 1905-1915",
  "outcome": "nothing",
  "coverage": "first page of results, 20 of 134",
  "note": "Only a namesake from another region. Not ours.",
  "independence_group": "loss-database-search",
  "expected": "The database lists casualties by surname and birth year. This query covers the reported year range."
}
```

| Key | Value |
|---|---|
| `id` | stable, unique across the logs supplied together |
| `expected` | required for `nothing`. Explain why this source and query could have found the person |
| `date` | the day of the check, `YYYY-MM-DD` |
| `who` | your researcher label |
| `line` | which family line (1-N); `0` for the whole family or for method |
| `people` | list of registry `id`s the check is about; empty when it is about a line in general |
| `expected_generation` | optional map of selected person ids to whole generation numbers known before matching |
| `source` | plain name of the source: the site, base, or book |
| `url` | the exact address read or searched; empty string when there is none |
| `query` | the words searched or the section read |
| `outcome` | exactly one of `found`, `lead`, `asked`, `nothing`, `blocked` — **no other word** |
| `coverage` | what you actually looked at (see [docs/03](../docs/03-evidence-and-coverage.md)) |
| `independence_group` | stable origin label; copies and extracts from the same act share it |
| `note` | one or two short sentences, plain words |
| `supersedes` | optional — when this check changes an earlier conclusion (see below) |

## Check which card the log points to

Two people on the same branch can share a name. Decide whose record you seek
before looking up an id. For a grandparent, the expected generation is -2.
If you know this independently, record `"expected_generation": {"demo-grandmother": -2}`.
Use the [registry convention](registry.md#a-person). Skip a generation you cannot establish.
Copying a value from the selected card would hide a mistake.

With both inputs, the validator checks each active log entry against the registry.
It reports a missing or different generation when you asked for that comparison.
It flags a family line if every named card has line data and none belongs to that line.
Cross-branch comparisons can list both people. Zero is for work across the family.
For a branch-wide search, leave the list empty until a person has an id.

Look under `journal_checks.targets` for the counts of references checked, missing line
data and generation checks. One person can appear in many entries. A match cannot
prove identity. Resolve a wrong choice with a correction and keep the earlier entry.
Each correction stands on its own. Repeat any independent generation check
that still applies. If the earlier expectation was mistaken, explain why in
the correction. Check both branches when two entries correct the same row.

## The five outcome words, and only these five

`found`, `lead`, `asked`, `nothing`, `blocked`. A reply you received is `lead` or `found`; a letter
you sent is `asked`. Any sixth word breaks tools that read the log — keep to the five.

- `found` — a document about your person.
- `lead` — plausible, not proven.
- `asked` — a request or letter went out; no answer yet.
- `nothing` — the source was read to the stated coverage and your person is not there. Only valid
  when the source *could* have held them (see coverage-before-nothing in docs/03).
- `blocked` — the source needs something an agent may not do (sign-in, payment, CAPTCHA, a browser).
  Say exactly what it needs.

## `supersedes`

Append a correction that points to the earlier entry. This is the pointer in the second example line.

```json
{
  "supersedes": {
    "id": "demo-1",
    "date": "2026-12-11",
    "who": "line-1 researcher",
    "why": "pagination turned with a different parameter; earlier nothing covered only page 1"
  }
}
```

A date and author can repeat on the same day. The id must point to an earlier row with that date
and author. Pass separate logs in order, original first, using one `--log` per file.
A missing row, duplicate id, forward reference or self-reference fails validation.

If a correction withdraws a positive reading, review every link that relied on that origin.
The checker flags a remaining direct citation or `record` in the supplied files. A correction
that confirms the same origin must state `found` and carry the same `independence_group`.
Check the corrected words against the image. Without `--log`, the report says
`journal_checks.supplied: false` and cannot catch withdrawals.

Two people can correct the same line independently. Their current conclusions must agree
on the origin, outcome and people, in any order. File order and dates cannot settle a dispute. Reopen the source.
Append a correction to each mistaken conclusion using its own id, date, author and the reason.
Keep the original and both readings. A separate new row with no pointer leaves the withdrawal
in force.

Suppose a reader finds that the record names a different Vera. The corrected outcome may
still be `found`. Change `people` to the people actually identified. Every document link
and record that relies on the removed person needs review. This also applies when someone
else still reports the old reading. A correction that drops an unrelated witness leaves
the parents' link intact.

Two separate logs can disagree without a correction pointer. The validator flags
`found` and `nothing` for the same person, origin and exact URL. If the origin labels differ,
independent searches are compared by person, address and query. Two different searches can
share a search page. Use a link to the exact passage whenever possible.

When a correction retracts a positive reading, the original address and each removed person
remain disputed. This includes a reassignment to a namesake or a downgrade to a lead.
Adding another witness, splitting the group or relabelling the origin cannot restore that person
at that address. Correct a mistaken withdrawal using `supersedes`.
If the right entry was on another row of that frame, cite the withdrawal, give the
new row and explain the correction. Changing the query alone cannot move a citation.
For entries without a URL, the checker compares the source and query together.
Use the exact frame address consistently. It cannot identify the same page behind two different URLs.
Search results for another frame or another person can differ. Empty `people` lists cannot
identify a dispute about one person.

A direct origin that appears in the log needs a current `found` row. A lead, unanswered
request, blocked search or negative result does not establish the claim. The report counts
distinct direct origins covered by the supplied logs in `journal_checks.direct_origins_checked`.
It reports origins absent from those logs under `direct_origins_unlogged`. Check those separately.

## Coverage is required

Every entry says what was really read. "Found 4 matches" is not coverage. "First page of seven, 20 of
134" is. For scanned cases, name the frames you read and the frame to resume from — the seen-mark
belongs to the frame, not the case.
