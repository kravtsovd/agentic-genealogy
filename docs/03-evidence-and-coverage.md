# 03 — Evidence and coverage

How a claim earns a status, and how to say what you actually looked at.

> **See it in a real search.** The theory was that two great-grandmothers were sisters. Both were named Anna, so it did not hold:
> [English, 0:47](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=47s) · [Русский, 0:46](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=46s).
> The record that came later made the link likely. One common ancestor is still not proven, and the film says so:
> [English, 1:15](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=75s) · [Русский, 1:15](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=75s).

## Status: five words

Every fact in your findings carries exactly one status. The first three are the everyday ones;
the last two exist because a family story and a disagreement are real information, not noise.

| Status | Means | Example |
|---|---|---|
| `record` | a document you read says it | a baptism entry naming both parents |
| `lead` | plausible, not proven — say what would prove it | a war card for a likely namesake |
| `context` | background on a place, a time, a unit — not about your person | the history of the village church |
| `family` | a relative told you; no document yet | "grandmother was born three years later than her papers say" |
| `conflict` | two sources you trust disagree — name both | the index says 1915, the headstone says 1918 |

Two rules:

- **A story and a record never merge.** They stand side by side, each with its own status.
- A `lead` must say, in its own text, the one concrete thing that would turn it into a `record`.

## Independence: count origins, not documents

The single most common way to overcount evidence: treating copies of one record as several
confirmations.

> An index entry, the scanned page it points to, and an extract typed from the same act are
> **one** source.

Two signs count as two only when their documents were created **for different occasions** and
neither copies the other. A birth record and a separate marriage record that both name the same
father — those are two. A database card and the scan it was keyed from — that is one.

When you record a relation, note its **independence group**: a short label for the origin of the
information. Two relations resting on the same origin do not strengthen each other.

## Coverage: say what you actually looked at

This is the field that stops the most common lie (see
[02, failure 4](02-how-an-agent-misleads-you.md)). Every check records what was really read.

Two mistakes coverage exists to stop:

- The reviewed part of a big tree is not the whole tree.
- The first page of results is not all the results.

So write coverage as a plain phrase:

- `"first page of results, 20 of 134"`
- `"frames 1-40 of 212, male column only"`
- `"whole inventory, 212 cases"`
- `"tree opened partially, 3 generations up"`

### Coverage before the word "nothing"

Before you log `nothing`, say what the source would have had to contain for its silence to mean
something. A land-tax roll does not list wives and children; its silence about a woman is not
evidence she was absent. If the source could not have held your person even if he were there, the
outcome is `blocked` or `context` — never `nothing`.

### The seen-mark belongs to the frame

When you read scanned archive cases, an *opened* frame is not a *read* frame. Inside coverage,
write: the case id, the frame numbers as the viewer shows them, which columns you read, and the
frame to resume from. This is the one universal "already seen this" mark that most projects lack.

## When a conclusion changes: supersede, do not delete

Research is revision. When a new check overturns an earlier conclusion, do not quietly edit the old
line away. Record the new line with a `supersedes` pointer to the old one:

```json
"supersedes": {"date": "2026-12-14", "who": "line-2 researcher",
               "why": "the church-name search is impossible in this inventory, not merely unhelpful"}
```

Why: a reader — or you, in a month — needs to see that the answer changed, and on what evidence.
A tree whose history is erased cannot be trusted or corrected.

---

*This method comes from a few searches. Do you do it another way, or did it fail for you? [Add your case](../CONTRIBUTING.md).*
