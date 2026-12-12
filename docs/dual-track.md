# How this follows the dual-track method

The agents work to the same model as the [dual-track method](https://jamieacutt.com/dual-track-method/v2/). It runs two tracks at once. Discovery works out what to build and runs ahead. Delivery builds it. A gate sits between them, and what is learned after release returns to discovery as a ranked list of what to learn next.

## The mapping

| Dual-track method | Here | Where to look |
| --- | --- | --- |
| Frame the opportunity: an opportunity brief | The compass and the behaviour model, then the opportunity brief in the summary | `[compass]` in `models/`, `make summary` |
| Learn and validate | The understand, plan and design stages, grounded in first-hand evidence | `steer-understand`, `steer-observe`, `steer-interview`, `steer-walk` |
| Pass the gate, with a written reason if it returns | Each gate returns advance, return or stop, with reasons | `steer gate`, the gate decisions in the summary |
| Build and ship | The build, test and deploy stages | `steer-build`, `steer-test`, `steer-deploy` |
| Measure and feed back: ranked discovery priorities | The maintain stage and `steer gaps`, shown as "what to learn next" | `steer-maintain`, `steer gaps` |
| Success brief | The intent: purpose, outcome with baseline, target and tolerance, acceptance checks | `intents/INT-*.toml`, the success brief in the summary |
| Customer compass: outcome, customer and vision | The `[compass]` table: vision, outcome, customer | `models/MOD-*.toml` |
| Name the corner before planning | `outcome_known` and `method_known`. Only when both are true is the work a recipe. Otherwise it is discovery | `compass_mode` in `steer/behaviour.py` |
| Amplify, then attenuate; people decide | The researcher diverges, then converges. Every merge is an attenuation with an owner and a review date | `researcher`, the `attenuation` table in the model |
| Artefacts people can read | `reports/<intent>-summary.md`, one page in plain English | `make summary` |

## What the agents produce for people

`python3 -m steer summary --intent INT-0001` writes `reports/INT-0001-summary.md`. It holds four parts.

1. **Opportunity brief.** Who it is for, the vision, the outcome, whether this is discovery or a recipe, and the people ranked by how badly they are served.
2. **Success brief.** The purpose, how we will know, and what checks it.
3. **Gate decisions.** Advance, return or stop for each stage, in plain words, with the reasons.
4. **What to learn next.** The least-evidenced circumstances where the most is at stake, ranked.

## What is not copied

The method names six gate conditions, a playbook of thirty plays, a RACI for four core roles, and a buffer of validated backlog held at two to three sprints. This repository does not model those. It has seven gates of its own, each decided by a person or a machine check, and no backlog. The mapping above covers the parts the agents use.
