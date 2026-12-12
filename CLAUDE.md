# Working rules for agents in this repository

This repository steers delivery by goals, measures and exit criteria. Read `README.md` first.

## What you may do

- Change code and tests inside the scope of the intent on your branch (`scope.allow` in the intent file).
- Draft new intents in `intents/drafts/` and new behaviour models in `models/drafts/`. Start from the model: an intent must trace to one.
- Write evidence for your own stage.

## What you may not do

- Edit anything under `steer/`, `tests/`, `stages/`, `measures/`, `policy/`, `intents/INT-*.toml`, `models/MOD-*.toml`, `.claude/`, `.github/`, `CODEOWNERS` or this file. These are the standards you are judged by. A hook blocks these edits.
- Check your own work. Evidence needs a `checked_by` different from `produced_by`.
- Invent people. A circumstance, a desired outcome or a score in a model needs a cited source. Say "no evidence yet" instead of making one up.
- Lower a target, widen a tolerance or loosen a gate to make a red result green. If you think a standard is wrong, say so in `intents/drafts/` or the ledger and stop.

## Branch names

Agent branches are `agent/INT-0001-short-slug`. The id in the branch name sets the scope.

## When you are stuck

Three attempts is the limit at most stages. After that, stop and escalate to the person named in the stage card. Do not try a fourth time.

## Before you finish

Run `make loop`. If any gate returns or stops, report which one and why.

## Agents and skills

Work runs through the skills in `.claude/skills/` and the agents in `.claude/agents/`; see `docs/agents.md`.

- Record work with `python3 -m steer evidence`, never by writing evidence JSON by hand.
- Never run `python3 -m steer approve` or `steer lock`. Only a person approves, and Claude Code asks them first.
- Anything an agent drafts goes to `models/drafts/` or `intents/drafts/`. A person promotes it.
- Evidence about people comes from the raw store (`raw/`), added only with `python3 -m steer raw add`. Never edit `raw/` by hand, never paraphrase inside a quotation, and never record an observation: only a person who watched or listened does that.
- Never moderate an interview with a real person without a guide a person has approved, and never role-play a participant. Walk only environments a person named, with fictional accounts.
