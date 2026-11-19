# People: who can unblock what

Copy this file to the `people` path in your config (default `~/.config/departures/people.md`) and
make it yours. It stays outside the repo. The morning scan reads it to know whom to ask and how to
bundle requests. Add a line when you learn something ("X owns Y", "Z is out until ...").

## My own limits
- I cannot merge in `acme/api`. Someone with merge rights must approve and merge.

## Where people are
- **Slack (my team):** Alex, Sam. Review asks for them go to **#team-reviews** as one message, not DMs.
- **Teams (the client):** Robin, Kim. DM only the person who must act.

## People
- **Alex** (GitHub `alex-example`): reviews `api`. Casual.
- **Robin** (GitHub `robin-example`): owner of `billing`, their approval is needed there. Can merge in `api`.
- **Kim**: product owner for checkout; asks product questions. Out Dec 1-5.

## Usual topics
- `Checkout redesign`: PROJ-120, PROJ-134 and the PRs on them. Key `ask:checkout-redesign`.

## How I like to ask
- One message per person, with every related request in it. Not one message per PR.
- Before drafting, read my last 20 to 40 messages in that chat and copy my tone, language and length.

### How I write
- Short and plain. Opens with "Hey", then the ask in one line: "Could you take a look at those PRs".
  No "when you have a moment", no sign-off.
- Bare links on their own lines, no bullets.
- One line of context at the end saying what they are for.
- Thanks is "thanks", sent later, never pre-written in the ask.
