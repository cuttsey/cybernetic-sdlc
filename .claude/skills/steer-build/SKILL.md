---
name: steer-build
description: Build the change inside the intent's scope on an agent branch. Use after the design gate passes.
---

# Build stage

Goal: the change stays inside the scope the intent allows.

1. Create or switch to the branch `agent/<intent>-short-slug`. The id in the name sets the scope.
2. Start the `builder` agent. It changes only files inside `scope.allow`, writes a test for each acceptance check and constraint named after its id, and never edits a protected standard.
3. Run `python3 -m steer scope --intent <id> --git-base origin/main`. Any breach returns the work to design with the file named.
4. Record the work with `python3 -m steer evidence build --intent <id> --by agent:builder --from-git origin/main --metric rework_cycles=<n>`.
5. Run `python3 -m steer gate build --intent <id>`.
