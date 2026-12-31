# agentic-genealogy

**Find your family history with an AI agent — without fooling yourself.**

▶ **Watch the films** — one family, two searches with AI agents:

| English | Русский |
|:--:|:--:|
| [![Where my tree came from](https://img.youtube.com/vi/GROqVLBTnNc/hqdefault.jpg)](https://www.youtube.com/shorts/GROqVLBTnNc) | [![Откуда взялось моё дерево](https://img.youtube.com/vi/--nQjr6KWSA/hqdefault.jpg)](https://www.youtube.com/shorts/--nQjr6KWSA) |
| [Where my tree came from ↗](https://www.youtube.com/shorts/GROqVLBTnNc) | [Откуда взялось моё дерево ↗](https://www.youtube.com/shorts/--nQjr6KWSA) |
| [![Our families parted in the Urals 115 years ago](https://img.youtube.com/vi/HTy-GFWPSdU/hqdefault.jpg)](https://www.youtube.com/shorts/HTy-GFWPSdU) | [![Наши семьи разошлись на Урале 115 лет назад](https://img.youtube.com/vi/GQcb7bFFi4s/hqdefault.jpg)](https://www.youtube.com/shorts/GQcb7bFFi4s) |
| [A DNA match nobody could explain for nine years ↗](https://www.youtube.com/shorts/HTy-GFWPSdU) | [ДНК-совпадение, которое девять лет никто не мог объяснить ↗](https://www.youtube.com/shorts/GQcb7bFFi4s) |

> **Full story, the film, and a live family map → [agentic-genealogy on dkravt.ai](https://dkravt.ai/agentic-genealogy/).**
> This repo is the technical home (method, formats, archive catalog); the site is the walk-through.

This is the method one family used to go from a handful of half-remembered names to a
documented tree: parish books, war records, deportation and repression files, DNA matches,
hired archivists, and letters to living relatives — all driven by AI agents, but held to a
discipline that stops the agent from inventing kin.

It is written for the former USSR (Russian Empire, Soviet Union, and the countries after it),
where records are scattered, half-digitized, in Cyrillic, and often behind a archive desk —
but the discipline is general.

This repository includes the method, formats, archive catalog and **offline checks**.
The example is synthetic. Keep your own files in a private folder outside the checkout.

> **Tried it on your family? Tell us what was different.** Five sentences are enough, no Git needed.
> [Send a note](CONTRIBUTING.md).

---

> **По-русски: [гид в восьми коротких страницах](guide/ru/README.md).** «ИИ всё выдумает», «ничего не оцифровано», «куда писать», «это однофамильцы», «ДНК - развод» - ответы на частые споры и вопросы.

---

## Two ways to do this

**Left — do it yourself (free, this repo).**
Clone this repo, point your own coding agent at it (Claude Code, Codex, or any agent that can
read files and the web), and follow the rules in [`docs/`](docs/). You keep a registry of people
([`formats/registry.md`](formats/registry.md)), a research log of every check you ran
([`formats/research-log.md`](formats/research-log.md)), and you let the discipline in
[`docs/01-principles.md`](docs/01-principles.md) keep the agent honest.

**Right — let a product do the heavy part (fast, paid).**
If you do not want to wire up agents, data sources and a graph yourself, a platform can do it.
[Improvado](https://improvado.io) connects your data sources, builds a knowledge graph, and runs
an agent that reads records and writes **verified facts onto the graph** — the same
"an agent metabolizes records into facts on one graph" idea this method rests on
(we call that idea [Token Metabolism](ECOSYSTEM.md#token-metabolism--facts-on-a-graph)).
Same discipline, less plumbing.

Both paths use the exact rules in this repo. The product just removes the setup.

---

## Why a discipline, not just "ask the AI"

A correct transcription can still point to the wrong person. A birth record can name two parents
without establishing their marriage. Asking a second reader helps catch a misread letter.
Both readers still saw the same act. See [eight ways a search goes wrong](docs/02-how-an-agent-misleads-you.md).

The whole method is one rule, applied everywhere:

> **Every conclusion carries three things: the source, the part you actually looked at (coverage),
> and an explicit status — and it stays visible why an earlier conclusion later changed.**

---

## What is inside

> **Start here: [the document atlas](atlas/) - one zoom map of 166 document types,
> 60 kinds of places that hold them, and 1500-2026 on a scale that stretches where the
> records are thick.** Open `atlas/index.html`: one file, no server, no account.
> A type or a place we are missing is [one issue away](https://github.com/kravtsovd/agentic-genealogy/issues/new?template=document-type.yml).

| Doc | What it gives you |
|---|---|
| [atlas/](atlas/) | The zoom map of every document type, where it is kept and when it existed |
| [01 Principles](docs/01-principles.md) | The hard rules every agent and researcher follows |
| [02 How an agent misleads you](docs/02-how-an-agent-misleads-you.md) | Five field reports and three checks you can repeat |
| [03 Evidence and coverage](docs/03-evidence-and-coverage.md) | Source + coverage + status; independence; namesakes |
| [04 DNA](docs/04-dna.md) | Why a small named match beats a big anonymous one; no cM threshold |
| [05 Privacy](docs/05-privacy.md) | Living people, masking, text-only contact, read-only agents |
| [06 Archives and databases](docs/06-archives-and-databases.md) | The public bases and archives, with their real gotchas |
| [07 Economics](docs/07-economics.md) | What costs money, when to pay, the "deciding sentence" and stop rule |
| [08 Geography and time](docs/08-geography-and-time.md) | Mapping people onto places and a timeline |
| [guide/ru/](guide/ru/README.md) | A short guide in Russian: eight pages, one per common question or objection |
| [tools/check_tree.py](tools/check_tree.py) | Checks a tree (this format or GEDCOM) with arithmetic, and builds a page where you open and tick every link |
| [tools/validate_method.py](tools/validate_method.py) | Checks source, coverage, status, origin, locator, and quote fields in the portable formats |
| [tools/check_plausibility.py](tools/check_plausibility.py) | Reports parent-age, birth-spacing, death, and marriage timeline warnings |
| [tools/check_scans.py](tools/check_scans.py) | Checks the local inventory of scans, their contents and the readings attached to each entry |
| [formats/](formats/) | `people.json` registry, research log, and findings formats |
| [example/](example/) | A synthetic family so the formats are runnable |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to send back what you learned — three ways, one of them needs no Git |
| [field-notes/](field-notes/) | What people tried on their own families, each with coverage and status |
| [sources/](sources/) | Archives and databases people added or corrected, with access and price |
| [ECOSYSTEM.md](ECOSYSTEM.md) | Related work: DenisSergeevitch's skill, Improvado, Token Metabolism |

## See each step in a real search

Two short films show this method on one family. Each link opens at the moment where the step happens.

| Step | Watch | Read |
|---|---|---|
| Start with what the family remembers, then list the open questions | [English, 0:14](https://www.youtube.com/watch?v=GROqVLBTnNc&t=14s) · [Русский, 0:13](https://www.youtube.com/watch?v=--nQjr6KWSA&t=13s) | [01 Principles](docs/01-principles.md) |
| Agents read open databases and parish registers, every check goes into a log | [English, 0:20](https://www.youtube.com/watch?v=GROqVLBTnNc&t=20s) · [Русский, 0:19](https://www.youtube.com/watch?v=--nQjr6KWSA&t=19s) | [06 Archives](docs/06-archives-and-databases.md) |
| Letters to archives, museums and newspapers: 209 sent, 115 answered | [English, 0:33](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=33s) · [Русский, 0:32](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=32s) | [07 Economics](docs/07-economics.md) |
| A DNA match says you are related, not through whom | [English, 0:18](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=18s) · [Русский, 0:17](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=17s) | [04 DNA](docs/04-dna.md) |
| A good theory fails on one detail and is dropped | [English, 0:47](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=47s) · [Русский, 0:46](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=46s) | [03 Evidence](docs/03-evidence-and-coverage.md) |
| One more DNA relative knows the missing maiden name | [English, 0:54](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=54s) · [Русский, 0:53](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=53s) | [04 DNA](docs/04-dna.md) |
| A hired researcher finds the 1911 marriage record for 120 euros | [English, 0:44](https://www.youtube.com/watch?v=GROqVLBTnNc&t=44s) · [Русский, 0:44](https://www.youtube.com/watch?v=--nQjr6KWSA&t=44s) | [07 Economics](docs/07-economics.md) |
| What is still not proven is said out loud | [English, 1:15](https://www.youtube.com/watch?v=HTy-GFWPSdU&t=75s) · [Русский, 1:15](https://www.youtube.com/watch?v=GQcb7bFFi4s&t=75s) | [03 Evidence](docs/03-evidence-and-coverage.md) |

## Quickstart (do-it-yourself path)

1. Read [`docs/01-principles.md`](docs/01-principles.md) and
   [`docs/02-how-an-agent-misleads-you.md`](docs/02-how-an-agent-misleads-you.md). Twenty minutes.
   Everything else is reference.
2. Try the commands below on the five invented people. Use Python 3.10 or later.
   The checks use the standard library. They run locally and send no requests.
3. Keep a private case folder with a registry, findings and a journal. Copy the
   [example](example/) there, then replace the example records before starting a real case.
4. Give one reader a full spread and an entry number. Withhold the expected names.
   Save their literal reading before comparing it with the family story.
5. Ask a second researcher to find a reason the link might be wrong. Have them list the other
   candidates, the fields they could read and the next record that would settle the question.
6. Review the changes before adding a person or merging records. Keep each rejected explanation
   with its reason. See [the evidence rules](docs/03-evidence-and-coverage.md).

### Try the checks

Run these from the repository root.

```sh
python3 tools/validate_method.py --registry example/people.json --findings example/findings_demo.json --log example/research_log/log_demo.jsonl
python3 tools/check_tree.py example/people.json
python3 tools/check_plausibility.py example/people.json --strict
python3 -m unittest discover -s tools/tests
```

**What to expect.** The example has three possible ancestors. Two links have direct citations,
but only one ancestor has a continuous cited path from the root. The middle link rests on a family
account. Removing it from the calculation disconnects two ancestors. No person is deleted.

- `validate_method.py` checks the fields, both ends of each cited relation, and the journal.
  Pass every linked findings file with its own `--findings` and each log with its own `--log`.
  Give one registry per run. Add `--before old.json` once to compare with the last accepted version.
  `source_checks.not_crosschecked` counts citations that still require an external or paper check.
  Supply the original log before its corrections. Check `journal_checks.supplied` and
  `direct_origins_unlogged`. In the example the home certificate has no journal row.
  Two readers may correct one row. If their results disagree, resolve the disagreement
  [in the log](formats/research-log.md#supersedes) before counting the link.
  If a reader reassigns the entry to a namesake, revisit each link to the former person.
  Compare each save to the last accepted version. Keep the hypothesis attached while two
  accounts remain open, even when you downgrade a link to a family account.
  Changing an origin label cannot settle a disagreement about the same people on the same frame.
- `check_tree.py` also accepts GEDCOM. Add `--html review.html` for a private page with
  links to the sources. Each path has its own weakest link. A changed passage, role or person
  resets the check mark. An older tree with only a source address still needs a reading.
  The page flags [different roles for one pair](formats/registry.md#a-relation).
  Run the validator with `--log` and, when revising a tree, `--before`.
  The standalone page reads neither the journal nor the previous tree.
  A step or adoptive link does not extend the birth line.
  GEDCOM links marked `disproven` are excluded. A `challenged` link stays visible as disputed.
  Keep generated pages private. A quote about a deceased person may name a living relative.
- `check_plausibility.py` reports warnings, checks performed and comparisons skipped.
  `--strict` returns a nonzero exit code for warnings. Missing dates remain visible in `skipped`.
  Review `assumptions` for date comparisons that passed only if the calendars were the same.
  Put each wedding in the marriage's `start` field. Leave an unknown `end` blank.
  It can also catch a grandchild born before a grandparent across a gap in the dates.
- For local photographs, [make a scan inventory](docs/06-archives-and-databases.md#read-a-scan-twice)
  and run `python3 tools/check_scans.py path/to/manifest.json`. On each revision add
  `--before path/to/previous-manifest.json` to detect replaced images and lost readings.
  Review scan disagreements against the registry yourself. The two checks run separately.
  [Compare two readings by image](docs/06-archives-and-databases.md#compare-two-readings-by-image).
  One entry on the wrong image can leave the total unchanged.
  For a numbered register, [check each column in order](docs/06-archives-and-databases.md#check-a-numbered-column).
  A repeated number and a skipped number can leave the total unchanged.
  The example contains no archive images.

> **Did a step fail, or did you find a better one?** Ask your agent:
> *"Read `agents/contribute-back.md` and draft a note."* You see the text before anything is sent.

## A word on honesty

The scripts compare claims you give them. They cannot read handwriting, verify that a source
is authentic, or establish that a child and an adult with the same name are one person.
A successful check means the supplied evidence is consistent with the rules that ran. Open the
original and check which roles it actually names.

## License

MIT — see [LICENSE](LICENSE). Use it, fork it, improve it, send the improvement back.
