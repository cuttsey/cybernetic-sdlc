---
name: steer-deploy
description: Prepare release evidence and ask a person to approve. Use after the test gate passes.
---

# Deploy stage

Goal: humans approve with evidence, and no flow or health measure is outside its band.

1. Start the `releaser` agent. It reports every flow and health measure outside its band, including suspected gaming, records the days since the rollback was last rehearsed (never estimating it), and writes release notes naming the circumstances that could be hurt.
2. Run `python3 -m steer gate deploy --intent <id>`. A measure in stop, such as an improvement that appears while its guardrail worsens, stops the release. Approval cannot override a stop.
3. If the gate is waiting only on approval, ask the release manager with AskUserQuestion, showing the evidence, and record it with `python3 -m steer approve deploy --intent <id> --by human:release-manager`. Claude Code asks them to confirm that command.

This repository has no deployment tool. The skill never releases anything itself.
