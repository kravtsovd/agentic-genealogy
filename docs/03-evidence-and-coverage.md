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

### Three separate decisions

1. What does the source say? Keep a short literal `quote`, `locator`, `coverage` and the role
   and ids in `claim`. Use the same claim in the finding. Put your reading of an uncertain letter
   in a note. Keep the image and the first transcription.
2. Who is this person? Give reasons for joining two entries and search for a competing household.
   If the identity is open, keep the proposed link as a hypothesis even when the quote is clear.
3. Is this part of a continuous chain? A well documented grandparent does not fill a gap
   between the root and the parent. Compare the possible chain, the chain by document labels
   and the chain supported by complete, reviewed links. [See the exact fields](../formats/registry.md).

Two readers can agree and still read the wrong row. Check both halves of a spread.
Write down the child's sex and column when entry numbers repeat. Treat birth, baptism,
death and burial as separate events. Record the calendar before comparing dates.
When an infant's recorded age disagrees with the dates, calculate the intervals from
birth to death and from birth to burial. Keep the written age. A match with the second
interval alone cannot tell you how the clerk counted.

### Check what the clerk usually wrote

Before using a missing kinship word as evidence, check comparable entries in the same hand.
For instance, a clerk may name an unmarried godmother as a sister and a married one by her husband.
Tally the wording for each group, including uncertain cases. Count appearances separately
from distinct people. A repeated name can describe one person serving many times.
If the clerk never labels married women as sisters, silence cannot rule out a sister in that group.
Check the marriage record for her earlier surname and compare the other witnesses.

### Test the nearest alternative

Compare a household across lists by named relationships. Write down the father, siblings,
spouses and children on both sides. Men's and women's household numbers can drift apart,
even within a village. Check each join by name. A surname change in one household
does not give permission to merge everyone with either surname.

If the ages are off by a year, try the same calculation on nearby households.
Set the selection rule first. Hide the ages while matching by names and kinship.
Keep the family under study out of the comparison. Report how many matches were
clear, ambiguous or missing. Show the age differences among the clear matches.
A common error can explain why a match is plausible. It cannot identify the child.

For an infant, read the number and its unit separately. Check the uncropped edge.
[Compare the actual pairs under each age convention](06-archives-and-databases.md#check-an-age-at-death).
Two conventions can match the same total while selecting different children.
Separate the date at the head of a household list from the date someone saw the family.
An apparent death before that heading needs a check of both dates and the proposed identity.

For a bride listed in a different village, test two explanations separately.
Look for a source that gives both place names for the same settlement. Then check
whether her mother remarried there. A widow with the right name is a lead.
Look for her first husband's death and a household list naming her daughter.
Check the groom's parish for a later marriage as well as the bride's parish.

Before assigning a birth to a death, check which other entries need the same birth.
Two apparently good links can contradict each other. Keep the proposed links and their reasons.
[Check the two lists together](06-archives-and-databases.md#can-the-proposed-pairs-coexist) before accepting either one.
Apply that constraint only where each person can occur once per list.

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
journal outcome is `blocked` if the relevant material was unavailable. Use `context` in the findings for background.

### The seen-mark belongs to the frame

When you read scanned archive cases, an *opened* frame is not a *read* frame. Inside coverage,
write: the case id, the frame numbers as the viewer shows them, which columns you read, and the
frame to resume from. This is the one universal "already seen this" mark that most projects lack.

## When a conclusion changes

Append a [journal entry](../formats/research-log.md) with a `supersedes` pointer to an earlier id.
Correct the derived notes and leave the original observation intact. Save the old registry first.

```sh
python3 tools/validate_method.py --before example/people.json --registry example/people.json --findings example/findings_demo.json
```

Both inputs are identical here, so no links should move. In your case supply two versions
with the same root. The report names changed fields and people gained or lost on each path.
It reports a deleted alternative even if the number of ancestors stays the same.
The comparison uses the citations saved in each registry. Only the current registry is
cross-checked against the supplied findings.

For each proposed parent, `ancestry.edges` holds out that link in memory. Its zero-based
`row` points into `relations`. The `loss` counts ancestors no longer reachable by any birth
path. Rows with no loss are omitted. Losses overlap, so never sum the column.
Use this measure to choose what to check first. It says nothing about how likely a claim is.

### What if a whole source is wrong?

One page can name two parents. A common ancestor may be reachable through either of them.
Checking one link at a time will miss that both paths rely on the same sheet.

Add `--by-origin` to the registry check. The [group report](../formats/registry.md#testing-a-shared-source)
asks three questions for each reported source.

1. Set the source aside. Which links still have a complete citation from another group?
   Which ancestors lose their last supported path?
2. Suppose the links that lost support are actually wrong. Who drops out of the full birth tree?
3. As a stronger test, reject every link the source mentions. Include open claims and links
   with other support. Who would disappear then?

In the [example](../example/people.json) the family account is the middle step.
Setting it aside costs no supported path. Rejecting that relationship removes two possible ancestors.
Two readers can repeat one error. Check the original before calling their citations independent.

Before accepting a change, inspect the contrary evidence. Record the decision, its author
and the remaining uncertainty. Rebuild the pages that depend on it and check the links again.

---

*This method comes from a few searches. Do you do it another way, or did it fail for you? [Add your case](../CONTRIBUTING.md).*
