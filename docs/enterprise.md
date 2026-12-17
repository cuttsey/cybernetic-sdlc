# Running it at enterprise scale

The repository shows one intent end to end. A large firm runs hundreds. This page says what changes, what the repository already does, and what is still a specification for your organisation to build. Each section is marked **Built** (the repository does it, with tests) or **Specified** (a design you would have to implement and operate).

## 1. The goal hierarchy (Built)

`goals/tree.toml` holds five tiers.

| Tier | What it is | Example | Who usually owns it |
|---|---|---|---|
| T0 | Enterprise outcome the board is held to | Servicing cost; upheld complaints | Finance, risk, conduct |
| T1 | Business or proposition outcome | Contacts about address changes | Product owner |
| T2 | Customer outcome (the desired outcomes in the behaviour model) | People change their address without chasing anyone | Product and design |
| T3 | Experience measure | Completion rate, effort score | Design and research |
| T4 | Delivery and health | Escaped defects, time to review, latency | Engineering |

Every node has a named human owner, a unit, a direction and a data supply. Every node below T0 must link upward until it reaches T0. A link is a claim with a mechanism, an association (same or inverse), a grade (`assumed`, `reported`, `observed`, `tested`), an owner and a review date, and may carry a predicted effect range with its unit.

What the engine does with it:

- `steer goals` refuses an orphan, a link that does not climb a tier, a node with no data supply, a source that is not registered, an owner who is not a person, and a half-stated effect range.
- `steer goals sight` follows an intent's outcome up to T0, multiplies the effect ranges along the chain and names the weakest link. The one-page summary carries the same text, so a funder reads what the work is predicted to be worth, and how well that is known, in the same place as the gate decisions.
- `steer goals test` compares the sign of each link with the readings (Pearson correlation, at least eight shared points, |r| of 0.5 or more). It reports `supported`, `not supported`, `CONTRADICTED` or `untestable`. A supported link is a clue. Only an experiment earns the grade `tested`, and only a person records that grade.

How UX metrics reach money: the chain is written down and each step is open to challenge. In the example, completion rate (T3) moves contacts (T1), and contacts move servicing cost (T0). The first claim is graded `observed` and the second `reported`, so the predicted saving is shown as a range with a `reported` weakest link. A path that rests only on `assumed` links is shown as an assumption to test, and the summary says so. Upward claims that finance or risk disagree with are theirs to change, which is why the file is a locked standard.

The tiers are the repository's structure. The numbers in the example are synthetic. Your finance team owns the real unit costs.

## 2. Getting data about the customer (Built, with one stub per source)

Going to see needs data that lives in other systems. `connectors/registry.toml` registers each source once:

| Field | Meaning |
|---|---|
| `mcp` | What kind of MCP server reaches it, run by whom. The register names no vendor |
| `access` | Always `read_only`. The server's own role or token must be read-only |
| `grade`, `lands_as` | The evidence grade it earns and whether it lands as raw material or as a readings series |
| `privacy`, `lawful_basis`, `redact` | The privacy class, why it may be used, and what is removed |
| `retention_days`, `owner`, `freshness_days`, `cadence` | How long it is kept, who answers for it, how stale is too stale |
| `feeds` | The goal nodes it supplies |
| `status` | `live`, `planned` or `fixture` |

Source classes in the example: call transcripts, research repository, product analytics, post-task survey, case management, complaints, finance. Others slot in the same way: app-store reviews, CRM, session replay, community forums.

`steer ingest raw` and `steer ingest readings` are the only route in. They refuse an unregistered or planned source, scan for emails, UK phone numbers, National Insurance numbers, sort codes with account numbers, postcodes and Luhn-valid card numbers, store nothing if they find any (or store a redacted copy with `--redact`), take the grade and privacy class from the register rather than from the agent, never overwrite a reading, and then call the same functions people use, so the hash and the gates still apply. `steer sources` lists every source with its freshness.

**What is not built.** The MCP servers themselves, their authentication and their redaction at source. The scanner is a safety net for common patterns. It does not replace redaction by the data owner, and it will miss a name in free text.

## 3. Standards that inherit (Specified)

One repository per squad does not scale. Use three layers.

1. **Enterprise standards**: stage gates, the autonomy policy, the connector register, T0 and T1 of the goal tree, the privacy classes. Owned by a small design-and-engineering standards group with risk, data protection and finance seats.
2. **Domain standards**: measure cards and T2 and T3 nodes for a business domain, such as savings or payments. Owned by the domain's design, product and analytics leads.
3. **Squad intents and models**: the work itself.

Each layer may add and tighten. None may loosen the one above. Implement this as a shared standards repository that squad repositories vendor by version, with `steer verify-standards` failing a squad whose lock is behind. The repository today implements the lock and its approval record for one layer.

