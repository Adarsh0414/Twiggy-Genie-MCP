import threading
"""Preview -> confirm -> place. Every rule is re-checked at each step."""
import hashlib, json, os, secrets
from datetime import timedelta
from sqlalchemy import delete, select, update
from ..models import CartItem, Dish, HighValueAck, Order, OrderConfirmation, OrderItem, Profile, Restaurant, StatusEvent, now
from ..policy import ineligible_reason, needs_high_value_ack
from . import budget
from .cart import get_cart, lines
from .catalog import dish_view, fail, location, orderable

CONFIRM_TTL = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))
ACK_TTL = int(os.getenv("HIGH_VALUE_ACK_TTL_SECONDS", "300"))
FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
BAD_ID = "That confirmation is invalid, expired or already used. Preview the order again."

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def check(s, user_id, cart):
    p, rows = s.get(Profile, user_id), lines(s, cart)
    if not rows:
        return fail("EMPTY_CART", "Your cart is empty.")
    if not p.onboarded:
        return fail("ONBOARDING_REQUIRED", "Finish setting up your profile first.")
    if not p.address_line.strip():
        return fail("ADDRESS_REQUIRED", "Add a delivery address first.")
    r = s.get(Restaurant, cart.restaurant_id)
    if r.city != p.city:
        return fail("DISH_NOT_ELIGIBLE", "This restaurant does not deliver to your city.")
    if not orderable(r):
        return fail("RESTAURANT_CLOSED", f"{r.display_name} is not taking orders right now.")
    where, items = location(s, p, r.city), []
    for item, d in rows:
        v = dish_view(d, r, where)
        reason = ineligible_reason(v, p.diet, p.allergens)
        if reason:
            return fail("DISH_NOT_ELIGIBLE", f"{d.name} is blocked by your profile ({reason}).")
        if d.price != item.unit_price_snapshot:
            return fail("PRICE_CHANGED", f"{d.name} now costs ₹{d.price}. Set its quantity again, then preview.")
        items.append({"dish_id": d.id, "name": d.name, "quantity": item.quantity, "unit_price": d.price,
                      "line_total": d.price * item.quantity, "eta": v["estimated_eta_minutes"]})
    total = sum(i["line_total"] for i in items)
    found = budget.limits(s, user_id, cart)
    if found["max_total"] is not None and total > found["max_total"]:
        return fail("OVER_BUDGET", f"Total ₹{total} is above your ₹{found['max_total']} limit ({budget.enforced_by(found)}).")
    fingerprint = sha(json.dumps([[(i["dish_id"], i["quantity"], i["unit_price"]) for i in items],
                                  p.address_line, p.city, where[:2], p.diet, sorted(p.allergens)]))
    return {"ok": True, "restaurant_id": r.id, "restaurant": r.display_name, "items": items, "total": total,
            "address": p.address_line, "city": p.city, "eta": max(i.pop("eta") for i in items),
            "eta_approximate": where[2], "fingerprint": fingerprint}

def valid_ack(s, user_id, cart):
    return s.scalar(select(HighValueAck).where(
        HighValueAck.user_id == user_id, HighValueAck.cart_id == cart.id,
        HighValueAck.cart_version == cart.version, HighValueAck.consumed_at.is_(None),
        HighValueAck.expires_at > now()).limit(1))

def acknowledge(s, user_id):
    """Only the REST/UI button may call this. It is never an agent or MCP tool."""
    cart = get_cart(s, user_id, lock=True)
    c = check(s, user_id, cart)
    if not c["ok"]:
        return c
    if not needs_high_value_ack(c["total"]):
        return fail("ACK_NOT_NEEDED", "This order does not need the extra acknowledgement.")
    s.add(HighValueAck(user_id=user_id, cart_id=cart.id, cart_version=cart.version,
                       expires_at=now() + timedelta(seconds=ACK_TTL)))
    s.commit()
    return {"ok": True, "total": c["total"], "expires_in_seconds": ACK_TTL}

