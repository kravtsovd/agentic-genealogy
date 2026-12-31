# How we keep this project alive

For maintainers and their agents. Contributors need only [CONTRIBUTING.md](CONTRIBUTING.md).

**The rule:** answer fast, accept small things, and let people decide what agents will read as instructions.

A project close to ours shows that this works. [ex-ussr-kinship-research](https://github.com/DenisSergeevitch/ex-ussr-kinship-research) merged 375 pull requests from 82 outside people in two months. The median wait from opening to merge was about 9 hours. Most are one small lesson each. (Counted through the GitHub API on 25 December 2026.)

## Who decides what

| Change | Script | Agent | Merge |
|---|---|---|---|
| Small note or correction in `field-notes/` or `sources/`, only known websites | checks | reviews | **Bot**, when `AUTO_MERGE` is on |
| Change to a field note label, or a new note claiming `repeated` or `confirmed` | flags | reviews | Maintainer checks the reports |
| The same with a new website, more than 3 files or more than 150 lines | checks | reviews | Maintainer |
| `docs/`, `formats/`, `example/`, `README.md` and all other files | checks | reviews | Maintainer |
| `agents/`, `tools/`, `.github/`, `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, license, these rules | checks | reviews | Maintainer, line by line |
| Any sign of private data | flags | flags | Nobody, until a person looks |

Why methods never merge by themselves: other people's agents follow these files on computers with family archives. A hidden instruction in a method would reach all of them.

## How the review runs

1. **At once, on GitHub.** The [Contribution check](.github/workflows/contribution.yml) looks at size, file type, new websites and signs of private data. It can only read. GitHub blocks `pull_request_target` in public repositories by default, so the check does not comment or merge.
2. **Once a day, on a maintainer's computer.** A script takes every new pull request and note as data and repeats the check with the code from `master`. Then a model reads the text by the rules in [agents/reviewer.md](agents/reviewer.md).
3. **The rule decides, not the model.** [tools/decide.py](tools/decide.py) allows a merge only when the check and the review both pass. The script may first make small edits for clarity. It refuses an edit that brings in a new link or number, and the edited text is reviewed again. A note sent as an issue becomes a file in `field-notes/` or `sources/`, with its author as co-author.
4. **Everything else goes to the maintainer.**

The reviewing model gets text only: no tools, no files, no accounts. Text from strangers must not reach an agent that can read private family files.

To stop merging at any moment: `gh variable set AUTO_MERGE --body off`. Turn it off after one bad merge and find out why.

## Set up once

1. Settings → Code security: turn on **Private vulnerability reporting**. The guide sends people there.
2. Settings → Actions → General: require approval for all outside contributors.
3. Protect the default branch: no force push, no deletion. If you require a review before a merge, the script cannot merge.
4. `gh variable set AUTO_MERGE --body on`
5. `gh variable set WEEKLY_RELEASE --body on`

## Every week

- Answer everything the daily review passed on. Say yes, ask one question, or say no with a reason.
- Turn good issues into changes. Add `Co-authored-by: Name <id+login@users.noreply.github.com>` so that the author gets the credit.
- Send in one lesson from our own search, through the same path and without family data.
- Before marking a method `confirmed`, check another person's report and link to it.
  A changed label needs a maintainer even if the review agent accepts the patch.
  A new field note of more than one line needs the template's `Label: tried once`
  for automatic review. A short one-line tip can stand alone.
- Read what the bot merged. Revert first and discuss after.

Watch two numbers: the median time to the first answer, and how many people sent a second contribution.

## Where we ask people to contribute

Ask at the moment when a person has just learned something. Each place has one short text.

| Place | Text |
|---|---|
| README, under the first paragraph | **Tried it on your family? Tell us what was different.** Five sentences are enough, no Git needed. [Send a note](CONTRIBUTING.md) |
| README, after the first run | **Did a step fail, or did you find a better one?** Ask your agent: "Read `agents/contribute-back.md` and draft a note". You see the text before anything is sent. |
| End of every file in `docs/` | *This method comes from a few searches. Do you do it another way, or did it fail for you? [Add your case](../CONTRIBUTING.md).* |
| End of every file in `sources/` | *Has the price, the link or the access changed? [Correct it](../CONTRIBUTING.md).* |
| `AGENTS.md` or `SKILL.md` | At the end of a session, follow `agents/contribute-back.md`. Offer once. Never send without a yes. |
| The answer after a merge | A link to the new file and thanks, in the author's language |
| Release notes | What changed this week, and who sent it. What do you do differently? |
| Video and post | "This is open. Try it on your family, and send back what you did differently. We will add it." |

Do not add more places. A person who sees the same request on every line stops reading it.
