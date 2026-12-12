# The agents and skills

The engine judges a loop. These files perform one. Everything lives under `.claude/` and runs in Claude Code.

## Shape

One skill per stage, one orchestrating skill, three skills for going to see, and nine agents.

| Stage | Skill | Producer | Independent check | Gate decided by |
| --- | --- | --- | --- | --- |
| understand | `steer-understand` | `researcher` | `challenger` | a person |
| plan | `steer-plan` | `drafter` | `challenger` | a person |
| design | `steer-design` | `designer` | `challenger` plus the trace check | a person |
| build | `steer-build` | `builder` | the scope check | the engine |
| test | `steer-test` | `builder` | the acceptance tests | the engine |
| deploy | `steer-deploy` | `releaser` | the measures | a person |
| maintain | `steer-maintain` | `monitor` | the measures and the model | a person |

`steer-loop` runs them in order, reads each gate's exit code (0 advance, 1 return, 2 stop), pauses for people, and escalates at the attempt limit.

Start it with a request such as "run the loop for INT-0001". Or use a stage skill alone, for example "draft the model for savings customers".

## What stops an agent marking its own homework

1. **Two commands, two identities.** `steer evidence` records work and refuses any producer that is not `agent:`. `steer approve` records an approval and refuses anything that is not `human:`, refuses the producer, and refuses machine-checked stages. No command lets an agent approve.
2. **A permission prompt.** `.claude/settings.json` marks `steer approve` and `steer lock` as `ask`, so Claude Code stops and asks the person before either runs. Pushes and moves of models and intents into place ask too.
3. **A hook.** The existing guard blocks edits to standards, so no agent can loosen a gate, a target or a model.
4. **A separate reviewer.** The `challenger` has no write tools. It reads the artefact cold and reports. It cannot approve.
5. **Promotion is a person's act.** Agents draft into `models/drafts/` and `intents/drafts/`. A person moves a draft into place and locks it.

## Going to see for yourself

An agent cannot stand where the customer is. The loop therefore measures how close the evidence sits, and refuses a model that rests on summaries.

| Grade | What it is | Who can record it |
| --- | --- | --- |
| observed | A person watched or listened in the real setting and recorded it | A person only, with `raw add observation` (Claude Code asks first) |
| recorded | Unprocessed material: transcript, ticket, replay, event data, recording | Anyone, including agents |
| reported | Someone's summary or study | Anyone, and it is the weakest grade |

The grade comes from the kind of material, never from what its adder says. The model cites raw material through `[[evidence]]` entries with a quotation, and `steer trace` checks that every quotation appears word for word in the raw file. A `[grounding]` policy in the model says how much must rest on fresh first-hand evidence and how many observations a person must have made. The understand gate enforces it, and `steer gaps` ranks where to go next. The `second-hand` scenario shows the gate refusing a model built on summaries (`make demo-secondhand`).

The rungs, from nearest the customer, and what is built for each:

| Rung | What it is | Built | Skill and agent |
| --- | --- | --- | --- |
| Simulated participants | An LLM role-playing customers | Refused by the raw store. Rehearsal only | None, by design |
| Reports and aggregate readings | Someone else's summary, or counts | Graded `reported`, the weakest | `researcher` |
| Raw artefacts of real people | Transcripts, tickets, replays, event data | `raw add`, hashes, verbatim quotation check | `researcher`, `steer-understand` |
| Walking the product | An agent uses the real product in a safe environment | Kind `walk`, graded `walked`, a log template that must state no real data and no real transactions, hashed screenshots | `walker`, `steer-walk` |
| Interviewing real people | An agent moderates with consenting participants | Guide lint, a person's approval tied to the guide's hash, consent reference required, ingest refused without a current approval | `interviewer`, `steer-interview` |
| A person in the real setting | Someone watches or listens where it happens | `brief` prepares them, a template with every section required, only a person can record it | `steer-observe` |

A walk shows the place and not the customer, so it never counts towards a circumstance's first-hand evidence on its own. A recording or observation of a real person does.

The interview lint follows the rules in Fitzpatrick's *The Mom Test*: <cite index="49-1">talk about their life instead of your idea, ask about specifics in the past instead of generics or opinions about the future</cite>, and listen more than you talk. Hypotheticals, leading questions, pitches and invented prices are errors. Generalisations and yes or no questions are warnings. A guide with no consent section is an error.

What is not built, and cannot be built here:

- **A research platform.** Nothing in this repository recruits participants, collects consent or records conversations. The interviewer drafts and lints the guide, and ingests the results. Running interviews needs a platform and connector that your organisation has set up and had reviewed.
- **Compliance review.** The guide asks for consent text and stop rules. Whether they meet your obligations is for whoever looks after consent and data protection to decide.
- **A browser in every session.** The walker needs a browser tool and a safe environment that a person names. Without them it stops.

## What this does not give you

- **Real enforcement of who approved.** In an interactive session the prompt is the approval. A person can click through it, and a determined agent could write the JSON by hand if the hook did not stop it. For anything that matters, require review by `CODEOWNERS` on a pull request, and have the pipeline run `steer gate`. `CODEOWNERS` still holds placeholders you must replace.
- **Independence from shared context.** A subagent starts with its own context, but it uses the same model. The challenger lowers the chance of shared blind spots. It does not remove it. A person is the check that counts.
- **Customer data.** The researcher can structure what you give it. It cannot interview anyone. Scores for importance and satisfaction come from the people described, or they are not in the model. The example raw material is invented and labelled so.
- **Meaning.** The engine proves a quotation exists and how old it is. Whether it supports the claim is a judgement for the challenger and the research lead.
- **A deployment tool.** The releaser prepares evidence. Nothing here releases software.
- **Trend detection on behaviour.** The gates read the latest reading of each behaviour and of the unplaced share of demand. Drift rules over their history are not built yet.

## Try it without risk

```
python3 -m steer evidence understand --intent INT-0001 --by agent:researcher --artefact models/MOD-0001-address-change.toml
python3 -m steer approve understand --intent INT-0001 --by human:research-lead
python3 -m steer gate understand --intent INT-0001
```

Do this in a scratch copy, since it changes the evidence files.
