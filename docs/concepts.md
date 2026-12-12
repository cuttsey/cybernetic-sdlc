# Concepts

## Start from people

Software exists to support or change what people do. The people it serves and the people who serve them are the system being regulated, and the team is the regulator. Ashby's law says only variety can absorb variety, and Conant and Ashby's good regulator theorem says a regulator must hold a model of what it regulates. So the first question is who the system is for and in which circumstances, and everything else is worked backwards from the answer.

A behaviour model records that. It describes circumstances in the person's own words, what they want in each, the behaviour that would show it being met, and predictions that could turn out wrong. It cannot hold every person, so it attenuates. The rule is that attenuation is a recorded decision with an owner and a review date, and that a residual measures what the model fails to account for. A limit for each circumstance stops a good average from hiding a group who are worse off. When an outcome is missed, the model is the first suspect, which is why the maintain gate returns work to the understand stage.

The model is a standard like any other. It is locked, owned by a human, and changed only with a reason and a different approver, because changing the model can redefine success as easily as changing a target can.

## Steering needs more than speed

A system that only gets faster without knowing where it is headed will arrive somewhere sooner. To steer, it needs a purpose it can read, a standard to compare against, a way to notice the gap, a way to correct, and a rule for when to stop. This repository makes each of those a file.

## Three nested loops

- **Outcome loop**, over weeks and months. Did the change move what people do, for every circumstance in the model? Owned by `models/`, `intents/` and `measures/outcome.*`.
- **Stage loop**, once per change. Does the evidence meet the exit criteria? Owned by `stages/`.
- **Agent loop**, once per attempt. Did this try work? Bounded by `max_attempts`.

The inner loops must never be able to change what the outer loops measure. That is why the standards are protected paths.

## Measures

- Every measure belongs to a family: **outcome** (is the customer better off), **flow** (how work moves), **health** (is the service safe).
- Every flow measure has a **guardrail**. A faster review time that comes with more escaped defects is not an improvement. The engine treats it as suspected gaming.
- Each measure is judged against its **own baseline**, a window of 30 to 90 readings. The rules are the familiar control-chart ones: one point beyond three standard deviations, two of three beyond two, four of five beyond one, or eight in a row on the worse side.
- Every card has a **review date**. A measure nobody reviews becomes a target, and a target stops being a measure.

## Exit criteria

An exit criterion says what **evidence** lets work leave a stage, who may check it, and what happens if it does not. Approval alone is not evidence. Each stage card lists pass levels such as trace, scope, freshness, metrics, measures and outcome.

## Independent checking

The producer of a piece of work may not be its checker. A builder agent cannot approve its own build. A deterministic check, a different agent, or a human can. Each stage card lists the kinds it accepts.

## Stop rules

Retrying is not correcting. Each stage allows a fixed number of attempts. After that, the system stops and names a person.

## Risk classes

Low, medium and high risk work require 0, 1 and 2 human approvals. Autonomy rises where mistakes are cheap and reversible, and falls where they are not.

## Learning, and questioning the standard

The ledger records every correction as one of five kinds: **work fixed**, **rule added**, **standard changed**, **goal changed**, **model changed**. If nearly all corrections only fix the work, the system is treating symptoms and the summary says so (this is single loop learning). The standards lock makes changing a target a deliberate, recorded act, approved by a human who is not the proposer. The party being judged may not approve changes to its own standard.

## Further reading

- Conant, R. C. and Ashby, W. R. (1970). [Every good regulator of a system must be a model of that system](https://doi.org/10.1080/00207727008920220). *International Journal of Systems Science*, 1(2).
- Ulwick, A. W. (2005). *What customers want: using outcome-driven innovation to create breakthrough products and services.* McGraw-Hill.
- Torres, T. (2021). *Continuous discovery habits.* Product Talk. See also [opportunity solution trees](https://producttalk.org/opportunity-solution-tree).
- Wiener, N. (1948). *Cybernetics: or control and communication in the animal and the machine.*
- Ashby, W. R. (1956). *An introduction to cybernetics.* The law of requisite variety.
- Beer, S. (1985). *Diagnosing the system for organizations.* The purpose of a system is what it does.
- Argyris, C. (1977). [Double loop learning in organizations](https://hbr.org/1977/09/double-loop-learning-in-organizations). *Harvard Business Review.*
- Meadows, D. (1999). [Leverage points: places to intervene in a system](https://donellameadows.org/archives/leverage-points-places-to-intervene-in-a-system/).
- Bainbridge, L. (1983). Ironies of automation. *Automatica*, 19(6).
- Manheim, D. and Garrabrant, S. (2018). [Categorizing variants of Goodhart's law](https://arxiv.org/abs/1803.04585).
- Amodei, D. et al. (2016). [Concrete problems in AI safety](https://arxiv.org/abs/1606.06565).
- Anthropic (2024). [Building effective agents](https://www.anthropic.com/research/building-effective-agents).
- [DORA research programme](https://dora.dev/research/).
