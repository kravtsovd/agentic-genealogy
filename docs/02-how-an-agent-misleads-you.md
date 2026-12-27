# 02 — How an agent misleads you

The first five cases come from a practitioner's family research. The next three are checks
you can reproduce, including a deliberately wrong link in the synthetic example.
Run them before accepting a new branch.

## 1. It made a find sound bigger than it was

**What happened.** One more DNA test from an *already known* family was reported as "a new group of
relatives found." Nothing new was learned; the headline said otherwise.

**The check.** Ask of every find: *what did this add that we did not already have?* A second test
inside a family you already mapped is confirmation, not discovery. State which it is.

## 2. It handed over volume instead of a result

**What happened.** The agent returned a register of 58 DNA matches with their trees — a big, busy
table — and no new repeating ancestor. The volume read as progress. It was not.

**The check.** A large table is not a discovery. When a wide pass finds nothing, **say so plainly**:
"Read 58 matches and their trees; no new shared ancestor." Do not let the size of the output stand
in for a conclusion.

## 3. It took a spelling coincidence for kinship

**What happened.** A search by a short name-stem surfaced a different, longer surname, and the agent
treated it as a variant of the family name. It was a different family.

**The check.** The namesake rule ([principle 5](01-principles.md)): *ours* needs two independent
matching points. A spelling that merely looks similar is a search hypothesis, never a fact. This is
worst on stem searches and on sites that fuzzy-match.

## 4. It did not state coverage

**What happened.** "We found 4 matches" — but was that the first page of seven, or all of them? Was
that part of the tree, or the whole tree? Without coverage, the number means nothing.

**The check.** Every conclusion carries what you actually looked at. "First page of results, 20 of
134." "Frames 1-40 of 212." "Tree opened partially." No coverage, no conclusion. See
[03 — Evidence and coverage](03-evidence-and-coverage.md).

## 5. It broke the data

**What happened.** A save from a stale in-memory array overwrote newer results. The data was
recovered, but it could have been lost silently.

**The check.** Write the raw observation *before* the conclusion. Never rewrite a whole data file
from a copy you loaded long ago. When you revise a conclusion, mark it as *superseding* the old one
rather than deleting — so it stays visible why the answer changed.

---

## 6. A real quotation gets attached to the wrong child

In the [example](../example/people.json), a baptism names Vera as Maria's daughter.
Copy that citation onto the link between Vera and her son. The words are still correct.
The child in the quote has changed.

**Test it.** Use a private copy of the example. The validator compares the two endpoints
and the role in `claim` against the finding. Changing a label or redirecting the link to
a file with the same name in another folder cannot supply the missing act.

## 7. Three copies look like three witnesses

An index, a scan and a transcript can all come from the same register entry. A second
reader can catch a mistake while adding no independent evidence about the event.

**Test it.** Give copies of one act the same `independence_group`. Count origins.
Ask how the information entered the next source. A second register copied from the first
can carry the very same error.

## 8. Zero warnings hides a gap in the dates

Remove a parent's birth date. Their age at the child's birth can no longer raise a warning.

**Test it.** Run the [date check](../tools/check_plausibility.py) and look at
`coverage.parent_age` and `skipped`. Separate exact comparisons, rough estimates and missing
dates. Record the calendar. A death in late December in the Julian calendar can fall in
January of the next Gregorian year.

## What to ask the reviewer

Show the passage, the people it names and the strongest competing explanation.
Then show what you checked, what you could not read and which branches depend on the decision.
The [regression tests](../tools/tests/test_counterexamples.py) let you try the same mistakes again.

---

*This method comes from a few searches. Do you do it another way, or did it fail for you? [Add your case](../CONTRIBUTING.md).*
