---
name: departures
description: The owner's Departures task board (a railway departure board for their work). Use when a message contains a `departures item <key>` ref (or the older `focus-board item <key>`), a board key (`gh:`, `review:`, `jira:`, `teams:`, `slack:`, `ask:`, `local:`, `manual:`), or the owner asks what is on their board or what to do next.
---

# Departures

A **ref** is one line the owner copies from the board: `departures item <key> "<title>"` (older refs
say `focus-board item`; they mean the same). It names the item; the item itself lives in the board.
Read it first, then work from it:

- `departures show '<key>'`: the item as compact text (kind, box, stage, why, source with the
  asker's words, links, steps with ticks, messages, the owner's notes). Read this one by default.
- `departures show '<key>' --json`: the same plus its `history` (who changed what, `ai` or `me`),
  for questions about how it got here.
- `departures export`: the whole board, only when the question spans several items.
- `departures config`: where things live (repo roots, people notes, GitHub orgs, Jira site).

If `departures` is not on PATH, try `focusboard` (the old name of the same CLI).

## Reading an item

- **Key** says where the thing lives: `gh:<org>/<repo>#N` is their own PR, `review:<org>/<repo>#N`
  a PR they owe a review, `jira:PROJ-N` a ticket, `teams:` / `slack:` a conversation, `ask:<topic>`
  requests they send to other people, `local:<repo>:<branch>` unpushed work, `manual:` a brain dump.
  Local checkouts are under the `repo_roots` from `departures config`.
- **Box** is the priority matrix: Do now, Plan, Quick, Later. **Stage** is where a PR or task stands.
- **Their notes** are their own words and often the reason for a snooze or drop ("waiting for Alex").
  They outrank anything else on the item.
- **Messages** are text they paste themselves. `(sent)` means it already went out.
- Who owns which repo, who can merge where, and how they write: the `people` file from `departures config`.

## The board is theirs

The morning scan writes items and the owner ticks, snoozes and notes them. Working on an item, you
keep its steps current and nothing else:

- `departures step '<key>' tick <n>` when a step is really finished (`n` as `departures show`
  numbers it, or the step's text). A draft waiting for them to send is not finished.
- Small fixes to the plan: `add "<text>" [--after <n>]`, `edit <n> "<text>"`, `drop <n>`. Open steps
  only, a few per item a day; the CLI refuses more. Bigger reorganizing is the morning scan's job.
- Never close the item: no done, resolved or status change, even when every step is ticked. Only
  the owner closes it, or the morning scan (Refresh) does. Never `upsert`, write notes or move it.
- Before you finish, hand off on the board: `add` a step for each thing now on them, then
  `departures report '<key>' "<what you did, 1 to 3 lines>"` (add `--moved-to <key>` when the work
  now lives under another PR or ticket). End your answer with what changed and what is on them.

When you draft a message for them, match how they write, from the people notes.
