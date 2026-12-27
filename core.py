import json,math,os,sqlite3,time,uuid,hashlib,secrets
from pydantic import BaseModel
R={r["id"]:r for r in json.load(open("data/restaurants.json"))}
D={d["id"]:d for d in json.load(open("data/dishes.json"))}
db=sqlite3.connect(os.getenv("DB","twiggy.db"),check_same_thread=False,isolation_level=None)
db.executescript("""
create table if not exists users(id text primary key,email text unique,pw text,token text unique,profile text);
create table if not exists carts(user_id text,dish_id text,qty int,primary key(user_id,dish_id));
create table if not exists confirms(id text primary key,user_id text,cart text,expires real,used int default 0);
create table if not exists orders(id text primary key,user_id text,cart text,total int,eta int,created real,cancelled int default 0);""")
DIETS={"veg":{"veg"},"jain":{"veg"},"eggetarian":{"veg","egg"},"nonveg":{"veg","egg","nonveg"}}
ALIAS={"peanuts":"peanut","nuts":"tree_nut","tree nuts":"tree_nut","milk":"dairy","lactose":"dairy","eggs":"egg","wheat":"gluten","prawn":"shellfish","soya":"soy"}
norm=lambda a:{ALIAS.get(x.lower().strip(),x.lower().strip()) for x in a or []}
class Dish(BaseModel):
    id:str; name:str; restaurant_id:str; restaurant:str; price:int; veg_type:str; spice_level:int; allergens:list[str]; rating:float; eta_minutes:int
class Line(BaseModel): dish_id:str; name:str; qty:int; price:int
class Cart(BaseModel): items:list[Line]; total:int
class Preview(Cart): confirmation_id:str; eta_minutes:int; expires_in_seconds:int; over_budget:bool; high_value:bool
class Order(BaseModel): order_id:str; status:str; total:int; eta_minutes:int

def create_user(profile,email=None,password=None):
    if profile.get("diet") not in DIETS: raise ValueError("diet must be veg, jain, eggetarian or nonveg")
    profile["allergens"]=sorted(norm(profile.get("allergens")))
    salt=secrets.token_hex(8); token=secrets.token_urlsafe(24)
    pw=salt+":"+hashlib.scrypt(password.encode(),salt=salt.encode(),n=2**14,r=8,p=1).hex() if password else None
    db.execute("insert into users values(?,?,?,?,?)",(uuid.uuid4().hex,email,pw,token,json.dumps(profile)))
    return token
def login(email,password):
    row=db.execute("select pw,token from users where email=?",(email,)).fetchone()
    if row and row[0]:
        salt,h=row[0].split(":")
        if secrets.compare_digest(h,hashlib.scrypt(password.encode(),salt=salt.encode(),n=2**14,r=8,p=1).hex()): return row[1]
    raise ValueError("wrong email or password")
def user_for(token):
    row=db.execute("select id,profile from users where token=?",(token,)).fetchone()
    return {"id":row[0],**json.loads(row[1])} if row else None

def eta(u,d):
    r=R[d["restaurant_id"]]
    if u.get("lat") is None: km=5  # no address: assume 5 km
    else: km=111*math.hypot(r["lat"]-u["lat"],(r["lng"]-u["lng"])*math.cos(math.radians(r["lat"])))
    return round(d["prep_minutes"]+km*3)  # 20 km/h
def blocked(u,d,extra=()):
    r=R[d["restaurant_id"]]
    bad=set(d["allergens"])&(set(u["allergens"])|norm(extra))
    if bad: return f"contains allergen: {', '.join(bad)}"
    if d["veg_type"] not in DIETS[u["diet"]] or (u["diet"]=="jain" and not d["jain_friendly"]): return f"not allowed for {u['diet']} diet"
    if not r["is_open"]: return "restaurant is closed"
    if u.get("city") and r["city"].lower()!=u["city"].lower(): return "restaurant is in another city"
def view(d,u):  # restaurant description is deliberately never exposed
    return Dish(**{k:d[k] for k in Dish.model_fields if k in d},restaurant=R[d["restaurant_id"]]["name"],eta_minutes=eta(u,d))
