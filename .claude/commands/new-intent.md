Draft a new intent for: $ARGUMENTS

1. Run `python3 -m steer new intent INT-XXXX short-slug`, choosing the next free id.
2. Fill in every field of the draft in `intents/drafts/`. Use the goal ladder: purpose with no numbers, an outcome with a baseline, target, tolerance and dates, machine-runnable acceptance checks, and at least one constraint.
3. Name three to five measures from `measures/`. Every flow measure needs a guardrail. If a card is missing, draft it with `python3 -m steer new measure <id>` and say so.
4. Run `python3 -m steer validate --file <draft>` and fix every problem.
5. Stop. Do not move the draft into `intents/`. A human accepts it.
