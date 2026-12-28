# When a site does not open for the agent, a person searches and the agent reads the screenshots

- **Label:** tried once
- **Region and years:** Tver province, 1914-1918
- **Kind of record:** First World War casualty cards, [gwar.mil.ru](https://gwar.mil.ru/)

## What I did

The site did not open in any browser the agent could use, because standard browsers do not trust its certificate. The agent did not try to get around the check.

A person opened the site in a browser that trusts the certificate. The agent said what to type, and the person sent back screenshots of the results. The agent chose the rows, and the person opened them and sent the card scans.

We ran three searches. Each one answers a different question.

| Search | What it tells you |
|---|---|
| Surname and patronymic, province and district. No first name, no village | Who could be ours |
| Surname and volost, without the patronymic | How rare the surname is there |
| Surname and regiment, without the province | Whether a namesake served in the same unit |

## What happened

Twenty minutes and seven screenshots gave two men with the right surname from the right volost. One is probably the grandfather's brother. The family knew nothing about his war service. The other shares the surname and the village, and no kinship is established.

The second search showed only two people with that surname in the volost, which made the first find weigh more. The third search found a full namesake from another province in the same regiment. Without it, he could later have been taken for ours.

## How much I looked at

Three searches with every result read (7, 3 and 4 rows), and three document scans in full.

## How to check it

Repeat the three searches for a surname you know.

## Where it does not work

- The cards often have no village and no age. A match of name, patronymic and volost stays **likely, not proven**.
- The cards mostly cover the wounded, the killed and prisoners. A man who came through the war unharmed may not be there.
- A person has to be available the whole time.

## A note from the maintainers

Checked on 2026-12-28: the certificate comes from "Russian Trusted Sub CA", and a standard check rejects it. Do not install its root certificate into your system for the sake of one site: your computer would then trust every certificate that authority issues. Use a separate browser that already trusts it, and enter nothing private there.

---

*Sent by [vl4dK](https://github.com/vl4dK) in Russian: [issue 5](https://github.com/kravtsovd/agentic-genealogy/issues/5).*
