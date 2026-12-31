# 06 — Archives and databases

These sources cover the former USSR. Check the terms for the particular collection and service.
An index, a timed reading room, a copy and a search by an archivist can have four different prices.
Record the service, currency, date, time limit and any extra charge for the answer.
Leave account creation, orders and payment to the person running the search. See [05 - Privacy](05-privacy.md).

> **See it in a real search.** Agents read open databases and parish registers and log every check:
> [English, 0:20](https://www.youtube.com/watch?v=GROqVLBTnNc&t=20s) · [Русский, 0:19](https://www.youtube.com/watch?v=--nQjr6KWSA&t=19s).

## The mechanics that save the most time

### Before you promise a record, check the years and the cover

An agent easily says "the birth must be in this parish's book" and starts reading. In one search the
scanned books twice ended 50-60 years too early.

1. **List the years first.** Open the collection's tree (province, district, parish, volume) and write
   down the years of every volume. In that search two parishes of three had nothing for the years
   needed. The honest answer then is "not online, only the archive is left".
2. **Read the cover before you announce a lead.** A section name in a catalogue is not a parish name.
   Two promising sections turned out to be a church 60 km away and a mixed volume for the whole
   district. Frames 1-2 usually show the archive reference, the church, the parish and the years.
3. **No cover, or the volume starts in the middle?** Identify the parish by the villages in the first
   entries. This is slower and less certain, so say so in the log.
4. **Use the film number.** On FamilySearch you can limit a name search to one film and see every
   indexed entry with that name in the volume. It returned nothing on two volumes of four, and we do
   not know why. Write "not in the index", which is weaker than "not in the book".

*Tried by one person in Tver province, 1830-1910. Sent by [vl4dK](https://github.com/vl4dK):
[years](https://github.com/kravtsovd/agentic-genealogy/issues/3),
[covers](https://github.com/kravtsovd/agentic-genealogy/issues/4).*

### Cyrillic first, and check which spelling matched

On any site holding post-Soviet records, the Cyrillic spelling finds records the Latin
transliteration misses entirely. One measured series on a major service:

| Latin | hits | Cyrillic | hits |
|---|---|---|---|
| `Zhuravlev` | 0 | `Журавлёв` | 4 |
| `Melnichenko` | 0 | `Мельниченко` | 5 |

*(illustrative surnames — the effect is real and repeatable; the exact counts vary by site)*

Search both, start with Cyrillic, and after a hit **open the record and read which exact surname
matched** — then log that spelling. A search by a short stem can surface a different, longer
surname; that is a search hypothesis, never a confirmed variant.

### Describe what failed

A timeout or an HTTP 403 alone says little about the cause. Record the address, time and method tried.
Look for an authorized catalogue, public edition or second copy. Respect access and copying restrictions.
Log a blocked image separately from an index you could search. Never report a missing person from a failed request.

### Read how an inventory titles a record type before choosing a search word

Metric books are often titled by district plus a list of settlements; a church's name appears only
on other record types. Searching an inventory by the church name can return nothing when the records
are there under the district name. Walk the inventory's case titles in full before concluding a
gap — the visible list often truncates long titles with an ellipsis, and your settlement can hide
behind exactly that cut.

## Read a scan twice

1. Read the cover, section title, place, date and column headings. A catalogue section can group several parishes.
   Record the viewer's frame number and the manuscript's folio separately. Check the reverse side.
   See the [catalogue example in issue 4](https://github.com/kravtsovd/agentic-genealogy/issues/4).
2. Keep the full spread where permitted. Enlarge the row with its neighbours and the right-hand columns.
   A birth number can occur in both the male and female columns. Include the column in the locator.
3. Give a second reader the same spread, crop and locator under a neutral filename. Withhold names, OCR,
   the proposed relationship and the first answer. Save both readings before discussing them.
4. Compare letters against a nearby line in the same hand. Keep uncertain letters, alternatives and gaps.
   Record a modern spelling separately. A human checks the original before accepting the conclusion.
5. Check the closest wrong row on purpose. State whether an adult was a parent, witness or godparent.
   Keep two godparents separate unless a source actually describes their relationship.

For an independent search, let each reader list a whole section before naming a target.
Save the first transcription and its checksum. Verify the file in a separate step before
opening the comparison images. Record any headings, totals or hints already visible.
A matching checksum shows that the saved text stayed the same. It cannot show what the reader saw first.
It also cannot show that the text belongs to the right image.
Before accepting a match, reopen the row, its column heading and the entries on either side.
When reading one word in isolation, mix in other words from the same hand.
Keep the first answer, then show the surrounding sentence. If the reader misses clear examples,
give the doubtful word another reading. A confidence score cannot settle it.

**Brief for a reader**

> Transcribe the entry and its headings. Give the section, number, column, event dates and each person's role.
> Quote the words of kinship. Whose relative does each phrase name? List any other possible reading.
> Mark letters you cannot read. Which fields come from the cover or a neighbouring row?
> Save the literal text before suggesting names or identities.

**Private image inventory.** List the expected frame ids before reading. Save one JSON file next to the images.
The following fields go into [the scan checker](../tools/check_scans.py).

| Object | What to store |
|---|---|
| Inventory | `expected` (unique frame ids) and `frames` (one object per image) |
| Frame | `id`, relative `file`, `archive` including collection and volume, `frame` as text, lowercase `sha256` of the bytes, `entries` |
| Entry | unique `locator` on this frame, `independence_group` of the act, `coverage`, `decision`, `status` and `readings` |
| Reading | unique `id`, `reader`, literal `text` and `blind` (true only if no prior reading or suggested answer was seen) |

Use `read`, `partial`, `unread` or `conflict`. An unread entry has an empty list of readings.
Describe what to inspect next in `decision`. A transcription difference can be as small as spelling.
The reader decides whether it changes a claim. An extract, OCR, two readings and two scans of one act
all share a single origin.

If a reader withdraws a reading, keep it with `withdrawn: true`. Append a new reading
in the same entry with `supersedes` set to the old reading id. Say what changed in
`correction`. A second look by the same reader has `blind: false`, even on a new crop.
The report retains both in `readings` but excludes withdrawals from the counts of readers,
blind checks and differences between transcriptions.

```sh
python3 tools/check_scans.py manifest.json
python3 tools/check_scans.py manifest.json --before previous-manifest.json
```

Use `--root` for a different image directory. The first command compares the inventory to local files.
Save the accepted inventory separately. On each revision, use the second command with that earlier file.
You need only the current images. The comparison flags a replaced frame even after a checksum update.
It also flags removed frames, lost entries, moved or rewritten readings and unexplained changes in coverage.
File names and order may change. A better image gets a new id, a distinct frame description
such as `41, second scan`, new readings and the original act's origin label.
When reading an unread entry, keep its locator. You can add a column, for example
`male column, No. 8` for `No. 8`. An unrelated entry cannot stand in for the missing one.
A change of coordinates or a correction to an old locator needs human review.

**Wrong row number on the right image.** Keep the original `locator` as the key for earlier exports.
After checking the same row again, append a decision to that entry's `locator_corrections` list.
For example, a neighbouring number may show that a fold hid a digit.

```json
{
  "locator_corrections": [
    {
      "value": "female column, No. 17 (inferred)",
      "reason": "The adjacent rows are 16 and 18.",
      "reading_id": "r2"
    }
  ]
}
```

The last value gives the current address. Use `current_locator(entry)` after validation.
Keep any uncertainty in the address itself when quoting the row.
Each decision must cite a reading in this entry. The latest one needs an active reading.
If that reading is withdrawn, append another decision citing its replacement, even if the address stays the same.
To undo a change, append the earlier value again with a reason.
Use `--before` to catch a missing or rewritten decision. The checker counts amendments separately.
It rejects identical current addresses on the same frame. Compare spelling variants by hand.
A different row or image needs its own entry.

When importing readings, call `select_entry(frame, locator)` on a validated frame.
Use the exact current label, including the column. Omit it only on a frame with one entry.
Check the column against the source before writing. Save the selected entry's original
`locator` in the new reading's optional `expected_locator` field. Keep that value through later label corrections.
This catches a reading copied to a different label. It cannot catch a wrong choice at the start.
Use `--before` to detect later edits or removal of that field.

A correction always has `blind: false`. The checker also flags identical readings of two or more
words by one reader in separate entries of the same origin if both are marked blind.
A short name can trigger this check. Verify the reading order. A single word or a changed
transcription can escape it. The checker cannot establish what a reader saw or whether the
supplied list covers a whole book. Without the earlier inventory it cannot detect lost history.

The scan inventory and registry are checked separately. Carry a material disagreement into
the findings, the log and the affected link. An entry marked `conflict` in the inventory alone
does not remove a registry link from the count.

## Compare two readings by image

Pick a section and count the entries on each original image before comparing names.
Use the same unit on both passes. For instance, count each child on a shared line.
Record which side comes first. Keep the image's SHA-256 even if you show readers smaller crops.
In each pass, write the entries in page order, including blank or unreadable cells.
Use literal strings for values, including numbers. Use `null` for any uncertain cell.
Agree on a separate mark for a visibly blank box. Use an empty list for a checked empty image.
Leave out an image key when the reader missed the image.

In this example the clerk used number 4 twice. The readers differ on the second name.
Replace the example hash with the digest of the original in your checked scan manifest.

```json
{
  "columns": ["number", "name"],
  "expected": [
    {"sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "rows": 2}
  ],
  "first": {
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa": [["4", "Anna"], ["4", "Vera"]]
  },
  "second": {
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa": [["4", "Anna"], ["4", "Vara"]]
  }
}
```

Save this as `rows.json`. Run `python3 tools/check_scans.py --rows rows.json`.
`different_at` gives `[1, 2, 2]` for image 1, entry 2, column 2. Positions start at 1.
The report omits all names and hashes. It flags missing images, uncertain cells and repeated
rows within an image. Question marks, square brackets, ellipses and broken characters count as uncertain.
If either count differs, the whole image goes into `unaligned`. Reopen that image before matching rows.
Other images still get compared. Keep the original readings alongside any correction.

Exit code 1 asks for review. Code 2 means the input is invalid. Code 0 means the supplied
cells match under these checks. Two readers can make the same mistake or see the same hints.
Run the manifest check separately to verify the images. Neither check proves identity or independence.

## Which details separate two entries?

Choose the register and the order of the checks before comparing names.
Keep every row in book order, even across image boundaries.
Use one row per child. Record the image and entry number in your private notes.
Make a new input for a second reading. Keep both readings unchanged.

In this fictional example four children share a name and a birth day.
One place differs. Another place is missing. Only the first two rows
still agree on every supplied detail before we check the parent.

```json
{
  "steps": [["child", "birth"], ["place"], ["parent"]],
  "rows": [
    ["Ada", "4 May", "Mill", "Ben"],
    ["Ada", "4 May", "Mill", "Roy"],
    ["Ada", "4 May", "Hill", "Ben"],
    ["Ada", "4 May", null, "Ben"]
  ]
}
```

Save this as `repeats.json`. Run `python3 tools/check_scans.py --repeats repeats.json`.
Each step adds columns to the earlier ones. Supply each column once, in order.
Use literal strings, including the year if you compare several years.
Write `null` for an unreadable or absent cell.

| Columns used so far | Rows with values | Pairs still alike | Pairs now different | Pairs lost to missing cells |
|---|---:|---:|---:|---:|
| Child and birth | 4 | 6 | 0 | 0 |
| Add place | 3 | 1 | 2 | 3 |
| Add parent | 3 | 0 | 1 | 0 |

The check starts with every pair. Each step splits the remaining pairs into
`pairs`, `different` and `lost_to_missing`. A pair lost at one step stays out.
Here row 4 could still describe the child in row 1 or row 3.
Recheck the scan. Try a separate run that puts parent before place.

The report lists matching row numbers in `groups`, starting at 1.
A group of three means three pairs. The check preserves case, spelling and spaces.
`complete_rows` and `pairs` include literal readings with editorial marks.
`unmarked_rows` and `unmarked_pairs` leave out readings with the uncertainty marks listed above.
`missing_at` and `uncertain_at` give row and column positions. No cell values appear.

Exit code 1 calls for review if the first step finds a pair or any cell is missing or marked.
Code 2 means invalid input. Code 0 can still miss a copied entry with a spelling change.
Look for a cancellation or a note in the margin. Even a copied entry can name a different witness.
Keep both rows and the reason for counting an event once.

### When another field is still readable

Run `python3 tools/check_scans.py --partial-repeats repeats.json` on the same input.
Row 4 lacks a place. It still gives a parent.
That parent differs from row 2 and agrees with rows 1 and 3.
Read the scan again for rows 1, 3 and 4. Keep the two possible pairs separate.
Rows 1 and 3 give different places.

Choose a first step that you trust. A blank or marked cell in that step
excludes the row from comparison. Find these rows in `excluded_at`.
Inspect them separately. A later blank or marked cell leaves a question open.
Compare every other field that both rows supply.

| Step | Clear pairs | Open pairs | Newly different | Of those, with gaps |
|---|---:|---:|---:|---:|
| Child and birth | 6 | 0 | 0 | 0 |
| Add place | 1 | 3 | 2 | 0 |
| Add parent | 0 | 2 | 2 | 1 |

- `complete_rows`, `pairs` and `groups` now require clear values throughout.
  Each group has at least two rows. `at_risk` counts the rows in these groups.
  Keeping one row per group would remove `would_discard` rows.
  For four equal rows, that means three removals, even though they make six pairs.
- `open_pairs` counts pairs with a gap and no readable difference so far.
  `open_at` lists their row numbers once each. It does not group them.
- `different` counts pairs separated at this step. `different_with_gaps` is the part
  with at least one blank or marked cell so far. Those pairs stay separate.
  Initially the check compares every pair of rows outside `excluded_at`.
  Each later step starts with the previous clear and open pairs.

Both commands return positions only. Both use the same exit codes.
A difference in spelling can come from the writer or the reader.
The program leaves the decision to you and keeps every row.

### Which field do you need to read again?

Run `python3 tools/check_scans.py --omit-one repeats.json` on the same input.
Each step forms one unit, even when it has several columns.
The tool omits each unit in turn and keeps the same rows throughout.
A row with any blank or marked cell stays out of every comparison.
Check `excluded_at` and return to the partial check for those rows.

In the example, row 4 stays out. Three rows give three pairs.
Place alone separates rows 1 and 3. Parent alone separates rows 1 and 2.
Rows 2 and 3 differ in both. Read those first two differences again.
Changing the order of the steps preserves the results for each unit.

- `pairs` counts every pair among the `compared` rows.
  `same`, `one_step` and `several_steps` divide them by how many units differ.
  `groups` lists rows that agree throughout.
- `pairs_without` includes those that already agreed. The increase over `same`
  is `only_difference`. Check the rows in `affected_at` for that increase.
- A row in `depends_on` occurs in every pair that this step alone separates.
  If two rows say the same thing and a third differs in one field,
  both differences rest on that third row. If just one pair relies on the step,
  check both rows. With no such pairs the list stays empty.
  All positions start at 1.

Try this on two ages from the same register. If the writer added a fixed
number of years, the second column may add no new distinction.
That pattern alone cannot tell you how the writer obtained the figures.

Exit code 1 means a row needs review for a gap, an editorial mark,
an exact match or just one differing step. Code 2 means invalid input.
Even several differences can come from one copying error.
A zero exit code makes no claim about identity or independence.

## Check catalogue captions

One repeated spread can hide a missing spread. The total stays the same.
Check the list even if you cannot open the images yet.

Work from one volume. Build the expected list from a separate source,
such as the archive's signed count and its notes on skipped numbers.
Include both sides within your search. In this example, `v` means the back.
List each catalogue caption as a group of sides, in the order shown.
Keep a record of covers and counting notes outside the numbered sequence.
Use `null` for one unclear side only when you know the space represents one side.

```json
{
  "expected": ["5v", "6", "6v", "7", "7v", "8"],
  "captions": [["5v", "6"], ["7v", "8"], ["7v", "8"]]
}
```

Save this as `captions.json`. Run `python3 tools/check_scans.py --catalogue captions.json`.
The three captions list six sides (`listed`). Four expected labels occur (`seen`).
Positions 3 and 4 are missing. Both sides of the last spread appear twice.
All positions start at 1. The first number in each pair identifies the caption.
The second gives the position within it.

- `missing` lists expected positions with no known match.
  `minimum_missing` counts how many would still be absent if each blank could
  cover one missing label anywhere. It ignores order.
- `fits_order` asks whether filling the blanks in place could give the exact list.
  For example, use `[["5v","6"],["7v",null],[null,"8"]]`.
  Two blanks could cover both missing labels. The first `7v` still comes too early.
- `repeated_at`, `unread_at`, `outside_at` and `backwards_at` locate repeat
  labels, blanks, unexpected labels and steps back among known labels.

Code 0 means the captions match. Code 1 asks for review, including any blanks.
Code 2 means invalid input. Check the images and the notes in the volume next.
A wrong caption can make a page look lost. A repeated caption alone cannot
tell you whether two files show the same image.

## Check page order

A scan can pass its checksum even if it sits in the wrong place.
An archive might list an inserted leaf before the one it follows.
Read the page marks before testing record numbers.

Make an ordered list from the inventory or a separate reading of the volume.
Give each expected side a unique label. Include blank sides within the search.
Write `v` for the back of a leaf if you use that convention throughout.
Keep inserted letters. Give repeated marks distinct labels only when something
else fixes their positions. Keep the marks as written in your notes.

List the images in the order you received them. Take the hashes from the
checked manifest. For each image list the visible sides in reading order.
Use `null` for an unreadable side. Leave question marks, brackets and ellipses in your notes. Never fill a gap by guessing.

```json
{
  "expected": ["5v", "6", "6v", "6a", "6av", "7"],
  "frames": [
    {"sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "pages": ["5v", "6"]},
    {"sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "pages": ["6av", "7"]},
    {"sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc", "pages": ["6v", "6a"]}
  ]
}
```

Save this as `folios.json`. Run `python3 tools/check_scans.py --folios folios.json`.
The report counts all six sides. It flags `backwards_at: [[3, 1]]`.
The first side of image 3 comes before the last side of image 2.
Record why you change the reading order. Keep the original list and run both.

Positions start at 1. `missing` lists positions in the expected list with
no known match. `reused_images` groups image positions with the same hash.
The other lists use pairs of image and side positions. `repeated_at` groups
the sightings of each expected side seen more than once. Blank scans may
share identical bytes. Overlapping photographs can repeat a page. Review them
before counting people. Keep a separate list for each copy of the book.

Exit code 0 means the supplied order agrees. Code 1 asks for review.
Code 2 means the input is invalid. The command checks labels exactly.
It cannot spot a side left out of both lists or verify image files.
Run the manifest check too. A missing match may be an unreadable page.

## Does the section resume?

A title can start on the right while the old list ends on the left.
The list may continue after a summary or in another part of the book.
A complete sequence of page numbers can hide that break.

Keep the images in the order checked above. Save a first selection.
Have a second reader survey the **whole** run without seeing that selection.
Include title pages, blank sides, signatures, tables and the next title.
Use a separate observation wherever the heading or purpose changes, even on one side.
Check the place, year and section against the book. Record the evidence for each
label separately. Never fill an uncertain field from the previous page.

Save this invented survey as `sections.json`:

```json
{
  "target": ["East", 1901, "births"],
  "frames": [
    [["East", 1901, "births"], ["East", 1901, "marriages"]],
    [["East", 1901, "summary"]],
    [["East", 1901, "births"]],
    [["East", null, "births"], ["West", 1901, "births"]]
  ],
  "selected": [[1, 1], [1, 2]]
}
```

Run `python3 tools/check_scans.py --sections sections.json`. Each observation
lists the place, year and section. Use consistent labels and a year from
1 through 9999. Write `null` for each unknown field. The target needs all three.
A position gives the image number and the observation number on it, both from 1.
List each selected position once, in any order.

- `outside_at` reports `[1, 2]`. The selection includes marriages.
- `missed_at` reports `[3, 1]`. The selection skipped the later births.
- `runs` gives the first and last positions of each stretch of exact matches.
  `resumed_at` reports `[3, 1]` because a different heading intervenes.
  A gap alone splits a run but cannot establish a return.
- `unknown_out` reports `[4, 1]`. Its year needs checking. Selecting that
  position would move it to `unknown_in`. One clear difference rules a position
  out even if another field is blank. That makes exact spelling important.

Exit code 1 asks for review if the tool finds no match, a missed or extra
position, or an unresolved observation. Code 2 flags bad input. Code 0 means
the selection agrees with the supplied survey. Save both versions when you
change it. Compare the last and first entries across a break. Check the
officiants, witnesses and totals in another copy. A match cannot prove how
the pages were bound, or find an image missing from both lists.

## Check a citation on the image

A correct page number can hide a wrong citation. Two columns may use the same
numbers. One column may even repeat a number. Ask a reader to list the numbered
slots in page order before showing them the citations.

Use the original image hash from the verified manifest. For each slot write
`[column, number]`. Name the printed column, even when the text describes someone
of another sex. Keep that observation separately. Use `null` for an unreadable
cell. List both slots for a pair of twins with two numbers. Count slots from 1.
Use the same slot order in the citations. Do not count a heading.

Here a reviewer cites 9 on the right. Only the left column has a 9.
The second citation needs a row because 8 occurs twice. The third gives one.

```json
{
  "images": {
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa": {
      "complete": true,
      "rows": [["L", 7], ["R", 7], ["L", 8], ["L", 8], ["L", 9]]
    }
  },
  "references": [
    {"sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "column": "R", "number": 9},
    {"sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "column": "L", "number": 8},
    {"sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "column": "L", "number": 8, "row": 4}
  ]
}
```

Save this as `references.json`. Run `python3 tools/check_scans.py --references references.json`.
The result gives `other_column: [1]`, `ambiguous: [2]` and one match. Each list points to
citations, starting at 1. Column labels must match exactly. Use positive whole numbers.
Check suffixes and words by hand, keeping the original spelling in the transcription.

Mark an image complete only after checking every slot. A skipped page, a partial list
and a possible match hidden by unreadable cells need review. They appear under
`unknown_image`, `incomplete` and `uncertain`. With a row specified, only that slot can match.
If the pair is elsewhere on the image, check `wrong_row`. An out-of-range row also goes there.
`absent` means the supplied list lacks that number in the requested scope.
Check the source before amending the citation.

An entry can continue onto another page. Check the number on the page where
the entry starts. Cite the continuation separately for the words on that page.
Keep nearby pages as context. Never add a number to them just to make a citation pass.

Exit code 1 asks for review. Invalid input gives 2. A zero only confirms that the
addresses fit the supplied list. This check reads no images. A copied error in
both lists can pass, as can a valid citation to a different person.


## Check a numbered column

Copy each printed number in page order. Keep each year, section and
numbering column separate. Include repetitions. Put `null` for an illegible number.
For a partial run, name the actual range checked. Only include a reported total
when it covers that same range. Use the book to set the bounds.
For a mark like `8a`, keep the exact spelling in the transcription and put `null`
in the number list. Check irregular numbering by eye.

Check what the book counts. Twins can have two numbers in a single entry.
Include each number in its own column's series. Record both in the same locator
and keep one origin for the shared entry. Count a shared statement about the
godparents once. If the clerk lists four names together, preserve the order and
leave each child's pairing open unless the text resolves it.

Twins can even share a given name. Two later deaths may account for both children
without telling you which twin died first. Try swapping the two assignments.
If both still fit, report the two deaths together and leave the individual matches open.

Check the last row on one page against the first on the next. A clerk can copy an entry
twice and change one word, even a godparent's name. Look for a correction further on
or in the closing notes. If it confirms a repeat, count the event once. Keep the
disputed name open. A repeated photograph, a repeated entry and a repeated number
each need a separate decision.

Go past the annual table. Check signed corrections, inserts and the back of the last leaf.
An entry may share its number with another entry on that page. Match the correction to the
name, column, event and adjacent rows before applying it. Keep the earlier reading and link
the correction to it. A note about one child leaves the other child in the count.
When a parish spans districts, add the district rows before comparing the parish register.
Check each district separately too. A counting error in one can hide an error in another.

Save one series as `numbers.json`. This example uses five lines of a fictional register.

```json
{"first": 7, "last": 11, "numbers": [7, 8, 8, 9, 11], "total": 5}
```

Run `python3 tools/check_scans.py --numbers numbers.json`. The count agrees, but rows
2 and 3 both say 8 and there is no 10. Row positions start at 1. Missing ranges
include both endpoints. Numbers and bounds are positive integers. The optional total
can be zero. Omit `total` when unknown. This leaves `matches_total` unknown.
Every specified range expects at least one entry, so an empty list always needs review.
Record a genuinely empty section in the log. Save the file as UTF-8 JSON.

Test the position of a blank before suggesting a number. Compare these two lists
for the same range of 7 through 11. Both lack 10. Both have five rows.

- `[7, 8, 9, null, 11]` could run in order.
- `[7, null, 8, 9, 11]` cannot. No number fits between 7 and 8.
  Rows 3 and 4 fall out of place.

`can_complete_in_order` asks whether the listed rows could cover the range exactly
once in order with the visible numbers unchanged. It is independent of the reported total.
With the expected row count, `position_mismatch_at` lists the readable rows that
disagree with that order. Those positions help you inspect the page. An earlier
omission or repeat can shift several later rows. With extra or missing rows the list
is `null`. The check leaves every unread number open for review.
Run a separate command for each column. Use each option only once.

Exit code 1 asks for review. Look at the original rows and their neighbours.
Two labels can belong to one event, and two people can share one label.
Keep both transcriptions. Record the evidence for any proposed correction separately.
Exit code 0 means only that this sequence and any supplied count agree.
It cannot rule out a missing page, a repeated event or a wrongly chosen range.
Exit code 2 means the input or command could not be read.
This check runs separately from the image and history checks.

## Test one extra row

Suppose a section has five rows for four consecutive numbers. Which row could
you set aside and still match the sequence and the written counts?
Test this only for one shared sequence, with one mark per person.
Keep the original rows and use a separate file. Here is a fictional example.

```json
{"first":7,"last":10,"numbers":[7,8,8,9,10],"rows":["f","m","f","f","m"],"written":[1,3]}
```

Run `python3 tools/check_scans.py --extra-row extra.json`. Look at row positions
starting at 1. The program considers each position separately.

- `fits_order_at` gives 2 and 3. Either leaves the numbers in order.
- `fits_counts_at` gives 2 and 5. Either leaves one male and three female marks.
- `fits_both_at` gives 2. Keeping the first 8 by default would lose the wrong mark.

The two lists must have the same length, exactly one more than the inclusive
range. Use `null` for an unread number, mark or count. The counts follow
[`--tally`](#check-a-count-with-blanks). An optional `total` also applies to the
rows left in each trial. A total alone cannot tell which row to set aside.
With no written figures the last two results are `null`. An empty list means
no position fits that test. Blanks need only admit a possible reading.

Every result calls for review (exit 1). The book might contain two real
entries with the same number. Compare the neighbouring entries, the people
and the correction list. Keep any proposed change separate from the reading.

## Check a count with blanks

Can the written figures still be right? Count one complete section first.
Use the same people for the total and both columns. Run each district separately.
Two children sharing one line need two entries.

Run `python3 tools/check_scans.py --tally counts.json` on a file like this one.

```json
{"written": [3, 1], "total": 4, "rows": ["f", "f", "m", null]}
```

- Copy the male and female figures in that order. Use `null` for an unreadable figure.
  Omit `total` if the book gives no separate total.
- Copy each person's column mark in order. Use `null` where the mark is missing.
  Keep a count based on names separate.
- The four people match the total. Yet two female marks already exceed one.
  Even if the blank belonged to the male column, it could reach only two.
  The command reports `minimum`, `maximum`, and `possible: false`.
- A single blank cannot fill both columns. The command checks both figures together.
  With no written figure, `possible` is `null`. A possible count cannot identify a person.
- Exit 0 requires readable marks, both figures and agreement on a nonempty list.
  Exit 1 calls for review, including a possible count with gaps. Exit 2 means invalid input.
  Recheck the images, district boundaries and your transcription before questioning the book.

## Can the same totals come from different readings?

Consider four people and a table with three age bands. The clerk counted two,
one and one. Two people clearly belong in the first band. Either of the
others might fit the last band. Keep your original readings. Copy the band
numbers each person could fit into a separate file.

Save this example as `bands.json`. Run `python3 tools/check_scans.py --allocations bands.json`.

```json
{"written": [2, 1, 1], "rows": [[1], [1], [2, 3], [1, 2, 3]]}
```

- Use the same book, period, population and units for the rows and the written counts.
  Count people once, even when several names share a line. Each person must fit one
  column. Column numbers start at 1. Include zero counts. Do not guess missing totals.
- List each possible column once per person. An empty list means no choice fits.
  For a completely unreadable row, list every column that could still apply.
  If one change would move several people together, run each version separately.
- `max_placed` counts how many people fit without exceeding any figure.
  `possible` asks whether all the figures can be met exactly. If too few people
  were transcribed, even placing everyone can leave a gap. If some cannot
  fit, `shortage` shows a set of competing rows, their columns and the available places.
- Here `multiple` is true. Rows 3 and 4 can trade places. Row 4 cannot go in
  column 1. For each disputed row, `choices` lists the columns it can occupy
  in at least one exact solution. The choices cannot be combined freely.
  With no solution, `multiple` is null and there is no list of choices.
- Suppose there are as many people as places, but one person cannot fit.
  `one_more` lists every way a single extra option could make the counts agree.
  Pick any one of its `rows` and any one of its `columns`. Positions start at 1.
  Other people may have to move within their existing choices. `options` counts
  these row and column pairs. The original result stays `possible: false`.
  If everyone fits or no single addition can work, this field is absent.
- For example, with `{"written":[1,1,1],"rows":[[1],[1],[2,3]]}`, either of
  the first two people could be reconsidered for either of the last two bands.
  That gives four leads. The total alone cannot tell which entry to reread.
  The clerk's total itself may be wrong. Never change a row just to make it fit.
- Exchanging two people within a column does not change a count. Even a unique
  assignment does not prove the original reading or distinguish ages within a band.
  Check the image and a separate event before correcting anything.
- Exit 0 requires an exact count and one stated choice per person in a nonempty book.
  Exit 1 means review, including an exact count with disputed rows. Exit 2 means invalid input.

## Check a monthly total

Copy the totals before changing any disputed row. Count births and baptisms separately.
For a death register, count deaths and burials. Read into the adjoining month, including
the next book at the turn of a year. Keep the months in the book's own calendar.

Run `python3 tools/check_scans.py --months months.json` with a separate file.
Here is a fictional example. One child died in December and was buried in January.

```json
{
  "section": "deaths",
  "totals": {"1901-01": [1, 1]},
  "rows": [["m", "1901-01", "1901-01"], ["f", "1900-12", "1901-01"]]
}
```

- Give the written totals in male, female order for each month checked. Use `null` for a missing
  count and zero only for a known zero. Omit months outside the check.
- Include every row touching a checked month, once per child or deceased person, in page order.
  Each row gives the column (`m` or `f`) and two months as `YYYY-MM`. For `births` the order is
  birth, baptism. For `deaths` it is death, burial. Use `null` for each unreadable field.
- The example returns 1. The January burial counts agree. The deaths give one male and zero females.
  Check row 2 in `different_months_at`. Read each column even if the combined count agrees.
- The output counts the readable cells. A comparison is `null` where a gap might affect it.
  Row numbers start at 1. Check `unknown_at`, reversed dates in `backwards_at`, and rows
  entirely outside the chosen months in `outside_at`. Each needs review, as does an empty list.
- For births and deaths, check each date column separately, for example `birth_possible`
  and `baptism_possible`. A false value rules out that count even with missing column marks.
  If a month is unreadable in a date column, this test stays open for that column.
  It checks one month at a time. It cannot assign the missing marks across months.
- Exit 0 means the supplied counts agree and no row raised a warning. Exit 1 asks for review.
  Exit 2 means the command or file is invalid. Check duplicates and missing pages separately.
  A count alone cannot tell you which date the clerk used.

**If the clerk groups rows under month headings**, copy the headings separately.
For the example above, add `"headings": ["1901-01", "1901-01"]` if both rows
appear under January. Enter one month per row, in the same order. Use `null` when
the heading is unknown. Never derive these labels from the dates or the total.
Compare `heading_matches` with the two date columns. Check `different_headings_at`
even if the totals match. Two rows can trade places without changing a count.

**If the source explicitly records no rite**, leave that date null. Give
the row numbers separately in `no_rite_at`, starting at 1. For example, a clerk
may count a stillborn child in a birth register. Keep the source wording with
your private transcription. A blank cell alone does not justify this label.
The check counts the birth and the heading separately and skips the baptism.
The row still needs review. A missing day, month or sex still appears in
`unknown_at`. These two options apply to births and deaths only.

**When the book gives only a total**, enter a single number for that month.
For example, `"totals": {"1901-01": 2, "1901-02": [1, 0]}` keeps January unsplit.
Compare `death_total` and `burial_total` with `written_total` for January.
The results are `death_total_matches` and `burial_total_matches`. Births use
`birth` and `baptism` in the same way. A known month counts even if the sex is unclear.
A missing date leaves its own comparison open. A total alone leaves the groups unchecked,
so the command still asks for review.

Count physical lines separately. If one burial line serves two named twins, enter two
people and retain their shared line number in your notes. Confirm the names and dates
on the other page before applying a shared cause of death. At the fold, follow a number
written in words to the start of the next line. Read the digits there too.

**Matching totals can hide different people.** Suppose two girls were born a month apart.
Each baptism fell in the next month. January has one birth and one baptism.

```json
{
  "section": "births",
  "calendar": "gregorian",
  "totals": {"1901-01": [0, 1]},
  "rows": [["f", "1900-12-31", "1901-01-01"], ["f", "1901-01-31", "1901-02-01"]]
}
```

January's `baptism_only_at` contains row 1. Its `birth_only_at` contains row 2.
The command returns 1 whenever a row crosses a month, even when both counts match.
Death registers use `death_only_at` and `burial_only_at`. Only known month pairs
can establish a crossing. A crossing can be perfectly ordinary. Follow the people across it.

**Could the clerk have used a mix of the two dates?** Add `"mixed": true` to a
birth or death file. Keep the same `--months` command. It checks all the supplied
counts together. Use one row per person. Include both sides of a month boundary.

In this fictional book, two people died in January and were buried in February.
A third person died and was buried in January.

```json
{
  "section": "deaths",
  "totals": {"1901-01": [1, 1], "1901-02": [0, 1]},
  "rows": [["m", "1901-01", "1901-02"], ["f", "1901-01", "1901-02"], ["f", "1901-01", "1901-01"]],
  "mixed": true
}
```

Neither date column alone works. Look under `mixed`. Row 1 must count in January
(`event_required_at`). Row 2 must count in February (`rite_required_at`).
Row 3 has only one month. The lists cover only rows that cross a month.
If a row appears in `either_at`, each choice works in some solution.
Two such choices may still clash. The check uses every row exactly once.

- `possible: true` means there is at least one fit. It does not prove the clerk's rule.
- `possible: false` rules out a mix of the two months for the rows and totals supplied.
  Check copies, missing pages, entries without numbers and the written summary.
- `possible: null` lists gaps in `missing_month_at`. A heading cannot fill a missing date.
  Only a documented `no_rite_at` row can rely on the event alone.
  To test an assumption, use a separate file. Keep the original gap and record what you changed.

An unreadable column mark can count in either group. A single total constrains both
groups together. Months and groups without figures have no quota. An impossible day
still contributes its written month. The test keeps the original warnings and exit codes.

**Checking the day as well.** Add `"calendar": "gregorian"` or `"calendar": "julian"`
for the entire file of births or deaths. Use one calendar as written, with dates as
`YYYY-MM-DD`. If the day is unreadable, keep `YYYY-MM`. That row appears in `unknown_at`.
A day impossible in that calendar appears in `invalid_days_at`. Both keep the readable
month in its count. The checker can now flag a burial before a death in the same month.
It never fills in or converts dates. Without a calendar, supply months only.

## Check an age at death

Fix the candidate pairs using names and relationships before you look at the ages.
Keep any uncertain pair separate. Save the rows in a local file, in that same order.
Run `python3 tools/check_scans.py --ages ages.json`. These dates are invented.

```json
{
  "calendar": "gregorian",
  "rows": [
    {"birth": "2023-02-01", "death": "2023-04-01", "age": 2, "unit": "months"},
    {"birth": "2023-07-01", "death": "2023-08-30", "age": 2, "unit": "months"}
  ]
}
```

The first child lived 59 days and reached two calendar months.
The second lived 60 days and fell short of two calendar months.
Both ways of counting agree with one entry. They pick different entries.
Check `review_at` and the list of differences on each row. Row numbers start at one.

- Use one calendar, `julian` or `gregorian`, for the whole file. Enter full dates.
- Give the written age as a whole number and the unit as `days`, `weeks`, `months` or `years`.
  Keep the four keys in each row. Use `null` for any unknown value, including a missing unit.
  For a fraction, keep the wording in the transcript and leave the number unknown here.
- Add `baptism` or `burial` when visible. Missing optional dates skip their comparisons.
  The main count runs from birth to death. The other checks change one date at a time.
  A separate check uses 30 days per month. Each comparison reports how many pairs it could test.
- Count completed units. Birth is day zero. A week lasts seven days.
  For months and years, use the day of birth or the last day of a shorter month.
  A child born on January 31 reaches two months on March 31.
- The command returns 1 for missing required values, reversed dates or any disagreement, even in an alternative count.
  It returns 2 for invalid input. No result establishes a child's identity or the clerk's convention.

## Check the four groups of couples

Two weddings can add up correctly even when both couples are in the wrong group.
Suppose the register reports one couple marrying for the first time and one couple
remarrying. The reading below gives one previously married groom and one previously
married bride, just as expected. It puts them in different couples.

```json
{
  "section": "weddings",
  "totals": {"1901-03": [1, 0, 0, 1]},
  "rows": [
    ["1901-03", "first", "repeat"],
    ["1901-03", "repeat", "first"]
  ]
}
```

Use `python3 tools/check_scans.py --months months.json`. Enter one row per marriage
with the month, groom and bride in that order. Use the categories only if the book
supports them. Preserve the exact words and marriage number in the transcription.
When the book gives four counts, enter them in this order.

1. Both marry for the first time.
2. Only the groom has married before.
3. Only the bride has married before.
4. Both have married before.

Here `pairs_match` is true and all four entries in `group_matches` are false.
Use `null` for an unknown month, status or count. A row with a known month still counts
toward `pairs`. Only rows with two clear statuses and a known month enter `groups`.
The affected comparisons return `null`. A missing row list entry cannot be detected
if another row replaces it. Compare the names and record numbers too.

If the clerk counted only weddings, enter the number of couples.
For example, `"totals": {"1901-03": 2}` checks two weddings, even when a spouse's
earlier status is missing. `pairs_match` compares the count with `written_total`.
All four group comparisons stay open. Never enter the number of spouses as the number of pairs.

Exit 0 means the supplied counts match. Exit 1 means review, including unread cells,
rows outside the listed months or an empty list. Exit 2 means invalid input.
Keep corrections separate. A count can flag a possible remarriage. It cannot tell
you the previous spouse's name or distinguish a second marriage from a third.

## Can the proposed pairs coexist?

One child's birth can fit two death records when checked separately. It cannot explain both.
Check the end of the previous volume and the start of the next one before choosing.
Keep an unpaired record open. A missing page, a namesake or a copying error could explain it.

Use this check only for lists where each item can match at most one item on the other side.
Count twins separately. Resolve duplicate copies first, or compare the different scenarios separately.
Do not use this rule for repeat appearances, such as several children of one parent.

Number the rows in each list from 1. Keep a local key from each row to its original entry.
Include rows without a candidate in the counts. Give each proposed pair once, left position first.
In this fictional example, two births both fit the first death. A third birth fits the other two deaths.

```json
{"left_rows": 3, "right_rows": 3, "candidates": [[1,1], [2,1], [3,2], [3,3]]}
```

Save this as `pairs.json` and run `python3 tools/check_scans.py --pairs pairs.json`.
Every row has a candidate. Only two pairs can coexist (`max_pairs`).
At least one row on each side stays open (`min_unpaired_left` and `min_unpaired_right`).
`multiple_maxima` is true because several choices give that same count.
The two `*_multiple_at` lists locate competing rows. The `*_without_candidate` counts include only rows with no option.

Exit code 1 asks for review if any row has zero or several options, or a list is empty.
Exit code 2 signals invalid input. Exit code 0 means only that the supplied choices pair every row exactly once.
Even a unique way to pair everyone cannot prove identity. The tool never chooses a relative.

### What changes if you accept one disputed pair?

Suppose two births fit the first death. Only the first birth fits the second death.
Someone proposes that the first birth and the first death describe the same child.
Put that proposal in `test_pair` and use the same command.

```json
{"left_rows": 2, "right_rows": 2, "candidates": [[1,1], [2,1], [1,2]], "test_pair": [1,1]}
```

- `test_pair.max_with` is 1. Accepting the proposal uses both first rows. The two remaining rows cannot go together.
- `test_pair.max_without` is 2. Excluding that proposal leaves two possible pairs that can coexist.

Recheck the entries that compete for the same rows. A missing birth could make the smaller count correct.
Equal counts mean the number of pairs cannot settle the question.

The pair must appear in at least one candidate list. With two lists, check the same fields under `second` and `shared`.
Where the list omits the pair, `max_with` is `null`. Testing a pair leaves the candidates and exit code unchanged.

### Compare the actual pairs

A household can have different numbers on facing pages. An extra entry on one side changes the gap.
Keep each original number. Identify continuations first. Check that both sides allow one group per household.
If a family splits into separate groups, stop and examine the page before using this check.

Fix the full lists in page order. Keep unmatched rows and rows without a number.
Ask another reader to cover the numbers and use names and kinship words.
Record both proposals against the same positions. Never renumber after removing unmatched rows.
Store the evidence for each choice privately.

In this fictional example, both proposals cover three households exactly once.

```json
{"left_rows": 3, "right_rows": 3,
 "candidates": [[1,1], [2,2], [3,3]],
 "second_candidates": [[1,1], [2,3], [3,2]]}
```

Run the same `--pairs` command. The two proposals each allow three pairs.
The largest set they have in common contains one pair (`shared.max_pairs`).
`only_first` and `only_second` locate the differences. The `second` report checks the second list on its own.
The tool compares every proposed pair, including alternatives outside the largest match.
With the optional second list, any difference also gives exit code 1. List order does not matter.
A shared error can still pass. Reopen the source and check each disputed row on both sides.

**Check each column separately.** A clerk can swap just the witnesses of two marriages.
Use the same three rows above. Suppose the ministers line up as in `candidates`.
A note beside each group of witnesses points to a marriage number as in `second_candidates`.
Both lists look complete. Reopen the two notes and follow each to its numbered row.
Keep the ministers in place. Record the two witness links separately, with the exact words
and a location for each note. A witness can serve many times. Here the unit is one group
of witnesses on the page, even if someone appears in both groups.

## Check the route before ordering

For example, the [Sverdlovsk archive's rules](https://gaso-ural.ru/uslugi/platnye/) describe a request
about one event in one year. The archive declines these requests from individuals by email.
It bills the search and the answer separately. Its [copy form](https://gaso-ural.ru/zaprosy/zsd/)
requires the collection, inventory, volume and folio. Check the current rules before each order.
Someone else's price, turnaround or successful email describes their particular case.

## The public bases

| Base | Holds | Note |
|---|---|---|
| **FamilySearch** | church books, civil records worldwide | free account to view many images; huge but uneven for the ex-USSR |
| **MyHeritage / Ancestry / 23andMe** | trees and DNA matches | Cyrillic-first; trees are user-made, treat as leads |
| **GEDmatch** | cross-service DNA, segment tools | the place to compare segments pairwise |
| **Yandex Archive** (`ya.ru/archive`) | digitized Russian archive cases and OCR | record separately whether you read an index, machine text or a scan. See the [service terms](https://yandex.ru/legal/archive/ru/) |
| **OBD Memorial / Pamyat Naroda / 1418museum.ru** | WWII service, loss, award, and POW records | award cards often carry a home address and relatives |
| **Repression and deportation lists** (regional "memorial" books) | arrests, sentences, rehabilitation | names a person to a place and year with precision |
| **Regional state archives** (oblast/krai) | the actual parish and civil books | often a paid desk or a formal request; this is where a hired archivist helps |
| **National portals** (e.g. `egov.kz`) | civil-registry requests in some countries | a formal route when an archive will not answer email |

## Traps measured in the field

- **Yandex Archive pagination turns with `&pageNum=2`** — `&page=` and `&p=` are silently ignored,
  so negatives written off "the first page" may have missed everything after result 10.
- **`&searchArea=title` is ignored** on that service too; a search never restricts itself to headings.
  To read a whole inventory's headings, walk the catalog pages and take each case's full long name
  from the page's embedded data, because the visible list truncates.
- **A machine reading** can point to an entry. Check the original and follow the
  [two readings](#read-a-scan-twice) above before relying on it.
- **An extract is not the act.** A full act carries columns an extract drops. A record held only as a
  database card or an extract is not finished.

## A note for agents without a browser

Many of the richest archives are behind a robot check or need a human to turn a page. That is not a
dead end — it is a `blocked` entry with a precise "what it needs" (a sign-in, a paid order, a browser),
handed to a human. Honest `blocked` beats a false `nothing`.

---

*Knows a source we miss, or a price or link that changed? Add or correct it in [`sources/`](../sources/). Do the method another way? [Add your case](../CONTRIBUTING.md).*
