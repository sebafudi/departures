---
name: Departures
description: A personal task board drawn as a station departures board, with a station clock as the focus timer.
colors:
  board-navy: "#0c2340"
  board-navy-deep: "#071528"
  panel-navy: "#0f2a4b"
  row-navy: "#112e52"
  row-navy-hover: "#143561"
  boarding-navy: "#0f3a6b"
  rule-navy: "#27456d"
  rule-navy-strong: "#36577f"
  flap-yellow: "#ffd200"
  flap-yellow-bright: "#ffe04d"
  board-white: "#f2f6fb"
  task-white: "#ffffff"
  dim-steel: "#a9bcd4"
  dim-steel-low: "#8aa2c0"
  arrived-green: "#5fd39a"
  arrived-green-ink: "#062a19"
  break-green: "#5fd39a"
  clock-dial: "#11294b"
  clock-rim: "#22385a"
  clock-hand: "#f4f8fc"
  quadrant-do: "#ff8a3d"
  quadrant-plan: "#6fa8ff"
  quadrant-quick: "#5fd39a"
  quadrant-later: "#a9bcd4"
typography:
  display:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "40px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.05em"
  headline:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.05em"
  title:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "21px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.01em"
  time:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 600
    lineHeight: 1
    fontFeature: "tnum"
  status:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.07em"
  readout:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "44px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.04em"
    fontFeature: "tnum"
  message:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "0.03em"
  body:
    fontFamily: "Barlow, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  control:
    fontFamily: "Barlow, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.2
  label:
    fontFamily: "Barlow Condensed, Arial Narrow, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    letterSpacing: "0.12em"
rounded:
  tile: "2px"
  control: "6px"
  panel: "8px"
  dialog: "10px"
  pill: "99px"
spacing:
  row-gap: "2px"
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  gutter: "32px"
  gutter-narrow: "16px"
components:
  button:
    backgroundColor: "transparent"
    textColor: "{colors.board-white}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "7px 14px"
    height: "38px"
  button-hover:
    backgroundColor: "{colors.row-navy-hover}"
  button-primary:
    backgroundColor: "{colors.flap-yellow}"
    textColor: "{colors.board-navy}"
    rounded: "{rounded.control}"
    padding: "7px 14px"
    height: "38px"
  button-primary-hover:
    backgroundColor: "{colors.flap-yellow-bright}"
  button-go:
    backgroundColor: "{colors.arrived-green}"
    textColor: "{colors.arrived-green-ink}"
    rounded: "{rounded.control}"
    padding: "7px 14px"
    height: "38px"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.dim-steel}"
    rounded: "{rounded.control}"
    padding: "7px 14px"
  button-small:
    padding: "4px 10px"
    height: "32px"
  board-row:
    backgroundColor: "{colors.row-navy}"
    textColor: "{colors.task-white}"
    padding: "9px 16px"
    height: "58px"
  board-row-boarding:
    backgroundColor: "{colors.boarding-navy}"
    textColor: "{colors.task-white}"
    padding: "20px 16px"
    height: "84px"
  flap-tile:
    backgroundColor: "{colors.board-navy-deep}"
    textColor: "{colors.flap-yellow}"
    rounded: "{rounded.tile}"
    padding: "4px 1px 3px"
  flap-tile-boarding:
    backgroundColor: "{colors.flap-yellow}"
    textColor: "{colors.board-navy}"
    rounded: "{rounded.tile}"
  message-line:
    backgroundColor: "{colors.board-navy-deep}"
    textColor: "{colors.flap-yellow}"
    typography: "{typography.message}"
    padding: "8px 16px"
    height: "42px"
  panel:
    backgroundColor: "{colors.panel-navy}"
    rounded: "{rounded.panel}"
    padding: "20px"
  segmented:
    backgroundColor: "transparent"
    textColor: "{colors.board-white}"
    rounded: "{rounded.control}"
    height: "38px"
  segmented-selected:
    backgroundColor: "{colors.flap-yellow}"
    textColor: "{colors.board-navy}"
  field:
    backgroundColor: "{colors.board-navy}"
    textColor: "{colors.board-white}"
    rounded: "{rounded.control}"
    padding: "8px 12px"
  tab:
    backgroundColor: "transparent"
    textColor: "{colors.dim-steel}"
    padding: "3px 18px 0"
    height: "64px"
  tab-current:
    textColor: "{colors.board-white}"
  toast:
    backgroundColor: "{colors.arrived-green}"
    textColor: "{colors.arrived-green-ink}"
    rounded: "{rounded.pill}"
    padding: "9px 18px"
