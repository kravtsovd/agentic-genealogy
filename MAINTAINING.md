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

## Three stages

| Stage | Switch | Move on when |
|---|---|---|
| **1. Script only** | none | The repository is public and the first pull request passed through |
| **2. Agent reviews, a person merges** | `AGENT_REVIEW=on` | 20 pull requests in a row where the maintainer agreed with every `bot:ready` label |
| **3. The bot merges small notes** | `AUTO_MERGE=on` | Stay here. Go back to stage 2 after one bad merge |

To stop the bot at any moment: `gh variable set AUTO_MERGE --body off`.

## Set up once

1. Settings → Code security: turn on **Private vulnerability reporting**. The guide sends people there.
2. Settings → Actions → General: require approval for all outside contributors.
3. Protect `main`: no force push, no deletion. If you require a review before a merge, the bot cannot merge.
4. Create an API key only for this repository, with a monthly spend limit. Then run `gh secret set ANTHROPIC_API_KEY`.
5. `gh variable set AGENT_REVIEW --body on`
6. `gh variable set WEEKLY_RELEASE --body on`
7. Open a test pull request from a second account. Check the comment, the label and that nothing merged.

The review runs on GitHub, not on a maintainer's computer. Text from strangers must not reach an agent that can read private family files.

## Every week

- Answer everything with the labels `bot:maintainer`, `bot:question` and `bot:private`. Say yes, ask one question, or say no with a reason.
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
| The bot, after a merge | Already in `tools/decide.py` |
| Release notes | What changed this week, and who sent it. What do you do differently? |
| Video and post | "This is open. Try it on your family, and send back what you did differently. We will add it." |

Do not add more places. A person who sees the same request on every line stops reading it.
