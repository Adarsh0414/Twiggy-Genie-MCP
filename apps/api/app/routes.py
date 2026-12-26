from typing import Literal
import asyncio, json
from fastapi import Depends, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Dish, Order, OrderItem, Profile, Restaurant
from .services import cart, catalog, orders, suggest

STATUS = {"NOT_FOUND": 404, "CART_RESTAURANT_MISMATCH": 409,
          "INVALID_CONFIRMATION": 409, "CANNOT_CANCEL": 409}

class CartChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_id: str = Field(max_length=10)
    quantity: int | None = Field(None, ge=1, le=20, strict=True)
    action: Literal["add", "set", "remove"] = "add"

class Place(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: str = Field(min_length=1, max_length=100)

def reply(result):
    return result if result["ok"] else JSONResponse(result, STATUS.get(result["code"], 422))

def with_delivery(s, user_id, result):
    """Web-only extras on the cart: where it goes and a current estimate."""
    if not result["ok"]:
        return result
    p = s.get(Profile, user_id)
    eta = None
    if result["restaurant_id"]:
        r = s.get(Restaurant, result["restaurant_id"])
        where = catalog.location(s, p, r.city)
        eta = max((catalog.dish_view(s.get(Dish, i["dish_id"]), r, where)["estimated_eta_minutes"]
                   for i in result["items"]), default=None)
    return {**result, "delivery": {"address": p.address_line, "city": p.city, "eta": eta},
            "default_budget": p.default_budget}

def with_contents(s, result):
    """Web-only extras on an order: its lines and destination. Call only after the ownership check."""
    if not result["ok"]:
        return result
    o = s.get(Order, result["order_id"])
    rows = s.scalars(select(OrderItem).where(OrderItem.order_id == o.id).order_by(OrderItem.dish_id))
    return {**result, "address": o.address, "city": o.city,
            "items": [{"dish_id": i.dish_id, "name": i.dish_name_snapshot, "quantity": i.quantity,
                       "unit_price": i.unit_price_snapshot} for i in rows]}

def register(app, db, principal):
    @app.get("/api/orders/{order_id}/events")
    def order_events(order_id: str, who=Depends(principal), s: Session = Depends(db)):
        first = orders.track(s, who[0], order_id)
        if not first["ok"]:
            return reply(first)
        engine, user_id = s.get_bind(), who[0]

        async def stream():
            last = None
            for _ in range(600):  # about ten minutes; the page can reconnect
                with Session(engine) as fresh:
                    status = orders.track(fresh, user_id, order_id).get("status")
                if status != last:
                    last = status
                    yield f"data: {json.dumps({'status': status})}\n\n"
                if status in (None, "DELIVERED", "CANCELLED"):
                    return
                await asyncio.sleep(1)
        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/api/suggestions")
    def suggestions(who=Depends(principal), s: Session = Depends(db)):
        return suggest.suggestions(s, who[0])

    @app.get("/api/browse")
    def browse(price_band: str | None = Query(None, pattern="^(" + "|".join(b[0] for b in catalog.PRICE_BANDS) + ")$"),
               who=Depends(principal), s: Session = Depends(db)):
        return catalog.browse(s, who[0], price_band)

    @app.get("/api/restaurants")
    def restaurants(query: str | None = None, city: str | None = None, cuisine: str | None = None,
                    min_rating: float | None = Query(None, ge=0, le=5), max_dish_price: int | None = Query(None, ge=0),
                    max_eta_minutes: int | None = Query(None, ge=1), min_dish_rating: float | None = Query(None, ge=0, le=5),
                    max_spice_level: int | None = Query(None, ge=0, le=5), limit: int = Query(10, ge=1, le=20),
                    min_spice_level: int | None = Query(None, ge=0, le=5),
                    veg_only: bool = False,
                    who=Depends(principal), s: Session = Depends(db)):
        return reply(catalog.search(s, who[0], query, city, cuisine, min_rating, max_dish_price,
                                    max_eta_minutes, min_dish_rating, max_spice_level, limit, min_spice_level,
                                    veg_only=veg_only))

    @app.get("/api/restaurants/{restaurant_id}/menu")
    def menu(restaurant_id: str, max_price: int | None = None, max_spice_level: int | None = None,
             min_rating: float | None = None, who=Depends(principal), s: Session = Depends(db)):
        return reply(catalog.menu(s, who[0], restaurant_id, max_price, max_spice_level, min_rating))

    @app.get("/api/cart")
    def view(who=Depends(principal), s: Session = Depends(db)):
        return with_delivery(s, who[0], cart.view(s, who[0]))

    @app.post("/api/cart/items")
    def change(body: CartChange, who=Depends(principal), s: Session = Depends(db)):
        return reply(with_delivery(s, who[0], cart.change(s, who[0], body.dish_id, body.quantity, body.action)))

    @app.post("/api/cart/high-value-ack")
    def ack(who=Depends(principal), s: Session = Depends(db)):
        return reply(orders.acknowledge(s, who[0]))

    @app.post("/api/orders/preview")
    def preview(who=Depends(principal), s: Session = Depends(db)):
        return reply(orders.preview(s, who[0]))

    @app.post("/api/orders/place")
    def place(body: Place, who=Depends(principal), s: Session = Depends(db)):
        return reply(orders.place(s, who[0], body.confirmation_id))

    @app.get("/api/orders")
    def recent(who=Depends(principal), s: Session = Depends(db)):
        result = orders.history(s, who[0])
        return reply({**result, "orders": [with_contents(s, o) for o in result["orders"]]})

    @app.delete("/api/orders/history")
    def hide_all(who=Depends(principal), s: Session = Depends(db)):
        return reply(orders.hide_delivered(s, who[0]))

    @app.delete("/api/orders/history/{order_id}")
    def hide_one(order_id: str, who=Depends(principal), s: Session = Depends(db)):
        return reply(orders.hide_delivered(s, who[0], order_id))

    @app.get("/api/orders/{order_id}")
    def track(order_id: str, who=Depends(principal), s: Session = Depends(db)):
        return reply(with_contents(s, orders.track(s, who[0], order_id)))

    @app.post("/api/orders/{order_id}/cancel")
    def cancel(order_id: str, who=Depends(principal), s: Session = Depends(db)):
        return reply(orders.cancel(s, who[0], order_id))
