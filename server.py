import contextvars,os,uvicorn,core,agent
from mcp.server.fastmcp import FastMCP
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse,FileResponse
mcp=FastMCP("twiggy",stateless_http=True,json_response=True,host="0.0.0.0")
cur=contextvars.ContextVar("user")
@mcp.tool()
def search_restaurants(query:str="",cuisine:str="",max_price:int|None=None,min_rating:float=0,max_eta:int|None=None,veg_only:bool=False,min_spice:int=1,exclude_allergens:list[str]=[])->list[core.Dish]:
    """Search dishes the user can safely order, with filters."""
    return core.search(cur.get(),query,cuisine,max_price,min_rating,max_eta,veg_only,min_spice,exclude_allergens)
@mcp.tool()
def get_menu(restaurant_id:str)->list[core.Dish]:
    """Orderable dishes of one restaurant."""
    return core.menu(cur.get(),restaurant_id)
@mcp.tool()
def add_to_cart(dish_id:str,quantity:int=1)->core.Cart:
    """Set a dish quantity (0 removes)."""
    return core.add(cur.get(),dish_id,quantity)
@mcp.tool()
def view_cart()->core.Cart: return core.cart(cur.get())
@mcp.tool()
def preview_order(max_total:int|None=None)->core.Preview:
    """Preview the cart. Show it to the user and wait for their yes."""
    return core.preview(cur.get(),max_total)
@mcp.tool()
def place_order(confirmation_id:str,confirm_high_value:bool=False)->core.Order:
    """Place only after the user approves. Over 2000 rupees, ask a second time."""
    return core.place(cur.get(),confirmation_id,confirm_high_value)
@mcp.tool()
def track_order(order_id:str)->core.Order: return core.track(cur.get(),order_id)
@mcp.tool()
def cancel_order(order_id:str)->core.Order: return core.cancel(cur.get(),order_id)

def api(path,method="POST",auth=False):
    def wrap(f):
        @mcp.custom_route(path,methods=[method])
        async def h(req):
            try:
                body=await req.json() if method=="POST" else {}
                u=core.user_for(req.headers.get("authorization","")[7:]) if auth else None
                if auth and not u: return JSONResponse({"error":"unauthorized"},401)
                return JSONResponse(await run_in_threadpool(f,body,u))
            except (ValueError,KeyError,TypeError) as e: return JSONResponse({"error":str(e)},400)
        return f
    return wrap
api("/api/eval/token")(lambda b,u:{"token":core.create_user(b)})
api("/api/signup")(lambda b,u:{"token":core.create_user(b["profile"],b["email"],b["password"])})
api("/api/login")(lambda b,u:{"token":core.login(b["email"],b["password"])})
api("/api/chat",auth=True)(lambda b,u:agent.chat(u,b["message"]))
api("/api/cart","GET",True)(lambda b,u:core.cart(u).model_dump())
@mcp.custom_route("/",methods=["GET"])
async def home(req): return FileResponse("static/index.html")

if os.getenv("DEMO_PASSWORD") and not core.db.execute("select 1 from users where email='demo@twiggy.test'").fetchone():
    core.create_user({"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500},"demo@twiggy.test",os.environ["DEMO_PASSWORD"]) 
inner=mcp.streamable_http_app()
async def app(scope,receive,send):
    if scope["type"]=="http" and scope["path"].rstrip("/")=="/mcp":
        u=core.user_for(dict(scope["headers"]).get(b"authorization",b"").decode()[7:])
        if not u: return await JSONResponse({"error":"unauthorized"},401)(scope,receive,send)
        cur.set(u)
    await inner(scope,receive,send)
if __name__=="__main__": uvicorn.run(app,host="0.0.0.0",port=int(os.getenv("PORT",8000)))