---

# Design System: Departures

## Overview

**Creative North Star: "The Departures Hall"**

The board is a station departures board for one person's day. Every task leaves at a time computed from now and the estimates before it, so time is visible without asking. The boarding row sits open at the top with its first step and one yellow action; everything after it waits in rows below, each showing when it would leave if he keeps going. The station clock, a navy enamel dial in a dark metal rim with a yellow second hand, is the focus timer and the one round object on the board.

The world is dark by design: a single board navy ground, lighter navy rows separated by thin navy gaps like flap modules, and flap yellow for everything the board announces (times, statuses, message lines, the primary action). Type is condensed uppercase on the board and plain humanist Barlow for prose and controls, so information the board shows reads differently from the words he types or reads at length. Density is that of a real board: one line per departure, full detail only for the row that is boarding or opened.

Motion is the flap cascade and nothing else. Status and time cells flip, character by character, when a row changes; panels and rows do not slide, fade in or bounce. With reduced motion every transition and animation is removed and the second hand is hidden.

**Key Characteristics:**
- Board navy ground, rows on a lighter navy separated by 2px gaps.
- Flap yellow carries the board's voice: times, statuses, message lines, the one primary action.
- The station clock is drawn in the board's own colors: navy dial, white faceted hands, yellow second hand and centre cap, and a yellow (green on a break) band for the minutes left.
- Arrived green means done: the Done action, done counts, arrived statuses, notes.
- Barlow Condensed caps for the board, Barlow for prose and controls; tabular numerals everywhere.
- Split-flap tiles for time and status cells, flipping in a staggered cascade when they change.
- Dark only; there is no light theme.

## Colors

A dark navy board with one announcing yellow, a green that means arrived (and a break on the clock), and four quadrant colors for the Eisenhower matrix.

### Primary
- **Flap Yellow** (flap-yellow): the board's voice. Departure times, statuses, message lines, the brand wordmark, the current tab underline, the primary button, the selected segment, the focus ring, text selection, caret and checkbox accents, and the checked step dots. Hover lifts it to **Bright Flap Yellow** (flap-yellow-bright).

### Secondary
- **Arrived Green** (arrived-green): done and arrived. The Done and Done-with-it buttons, the done-today count in the top bar, DONE statuses, note rules, the "you placed this" chip and the confirmation toast. Text on green is **Arrived Green Ink** (arrived-green-ink), never white.
- **Break Green** (break-green): the timer band during a break, on the clock and the favicon, in place of the yellow focus band. Same value as Arrived Green.

### Tertiary
- **Quadrant colors** (quadrant-do orange, quadrant-plan blue, quadrant-quick green, quadrant-later steel): the four Eisenhower boxes, shown only as a 9px square beside the quadrant name in the Platform column and Matrix headings.

