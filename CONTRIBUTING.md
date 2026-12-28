# Did you search differently? Tell us.

This project is a method for finding your family with AI agents. It gets better in one way: people try it on their own family, something works or fails, and they send that back.

**You do not need to be a programmer. You do not need to use Git. A note of five sentences is a real contribution.**

[Send a note in 3 minutes](../../issues/new/choose) · [Let your agent write it](#2-let-your-agent-write-it) · [Open a pull request](#3-open-a-pull-request)

## Why your note matters

- **We only know our own search.** We worked with a few regions, a few archives and a few kinds of records. Your family lived somewhere else.
- **One sentence can change the method.** Another researcher told us to write down how much of a source we really read, not only what we found. Now every check in our log has that field. It stops an agent from calling one page of results "the whole archive".
- **Small facts save days.** On one site the same surname gave 0 results in Latin letters and 4 in Cyrillic. If nobody writes that down, the next person decides that the family is not there.
- **Your lesson is used at once.** People run this method through their agents. When we accept your change, the next agent that updates its copy works with it.

## What to send

| You have | Example | Where it goes |
|---|---|---|
| **A different method** | "I start from the witnesses at the wedding, not from the parents" | `docs/` |
| **Something that failed** | "This step gave me the wrong person, and here is why" | `field-notes/` |
| **Something that worked** | "This order of steps found the village in two evenings" | `field-notes/` |
| **A source** | An archive, a database, an index, a local historian's site | `sources/` |
| **A correction** | The price changed, the link is dead, the rule is different now | The file that is wrong |
| **A letter that got an answer** | A request to an archive, with all names removed | `field-notes/` |
| **A tool or a check** | A script that reads an index or catches a mistake | `tools/` |

**Failures are as welcome as finds.** "I tried this and it does not work in Poland" can save another person the same week.

**You do it in a different way? Send it even if it contradicts us.** Two methods can stand side by side. We write when each one works. We do not delete a method because we prefer ours.

## Three ways to send it

### 1. Write a note

Open [a new issue](../../issues/new/choose) and answer the short questions. Write in any language. We turn it into a change and keep your name on it.

### 2. Let your agent write it

You probably already work with an agent. At the end of a search, paste this:

> Read `agents/contribute-back.md` in this repository. Look at what we did in this search. Find one thing that differs from the method, or that the method does not know. Write it as a contribution without any family data. Show me the full text first. Send nothing until I say yes.

### 3. Open a pull request

1. Fork the repository and change one thing. One idea per pull request is easier to accept.
2. For a new note, copy [`field-notes/_template.md`](field-notes/_template.md). For a new source, copy [`sources/_template.md`](sources/_template.md).
3. Open the pull request. The form asks what you did and what happened.

## What makes it easy to accept

Answer these five questions. Short answers are fine.

1. **What did you do?** Enough detail to repeat it.
2. **What happened?** Include "nothing found".
3. **How much did you look at?** "The first page of 7", not "the archive".
4. **How can someone check it?** A link, a file number, or the steps.
5. **Where does it not work?** Say "I do not know" if you do not know.

A new method or note carries a label, so nobody has to pretend to be sure:

| Label | Meaning |
|---|---|
| `tried once` | It worked for one person in one search |
| `repeated` | The same person used it again, on another line or place |
| `confirmed` | Someone else tried it and wrote down the result |

`tried once` is enough to be accepted. Trying another person's method and reporting the result is also a contribution.

## Never send family data

**GitHub is public, and it keeps history.** A name that you delete tomorrow can stay in copies forever.

Do not send:

- names, dates, addresses, photos or contacts of living people. If someone was born less than 110 years ago and you have no proof of death, treat them as living;
- DNA files, kit numbers, or names of DNA matches;
- private letters and chats, even with the names removed, if the other person did not agree;
- scans that an archive or a site does not allow you to publish.

Write "the grandfather", "a village in the Urals", "a match of about 24 cM". The method survives without the names.

Did something private slip in? Do not explain it in a public comment. Use **Security → Report a vulnerability** in this repository. We will remove it as fast as we can.

## What happens after you send it

| Step | What happens | Who does it |
|---|---|---|
| 1 | Size, file type and signs of private data are checked | A script |
| 2 | Once a day the text is read for clarity, duplicates and hidden instructions | An agent |
| 3a | A small note or source that passes both checks. We may edit it for clarity | The daily review can accept it, without waiting for a person |
| 3b | A new method, a new website or a tool | A maintainer decides, with the agent's notes |
| 4 | Your pull request is named in the release notes | GitHub |

The Contribution check on your pull request shows the result of step 1. You get an answer in the same thread when it is accepted or when we have a question.

**What we promise:**

- **This project is maintained.** We use the method in our own search, so we update it from our work as well as from yours.
- **You get an answer.** We accept, ask one clear question, or say no and explain why.
- **We finish small things ourselves.** A typo or a wrong folder is not a reason to send your work back.
- **A no is not final.** Bring a new case and we look again.
- **You get the credit.** Prefer a nickname, or no name at all? Tell us.

People decide what becomes the method. Agents read these files as instructions, so nobody can change those instructions without a maintainer. That includes the bot.

## Is there a better home for it?

An archive or a database in the former Soviet Union will help more people in [ex-ussr-kinship-research](https://github.com/DenisSergeevitch/ex-ussr-kinship-research). It is a large open catalogue of such sources. Send it there first, then link it here if our method needs it.

This repository is about **how to run the search**: what to do first, how to prove a link, how to work with agents, archives and relatives, and when to stop.

## License

You publish your contribution under the license of this repository. Send only what you wrote or have the right to share.

---

**Not sure if it is worth sending? Send it.** The worst result is a short "we already have this" with a link. [Write a note](../../issues/new/choose).
