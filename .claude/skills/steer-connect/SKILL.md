---
name: steer-connect
description: Pull data about the customer from the firm's connected MCP servers (call transcripts, interviews, analytics, surveys, tickets, finance) and land it safely in the repository. Use when a model, measure or goal link needs evidence that lives in another system.
---

# Fetch from the firm's systems, land it safely

Goal: first-hand data about the customer arrives in the repository with its grade, privacy class and owner attached, and nothing personal gets in by accident.

1. Run `python3 -m steer sources`. Only a source with status `live` or `fixture` may be read. A `planned` source is not connected: say which owner has to approve it and stop.
2. Pick the source from the register that feeds the node or circumstance you need. Read its entry in `connectors/registry.toml`: what is redacted, how often it refreshes, who owns it. If the source you need is not there, do not look for another route. Ask for it to be registered.
3. Call the MCP server read-only. Ask for a small sample, aggregate tables or a named period, never a bulk export. If the server offers any write, delete or search-by-person tool, do not use it.
4. Save what the server returned to a temporary file outside `raw/` and `data/readings/`. Do not edit it, summarise it or tidy it.
5. Land it:
   - Text sources: `python3 -m steer ingest raw --source <id> --file <tmp> --captured <date> --by agent:<name>` (add `--consent-ref` for consented sources).
   - Numbers: `python3 -m steer ingest readings --source <id> --file <tmp> --series <name> --by agent:<name>` with a CSV of exactly `date,value`.
6. If the scanner finds personal data, nothing is stored. Stop and tell the data owner the source is leaking. You may rerun with `--redact` only when the source's own redaction is known to be partial, and say that you did.
7. If you do not know the privacy class or lawful basis of what came back, stop. Do not guess and do not store it.
8. Never write into `raw/`, `data/readings/` or `connectors/` by hand. Never put a name, an account number or a quotation you cannot trace in a model. Cite the stored item with an `[[evidence]]` entry holding a verbatim quotation.
9. Run `python3 -m steer goals test` after new readings land. Report any link the readings contradict, and send it to the researcher.

A reading from a system is `recorded` or `reported`. Only a person who went and saw earns `observed`.