def preview(s, user_id):
    cart = get_cart(s, user_id, lock=True)
    c = check(s, user_id, cart)
    if not c["ok"]:
        return c
    if needs_high_value_ack(c["total"]) and not valid_ack(s, user_id, cart):
        return {"ok": True, "status": "HIGH_VALUE_ACK_REQUIRED", "requires_high_value_acknowledgement": True,
                "total": c["total"], "cart_version": cart.version,
                "message": "Above ₹2,000: the user must acknowledge the amount (app button or link), then preview again."}
    raw, expires = secrets.token_urlsafe(32), now() + timedelta(seconds=CONFIRM_TTL)
    s.add(OrderConfirmation(confirmation_hash=sha(raw), user_id=user_id, cart_id=cart.id, cart_version=cart.version,
                            cart_fingerprint=c.pop("fingerprint"), total_amount=c["total"], expires_at=expires))
    s.commit()
    return {**c, "status": "AWAITING_USER_CONFIRMATION", "requires_high_value_acknowledgement": False,
            "confirmation_id": raw, "expires_at": expires.isoformat(), "cart_version": cart.version}

def discard(s, user_id):
    """User said no: kill every pending confirmation."""
    s.execute(update(OrderConfirmation).where(OrderConfirmation.user_id == user_id,
              OrderConfirmation.consumed_at.is_(None)).values(consumed_at=now()))
    s.commit()

def place(s, user_id, confirmation_id):
    placed.set()
    cart = get_cart(s, user_id, lock=True)  # serialises with cart edits and other placements
    conf = s.scalar(select(OrderConfirmation).where(
        OrderConfirmation.confirmation_hash == sha(confirmation_id or ""), OrderConfirmation.user_id == user_id,
        OrderConfirmation.consumed_at.is_(None), OrderConfirmation.expires_at > now()).with_for_update())
    if not conf or conf.cart_id != cart.id or conf.cart_version != cart.version:
        return fail("INVALID_CONFIRMATION", BAD_ID)
    c = check(s, user_id, cart)
    if not c["ok"]:
        # SQLite has no row locks: a parallel request may have just placed this order and emptied the cart.
        if s.scalar(select(OrderConfirmation.consumed_at).where(OrderConfirmation.id == conf.id)):
            return fail("INVALID_CONFIRMATION", BAD_ID)
        return c
    if c["fingerprint"] != conf.cart_fingerprint or c["total"] != conf.total_amount:
        return fail("INVALID_CONFIRMATION", BAD_ID)
    ack = None
    if needs_high_value_ack(c["total"]):
        ack = valid_ack(s, user_id, cart)
        if not ack:
            return fail("HIGH_VALUE_ACK_REQUIRED", "The high-value acknowledgement expired.")
    claimed = s.execute(update(OrderConfirmation).where(
        OrderConfirmation.id == conf.id, OrderConfirmation.consumed_at.is_(None)).values(consumed_at=now()))
    if claimed.rowcount != 1:
        s.rollback()
        return fail("INVALID_CONFIRMATION", BAD_ID)
    if ack:
        ack.consumed_at = now()
    order = Order(user_id=user_id, restaurant_id=c["restaurant_id"], subtotal=c["total"],
                  address=c["address"], city=c["city"], eta_minutes=c["eta"])
    s.add(order)
    s.flush()
    for i in c["items"]:
        s.add(OrderItem(order_id=order.id, dish_id=i["dish_id"], dish_name_snapshot=i["name"],
                        quantity=i["quantity"], unit_price_snapshot=i["unit_price"]))
    s.add(StatusEvent(order_id=order.id, to_status="PLACED", source="user"))
    s.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    cart.restaurant_id, cart.version, cart.max_total = None, cart.version + 1, None
    s.commit()
    return {"ok": True, "order_id": order.id, "status": "PLACED", "total": c["total"],
            "estimated_eta_minutes": c["eta"], "message": "Order placed."}

def track(s, user_id, order_id):
    o = s.scalar(select(Order).where(Order.id == order_id, Order.user_id == user_id))
    if not o:
        return fail("NOT_FOUND", "Order not found.")
    events = s.scalars(select(StatusEvent).where(StatusEvent.order_id == o.id).order_by(StatusEvent.created_at))
    return {"ok": True, "order_id": o.id, "status": o.status, "restaurant": s.get(Restaurant, o.restaurant_id).display_name,
            "total": o.subtotal, "placed_at": o.created_at.isoformat(), "estimated_eta_minutes": o.eta_minutes,
            "history": [{"status": e.to_status, "at": e.created_at.isoformat()} for e in events]}

