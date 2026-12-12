---
name: steer-loop
description: Run the cybernetic SDLC for one intent from understanding the people to maintaining the result. Use when asked to deliver, run, continue or resume an intent, or to move a change through the gates.
---

# Run the loop for one intent

You orchestrate. You do not produce the stage work yourself: each stage has an agent, and the gate decides. Work in this order and never skip a stage.

| Stage | Producer agent | Skill with the detail | Who checks |
| --- | --- | --- | --- |
| understand | researcher | steer-understand | challenger reviews, a person accepts |
| plan | drafter | steer-plan | challenger reviews, a person accepts |
| design | designer | steer-design | challenger reviews, a person approves |
| build | builder | steer-build | the scope check |
| test | builder | steer-test | the acceptance tests |
| deploy | releaser | steer-deploy | a person approves |
| maintain | monitor | steer-maintain | a person approves |

## Two tracks

The seven stages run as two tracks, as in the dual-track method. **Discovery** works out what to build: understand, plan and design, with the customer compass named first. **Delivery** builds it: build, test and deploy. Discovery runs ahead, so delivery only picks up work that has been through the gates. Maintain closes the loop: what it finds returns to discovery as a ranked list of what to learn next (`python3 -m steer gaps`). Where the compass says the outcome and the method are both known, the work is a recipe and discovery can be short. Anything else is discovery, and it ends when the model is accepted, not on a date. People decide at every gate and agents only propose.

## For each stage

1. Read `stages/<stage>.toml` for the goal, `max_attempts`, `return_to` and `escalate_to`. These are standards. Never edit them.
2. Start the producer agent with the Agent tool, naming the intent and the stage, and following the stage's skill.
3. For understand, plan and design, start the `challenger` agent on the artefact before any person is asked. Give it the artefact and the repository only, not the producer's reasoning. Show the person its findings.
4. Run `python3 -m steer gate <stage> --intent <id>`. Exit 0 means advance, 1 means return, 2 means stop.
5. If the gate returns because an approval is missing, ask the person with AskUserQuestion. Show the evidence and the challenger's findings and offer approve, return or stop. If they approve, run `python3 -m steer approve <stage> --intent <id> --by human:<their role>`. Claude Code will ask them to confirm that command, and that confirmation is the approval. Never write an approval any other way and never approve on a person's behalf.
6. Decide by the gate result:
   - **advance**: go to the next stage.
   - **return**: go back to the stage named in `return_to` with the gate's reasons, and count the attempt. The producer must change something, not repeat itself.
   - **stop**: do not continue. Tell the person named in `escalate_to` what stopped and why, with the gate's reasons, and wait.
7. Three attempts is the limit at most stages (`max_attempts` on the card). Past it, stop and escalate. Do not try again quietly.

## Going to see

The understand stage starts from `python3 -m steer gaps`. To close a gap use `steer-observe` (a person watches), `steer-interview` (real, consenting people, with an approved guide) or `steer-walk` (an agent uses the product, which shows the place and not the customer). Simulated participants are never evidence.

## Where a person must act

Agents may not write to `models/MOD-*.toml` or `intents/INT-*.toml`. When the researcher or drafter has a draft that a person accepts, tell the person exactly what to do, then wait: set `status = "accepted"` in the draft, move it with `git mv models/drafts/<file> models/<file>` (or the intents equivalent), and record the change with `python3 -m steer lock --reason "<why>" --proposed-by agent:<name> --approved-by human:<role>`. Then run the gate again.

## Rules

- Never lower a target, widen a tolerance or loosen a gate to turn a result green. If a standard looks wrong, say so and stop.
- A stop at understand or maintain usually means the model no longer matches what people do. That is a finding about the model, not a failure of the build.
- Write for people. At the end of every run give the person the one-page summary from `python3 -m steer summary --intent <id>`: the opportunity brief, the success brief, each gate decision in plain words, and what to learn next.
- Finish by running `python3 -m steer loop --intent <id>` and reporting which gates advanced, returned or stopped, and who is being asked to act next.
