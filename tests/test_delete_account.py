from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_auth import BODY, client, head
from test_cart import lunchtime
from app.auth import resolve_user_id
from app.models import Cart, Conversation, Order, Profile, User
from app.services import cart, orders

def signup(client, email):
    body = {"email": email, "password": "long-password", "city": "Bengaluru", "diet": "veg",
            "address_line": "14 Lake View Road"}
    return head(client.post("/api/auth/signup", json=body).json()["token"])

def remove(client, h, password):
    return client.request("DELETE", "/api/me", json={"password": password}, headers=h)

def test_delete_removes_only_my_data(client):
    mine, other = signup(client, "bye@example.com"), signup(client, "stay@example.com")
    dish = client.get("/api/restaurants", headers=mine).json()["restaurants"][0]["top_dishes"][0]["dish_id"]
    with Session(client.app.state.engine) as s:
        me = resolve_user_id(s, mine["Authorization"].split()[1])
        assert cart.change(s, me, dish, 1)["ok"]
        preview = orders.preview(s, me)
        assert orders.place(s, me, preview["confirmation_id"])["ok"]
        cart.change(s, me, dish, 1)
        s.add(Conversation(user_id=me))
        s.commit()
    assert remove(client, mine, "wrong-password").status_code == 403
    assert client.get("/api/me", headers=mine).status_code == 200
    assert remove(client, mine, "long-password").status_code == 204
    assert client.get("/api/me", headers=mine).status_code == 401
    assert client.get("/api/me", headers=other).status_code == 200
    with Session(client.app.state.engine) as s:
        for model in (Profile, Cart, Order, Conversation):
            assert not s.scalar(select(func.count()).select_from(model).where(model.user_id == me))
        assert not s.get(User, me)
    assert signup(client, "bye@example.com")