def recent(s, user_id):
    ids = s.scalars(select(Order.id).where(Order.user_id == user_id).order_by(Order.created_at.desc()).limit(20))
    return {"ok": True, "orders": [track(s, user_id, i) for i in ids.all()]}

def usual(s, user_id, limit=3):
    """Most ordered dishes that are still safe for this profile and in this city."""
    p, found = s.get(Profile, user_id), {}
    rows = s.execute(select(OrderItem.dish_id, Order.id).join(Order, Order.id == OrderItem.order_id)
                     .where(Order.user_id == user_id, Order.status != "CANCELLED"))
    for dish_id, order_id in rows:
        found.setdefault(dish_id, set()).add(order_id)
    out = []
    for dish_id, ids in sorted(found.items(), key=lambda x: (-len(x[1]), x[0])):
        d = s.get(Dish, dish_id)
        r = d and s.get(Restaurant, d.restaurant_id)
        if not r or r.city != p.city or ineligible_reason(
                {"veg_type": d.veg_type, "jain_friendly": d.jain_friendly, "allergens": d.allergens}, p.diet, p.allergens):
            continue
        out.append({"dish_id": d.id, "name": d.name, "restaurant": r.display_name, "restaurant_id": r.id,
                    "price": d.price, "times_ordered": len(ids), "open_now": orderable(r)})
    return out[:limit]

def history(s, user_id):
    """Web history: every order the user has not hidden."""
    ids = s.scalars(select(Order.id).where(Order.user_id == user_id, Order.hidden_from_history_at.is_(None))
                    .order_by(Order.created_at.desc()))
    return {"ok": True, "orders": [track(s, user_id, i) for i in ids.all()]}

def hide_delivered(s, user_id, order_id=None):
    """Soft delete. Only this user's DELIVERED orders; all of them when order_id is None."""
    stmt = update(Order).where(Order.user_id == user_id, Order.status == "DELIVERED",
                               Order.hidden_from_history_at.is_(None))
    if order_id is not None:
        current = track(s, user_id, order_id)
        if not current["ok"]:
            return current
        if current["status"] != "DELIVERED":
            return fail("NOT_DELIVERED", "Only delivered orders can be removed from history.")
        stmt = stmt.where(Order.id == order_id)
    hidden = s.execute(stmt.values(hidden_from_history_at=now())).rowcount
    s.commit()
    return {"ok": True, "hidden": hidden}

def cancel(s, user_id, order_id):
    current = track(s, user_id, order_id)
    if not current["ok"]:
        return current
    for old in ("PLACED", "ACCEPTED"):
        if move(s, order_id, old, "CANCELLED", "user"):
            s.commit()
            return {"ok": True, "order_id": order_id, "status": "CANCELLED"}
    s.rollback()
    return fail("CANNOT_CANCEL", f"Order is {track(s, user_id, order_id)['status']} and can no longer be cancelled.")

def move(s, order_id, old, new, source):
    done = s.execute(update(Order).where(Order.id == order_id, Order.status == old)
                     .values(status=new, status_updated_at=now())).rowcount == 1
    if done:
        s.add(StatusEvent(order_id=order_id, from_status=old, to_status=new, source=source))
    return done

# Set when an order is placed, so the simulator can sleep (and let the database sleep) when idle.
placed = threading.Event()

def has_active(s):
    return s.scalar(select(Order.id).where(Order.status.in_(FLOW[:-1])).limit(1)) is not None

def advance(s, interval_seconds):
    due = s.execute(select(Order.id, Order.status).where(
        Order.status.in_(FLOW[:-1]), Order.status_updated_at <= now() - timedelta(seconds=interval_seconds))).all()
    for order_id, status in due:
        move(s, order_id, status, FLOW[FLOW.index(status) + 1], "simulator")
    s.commit()
    return len(due)
