# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One person: a software engineer with ADHD, working on client projects. They open the board on a desktop browser during the work day and on their phone (over a private network). The hard moments are the start of the morning, the gap after a call, and finishing: PRs opened and never sent to review, approved PRs never merged, tickets never moved.

## Product Purpose

Departures is the one place that lists everything they have to do, with links, sorted by priority and broken into steps small enough to start. A morning AI scan (Claude, read-only) pulls GitHub, Jira, Teams, Slack, daily notes and local branches into stable items; they capture the rest by brain dump. Success is that they start the first step within a minute of opening it, notice time passing while they work, and end the day with loose ends parked instead of carried in their head.

## Positioning

An agent keeps the board true for them: items arrive already sorted, with a 2-minute first step, the source and the person's own words, ready-to-paste messages, and a button that hands a step to a coding agent (T3 thread). Their own decisions (placement, ticks, notes, discards) always win over the scan. A generic to-do app has to be fed; this one is fed and they only have to act.

## Operating Context

- Morning scan (scheduler job, weekdays at the opening hour) writes items and a morning note; a Refresh button runs it on demand.
- Sources: GitHub PRs (theirs and reviews owed), Jira, Teams, Slack, daily notes, local branches, brain dump.
- Hands work to agents: "Copy ref" for any agent, "Start T3 thread" with a step picker and prompt preview.
- Private network only, no login.

## Capabilities and Constraints

- Python stdlib server, single static HTML page, SQLite in the state folder (`~/.local/state/departures/board.db` by default). No build step, no external runtime dependencies.
- Items: kind (start, finish, review, reply, decide, admin, task, ask), stage, urgent/important (Eisenhower matrix: Do now, Plan, Quick, Later), first step, steps, estimate, due, since, origin with quote, messages to send, notes, links.
- The Eisenhower matrix stays (confirmed by the owner 2026-11-19).
- Statuses: open, snoozed (tomorrow, next week), done, dropped, discarded (final, restorable only by the owner).
- Every change goes to an events log with actor `ai` or `me`.
- New capabilities confirmed for the 2026-11 redesign: a focus session with a visual timer, an energy and time filter, and a day shape (pick today's few things) with an end-of-day shutdown.

## Brand Commitments

- Plain, literal, kind wording. No idioms, no em dashes. Short sentences.
- Never shame: no overdue walls, no streaks or loss counters.

## Evidence on Hand

Real items come from the owner's live board, which is never published. No testimonials or metrics exist; none should be invented.

## Product Principles

1. One thing at a time. The default view answers "what do I do now" with a single action, not a list.
2. Make time visible. Estimates, elapsed and remaining time are shown, not remembered.
3. Starting beats planning. Every item offers a first step under two minutes and a one-tap way to begin.
4. Out of the head, onto the board. Capture is always one keystroke away and never asks for detail.
5. Forgive. Absence, slips and snoozes are normal states with a gentle way back, never a red backlog.

## Accessibility & Inclusion

Designed for ADHD (working memory, time blindness, task initiation, delay aversion). Respect `prefers-reduced-motion`, keep layout stable, give undo for destructive actions, avoid notification noise. Works in light and dark, desktop and phone width.
