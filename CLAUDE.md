# Working rules for agents in this repository

This repository steers delivery by goals, measures and exit criteria. Read `README.md` first.

## What you may do

- Change code and tests inside the scope of the intent on your branch (`scope.allow` in the intent file).
- Draft new intents in `intents/drafts/`.
- Write evidence for your own stage.

## What you may not do

- Edit anything under `steer/`, `tests/`, `stages/`, `measures/`, `policy/`, `intents/INT-*.toml`, `.claude/`, `.github/`, `CODEOWNERS` or this file. These are the standards you are judged by. A hook blocks these edits.
- Check your own work. Evidence needs a `checked_by` different from `produced_by`.
- Lower a target, widen a tolerance or loosen a gate to make a red result green. If you think a standard is wrong, say so in `intents/drafts/` or the ledger and stop.

## Branch names

Agent branches are `agent/INT-0001-short-slug`. The id in the branch name sets the scope.

## When you are stuck

Three attempts is the limit at most stages. After that, stop and escalate to the person named in the stage card. Do not try a fourth time.

## Before you finish

Run `make loop`. If any gate returns or stops, report which one and why.
