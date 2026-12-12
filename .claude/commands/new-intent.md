Draft a new intent for: $ARGUMENTS

Work backwards from the behaviour model. If there is no accepted model for the people this serves, stop and use `/new-model` first.

1. Run `python3 -m steer new intent INT-XXXX short-slug`, choosing the next free id.
2. Name the model in `model`. List in `purpose.serves` the desired outcomes this work is for. Read them with `python3 -m steer chain` if an intent already exists, and start with the most underserved.
3. Fill in every field of the draft in `intents/drafts/`. Use the goal ladder: purpose with no numbers, an outcome that is the reading of one behaviour in the model (with a baseline, target, tolerance and dates), machine-runnable acceptance checks that each say which desired outcome they serve or whom they protect, and at least one constraint that says what it protects.
4. Every desired outcome in `purpose.serves` needs at least one check. If you cannot write one, say so in your report: either the outcome is not ready to build, or the model needs work.
5. Name three to five measures from `measures/`. Every flow measure needs a guardrail. If a card is missing, draft it with `python3 -m steer new measure <id>` and say so.
6. Run `python3 -m steer validate --file <draft>` and fix every problem.
7. Stop. Do not move the draft into `intents/`. A human accepts it.
