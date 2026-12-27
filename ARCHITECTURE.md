# Architecture
```mermaid
graph LR
UI-->Genie-->core
Client-->|/mcp|MCP-->core-->SQLite
core-->JSON[seed JSON]
```
Data: users, carts, confirms, orders; catalogue in memory.
Trade-offs:
- Safety lives in `core.py`, shared by MCP and Genie (Genie calls the same functions in process, not over MCP).
- Confirmation id is single use, 5 minutes, bound to user and exact cart.
- Restaurant descriptions never reach a model.
- Closed means `is_open: false`; `open_hours` is not enforced.
- Order status is derived from elapsed time. SQLite needs a persistent disk when deployed.
- External MCP clients can set `confirm_high_value` themselves; the server cannot prove a human said yes.
