---
name: steer-interview
description: Draft and lint an interview guide, get a person to approve it, and ingest the transcripts from real consenting participants. Use when a circumstance needs people's own accounts.
---

# Interview real people

Goal: hear people's own accounts of the last time, with their consent, without leading them.

1. Start the `interviewer` agent to draft `interviews/guides/<name>.md` from `templates/interview-guide.md`.
2. Run `python3 -m steer interview lint interviews/guides/<name>.md`. Fix every error. Hypotheticals, leading questions, pitches and invented prices are errors. Generalisations and yes or no questions are warnings.
3. Show the person the guide, in particular the consent text and the stop rules, and ask them to check them with whoever looks after consent and data protection in your organisation. This repository does not do that review for you.
4. A person approves the exact text: `python3 -m steer interview approve interviews/guides/<name>.md --by human:<name>`. Claude Code asks them to confirm. Any later edit removes the approval.
5. Interviews run on a research platform that a person has set up. If none is connected, stop here and say so. Do not role-play participants.
6. Bring the transcripts in with `steer raw add transcript ... --consent-ref <ref> --moderator agent:interviewer --guide <guide>`. The store refuses it without a current approval.
7. Quotations from the transcripts go in the model with `[[evidence]]`, and `steer trace` checks them.
