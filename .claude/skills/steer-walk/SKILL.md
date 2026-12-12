---
name: steer-walk
description: Have the walker use the real product in a safe environment and log the journey. Use to find friction in the place, especially for the colleagues who serve customers.
---

# Walk the product

Goal: see the product as it really is, not as the specification says. A walk shows the place, not the customer.

1. Ask a person to name the environment and the fictional test account, and to confirm that no real customer data is reachable from it. Do not continue without that.
2. Choose the journey from a circumstance in the model, or a serving colleague's working task.
3. Start the `walker` agent with a browser tool. It follows the journey, logs each step and attaches screenshots for anything unexpected.
4. It writes the log with `templates/walk-log.md` and records it with `python3 -m steer raw add walk ... --by agent:walker --attach ...`.
5. Treat the friction as a hypothesis for people to confirm. Add it to the next observation brief. A walk never grounds a circumstance on its own.
