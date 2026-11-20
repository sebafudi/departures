# Departures

A personal task board for an ADHD brain, drawn as a railway departure board: navy, flap yellow and
a station clock. One place that lists everything to do, with links, sorted into a priority matrix
and broken into steps small enough to start. An optional morning AI scan keeps it filled from
GitHub, Jira, chat and your notes; you capture the rest by brain dump.

It is one Python file (standard library only, Python 3.11+), one static HTML page (vanilla JS, no
build step) and a SQLite database outside the repo. It has no login: run it on your own machine or a
private network only.

## Setup

```sh
git clone https://github.com/sebafudi/departures.git ~/code/departures
cd ~/code/departures
mkdir -p ~/.config/departures ~/.local/bin
cp config.example.toml ~/.config/departures/config.toml   # then edit it
cp agent/people.example.md ~/.config/departures/people.md  # optional, for the morning scan
ln -s "$PWD/departures.py" ~/.local/bin/departures
departures serve                                          # http://127.0.0.1:6120
```

To keep it running as a systemd user service:

```sh
ln -s "$PWD/deploy/departures.service" ~/.config/systemd/user/departures.service
systemctl --user daemon-reload && systemctl --user enable --now departures
```

Agents (Claude Code and others that read Agent Skills) can read board items through the skill in
`skills/departures/`: link it into `~/.claude/skills/departures` or your agent's skills folder.

## Configuration

Everything personal lives in `~/.config/departures/config.toml` (another path: `DEPARTURES_CONFIG`).
`config.example.toml` lists every key with an example. Any key can be overridden from the environment
as `DEPARTURES_<SECTION>_<KEY>`, lists comma separated: `DEPARTURES_SERVER_PORT=6200`,
`DEPARTURES_GITHUB_ORGS=acme,acme-labs`.

| Section | What it sets |
| --- | --- |
| `[owner]` | Your name, for the morning scan. |
| `[server]` | Bind address (`127.0.0.1` by default), port (6120), state folder (`~/.local/state/departures`). |
| `[github]` | Organisations to search for your PRs; the first one is the default for a bare `repo#123`. |
| `[jira]` | Site URL and project keys for links and live status; the `acli` binary and its config; the dev panel and sprint field ids. |
| `[paths]` | Repo roots for the local branch scan, the daily notes pattern, your people notes. |
| `[t3]` | T3 Code project folders, the `t3` binary and the models offered for new threads. |
| `[scan]` | The scheduler job id, model, timezone, opening hour, days, timeout and extra tools for the morning scan. |
| `[sound]` | Folder of departure melodies for the end-of-focus sound (`~/.local/share/departures/melodies`). |

