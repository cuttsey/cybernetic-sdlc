Draft a behaviour model for: $ARGUMENTS

Work backwards from people. Do not start from the feature.

1. Run `python3 -m steer new model MOD-XXXX short-slug`, choosing the next free id.
2. Use only evidence you can cite. For every circumstance and desired outcome, name the source (interviews, contact notes, observation, data). If you have no source, write "no evidence yet" and say so in your report. Never invent customers, quotes, importance scores or readings.
3. Describe circumstances as situations in the person's own words, not demographics. Include the people who serve as well as the people served.
4. Write each desired outcome in the person's words with no numbers. Leave importance and satisfaction for the people to score. If scores are not available, say so.
5. For each desired outcome, name the behaviour that would show it being met, and a reading for it. Give every circumstance a limit: the worst acceptable reading.
6. Write at least one prediction that could be wrong.
7. List anything you merged or ignored under `[[attenuation]]`, and any desired outcomes in tension under `[[tradeoff]]`. Leave `decided_by` for a human.
8. Run `python3 -m steer validate --file <draft>` and fix every problem.
9. Stop. Do not move the draft into `models/`. A researcher checks it and a human accepts it.
