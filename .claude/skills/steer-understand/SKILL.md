---
name: steer-understand
description: Draft or refresh the behaviour model of the people a change is for. Use at the start of any intent, when a model is missing, or when the maintain stage returns work here.
---

# Understand stage

Goal: the people, their circumstances and what they want are modelled well enough to steer by.

Go and see for yourself. Second-hand reports are not evidence of customers. The loop climbs from summaries towards raw material and, where only a person can, towards observation.

1. Check whether a model already exists for these people: `ls models/` and `python3 -m steer model`. If one is accepted and healthy, record that and move on. If it is stale, missing a circumstance or in `look` or `stop`, refresh it.
2. Run `python3 -m steer gaps --model <id>` and show the person the ranking. Then start the `researcher` agent. It ingests raw material with `steer raw add`, drafts in `models/drafts/` with a verbatim quotation for every claim, and says "no evidence yet" where there is none. It never invents people, quotations or scores.
3. Close the gaps with `steer-observe`, `steer-interview` and `steer-walk` as fits. Ask the person for what only they can supply: the raw material (recordings, transcripts, tickets, data), the importance and satisfaction scores from the people described, and observations. Observations are the go-and-see itself: someone listens in on calls, sits in a branch or watches someone use the product, then records it with `steer raw add observation ... --by human:<name> --observed-by human:<name>`. Claude Code asks them to confirm that command. Never record one for them.
4. Start the `challenger` agent on the draft. It looks for uncited claims, demographics posing as circumstances, solutions posing as desired outcomes, limits that sit where the reading already is, and groups a good headline would hide.
5. Run `python3 -m steer validate --file <draft>` and `python3 -m steer trace --model <id>`, and fix every problem. The trace checks every quotation against the raw file and shows how close each circumstance sits to real people.
6. Hand to the person to accept. The model is a locked standard: they set `status = "accepted"`, `git mv` it into `models/`, and run `steer lock`.
7. Run `python3 -m steer gate understand --intent <id>`. It passes only when the model is accepted, grounded (enough circumstances on fresh first-hand evidence and at least one observation by a person), the share of demand it cannot place is under its look threshold, and a person other than the producer has approved.

If the gate stops because demand fits no circumstance, the model is wrong or out of date. Do not plan on top of it.
