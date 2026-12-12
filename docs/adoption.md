# A thirty day adoption path

Do the smallest useful thing first. A single intent, read by real measures, is worth more than a full set-up nobody trusts.

## Days 1 to 7: understand the people, then read before you steer

- Choose one piece of work with a customer outcome you can already read, even roughly.
- Draft a behaviour model with `python3 -m steer new model`. List the circumstances people are in, in their words, including the colleagues who serve them. Cite where you know each from. Where you have no evidence, write that down: finding it is the first task.
- Ask people to score importance and satisfaction for each outcome. Do not score them yourself.
- Write the purpose in one sentence with no numbers, naming the desired outcomes it serves.
- Start collecting the measures: one outcome, one flow, at least one health guardrail. Record readings daily from now. Use history if you have it.
- Do not set targets yet. You do not know the baseline.

## Days 8 to 14: set the standard

- Give every circumstance a limit: the worst acceptable reading. Write at least one prediction that could be wrong.
- Set a baseline, target and tolerance for the outcome, and agree the review date with the owner.
- Write acceptance checks a machine can run, each tied to the desired outcome it serves or the person it protects. Run `python3 -m steer chain` and look for any outcome nothing checks. If a requirement cannot be turned into a check, record it as an open ambiguity and resolve it.
- Fill in the intent from `templates/intent.toml` and run `python3 -m steer validate --file`.
- Make the first lock, approved by a person other than the drafter.

## Days 15 to 21: run the loop in shadow

- Run `loop` in CI as advisory. Do not block yet.
- Collect the places where evidence is missing, or where checker and producer are the same. Fix the process, not the report.
- Review each stage card with the people who own the stage. Adjust thresholds through `lock`, never by editing quietly.

## Days 22 to 30: make it binding

- Turn the CI jobs into required checks. Turn on code owner review.
- Add the hook from `.claude/settings.json` to your agent set-up.
- Hold the first review of the ledger. Ask what share of corrections only fixed the work.
- Review the model's residual, predictions and attenuation dates. Ask what share of demand it cannot account for.
- Choose the next intent.

## Signs it is working

- A gate has returned or stopped work, and people were glad.
- A target was changed through the lock, with a reason, rather than quietly.
- Someone retired a measure because it stopped answering a question.
- A prediction in the model missed, and the model was changed rather than the story.

## Signs it is theatre

- Every gate always advances.
- The approver is always the same person and approves within a minute.
- No measure has ever been reviewed.
- The model has never been wrong, never been revised, and every circumstance looks like the team.
- Scores in the model were filled in by the team, not by the people they describe.
