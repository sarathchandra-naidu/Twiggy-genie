# Twiggy Genie
Run: `pip install -r requirements.txt`, export the variables in `.env.example`, `python server.py`.
Test: `pip install pytest && pytest`. Evals: `python evals.py`.
Token: `curl -X POST localhost:8000/api/eval/token -d '{"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}'`
MCP: `npx @modelcontextprotocol/inspector`, Streamable HTTP, URL `/mcp`, header `Authorization: Bearer <token>`.
## Status
Done: auth, profile, search/menu/cart/order, 8 MCP tools, guardrails, agent, cart panel, basic evals.
Not done: token streaming, live tracking push, preference memory, test logins.
## Eval results
Not run yet.
## AI usage log
Claude generated the first version of the code. (Add what you checked and changed.)
"# Twiggy-genie" 
"# Twiggy-genie" 