### Neutral
- **Board Navy** (board-navy): page ground, top bar, focus overlay, field and first-step backgrounds, text on yellow.
- **Deep Board Navy** (board-navy-deep): flap tile backgrounds, message lines and the capture bar; the darkest layer.
- **Panel Navy** (panel-navy): side panels, the plan card and dialogs.
- **Row Navy** (row-navy): every board row, arrival row and loose-end row.
- **Row Hover Navy** (row-navy-hover): hovered rows, opened rows, hovered buttons and segments, selected plan rows.
- **Boarding Navy** (boarding-navy): the one boarding row, a bluer step that marks "this one now".
- **Rule Navy** (rule-navy) and **Strong Rule Navy** (rule-navy-strong): borders, dividers, switch tracks, dashed message and call-to-action outlines, the steps line.
- **Board White** (board-white): body text and default controls. **Task White** (task-white): task titles, first steps and the clock readout, a step brighter than body text.
- **Dim Steel** (dim-steel) and **Low Dim Steel** (dim-steel-low): secondary text, labels, column heads, waiting statuses; the lower one for placeholders, past statuses and provenance.
- **Clock Dial** (clock-dial), **Clock Rim** (clock-rim) and **Clock Hand** (clock-hand): the station clock only. The dial is a radial navy gradient lit from the upper left; the rim a vertical metal gradient; hands are split into a lit half and a #c3d2e4 shaded half.