The end-of-focus sound is a soft synth chime or a random Tokyo station departure melody, picked in the
cog menu with its volume (kept per browser). The melodies are copyrighted, so the repo ships none: put any
`.mp3`, `.ogg`, `.opus`, `.m4a` or `.wav` files in the `[sound]` folder. One way is this
[SoundCloud set](https://soundcloud.com/user-188398066/sets/tokyo-train-station-departure-sounds):

```sh
cd ~/.local/share/departures/melodies
uvx yt-dlp -x -o "%(title)s.%(ext)s" https://soundcloud.com/user-188398066/sets/tokyo-train-station-departure-sounds
```

With an empty folder the Tokyo choice falls back to the chime.

`departures config` prints the effective settings. The GitHub features use the signed-in `gh` CLI,
live Jira status uses the signed-in Atlassian CLI (`acli`), and "Start T3 thread" uses
[T3 Code](https://github.com/pingdotgg/t3code). Each one is optional: the board works without it.

## Morning scan

`agent/morning.md` is the prompt for a read-only agent run (Claude Code `claude -p`) that writes items
and a morning note through the CLI. It reads its settings from `departures config` and the people
notes from your `people` file, so the prompt itself holds nothing personal.

The board's **Refresh** button, the "Station opens at" setting and the Engineering works screen talk
to a scheduler CLI (`[scan] scheduler`, default `scheduler`) with `job show|patch|run <id>` and
`snapshot` commands. `departures job` prints the job definition built from your config (schedule,
prompt, allowed tools, folders); apply it with your scheduler (`scheduler job apply FILE`) or adapt
it for cron. Without a scheduler the board still works; it opens at `open_hour`.

The evening check is a second job, `departures job --evening` (id `[scan] evening_job_id`, by default the
scan's id with `-evening`). It has no schedule of its own (`enabled: false`): End service runs it. It
writes its verdict with `departures evening FILE` into meta `evening`, and the next morning scan reads it.

**Refresh** (top right) runs the morning scan now. While it runs, an **Engineering works** screen
covers the board: when it started, how long it has run, when the board should be back (from the last
good run) and what the scan checks. "Go to the board" (or Esc) dismisses it; the brain dump stays
usable. The board reloads by itself when the works end.

## Views

The design is a railway departure board (navy, flap yellow, a station clock). `DESIGN.md` records the
system; `PRODUCT.md` says who it is for. An older, plainer UI is kept at `/classic`.

- **Today** ("Departures"): one item is **boarding**: its first 2 minutes, Start focus, Done, Not today.
  Below it are today's picks and later departures. Each row shows the time it would leave if you work
  through the board in order (now plus the estimates before it), so time is visible without asking.
  One announcement from the morning scan: its headline, then chips for what changed since you last looked
  (closed for you, new, moved along, back on the board, re-sorted, you finished N) and its notes. A chip
  opens its list below the chips; Got it hides the announcement until the next scan. Every announcement is kept
  (table `announcements`, `/api/announcements`): the cog in the header opens a menu with **Announcements**
  (each scan's card with what changed before it), the end-of-focus sound (chime or Tokyo melody, volume), the time the station opens and the classic board. A welcome back after 3+ days away.
- **Plan today**: pick up to 3 items (or take the suggestion). They board first, in that order. Stored
  in meta `day`; any row can also be picked, unpicked, or boarded now ("Do this now").
- **Focus session**: one tap on a length in the timer panel (10, 15, 25, 45 or 60 min) starts focus on
  the boarding item, or on a "Special service" (no task: work that is not on the board, or nothing boarding);
  the boarding row's Start focus has the lengths attached: tapping a number only sets the length (remembered), the button starts. A break is
  one tap too (5, 10, 15, 20 or 30 min). A running session can take +5, +10 or +15 min. Full screen shows
  the station clock with the minutes left as a yellow band (green on a break), the next step with
  "Step done", pause, stop and "Park it" (also in the board's timer panel): a box for where you stopped, which goes on the task as a note and stops the session as parked. Cancel or Esc closes the box and keeps the session running. The tab title and
  favicon count down too. At the end: a soft chime or a random Tokyo departure melody (can be turned off) and a check-in: done, 10 more
  minutes, a 5 minute break, or park it with a note on where you stopped. Sessions are shared by every
  device (meta `session`) and the minutes are logged as `focus` events.
- **What fits right now?**: filter by time I have (5, 15, 30 min, 1 h: shows what fits in it) and energy
  (low: slow train, ok: regional, sharp: express). Rows that do not fit are dimmed, not hidden. One-tap presets, drawn as tickets: After a call (15 min,
  low), Quick win (5 min), Deep work (1 h, sharp); tap again to clear. Replaces the old Break tab.
- **Matrix**: the Eisenhower matrix (Do now, Plan, Quick, Later), the brain dump to sort, snoozed items.
- **Done** ("Arrivals"): one timeline of everything you finished, newest first, under "Today",
  "Yesterday", "This week", "This month", then one divider per month, with focus minutes. It loads more as you scroll
  (`/api/done?before=<done_at>`). "Show cancelled" lists discarded items, with Restore.
- **End service** (top right): what arrived today, where each loose end goes (keep, tomorrow, next week)
  with a "where I stopped" note, a reminder to empty your head into the brain dump, and the first
  departure for tomorrow. "Tomorrow" is the next service day (`[scan] days`): on a Friday it is Monday,
  for snoozes and the first departure alike.
  Then the **final inspection** runs: an evening agent check (`agent/evening.md`, scheduler job
  `departures job --evening`) looks for anything that cannot wait until the next service day. While it
  runs, a "Last train inspection" screen shows a lantern walking the track ("Close without waiting"
  skips it). If it finds something, "Signal at danger: Hold the last train?" lists it with its first step:
  "Board it now" reopens the board on that item, "Monday is fine" (or "Tomorrow") snoozes it, or close
  anyway. Otherwise the station closes by itself and the cover shows the inspector's report.
  The cover sits over the board (the board itself is
  unchanged): "Closed for tonight" (or "for the weekend") with the station clock, the next departure and how long until it.
  "Reopen and refresh" opens the board again and runs the scan.
  On a new day the cover stays up until the station opens (`open_hour`, 08:00 by default, set in the cog menu or under "Staff only":
  6 to 10): "Early train", or "No night trains" before 04:00. On a day without service it says "No weekend service" with "Open the station anyway".
  "Open the station" lets you in and runs
  the morning scan if it has not run today. "Staff only" (a hazard-striped button in the cover's top bar, exactly where the board's End service button sits) also
  has Inspection, the way in without refreshing: the normal board opens and the header's End service
  button turns into a hazard-striped "End inspection" (a reload closes the station again). The brain dump stays
  usable on top of the cover, and the cover counts the notes waiting for the morning scan.

**Screen changes**: only a change of the full screen (the station cover and its states, engineering works, the
final inspection, focus) is animated; everything else repaints at once. The cog menu picks the style: **Train**
(a train crosses from the left and pulls the new screen in behind it), **Quick slide** (the screen comes up from the
bottom, and slides back down when you return to the board) or **Off**. Reduced motion turns it off.

Every GitHub PR anywhere on the board (titles, notes, steps, `repo#123`, full PR URLs, link buttons)
gets live status icons after it, no text: the PR state as a colored GitHub octicon (open, draft,
merged, closed), then one icon per signal (waiting for your review, you approved, approved and ready
to merge, changes requested, waiting for others, conflicts, checks failing or running). Hovering the
link or the icons shows what they mean.

Jira keys (`PROJ-123`, browse URLs, link buttons) get the same treatment: a status icon (to do, in
progress, in review, blocked, done) and signals for bug, high priority, unassigned or assigned to
someone else, and the state of its linked PRs; the hint also names the active sprint. The server
reads Jira through the signed-in `acli`, one key at a time (three in parallel), cached 5 minutes,
only for keys a page asked about in the last 15 minutes (`/api/jira`).

For PRs the page asks
the server (`/api/pr`) every minute; the server answers from a 2 minute cache and refreshes in a
background thread with one batched GraphQL query (up to 40 PRs), at most every 30 seconds, only for
PRs a page asked about in the last 15 minutes.

Every action that changes an item (done, tomorrow, next week, discard, move, pin) offers Undo and an
optional "why" note. `/` focuses the brain dump, Esc leaves it (and the focus screen). Enter adds a
brain dump; for 15 seconds Undo takes it back and puts the text in the box again, and anything you
had typed since then waits behind a "Stashed" chip that swaps back in. Only a fresh, unsorted brain
dump (under 10 minutes old) can be taken back (`DELETE /api/items/<key>`).

Every item has **Copy** (the item as plain text to send to someone: what, why, source, link, steps),
**Copy ref** (one line, `departures item <key> "<title>"`, for an agent: the `departures` skill reads
the rest with `departures show <key>`) and, except asks,
**Start T3 thread** (also a small `T3` button on every open step): a step picker, a preview of the
prompt (goal for the item's kind, the picked steps, then the item), the model
(the first of `[t3] models`), the project folder, and Start or Copy prompt. The t3 CLI cannot set effort, so a
thread starts at the model's default effort. Steps that reach people or a remote
(send, post, push, merge, submit, close, decide, mention in standup...) are marked `yours` and start
unticked; tick one anyway and the prompt tells the agent to prepare it and ask you first. The thread link lands in the item's notes.
  The thread ticks steps as it finishes them (`departures step KEY tick N`) and may add, reword or drop a
  few open steps, but never closes the item: you do that, or the next scan (Refresh or the morning run)
  when every step is ticked. Its changes show in the item's history as `ai`.
Agents read references through the `departures` skill (`skills/departures/SKILL.md`).

Each card says where the item came from (GitHub, Jira, Teams, Slack, a daily note, a local branch,
your brain dump) with a link to the source, and, when the scan has it, the person and their own words
as a quote. The scan writes `origin`; the app fills the source and link from the key when it is missing.

Every item shows how long ago it started and when it is due. `AI` and `YOU` badges show who placed
it in the matrix. Your moves stick: the scan never re-sorts an item you placed.

## How the rolling board works

- Items have stable keys (`gh:acme/web#123`, `jira:PROJ-120`, ...). The scan updates them in place.
- The scan closes items only on evidence (PR merged). Those show up as wins.
- When the same work gets a new key (a local branch becomes a PR), the scan sends the new key with
  `continues: <old key>` and it stays one item: your notes, ticks, placement and history carry over,
  the old key is retired, and `departures show <old key>` still finds it.
- If you mark something done and the situation changes later (new `stage`), it comes back.
- Every change goes to an `events` table with actor `ai` or `me`. The daily summary and the scan both read it.
- Items carry `energy` (`low`, `ok`, `sharp`) from the scan; without it the app guesses from kind and estimate.
- The board's day turns at 04:00, not midnight (`DAY_TURN_HOUR`): a late night still belongs to the day before,
  so the closed cover stays up and "tomorrow" snoozes wake in the early morning, before the first train.
- The app keeps the day's shape in meta `day` (picks, current item, shutdown) and `next_day`, and the
  running focus session in meta `session` (`POST /api/day`, `POST /api/session`).

## CLI

```
departures serve [--port N] [--bind ADDR]  # the web app
departures export            # board as JSON, plus what you changed since the last scan
departures upsert FILE       # agent writes items
departures note FILE         # agent writes the morning note and start order
departures gh                # read-only GitHub snapshot with a computed stage per PR
departures local [ROOT...]   # read-only: local branches never pushed or without PR
departures add "title"       # quick capture
departures show KEY [--json] # one item as compact text for an agent (--json adds its history)
departures step KEY tick N   # a T3 thread ticks a step (also add TEXT, edit N TEXT, drop N); never closes the item
departures config            # effective settings
departures job [--evening]    # scheduler job JSON for the morning scan (or the evening check)
departures evening FILE      # agent writes the evening verdict: report and urgent items
```

Data: `<state_dir>/board.db` (SQLite). Agent inbox: `<state_dir>/inbox/`.

## License

MIT, see `LICENSE`. The status icons are GitHub Octicons (MIT, (c) GitHub Inc.); the Barlow fonts are
under the SIL Open Font License 1.1.
