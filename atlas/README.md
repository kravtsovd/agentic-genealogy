# The document atlas

**One zoom map of every document a family leaves behind.** Open
[`index.html`](index.html) in a browser - one file, no server, works offline.

Three bands, one canvas. Zoom with the wheel or two fingers; nothing moves under
your hands.

| Band | What you see | What the zoom gives you |
|---|---|---|
| **What was written down** | document types in seven groups | the sample page, what the document says about a person, how to ask for it |
| **Where it is kept** | kinds of places, from the family box to Arolsen | every type that place holds, and the link to its search |
| **When it existed** | 1500-2026, one bar per type | a year is as wide as the number of types alive in it, so the crowded decades are wide |

Select a document and curves run to its places and to its years. Filter by
country, by access or by search; click a year to keep only what existed then.
The content reads in Russian or English (the `RU`/`EN` button); the interface is
English.

Colour is access, not quality: green free, amber paid, blue ask an archive,
violet relatives with proof, pink a state portal, red closed, dark green at home.

## The data

Three files under [`data/`](data/), plain JSON, one record per document type or
place. [`build/build.py`](build/build.py) checks them and writes `index.html`.

```bash
python3 atlas/build/build.py --check   # validate the data
python3 atlas/build/build.py           # rebuild index.html
```

Every document carries both languages, the years it existed, the countries, how
open it is, the places that hold it and one line of advice. A sample page is a
freely licensed image from Wikimedia Commons, credited on the card.

Your own progress is a private overlay the public data never sees:

```bash
python3 atlas/build/build.py --own ../my-search.json --out ../my-map.html
```

```json
{"own": {"revision": {"s": "found", "t": {"ru": "...", "en": "..."}}},
 "next": [{"d": "rkk_index", "t": {"ru": "...", "en": "..."}}]}
```

`s` is one of `found`, `nothing` (searched, nothing yet), `wait` (a letter is
out), `todo` (not tried), `na` (not for this family). The map then colours by
your progress and shows a "Next to try" list. Keep that file out of Git.

## Add what you know

This map is written for the former Russian Empire and the Soviet Union, where
the records are scattered and half of them are not online. It is thinner
elsewhere, and every country is missing something.

- A type we do not have, or a place that holds one: open an
  [issue](https://github.com/kravtsovd/agentic-genealogy/issues/new?template=document-type.yml).
  Five sentences are enough; you do not need Git.
- A correction (wrong years, an archive that moved, a link that died): the same
  issue form, or a pull request on `data/`.
- Say where you saw it. A link to the archive page or the law beats a memory.

## What it is built on

Checked against the sources below in December 2026; mistakes here are ours.

- [GenWiki Quellengattung](https://wiki.genealogy.net/Kategorie:Quellengattung) - German source genres.
- [FamilySearch Wiki](https://www.familysearch.org/en/wiki/) country guides and record finders (CC BY-SA).
- [Arolsen e-Guide](https://eguide.arolsen-archives.org/en/liste) - 74 Nazi-era and displaced-person forms, each explained.
- [The National Archives research guides](https://www.nationalarchives.gov.uk/help-with-your-research/research-guides/) (UK, OGL v3) and [NARA genealogy topics](https://www.archives.gov/research/genealogy/topics) (US).
- Sample images: Wikimedia Commons, each credited with its licence on the card.

We looked for an open map that joins type, place and time, and found none: the
nearest is a paid British poster. The Soviet and post-Soviet branch here seems
to be the first open list of its kind. Prove us wrong in an issue.
