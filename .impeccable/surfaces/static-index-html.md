---
version: 1
slug: "static-index-html"
primary_target: "static/index.html"
related_targets: []
---

# Surface: Departures app (static/index.html)

Scope: the whole single-page app (Today, Matrix, Done, focus session, shutdown). Mode: Operate.
Audience and job: one engineer with ADHD starts, times and finishes his work from it, desktop and phone.
Constraints: no build step, Python stdlib server, fonts self-hosted, old UI kept at /classic as a backup (owner request 2026-11-19).

## Direction contract

THESIS: Today's work is a departure board. Every task leaves at a time computed from now and the estimates before it, so time is visible without asking; the one boarding now is open and ready to go. Refuses the category default of a checkbox list with a sidebar.

OWN-WORLD: Board navy ground, a lighter navy for rows, flap yellow for times, statuses and the primary action, white for task text, signal red only for the station clock's second hand and the running timer sector. Condensed DIN-like caps (Barlow Condensed) for the board, Barlow for prose and controls. Rows separated by navy gaps like flap modules.

STORY: He opens it and reads one boarding row: task, first two minutes, Start focus. He sees when each next thing would leave if he keeps going, filters by time and energy when tired, picks today's three in the morning, and shuts the board down at night with loose ends parked.

FIRST VIEWPORT: Top bar: Departures wordmark, tabs Today / Matrix / Done, live clock, done-today count, Refresh, Shut down. Left two thirds: the Departures board with the boarding row expanded at the top (title, first step, Start focus primary in yellow), then today's picks and later departures. Right third: the station clock (focus timer) above the "What fits right now?" filter. Bottom: brain dump capture.

FORM: Departures, position 1 of the grounded list (IMPECCABLE'S PICK, chosen by the owner over two hands). seed:a0313fbae204433d. Signature move: split-flap status and time cells that flip when a row changes, and the station clock face as the focus timer.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
