---
name: steer-design
description: Write the specification that links every requirement to an acceptance check. Use after the plan gate passes.
---

# Design stage

Goal: every requirement traces to a check, and every check is covered.

1. Start the `designer` agent. It writes `specs/<intent>/spec.toml`, with each requirement covering at least one acceptance check or constraint by id, and every check covered.
2. Run `python3 -m steer gate design --intent <id>` to see the trace result before anyone is asked.
3. Start the `challenger` agent. It looks for requirements that no test could fail and checks that nothing covers.
4. Ask the person to approve the design gate. Show them the trace and the challenger's findings.

If the design shows the intent is wrong, stop and say so. The designer does not edit the intent.
