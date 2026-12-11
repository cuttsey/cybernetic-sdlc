# A thirty day adoption path

Do the smallest useful thing first. A single intent, read by real measures, is worth more than a full set-up nobody trusts.

## Days 1 to 7: read before you steer

- Choose one piece of work with a customer outcome you can already read, even roughly.
- Write the purpose in one sentence with no numbers.
- Start collecting the measures: one outcome, one flow, at least one health guardrail. Record readings daily from now. Use history if you have it.
- Do not set targets yet. You do not know the baseline.

## Days 8 to 14: set the standard

- Set a baseline, target and tolerance for the outcome, and agree the review date with the owner.
- Write acceptance checks a machine can run. If a requirement cannot be turned into a check, record it as an open ambiguity and resolve it.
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
- Choose the next intent.

## Signs it is working

- A gate has returned or stopped work, and people were glad.
- A target was changed through the lock, with a reason, rather than quietly.
- Someone retired a measure because it stopped answering a question.

## Signs it is theatre

- Every gate always advances.
- The approver is always the same person and approves within a minute.
- No measure has ever been reviewed.
