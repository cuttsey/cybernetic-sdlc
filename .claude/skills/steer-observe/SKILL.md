---
name: steer-observe
description: Prepare a person to go and see a circumstance for themselves, then bring their observation into the store. Use when gaps show a circumstance nobody has watched, when a prediction misses, or before a model is accepted.
---

# Go and see

Goal: a person watches or listens in the real setting and records what they saw. Nothing an agent does stands in for this.

1. Run `python3 -m steer gaps --model <id>` and pick the circumstance with the most at stake and the least first-hand evidence.
2. Run `python3 -m steer brief --model <id> --circumstance <CIR-n> --write`. The brief says what the model believes, what already exists, what would show the model is wrong, where to go and how to watch. Give it to the person.
3. Ask the person to go. Do not go for them, and do not offer a summary of what they might see. If they cannot go, say which circumstance stays ungrounded and move on.
4. When they return, help them write the notes with `templates/observation.md`. Their words go in as theirs. You may tidy spelling, and you may ask what surprised them. You may not add anything they did not say.
5. They record it themselves: `python3 -m steer raw add observation notes.md --source "<where>" --captured <date> --privacy <redacted|consented> --by human:<name> --observed-by human:<name>`. Claude Code asks them to confirm.
6. Read the section "Where the model was wrong or silent". If it names something, send it to the researcher to propose a change to the model. A visit that changes nothing is a reason to ask whether it looked hard enough.
