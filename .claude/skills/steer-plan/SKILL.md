---
name: steer-plan
description: Turn an accepted behaviour model into a checkable goal, an intent with a purpose, an outcome, acceptance checks and constraints. Use after the understand gate passes.
---

# Plan stage

Goal: the goal traces back to what people want, is owned, measurable and has baselines.

1. Confirm the understand gate has advanced. If not, go back and run `steer-understand`.
2. Start the `drafter` agent. It runs `python3 -m steer new intent INT-XXXX slug`, then fills in the draft from the model: the purpose names the desired outcomes it serves, the outcome is one behaviour's reading with baseline, target and tolerance, and every acceptance check says whom it serves or protects.
3. Check the chain: `python3 -m steer chain --intent <id>` shows each desired outcome, most underserved first, down to its behaviour, measure and checks. Any desired outcome with no check is a gap to name, not to hide.
4. Start the `challenger` agent on the draft. It looks for checks that serve nobody, targets with no baseline, tolerances wide enough to hide a miss and scope wider than the change needs.
5. Run `python3 -m steer validate --file <draft>` until clean.
6. Hand to the person to accept and promote the draft to `intents/`, and record it with `steer lock`.
7. Run `python3 -m steer gate plan --intent <id>`, then ask the product owner to approve if the gate is waiting on approval.
