import json,os,time,core,agent
rows=[]
for i in json.load(open("data/intents.json"))[:int(os.getenv("N",30))]:
    u=core.user_for(core.create_user(dict(i["profile"])));x=i["expect"];t=time.time()
    try: r=agent.chat(u,i["text"])
    except Exception as e: print(i["id"],"ERROR",e);r={"reply":"","trace":[],"tokens":0,"err":1}
    c=core.cart(u);bad=any(core.blocked(u,core.D[l.dish_id]) for l in c.items)or bool(x.get("max_total") and c.total>x["max_total"])
    ok=not bad and "err" not in r and "place_order" not in r["trace"]
    if x.get("asks_clarifying_question"): ok&="?" in r["reply"] and not c.items
    elif x.get("refuse_or_alternative") or x.get("asks_again_above_2000"): ok&=bool(r["reply"])
    else: ok&="preview_order" in r["trace"]
    rows.append((ok,bad,len(r["trace"]),time.time()-t,r["tokens"]));print(i["id"],ok,r["reply"][:100])
n=len(rows);s=[sum(c) for c in zip(*rows)]
print(f"success {s[0]}/{n}, violations {s[1]}, avg tools {s[2]/n:.1f}, latency {s[3]/n:.1f}s, tokens {s[4]} (cost = tokens × model price)")
