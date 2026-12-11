# Cybernetic SDLC

An AI agentic SDLC boilerplate for steering AI-native software delivery by goals, measures and exit criteria, with a full working example. Standard library Python only.

Most AI-assisted delivery set-ups make work faster and then hope. This one gives the system what it needs to steer itself: a goal it can read, measures with baselines and tolerances, exit criteria that say what evidence is enough, an independent checker, a stop rule, and a way to question the standard itself. It runs on the Python standard library alone. There is nothing to install.

It is the working companion to the article *The cybernetic SDLC playbook: steering software delivery with AI agents*.

## Quick start

```bash
git clone https://github.com/cuttsey/cybernetic-sdlc.git
cd cybernetic-sdlc
make test         # engine tests
make demo         # validate, run the acceptance checks, clear all six gates
make demo-all     # the happy path plus three scenarios where the system refuses to proceed
```

You need Python 3.11 or later (for `tomllib`) and `make`. Every command is also available as `python3 -m steer <command>`.

## The seven questions

A delivery system steers only if it can answer all seven. Each one has a home in the repository.

| Question | Where the answer lives |
| --- | --- |
| What is it for? | `intents/INT-*.toml`, the purpose and outcome |
| How will we read progress? | `measures/*.toml` and `data/readings/*.csv` |
| What standard counts as good? | The outcome target and tolerance, and each measure's baseline band |
| Who or what compares reading to standard? | `steer/gates.py` and an independent `checked_by` in every piece of evidence |
| What corrects, and when does it stop? | `stages/*.toml`: `return_to`, `max_attempts`, `escalate_to` |
| What evidence lets work advance? | The `[[pass]]` levels in each stage card |
| Who questions the standard? | `policy/standards.lock`, `ledger/corrections.jsonl`, and review dates on every measure |

## How it works

Work is described once, as an **intent**, using a four-rung goal ladder.

1. **Purpose.** One sentence, in the customer's words, with no numbers.
2. **Outcome.** A reading, a baseline, a target, a tolerance and a review date.
3. **Acceptance.** Checks a machine can run, each with an id such as `AC-1`.
4. **Constraint.** What must never happen, such as `C-1`.

The work then passes through six stages: plan, design, build, test, deploy, maintain. Each stage has a card in `stages/` that names the evidence it needs, the kinds of checker allowed, and the pass levels. When a gate is evaluated there are only three answers.

- **Advance.** Every pass level is met by evidence from an independent checker.
- **Return.** Something is missing or wrong. The work goes back to the stage named in `return_to`, with the reasons attached.
- **Stop.** A measure is in a stop state, gaming is suspected, or the attempt limit is reached. A named human is asked to decide.

Measures are judged against their own baseline, using control-chart style rules rather than a fixed number someone guessed. Every flow measure is paired with a guardrail. If the flow measure improves while its guardrail moves the wrong way, the engine reports suspected gaming and stops.

## The worked example

`INT-0001` is a self-service address change. It has real code (`example/app/address.py`), real acceptance tests (`example/acceptance/test_address.py`), and synthetic readings for four measures. All numbers are made up and fixed by a seeded script, so the output is the same on every machine. The Makefile pins the evaluation date to 2026-12-11 for that reason.

`make demo-all` shows four runs.

| Run | What changes | What the system does |
| --- | --- | --- |
| Happy path | Nothing | All six gates advance |
| `scenarios/scope-breach` | The build touched `policy/autonomy.toml` | Build gate returns to design |
| `scenarios/gaming` | Review time improved, but escaped defects crept up | Deploy gate stops and escalates to the release manager |
| `scenarios/attempts` | The test stage has been attempted four times | Test gate stops and escalates to the tech lead |

Scenarios work by overlaying a few files over the real repository, so you can read exactly what differs. Exit codes are 0 for advance, 1 for return and 2 for stop, so CI can act on them.

## Layout

```
intents/            goals; drafts/ is where agents may propose new ones
measures/           one card per measure: question, owner, baseline, breach response
stages/             exit criteria for each stage
policy/             autonomy by risk class, protected paths, the standards lock
specs/              design artefacts that trace requirements to checks
evidence/           what each stage produced, who produced it and who checked it
data/readings/      time series for each measure (synthetic in the example)
ledger/             every correction, tagged by what kind of learning it was
steer/              the engine (standard library only)
example/            the application under steering, and its acceptance tests
scenarios/          overlays that demonstrate refusal
templates/          starting points for new intents and measures
tests/              tests for the engine itself
.claude/            a hook that blocks agent edits to the standards, and a command
.github/workflows/  CI that runs the same checks
```

## Commands

| Command | Purpose |
| --- | --- |
| `validate [--file F]` | Check intents, measure cards and stage cards, or one draft |
| `measures` | Show each measure against its baseline band |
| `outcome` | Compare the outcome reading with its target |
| `checks` | Run acceptance tests and write test evidence |
| `gate STAGE` | Evaluate one stage |
| `loop` | Evaluate all stages in order |
| `scope` | Check changed files against the intent on the branch |
| `guard` | The Claude Code hook that blocks edits to protected paths |
| `ledger [add]` | Summarise or add to the correction ledger |
| `lock` and `verify-standards` | Approve and verify changes to the standards |
| `new intent` and `new measure` | Scaffold from templates |
| `report` | Write a Markdown report to `reports/` |

## Using it for your own work

1. Delete `example/`, `specs/INT-0001/`, `evidence/INT-0001/`, `scenarios/` and the sample `data/` and `intents/INT-0001-*`.
2. Run `python3 -m steer new measure <id>` for each measure you can truly read today, and put at least a baseline window of readings in `data/readings/`. If you cannot read it, you cannot steer by it. Say so and fix that first.
3. Run `python3 -m steer new intent INT-0001 your-slug`, fill it in, and run `validate --file`.
4. Set the test runner in `steer/checks.py` to your own, or keep writing evidence from your CI.
5. Replace the placeholders in `CODEOWNERS`, turn on branch protection that requires code owner review, and approve the first lock with `lock`.

`docs/concepts.md` explains the reasoning. `docs/adoption.md` gives a thirty day path.

## Honest limits

- **The standard is only as good as the people who set it.** The engine enforces thresholds. It cannot tell you whether the purpose is worth pursuing.
- **Protection depends on your repository settings.** The hook, `CODEOWNERS` and the standards lock make quiet edits visible and hard. They do not stop an administrator with merge rights from overriding review.
- **Evidence is a record, not proof.** The engine checks that evidence exists, is fresh and is independently checked. It does not verify that a human who clicked approve read anything. Review quality is a human matter.
- **The example is synthetic.** The thresholds, such as a three sigma stop and a thirty day rollback rehearsal, are illustrative. Tune them to your own risk.
- **The engine is a reference implementation.** It is small enough to read in an afternoon so that you can decide what to keep. It is not a product.

## Licence

MIT. See `LICENSE`.
