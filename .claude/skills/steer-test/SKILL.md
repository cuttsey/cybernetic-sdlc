---
name: steer-test
description: Run the acceptance tests and record the result as evidence. Use after the build gate passes.
---

# Test stage

Goal: every acceptance check and constraint passes against the current code.

1. Run `python3 -m steer checks --intent <id> --attempt <n> --producer agent:builder`. It runs the acceptance tests and writes `evidence/<intent>/test.json` with the counts and a fingerprint of the code.
2. Run `python3 -m steer gate test --intent <id>`. Stale evidence, a failing test or a check with no passing test returns the work to build.
3. On a return, the builder reads the failing check ids and changes something. Count the attempt. At the limit on the card, stop and escalate to the tech lead.

The test stage is checked by machines. Nobody is asked to approve it.