## 4. Who decides what (Specified)

| Decision | Responsible | Accountable | Consulted |
|---|---|---|---|
| Goal tree changes at T0 and T1 | Finance partner, product owner | Head of the business area | Risk, conduct |
| Link grade changes | Analytics lead | Link owner | Finance, research |
| New data source | Data owner | Data protection officer | Information security, research |
| Standards lock | Standards group | Head of design and engineering | Risk |
| Gate approval for an intent | Squad lead | Product owner | Design, risk if the change touches a regulated outcome |

Approvals in the repository are always `human:`. Agents propose and cannot approve.

## 5. Cadence (Specified)

- **Weekly, per squad**: `steer loop`, new readings landed, links the readings contradict.
- **Monthly, per domain**: stale sources, links past their review date, intents whose outcome is not in the tree, the correction ledger by kind.
- **Quarterly, enterprise**: re-test every T0 to T1 link with finance, retire links nobody can support, review the connector register with data protection.

## 6. Regulatory fit (Specified, with sources)

The Financial Conduct Authority's [Consumer Duty](https://www.fca.org.uk/firms/consumer-duty) expects firms to monitor outcomes across products and services, price and value, consumer understanding and consumer support, and to evidence what they find. Its [Handbook rule PRIN 2A.9](https://www.handbook.fca.org.uk/handbook/PRIN/2A/9.html) sets the monitoring obligation. The FCA's review of firms found that some relied on measures of process completion and had limited evidence of how outcomes differ between customer groups. The goal tree answers the first point by making the outcome measure the thing that is owned and linked upward. The second needs customer-group cuts in the readings, which the example does not include: add a `group` dimension to the series for the groups your firm monitors.

For measure design, Google's [HEART framework](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/) (Happiness, Engagement, Adoption, Retention, Task success, with Goals, Signals, Metrics) suits T3. The repository takes the category as the `heart` field on a T3 node. Engagement, adoption and retention fit products where use is optional, so a servicing task such as an address change will mostly use task success and happiness.

This repository is not legal or compliance advice. Your compliance function decides what satisfies the rules that apply to you.

## 7. Securing the MCP connections (Specified)

The [OWASP MCP security cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html) and the [MCP specification's security guidance](https://modelcontextprotocol.io/specification/draft/basic/security_best_practices) name the risks that matter here: over-scoped tokens, tool shadowing, the confused-deputy problem and token passthrough. Controls to implement:

- Enforce read-only at the data source with a read-only role or token. Telling the model to be careful is not a control.
- One service identity per source and per squad, with the narrowest scope that serves the registered feed. No shared tokens.
- Authorise through your identity provider with OAuth, per client, with consent recorded.
- Expose aggregate tables and pre-redacted views, not raw stores.
- Log every call with the agent, the intent and the source, and keep the log outside the agent's write reach.
- Keep data in the region the lawful basis allows. Check where the model provider processes it before connecting a source.
- Review the tool list of every server on change. A new tool is a new risk.

## 8. Rolling it out (Specified)

| Phase | Scope | Exit criteria |
|---|---|---|
| 0. Prove | One squad, one intent, fixture sources | Gates run; the goal tree validates; finance has challenged the T0 link |
| 1. Connect | Same squad, two live sources (one raw, one readings) | Data protection sign-off; scanner has caught a planted test; readings fresh for three cycles |
| 2. Extend | One domain, five to ten intents | Every intent outcome in the tree; at least one link retested with an experiment; a contradicted link led to a change |
| 3. Federate | Several domains, shared standards repository | Layered standards in place; monthly review running; programme measures below published |

Programme measures: share of intents whose outcome is in the tree, share of links graded `observed` or better, median age of readings against promise, corrections per intent by kind, and the number of times a gate stopped work. A rising count of stops usually means the gates are working.

## 9. Failure modes to expect

- **The tree becomes a mural.** Links nobody tests. Cure: review dates, and the quarterly retest.
- **Goodhart.** A T3 measure becomes a target and stops meaning what it did. Cure: the paired guardrail that `steer validate` requires, and first-hand observation to check the number still means what you think.
- **Source drift.** A server changes what it returns. Cure: freshness checks, owner-signed changes to the register.
- **False comfort from correlation.** Two series move together for another reason. Cure: the grade `tested` is reserved for an experiment.
- **Privacy leakage through free text.** The scanner misses names. Cure: redaction at source, sampling, and treating an agent's transcript summaries as personal data until reviewed.
- **Approval fatigue.** People approve locks without reading. Cure: small locks, with the reason in the ledger, reviewed by someone who did not propose them.
