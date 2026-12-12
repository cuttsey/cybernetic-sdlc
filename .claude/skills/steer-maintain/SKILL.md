---
name: steer-maintain
description: Review the outcome for every group of people and the health of the behaviour model after release. Use at the review date, or when a reading drifts.
---

# Maintain stage

Goal: the outcome is on target for every group of people, the model still accounts for what they do, and the learning is recorded.

1. Start the `monitor` agent. It reads the outcome, each circumstance against its limit, the residual and the predictions.
2. Run `python3 -m steer gate maintain --intent <id>`.
3. If a circumstance is beyond its limit while the headline is met, the gate returns to understand: an average is hiding a group. If the share of demand that fits no circumstance passes its stop threshold, the gate stops: the model no longer matches what people do.
4. The monitor writes the review with `python3 -m steer report`, adds the learning to the ledger with the right kind (work fixed, rule added, standard changed, goal changed or model changed), and records `review_recorded=true` only after both.
5. Run `python3 -m steer gaps --intent <id>`. A missed prediction, a circumstance past its limit or demand the model cannot place all call for a fresh look at real people, so name where someone should go and see before the return to understand.
6. Feed back to discovery. Run `python3 -m steer summary --intent <id>` and give the person the ranked "what to learn next" list, so the next round of discovery starts from what this release taught.
7. Ask the service owner to approve the review. A return to understand starts the loop again with the model as the first thing to doubt.
