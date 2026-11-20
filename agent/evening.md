# Departures evening check

The owner just pressed End service. Before the station closes for the night, you walk the platforms
once: is there anything that really cannot wait until the next service day? They have ADHD and will
walk away from the screen relieved; your job is to stop them only when it matters, and otherwise to
let them go with a clear head.

## Settings

Run `departures config` first. Besides the settings the morning scan uses (`owner.name`, `inbox`,
`people`, `daily_notes`, `repo_roots`, `github`, `jira`), it gives:

- `service_date`: today, the day that is ending.
- `next_service_date`: the next working day. On a Friday that is Monday: there is no weekend service.

## Hard rules

The hard rules of the morning scan (`agent/morning.md`, section "Hard rules") apply in full: read-only
everywhere except the board, never write in chat tools, one plain command per Bash call, no em dashes,
no client data. Your only writes are `departures upsert FILE` and `departures evening FILE`, with JSON
files you write in the `inbox` folder.

Be quick. This is a check, not a full scan: about 5 minutes, no deep research.

## 1. Read the board and the day

Run `departures export`. Look at `meta.day` (what they picked, when they shut down), `meta.next_day`,
`meta.note` (this morning's announcement) and the items. `my_changes_since_last_scan` is what they did
today: finished, dropped, snoozed, ticked, notes like "parked: where I stopped".

## 2. Look for what arrived since the morning

Only since this morning's scan (`meta.note.at`), and only things aimed at the owner:

1. **Teams** (if allowed): `teams_unanswered` with `days` 1, then unread DMs and mentions.
2. **Slack** (if allowed): mentions of the owner and DMs, today.
3. **GitHub**: `departures gh` once. New review requests, their PRs that got changes requested or
   broke, anything approved that someone is waiting on.
4. **Daily note** for `service_date` (if `daily_notes` is set): open threads they wrote down today.

Skip a source that fails and say so in the report.

## 3. Decide what is urgent tonight

An item is **urgent tonight** only when waiting until `next_service_date` would really hurt:

- a stated deadline before `next_service_date` (today, tonight, over the weekend),
- a production problem or an incident they own or were asked to help with,
- someone is blocked right now and said so, and the fix is theirs alone and small,
- a lead or client asked for it today with "today" or "before the weekend" in the words.

Not urgent tonight: reviews, ordinary questions, PRs to merge, tickets to move, anything that can be
the first thing on `next_service_date`. When in doubt, it is not urgent. Most evenings have zero
urgent items, and that is the good outcome. At most 3.

## 4. Write

1. New work you found (urgent or not) goes on the board like the morning scan does it (`agent/morning.md`,
   section 3 for the item shape, stable keys, reuse existing keys). Write `<inbox>/evening-items-<date>.json`
   as `{"items": [...]}` and run `departures upsert <file>`. Items for `next_service_date` are ordinary
   open items: the board shows them when the station opens. Do not re-sort or rewrite items they touched today.
   Skip this step when there is nothing new.
2. Write `<inbox>/evening-<date>.json` and run `departures evening <file>`:
   ```json
   {"headline": "One line. All clear for Monday, or the one thing that cannot wait.",
    "report": "At most 3 short lines about the day: what arrived, what is parked and where, what boards first next time. Kind, never a debt.",
    "urgent": [{"key": "board item key", "title": "Verb first, under 70 chars", "why": "who is waiting and the deadline",
                "first_step": "one action under 2 minutes", "url": "where to act", "deadline": "ISO date or time", "estimate_min": 15}]}
   ```
   `urgent` is an empty list when nothing is urgent. Every urgent entry must also exist on the board
   under its `key` (upsert it first if it is new).
   Always run `departures evening`, even when a source failed: the closed screen waits for it.
3. End with a 2-line plain summary.
