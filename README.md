# Cybernetic SDLC

Adaptive software that powers better customer outcomes. Cybernetic SDLC is a customer-obsessed agentic SDLC boilerplate: AI agents start from a model of the people the software serves, check it against first-hand evidence, and go back to those customers whenever the software misses. It steers delivery by goals, measures and exit criteria, with a full working example. Standard library Python only.

Most AI-assisted delivery set-ups make work faster and then hope. This one starts from the people the software is for. Software exists to support or change what people do, so the steering system must hold a model of those people that is as rich as the situations they are really in. Everything else is worked backwards from that model. It gives the system what it needs to steer itself: a model of the people it serves, a goal it can read, measures with baselines and tolerances, exit criteria that say what evidence is enough, an independent checker, a stop rule, and a way to question the standard itself. It runs on the Python standard library alone. There is nothing to install.

It is the working companion to the article *The cybernetic SDLC playbook: steering software delivery with AI agents*.

A nine-step interactive walkthrough, using one address change as the example, is on the project site, which is intended to live at [jamieacutt.com/agentic-sdlc](https://jamieacutt.com/agentic-sdlc). Its source is in [`site/`](site/): static HTML and CSS with no build step, with `index.html` as the entry page.

## Quick start

```bash
git clone https://github.com/cuttsey/cybernetic-sdlc.git
cd cybernetic-sdlc
make test         # engine tests
make demo         # validate, run the acceptance checks, clear all seven gates
make chain        # trace what people want, forwards to the checks that prove it
make demo-all     # the happy path plus five scenarios where the system refuses to proceed
```

You need Python 3.11 or later (for `tomllib`) and `make`. Every command is also available as `python3 -m steer <command>`.

## The seven questions

A delivery system steers only if it can answer all seven. Each one has a home in the repository. The first answer starts with people.

| Question | Where the answer lives |
| --- | --- |
| What is it for, and for whom? | `models/MOD-*.toml`: the people, their circumstances, what they want. Then `intents/INT-*.toml`, traced back to it |
| How will we read progress? | `measures/*.toml`, `data/readings/*.csv`, and a limit for every circumstance in the model |
| What standard counts as good? | The outcome target and tolerance, and each measure's baseline band |
| Who or what compares reading to standard? | `steer/gates.py` and an independent `checked_by` in every piece of evidence |
| What corrects, and when does it stop? | `stages/*.toml`: `return_to`, `max_attempts`, `escalate_to` |
| What evidence lets work advance? | The `[[pass]]` levels in each stage card |
| Who questions the standard? | `policy/standards.lock`, `ledger/corrections.jsonl`, review dates, and the model's own residual and predictions |

## How it works

Work is steered backwards from what people want. There are two files, and the first comes first.

A **behaviour model** (`models/MOD-*.toml`) describes the people the software is for and the people who serve them. For each *circumstance* they are in (a situation in their own words, not a demographic), it records what they want, the behaviour that would show it being met, and predictions the team is willing to be wrong about. Every circumstance gets a *limit*: the worst acceptable reading, so a good average cannot hide a group who are worse off. Anything the team chooses to merge is recorded as an *attenuation* with an owner and a review date, because every merge loses variety. Where two outcomes pull against each other, a *trade-off* records who decided.

An **intent** (`intents/INT-*.toml`) is then worked backwards from the model, using a four-rung ladder.

1. **Purpose.** One sentence, in the customer's words, with no numbers, naming the desired outcomes in the model it serves.
2. **Outcome.** The reading of one behaviour in the model, with a baseline, a target, a tolerance and a review date.
3. **Acceptance.** Checks a machine can run, such as `AC-1`. Each says which desired outcome it serves, or whom it protects. A check that serves nobody is refused, and so is a desired outcome that nothing checks.
4. **Constraint.** What must never happen, such as `C-1`, and whom it protects.

Run `make chain` to read the ladder from the top: for each desired outcome, who wants it, how underserved it is (importance plus any shortfall in satisfaction, after Ulwick's outcome-driven innovation), what would show it met, and which checks prove it.

The work then passes through seven stages: understand, plan, design, build, test, deploy, maintain. The first gate checks the model, not the code. Each stage has a card in `stages/` that names the evidence it needs, the kinds of checker allowed, and the pass levels. When a gate is evaluated there are only three answers.

- **Advance.** Every pass level is met by evidence from an independent checker.
- **Return.** Something is missing or wrong. The work goes back to the stage named in `return_to`, with the reasons attached. A missed outcome returns to *understand*, because the first thing to doubt is the model.
- **Stop.** A measure is in a stop state, gaming is suspected, the model no longer accounts for what people do, or the attempt limit is reached. A named human is asked to decide.

The model is itself judged. Its **residual** is the share of observed demand that no circumstance accounts for. Its **predictions** are set against what happened. Its **attenuations** go stale on their review dates. A model that stops matching reality stops the loop before anything more is built on it.

Measures are judged against their own baseline, using control-chart style rules rather than a fixed number someone guessed. Every flow measure is paired with a guardrail. If the flow measure improves while its guardrail moves the wrong way, the engine reports suspected gaming and stops.

## The dual-track method

The agents follow the same model as the [dual-track method](https://jamieacutt.com/dual-track-method/v2/): discovery runs ahead of delivery, a customer compass is pointed before planning, and every stage produces something a person can read. Each model carries a `[compass]` (vision, outcome, customer, and whether the outcome and method are known). `make summary` writes a one-page plain-English account: opportunity brief, success brief, gate decisions and what to learn next. [docs/dual-track.md](docs/dual-track.md) maps one to the other.

## At enterprise scale

Two additions make the model usable in a large organisation. [docs/enterprise.md](docs/enterprise.md) marks what the repository builds and what it only specifies.

- **A goal hierarchy.** `goals/tree.toml` links delivery and experience measures up through customer and business outcomes to the financial and conduct outcomes the board is held to. Each link is a claim with a mechanism, a grade and an owner. `make goals-sight` shows the predicted effect of an intent on the top tier and its weakest link. `make goals-test` checks each claim against the readings.
- **Connectors.** `connectors/registry.toml` registers each outside source of customer data (transcripts, research, analytics, surveys, tickets, finance), read-only, with its grade, privacy class, owner and freshness. `steer ingest` is the only route in, and a scanner stops personal data. The `steer-connect` skill tells agents how to fetch from the firm's MCP servers and land the result.

## The worked example

`INT-0001` is a self-service address change, steered by `MOD-0001`, a model of four circumstances: a planned move, an urgent move, a customer who cannot pass the online checks, and the colleague on the phone. Working backwards exposed two gaps in the first version of this example, an assisted route for people the checks defeat and redirecting post already due, so both now have code and tests. It has real code (`example/app/address.py`), real acceptance tests (`example/acceptance/test_address.py`), and synthetic readings for four measures. All numbers are made up and fixed by a seeded script, so the output is the same on every machine. The Makefile pins the evaluation date to 2026-12-11 for that reason.

`make demo-all` shows six runs.

| Run | What changes | What the system does |
| --- | --- | --- |
| Happy path | Nothing | All seven gates advance |
| `scenarios/scope-breach` | The build touched `policy/autonomy.toml` | Build gate returns to design |
| `scenarios/gaming` | Review time improved, but escaped defects crept up | Deploy gate stops and escalates to the release manager |
| `scenarios/attempts` | The test stage has been attempted four times | Test gate stops and escalates to the tech lead |
| `scenarios/hidden-group` | The headline outcome is met, but people who fail the online checks are completing at 58 in 100 against a limit of 70 | Maintain gate returns to understand: an average is hiding a group |
| `scenarios/unmodelled-demand` | A quarter of contacts are about something no circumstance in the model accounts for | Understand gate stops and escalates to the research lead, before anything more is built |

Scenarios work by overlaying a few files over the real repository, so you can read exactly what differs. Exit codes are 0 for advance, 1 for return and 2 for stop, so CI can act on them.

## Run it with agents

Open the repository in Claude Code and ask it to run the loop for an intent. The `steer-loop` skill starts each stage's agent, has an independent `challenger` attack the work before a person sees it, runs the gate, and stops for a person wherever the stage card says a person decides. `docs/agents.md` shows how it works and what it does not guarantee.

## Layout

```
models/             the people: circumstances, desired outcomes, behaviour, predictions; drafts/ for proposals
intents/            goals, traced back to a model; drafts/ is where agents may propose new ones
measures/           one card per measure: question, owner, baseline, breach response
stages/             exit criteria for each stage
policy/             autonomy by risk class, protected paths, the standards lock
specs/              design artefacts that trace requirements to checks
raw/                first-hand material about people, hashed and never edited: transcripts, tickets, recordings, observations
interviews/         interview guides agents may draft, and the approvals a person has recorded for them
observations/       briefs that prepare a person to go and see
evidence/           what each stage produced, who produced it and who checked it
data/readings/      time series for each measure (synthetic in the example)
ledger/             every correction, tagged by what kind of learning it was
steer/              the engine (standard library only)
example/            the application under steering, and its acceptance tests
scenarios/          overlays that demonstrate refusal
templates/          starting points for new intents and measures
tests/              tests for the engine itself
.claude/            nine agents, a skill for each stage, one for the whole loop and three for going to see, a hook that blocks agent edits to the standards, and commands
.github/workflows/  CI that runs the same checks
```

## Commands

| Command | Purpose |
| --- | --- |
| `validate [--file F]` | Check models, intents, measure cards and stage cards, or one draft |
| `model` | Show the model's health: residual, predictions, limits by circumstance |
| `chain` | Trace each desired outcome forward to its behaviour, measure and checks |
| `measures` | Show each measure against its baseline band |
| `outcome` | Compare the outcome reading with its target |
| `checks` | Run acceptance tests and write test evidence |
| `gate STAGE` | Evaluate one stage |
| `loop` | Evaluate all stages in order |
| `scope` | Check changed files against the intent on the branch |
| `guard` | The Claude Code hook that blocks edits to protected paths |
| `ledger [add]` | Summarise or add to the correction ledger |
| `raw add KIND FILE` and `raw verify` | Add first-hand material (observation, transcript, ticket, replay, events, recording, walk or report), or check its hashes. Simulated participants are refused |
| `brief --circumstance C` | Prepare an observation brief for a person who is going to see |
| `interview lint F` and `interview approve F` | Lint an interview guide, and record a person's approval of its exact text |
| `trace` | Check every quotation in the model against the raw file and show how close each circumstance sits to real people |
| `gaps` | Rank where to go and see next |
| `evidence STAGE` | Record what an agent produced for a stage (refuses a human producer) |
| `approve STAGE` | Record a person's approval (refuses agents, producers and machine-checked stages; Claude Code asks first) |
| `lock` and `verify-standards` | Approve and verify changes to the standards |
| `new model`, `new intent` and `new measure` | Scaffold from templates |
| `report` | Write a Markdown report to `reports/` |
| `summary` | Write a one-page plain-English summary to `reports/`: opportunity brief, success brief, gate decisions and what to learn next |

## Using it for your own work

1. Delete `example/`, `specs/INT-0001/`, `evidence/INT-0001/`, `scenarios/`, the sample `data/`, `models/MOD-0001-*` and `intents/INT-0001-*`.
2. Start with people. Run `python3 -m steer new model MOD-0001 your-slug` and fill it in from what you actually know: who it is for, in which circumstances, what they want, and where you know it from. If you have no evidence yet, write that down. Getting it is the first piece of work.
3. Run `python3 -m steer new measure <id>` for each measure you can truly read today, and put at least a baseline window of readings in `data/readings/`. If you cannot read it, you cannot steer by it. Say so and fix that first.
4. Run `python3 -m steer new intent INT-0001 your-slug`, fill it in so that it traces back to the model, and run `validate --file`.
5. Set the test runner in `steer/checks.py` to your own, or keep writing evidence from your CI.
6. Replace the placeholders in `CODEOWNERS`, turn on branch protection that requires code owner review, and approve the first lock with `lock`.

`docs/concepts.md` explains the reasoning. `docs/adoption.md` gives a thirty day path. `docs/agents.md` covers the agents and skills.

## Honest limits

- **The standard is only as good as the people who set it.** The engine enforces thresholds. It cannot tell you whether the purpose is worth pursuing.
- **The model is a coarse image of people, not people.** The engine checks that it is complete, traced, tested against predictions and kept honest by a residual. It cannot check that the circumstances are the right ones, or that the scores came from real people. Those come from research, and from the researchers who check the model.
- **Desirable for whom is a human decision.** Where outcomes pull against each other the model records the trade-off and who made it. It does not resolve it. Pushing hard on a measure of a modelled outcome also pushes on the model's errors, which is why the residual, the limits and the review dates exist.
- **Protection depends on your repository settings.** The hook, `CODEOWNERS` and the standards lock make quiet edits visible and hard. They do not stop an administrator with merge rights from overriding review.
- **Grounding proves the words exist, not that they mean what the model says.** The engine checks that each quotation is in the raw file, and grades the evidence by what kind of material it is. Whether the quotation supports the claim is for the challenger and the research lead. An observation is a person's signed record, and nothing stops a person recording a visit they did not make.
- **Approval in a session is a prompt, not a signature.** Claude Code asks the person before `approve` runs, which is useful and also clickable-through. For work that matters, require code owner review on a pull request.
- **Evidence is a record, not proof.** The engine checks that evidence exists, is fresh and is independently checked. It does not verify that a human who clicked approve read anything. Review quality is a human matter.
- **The example is synthetic.** The thresholds, such as a three sigma stop and a thirty day rollback rehearsal, are illustrative. Tune them to your own risk.
- **The engine is a reference implementation.** It is small enough to read in an afternoon so that you can decide what to keep. It is not a product.

## Licence

MIT. See `LICENSE`.
