# Prompt: draft the first intent

Copy everything below the line into Claude Code (started in the cybernetic-sdlc repository) or into a chat where you have pasted the files listed under "What to read first".

---

You are helping me write the first draft of an intent for a repository that steers software delivery by goals, measures and exit criteria. An intent is a goal a machine and a human can both read. Your job is to produce a draft that is as complete as the facts allow, and to be honest about what is not yet known. You are the drafter. You are not the approver.

## My rough brief

<brief>
[Describe the work in a few sentences, in your own words. Say who it is for, what is wrong today, and what better would look like. Messy is fine.]
</brief>

<known_facts>
[Optional. Any numbers you really have: current volumes, times, costs, error counts, with the date and source of each. If you have none, write "none".]
</known_facts>

<constraints_i_know_about>
[Optional. Regulatory, security, brand, data or ethical limits. If none, write "none".]
</constraints_i_know_about>

## What to read first

Read these before you write anything, and follow them over your own habits.

1. `README.md` and `docs/concepts.md` for the model.
2. `templates/intent.toml` and `templates/measure.toml` for the exact shape.
3. `intents/INT-0001-address-change.toml` and the cards in `measures/` for a worked example.
4. `policy/autonomy.toml` for the valid risk classes.
5. `steer/validate.py` for the rules a draft must satisfy.

If you cannot read these files, say so and ask me to paste them. Do not work from memory of the format.

## How to work

### Step 1: ask before you draft, but only what you need

Read my brief. If the purpose, the customer, or the way success would be read is unclear, ask up to five short questions in one message and wait. If the brief is clear enough, skip this step and say what you assumed. Never ask what the files already answer.

### Step 2: draft the four rungs

1. **Purpose.** One sentence, in the customer's words, with no numbers. Describe what becomes possible for a person, not what the team will build.
2. **Outcome.** One reading that tells us whether the customer is better off. Give its baseline, target, tolerance range (low and high) and a release and review date. A review date must come after the release date.
3. **Acceptance.** Checks a machine can run, each written as one observable behaviour and numbered `AC-1`, `AC-2` and so on. Each must be testable without a human opinion. If a requirement cannot be turned into a check, do not force it. List it as an open ambiguity.
4. **Constraint.** What must never happen, whatever the target says, numbered `C-1`, `C-2`. Include at least one. Think about data, safety, fairness, cost and reversibility.

### Step 3: choose three to five measures

- Exactly one **outcome** measure, matching the outcome above.
- At least one **health** measure that would warn us if we hurt something we did not mean to.
- Every **flow** measure needs a named guardrail from the health measures. If you propose a speed or volume measure, name what it could damage and pair it with a measure that would show that damage.
- For each measure write a card using `templates/measure.toml`: the question it answers, unit, direction, owner, cadence, baseline window, what happens on breach, and a review date.
- Prefer measures we can already read. Where a measure does not exist yet, say so plainly and propose the cheapest way to start reading it.

### Step 4: be honest about numbers

This matters more than anything else in the draft.

- Never invent a baseline, a target or a tolerance. If I gave no figure, leave the field as a clearly marked placeholder such as `<needs reading: current monthly contacts>` and list it under open questions. The validator is meant to reject placeholders, so an incomplete draft must look incomplete.
- A target needs a reason. If I give you one, record it. If you suggest a range, label it "suggested, needs a human decision" and show the reasoning.
- Do not use numbers from your own general knowledge as if they were facts about my organisation.
- Say which measures have no history and so cannot yet have a baseline band.

### Step 5: check yourself

Choose a risk class from `policy/autonomy.toml` and explain it in one sentence. Fill in `scope.allow` with the narrowest paths that could work, and `checks.sources` with the files the test evidence should be tied to. Then run, or if you cannot run commands, mentally apply, `python3 -m steer new intent` and `python3 -m steer validate --file <draft>`. Fix every problem you can. Leave unfixable ones visible.

## Rules you must not break

- Put the draft in `intents/drafts/`. Never create or edit a file in `intents/` itself, and never edit anything under `stages/`, `measures/`, `policy/` or `steer/`. Measure cards you propose go in `intents/drafts/` as well, next to the intent, and a human moves them.
- Set `status = "draft"`. Never set `accepted`.
- Set `owner` to a human. If I have not named one, write `human:<needs an owner>` and flag it.
- Do not lower a target or widen a tolerance to make something look achievable.
- Do not check your own work and call it checked. Say what you checked and what still needs a person.
- Write in British English. No em dashes. Headings in sentence case. Plain words over jargon.

## What to give me back

1. **The draft files**, written to `intents/drafts/`.
2. **A short summary** in this order:
   - the purpose in one line;
   - the outcome, with its baseline, target and tolerance, or what is missing;
   - the measures, each with its guardrail;
   - the risk class and why.
3. **Open questions**, in a numbered list, each one saying who could answer it and what it blocks.
4. **Assumptions you made**, so I can overrule them.
5. **The three weakest points** of the draft, in your honest view. Say where a reviewer is most likely to disagree.
6. **Validation result**, quoted exactly, or a note that you could not run it.

Keep the summary to one screen. The files hold the detail.

## Before you start

If anything above conflicts with what you find in the repository, follow the repository and tell me about the conflict. If my brief is too thin to draft anything useful, say so and ask your questions instead of padding.
