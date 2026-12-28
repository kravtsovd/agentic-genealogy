# 06 — Archives and databases

Where the records are, and the traps that waste a search. This catalog is for the former USSR.
Everything here is a public source; none of it needs a paid account to *search* (opening some scans
does — that is a human decision, see [05 — Privacy](05-privacy.md)).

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

### A 403 is not a country block

An automated fetch is often refused where an ordinary browser opens the same file. Try, in order:
a browser-like user agent, plain `http`, then the Internet Archive copy
(`https://web.archive.org/web/<address>`). Only then log it — and if you never tried a browser,
log it as "not checked in a browser", not `blocked`.

### Read how an inventory titles a record type before choosing a search word

Metric books are often titled by district plus a list of settlements; a church's name appears only
on other record types. Searching an inventory by the church name can return nothing when the records
are there under the district name. Walk the inventory's case titles in full before concluding a
gap — the visible list often truncates long titles with an ellipsis, and your settlement can hide
behind exactly that cut.

## The public bases

| Base | Holds | Note |
|---|---|---|
| **FamilySearch** | church books, civil records worldwide | free account to view many images; huge but uneven for the ex-USSR |
| **MyHeritage / Ancestry / 23andMe** | trees and DNA matches | Cyrillic-first; trees are user-made, treat as leads |
| **GEDmatch** | cross-service DNA, segment tools | the place to compare segments pairwise |
| **Yandex Archive** (`ya.ru/archive`) | digitized Russian archive cases, OCR'd | **the recognized text is free to read**; opening a frame image asks for an account |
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
- **Russian/Kazakh/Belarusian/Ukrainian archive sites** often refuse robots or serve only over plain
  `http`. Expect to try the three fallbacks above.
- **Handwritten scans** (19th-century Russian cursive) need a vision OCR pass and then a human read.
  Keep the literal reading apart from the modern normalized form.
- **An extract is not the act.** A full act carries columns an extract drops. A record held only as a
  database card or an extract is not finished.

## A note for agents without a browser

Many of the richest archives are behind a robot check or need a human to turn a page. That is not a
dead end — it is a `blocked` entry with a precise "what it needs" (a sign-in, a paid order, a browser),
handed to a human. Honest `blocked` beats a false `nothing`.

---

*Knows a source we miss, or a price or link that changed? Add or correct it in [`sources/`](../sources/). Do the method another way? [Add your case](../CONTRIBUTING.md).*
