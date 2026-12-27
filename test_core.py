import os;os.environ["DB"]=":memory:"
import pytest,core
def user(**p): return core.user_for(core.create_user({"diet":"veg","allergens":["peanuts"],"city":"Bengaluru",**p}))
def test_guardrails_and_confirmation():
    u=user();d=core.search(u)[0];core.add(u,d.id);p=core.preview(u)
    core.add(u,d.id,2)
    with pytest.raises(ValueError): core.place(u,p.confirmation_id)
    p=core.preview(u);assert core.place(u,p.confirmation_id).status=="PLACED"
    with pytest.raises(ValueError): core.place(u,p.confirmation_id)
    bad=next(x for x in core.D.values() if "peanut" in x["allergens"])
    with pytest.raises(ValueError): core.add(u,bad["id"])