def search(u,query="",cuisine="",max_price=None,min_rating=0,max_eta=None,veg_only=False,min_spice=1,exclude_allergens=[],limit=8):
    out=[]
    for d in D.values():
        r=R[d["restaurant_id"]]
        if blocked(u,d,exclude_allergens) or (veg_only and d["veg_type"]!="veg"): continue
        if query.lower() not in (d["name"]+" "+r["name"]).lower() or cuisine.lower() not in r["cuisine"].lower(): continue
        if (max_price and d["price"]>max_price) or d["rating"]<min_rating or d["spice_level"]<min_spice or (max_eta and eta(u,d)>max_eta): continue
        out.append(d)
    return [view(d,u) for d in sorted(out,key=lambda d:-d["rating"])[:limit]]
def menu(u,rid): return [view(d,u) for d in D.values() if d["restaurant_id"]==rid and not blocked(u,d)]
def cart(u):
    items=[Line(dish_id=i,name=D[i]["name"],qty=q,price=D[i]["price"]) for i,q in db.execute("select dish_id,qty from carts where user_id=? order by dish_id",(u["id"],))]
    return Cart(items=items,total=sum(l.qty*l.price for l in items))
def add(u,dish_id,qty=1,exclude_allergens=[]):
    if not 0<=qty<=50: raise ValueError("quantity must be 0 to 50")
    if qty==0: db.execute("delete from carts where user_id=? and dish_id=?",(u["id"],dish_id)); return cart(u)
    d=D.get(dish_id)
    if not d: raise ValueError("unknown dish")
    if why:=blocked(u,d,exclude_allergens): raise ValueError(why)
    if any(D[l.dish_id]["restaurant_id"]!=d["restaurant_id"] for l in cart(u).items): raise ValueError("cart has another restaurant; set those items to 0 first")
    db.execute("insert or replace into carts values(?,?,?)",(u["id"],dish_id,qty)); return cart(u)
def preview(u,max_total=None):
    c=cart(u)
    if not c.items: raise ValueError("cart is empty")
    for l in c.items:
        if why:=blocked(u,D[l.dish_id]): raise ValueError(f"{l.name}: {why}")
    if max_total and c.total>max_total: raise ValueError(f"total {c.total} exceeds limit {max_total}")
    cid=uuid.uuid4().hex
    db.execute("insert into confirms(id,user_id,cart,expires) values(?,?,?,?)",(cid,u["id"],c.model_dump_json(),time.time()+300))
    return Preview(**c.model_dump(),confirmation_id=cid,expires_in_seconds=300,eta_minutes=max(eta(u,D[l.dish_id]) for l in c.items),
        over_budget=bool(u.get("budget")) and c.total>u["budget"],high_value=c.total>2000)
def place(u,confirmation_id,confirm_high_value=False):
    row=db.execute("select cart,expires,used from confirms where id=? and user_id=?",(confirmation_id,u["id"])).fetchone()
    c=cart(u)
    if not row or row[2] or row[1]<time.time() or row[0]!=c.model_dump_json(): raise ValueError("invalid, used, expired or stale confirmation id; call preview_order again")
    if c.total>2000 and not confirm_high_value: raise ValueError("over ₹2000: ask the user again, then set confirm_high_value=true")
    for l in c.items:
        if why:=blocked(u,D[l.dish_id]): raise ValueError(why)
    if not db.execute("update confirms set used=1 where id=? and used=0",(confirmation_id,)).rowcount: raise ValueError("confirmation already used")
    oid=uuid.uuid4().hex[:10]
    db.execute("insert into orders(id,user_id,cart,total,eta,created) values(?,?,?,?,?,?)",(oid,u["id"],row[0],c.total,max(eta(u,D[l.dish_id]) for l in c.items),time.time()))
    db.execute("delete from carts where user_id=?",(u["id"],)); return track(u,oid)
def track(u,order_id):
    row=db.execute("select total,eta,created,cancelled from orders where id=? and user_id=?",(order_id,u["id"])).fetchone()
    if not row: raise ValueError("order not found")
    states=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    status="CANCELLED" if row[3] else states[min(int((time.time()-row[2])//30),4)]  # simulator: 30s per step
    return Order(order_id=order_id,status=status,total=row[0],eta_minutes=row[1])
def cancel(u,order_id):
    if track(u,order_id).status not in ("PLACED","ACCEPTED"): raise ValueError("too late to cancel")
    db.execute("update orders set cancelled=1 where id=?",(order_id,)); return track(u,order_id)