### Named Rules
**The No Red Rule.** Nothing on the board is signal red: no red buttons, badges, warnings or overdue states. (The PR and Jira status icons use GitHub's own state colors at icon size; they are data, not alarms.)

**The One Voice Rule.** Flap yellow is what the board says. On any screen the yellow fills are the boarding tiles, the one primary action and selected segments; everything else yellow is text.

**The Arrived Rule.** Green means done or arrived. It never marks progress, urgency or a quadrant other than Quick.

## Typography

**Display Font:** Barlow Condensed (with Arial Narrow, system-ui)
**Body Font:** Barlow (with system-ui, -apple-system, Segoe UI)

**Character:** Barlow Condensed is the DIN-like lettering of a station board, set in caps for headings, statuses and labels and in mixed case for task titles. Barlow is its quieter sibling for sentences, controls and anything he reads at length. Both are self-hosted (weights 400, 500, 600 for Barlow; 500, 600, 700 for the condensed cut).

### Hierarchy
- **Display** (Condensed 700, 40px, line-height 1, 0.05em, uppercase): screen titles such as DEPARTURES. Shutdown uses 48px and the closed board 56px in flap yellow.
- **Headline** (Condensed 700, 24px to 30px, line-height 1 to 1.1, 0.05em, uppercase): Matrix quadrant names, the plan card, the check-in card, shutdown section heads, dialog titles.
- **Title** (Condensed 600, 21px, line-height 1.2): task titles in rows, mixed case, task white. The boarding row raises it to 30px/1.05; the focus overlay to 46px/1.04 at weight 700.
- **Time** (Condensed 600, 24px, line-height 1, flap yellow, tabular): departure times inside flap tiles; 26px on the boarding row.
- **Status** (Condensed 600, 17px, 0.07em, uppercase): flap-tile statuses, right aligned.
- **Readout** (Condensed 600, 44px, 0.04em, tabular): the timer readout under the clock; 88px in the focus overlay with a 28px dim "left".
- **Message** (Condensed 600, 17px/1.3, 0.03em, flap yellow): the board's message lines.
- **Body** (Barlow 400, 16px/1.5, tabular): prose, explanations and messages; detail text capped at 68ch.
- **Control** (Barlow 500, 14px/1.2): buttons, tabs (15px), segments, summaries.
- **Label** (Condensed 600, 13px, 0.12em, uppercase, dim steel): column heads, panel titles, section labels such as LATER DEPARTURES.

### Named Rules
**The Board Speaks Condensed Rule.** Anything the board displays (times, statuses, titles, headings, column heads) is Barlow Condensed. Anything he reads as a sentence or presses as a control is Barlow.

**The Tabular Rule.** Numerals are tabular on every surface so times and counts never jitter as they change.

## Layout

The Today screen is a two-column grid inside a 1440px container: the departures board takes the flexible column, a 340px side column holds the station clock panel above the "What fits right now?" filter, with a 32px gap. Page gutters are 32px. A sticky 64px top bar carries the wordmark, tabs, live clock, done count and two small actions; a fixed capture bar in deep navy sits at the bottom, so main content reserves 160px of bottom padding.

The board is a four-column grid (92px time, flexible task, 200px platform, 170px status, 16px gap, 16px side padding) under a 2px board-white rule beneath the column heads. Rows stack with 2px gaps that show the ground through, like flap modules. Row detail indents to 112px so it lines up with the task column. Matrix is a 2x2 grid with 24px gaps and a three-column compact row (task, 64px time, 132px status).

The focus overlay is a fixed full-screen layer: clock column (300px to 460px) and task column (up to 640px) centred with a 64px gap, below its own 64px bar.

Spacing is an 8px-based rhythm with 2px for row gaps, 12px and 16px inside rows and panels, 20px panel padding, 24px and 32px between regions.

Responsive behavior:
- **At 1180px and below** the side column drops under the board as a two-column panel row, and the board narrows to 88px / flexible / 160px / 160px.
- **At 900px and below** gutters become 16px, the top bar wraps with full-width tabs, the column heads and the Platform column hide (the meta line moves under the title), the row grid becomes 76px / flexible / auto, the clock and filter panels hide and the filter moves above the board as compact segments, Matrix becomes one column, and the focus overlay stacks to one column with a 240px clock and a 56px readout.

## Elevation & Depth

The system is flat and tonal. Depth comes from navy steps: deep navy for tiles, message lines and the capture bar, board navy for the ground, panel navy for panels and dialogs, row navy for rows, then row-hover and boarding navy for the active row. Borders in rule navy separate what tone does not.

### Shadow Vocabulary
- **Floating notice** (`box-shadow: 0 12px 32px rgba(0, 0, 0, .35)`): only on the bottom notice that floats over the board. No other surface casts a shadow.
- **Last call underline** (`box-shadow: inset 0 -2px 0` in flap yellow): the 2px yellow underline inside flap tiles for a LAST CALL status. It is a marking, not elevation.
- **Dialog backdrop** (`rgba(4, 12, 24, .7)`): dims the board behind dialogs.

### Named Rules
**The Tonal Step Rule.** Lift a surface by moving it one navy step, never by adding a shadow. The floating notice is the only exception.

## Shapes

Corners are small and practical: 2px on flap tiles, 6px on buttons, fields, segments and dashed outlines, 8px on panels and cards, 10px on dialogs, and a full pill only on the confirmation toast and the switch. Board rows themselves have square corners; they read as one continuous board broken only by 2px gaps.

Each flap tile is a dark rectangle with a 1px black hairline across its middle, the split where the flap folds. The station clock is the one round object: a navy enamel dial in a 9px metal rim, white hour batons, fine minute ticks, large condensed numerals, a small FOCUS wordmark, tapered two-tone hands with a soft drop shadow, and a thin yellow second hand whose counterweight is a tiny split-flap tile. The Calling at steps run down a 2px vertical line with 20px ring markers that fill yellow when ticked. Energy is three ascending 3px bars.

## Components

### Buttons
Plain, firm and labelled; one yellow action per context.
- **Shape:** gently rounded (6px), 38px minimum height, 7px 14px padding, 1px rule-navy border, optional 16px stroke icon before the label.
- **Default:** transparent with board-white text; hover fills row-hover navy and strengthens the border.
- **Primary:** flap yellow fill, navy text, weight 600; hover brightens to bright flap yellow. Used for Start focus and the one main action of a panel.
- **Go:** arrived green fill with green ink text for Done.
- **Ghost:** no border, dim steel text; hover lifts to board white.
- **Small:** 32px height, 4px 10px padding, 13px text, for the top bar and secondary rows.
- **Focus:** a 2px flap-yellow outline at 2px offset on every focusable element.

### Split-flap tiles (signature)
Time and status cells are rows of individual character tiles: deep navy, 2px corners, 2px apart, flap-yellow characters, a dark hairline across the middle. Spaces render as narrow empty gaps. The boarding status inverts to yellow tiles with navy characters. When a cell's text changes, each tile flips (a scaleY squash, 0.11s, two steps, four times) with a 40ms stagger per character.

### Board rows
- **Row:** row navy, 58px minimum height, the four-column grid, pointer cursor; hover moves one step lighter. Filtered-out rows drop to 0.36 opacity.
- **Boarding row:** boarding navy, 84px minimum, larger time and title, expanded detail: the why line, the yellow-labelled first step in a board-navy box, action buttons, message drafts, then a disclosure for source and more options.
- **Opened row:** row-hover navy with the same detail.
- **Section heads:** label-style caps with a dim note at the right.

### Message lines
The board's own announcements: deep navy strips, 42px minimum, one flap-yellow condensed line each, with " · more" in dim steel opening details below. Stacked lines are separated by a 1px board-navy rule.

### Station clock (signature)
The focus timer is an original station clock drawn in SVG. When a session runs, a 6px band just inside the rim (yellow, break green during a break) spans the remaining minutes from the minute hand and ends at a ring marker, the departure; it drops to 0.4 opacity when paused. The second hand ticks once a second with a short overshoot (0.32s, cubic-bezier(.34, 1.9, .5, 1)) and is hidden under reduced motion. The readout sits below in large condensed tabular numerals.

### Segmented controls
- **Style:** a 1px rule-navy outline with 6px corners, equal-width segments divided by rule lines, 38px tall, Barlow 500 14px.
- **State:** hover fills row-hover navy; the pressed segment fills flap yellow with navy text at weight 600.

### Navigation
Tabs in the top bar are Barlow 500 15px in dim steel with a 3px bottom border that turns flap yellow on the current tab, which also lifts to board white. Counts beside a tab are small condensed numerals. At 900px the tabs take a full-width row of their own.

### Panels and cards
- **Corner Style:** 8px.
- **Background:** panel navy, 1px rule-navy border, 20px padding.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Plan and check-in cards:** a 1px flap-yellow border instead of rule navy to mark a question the board is asking.
- **Dashed outlines:** message drafts and the plan call-to-action use a 1px dashed strong rule border at 6px.

### Inputs / Fields
- **Style:** board-navy fill, 1px rule-navy border, 6px corners, 8px 12px padding, 15px Barlow; the capture bar's field is 16px with 8px corners and 12px 16px padding.
- **Focus:** border turns flap yellow; the caret is flap yellow.
- **Switch:** 36 by 20px track in rule navy with a white knob; on, the track turns flap yellow and the knob turns navy.

### Focus overlay
A full-screen board-navy layer with its own bar: the clock large on the left, the task title in 46px condensed white on the right, the first step in a row-navy card at 26px, then Pause, +5 min, Done with it and Stop. The check-in card replaces controls at the end with a yellow-bordered card and yellow condensed heading.

### Toast and notice
The confirmation toast is an arrived-green pill with green ink text at the top. The notice is a panel-like strip that rises from above the capture bar, the only shadowed surface.

## Do's and Don'ts

### Do:
- **Do** compute and show a departure time for every waiting row; time on the board is the product.
- **Do** keep the clock in the board's colors: navy, white, yellow, break green.
- **Do** use one flap-yellow primary action per context and let the other actions be outline or ghost buttons.
- **Do** set times, statuses and titles in Barlow Condensed and sentences and controls in Barlow, with tabular numerals.
- **Do** separate board rows with 2px gaps on the ground colour instead of borders.
- **Do** lift surfaces by one navy step rather than with shadows.
- **Do** flip flap tiles in a staggered cascade when their text changes, and remove all motion under reduced motion.
- **Do** collapse to one column at 900px with the filter as compact segments above the board.

### Don't:
- **Don't** use red for warnings, overdue items, badges or destructive buttons.
- **Don't** add a light theme; the board is dark only.
- **Don't** animate anything other than the flap cascade, the clock hands and small state transitions (button colour, switch knob, toast and notice entrance).
- **Don't** add shadows to rows, panels or buttons.
- **Don't** introduce colours outside the navy, yellow, white, green and quadrant palette.
- **Don't** set prose or controls in condensed caps.
- **Don't** show overdue walls, streaks or loss counters.
