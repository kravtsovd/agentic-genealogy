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

This repository is the **method, the data formats, and the archive catalog**. It contains
**no family data** — only a small synthetic example so you can run it.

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

An agent that researches your family will, left alone, make a find sound bigger than it was,
hand you a big table instead of a result, mistake a spelling coincidence for kinship, and quietly
fail to tell you how much of a source it actually read. These are not hypotheticals — they are the
five real failures catalogued in
[`docs/02-how-an-agent-misleads-you.md`](docs/02-how-an-agent-misleads-you.md).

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
| [02 How an agent misleads you](docs/02-how-an-agent-misleads-you.md) | The five real failures, and the check against each |
| [03 Evidence and coverage](docs/03-evidence-and-coverage.md) | Source + coverage + status; independence; namesakes |
| [04 DNA](docs/04-dna.md) | Why a small named match beats a big anonymous one; no cM threshold |
| [05 Privacy](docs/05-privacy.md) | Living people, masking, text-only contact, read-only agents |
| [06 Archives and databases](docs/06-archives-and-databases.md) | The public bases and archives, with their real gotchas |
| [07 Economics](docs/07-economics.md) | What costs money, when to pay, the "deciding sentence" and stop rule |
| [08 Geography and time](docs/08-geography-and-time.md) | Mapping people onto places and a timeline |
| [guide/ru/](guide/ru/README.md) | A short guide in Russian: eight pages, one per common question or objection |
| [tools/check_tree.py](tools/check_tree.py) | Checks a tree (this format or GEDCOM) with arithmetic, and builds a page where you open and tick every link |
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
2. Copy [`example/people.json`](example/people.json) to your own case folder **outside this repo**
   and replace the synthetic family with the two or three people you are sure of.
3. Give your agent this repo and the task: *"Research person X. Follow every rule in docs/.
   Log every check in the research-log format. Never state kinship on one source."*
4. Read back the log. If a conclusion has no coverage, it is not a conclusion yet.
5. Let code check the arithmetic, then check the rest with your own eyes:
   `python3 tools/check_tree.py people.json --html review.html`. It finds parents who are too young, births after a death,
   patronymics that do not match, and links without a source. The page shows each link of the chain with its quote and address.
   It works with a GEDCOM file too. It finds the impossible; it does not prove kinship.

> **Did a step fail, or did you find a better one?** Ask your agent:
> *"Read `agents/contribute-back.md` and draft a note."* You see the text before anything is sent.

## A word on honesty

This method exists because an AI agent is a fast, tireless researcher that is also a confident liar
when you let it be. The rules here are the scar tissue: each one comes from a real way an agent, or a
human in a hurry, got a family tree wrong. Keep them and the agent becomes trustworthy. Drop them and
you will build a beautiful tree of people who were never related.

## License

MIT — see [LICENSE](LICENSE). Use it, fork it, improve it, send the improvement back.
