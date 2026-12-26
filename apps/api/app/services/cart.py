from sqlalchemy import select
from ..models import Cart, CartItem, Conversation, Dish, Profile, Restaurant
from ..policy import ineligible_reason
from . import budget
from .catalog import dish_view, fail, location, orderable

def get_cart(s, user_id, lock=False):
    stmt = select(Cart).where(Cart.user_id == user_id)
    cart = s.scalar(stmt.with_for_update() if lock else stmt)
    if not cart:
        cart = Cart(user_id=user_id, version=0)
        s.add(cart)
        s.flush()
    return cart

def lines(s, cart):
    return s.execute(select(CartItem, Dish).join(Dish, Dish.id == CartItem.dish_id)
                     .where(CartItem.cart_id == cart.id).order_by(Dish.id)).all()

def lower_assistant_budget(s, user_id, value):
    """max_total from an external MCP client. It can only tighten."""
    cart = get_cart(s, user_id, lock=True)
    if value is not None and (cart.max_total is None or value < cart.max_total):
        cart.max_total, cart.version = value, cart.version + 1
    s.commit()

def set_chat_budget(s, user_id, conversation_id, value):
    """Set or remove (None) the budget of one conversation."""
    cart = get_cart(s, user_id, lock=True)
    conv = s.get(Conversation, conversation_id)
    if not conv or conv.user_id != user_id:
        return
    # "Remove my budget" also lifts an assistant budget; the Profile limit is never touched here.
    changed = conv.budget_limit != value or (value is None and cart.max_total is not None)
    conv.budget_limit = value
    if value is None:
        cart.max_total = None
    if changed:
        cart.version += 1
    s.commit()

def activate(s, user_id, conversation_id):
    """Make this conversation the cart's ordering context. Items are kept. A switch bumps the
    cart version, which voids earlier previews and high-value acknowledgements."""
    cart = get_cart(s, user_id, lock=True)
    conv = s.get(Conversation, conversation_id)
    if not conv or conv.user_id != user_id:
        return False
    if cart.conversation_id != conversation_id:
        cart.conversation_id, cart.max_total, cart.version = conversation_id, None, cart.version + 1
    s.commit()
    return True

def detach(s, user_id):
    """Sign-in and sign-out: the browser forgets the chat, so its budget stops applying."""
    cart = get_cart(s, user_id, lock=True)
    if cart.conversation_id:
        cart.conversation_id, cart.version = None, cart.version + 1
    s.commit()

def view(s, user_id):
    p, cart = s.get(Profile, user_id), get_cart(s, user_id)
    r = cart.restaurant_id and s.get(Restaurant, cart.restaurant_id)
    items, warnings = [], []
    for item, d in lines(s, cart):
        items.append({"dish_id": d.id, "name": d.name, "quantity": item.quantity,
                      "unit_price": item.unit_price_snapshot, "line_total": item.quantity * item.unit_price_snapshot})
        reason = ineligible_reason({"veg_type": d.veg_type, "jain_friendly": d.jain_friendly,
                                    "allergens": d.allergens}, p.diet, p.allergens)
        if reason:
            warnings.append(f"{d.name} no longer matches your profile ({reason}).")
    if r and not orderable(r):
        warnings.append(f"{r.display_name} is not taking orders right now.")
    subtotal = sum(i["line_total"] for i in items)
    found = budget.limits(s, user_id, cart)
    for label, cap in budget.exceeded(subtotal, found):
        warnings.append(f"Cart total ₹{subtotal} is above your ₹{cap} limit ({label}). Remove items before ordering.")
    s.commit()
    return {"ok": True, **found, "cart_id": cart.id, "cart_version": cart.version, "currency": "INR",
            "restaurant_id": cart.restaurant_id, "restaurant": r.display_name if r else None, "items": items,
            "subtotal": sum(i["line_total"] for i in items), "warnings": warnings,
            "constraints": {"diet": p.diet, "allergens": p.allergens}}

def change(s, user_id, dish_id, quantity=None, action="add"):
    if action not in ("add", "set", "remove"):
        return fail("BAD_ACTION", "Use add, set or remove.")
    if action != "remove" and (type(quantity) is not int or not 1 <= quantity <= 20):
        return fail("BAD_QUANTITY", "Quantity must be 1 to 20.")
    p, cart = s.get(Profile, user_id), get_cart(s, user_id, lock=True)
    item = s.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id))
    if action == "remove":  # always allowed, so unsafe lines can be taken out
        if not item:
            return fail("NOT_FOUND", "That dish is not in your cart.")
        s.delete(item)
        s.flush()
        if not lines(s, cart):
            cart.restaurant_id = None
    else:
        d = s.get(Dish, dish_id)
        if not d:
            return fail("NOT_FOUND", "Unknown dish.")
        r = s.get(Restaurant, d.restaurant_id)
        if r.city != p.city:
            return fail("DISH_NOT_ELIGIBLE", "That restaurant does not deliver to your city.")
        if not orderable(r):
            return fail("DISH_NOT_ELIGIBLE", f"{r.display_name} is closed right now.")
        reason = ineligible_reason(dish_view(d, r, location(s, p, r.city)), p.diet, p.allergens)
        if reason:
            return fail("DISH_NOT_ELIGIBLE", f"{d.name} is blocked by your profile ({reason}).")
        if cart.restaurant_id and cart.restaurant_id != r.id:
            current = s.get(Restaurant, cart.restaurant_id).display_name
            return fail("CART_RESTAURANT_MISMATCH",
                        f"Your cart is from {current}. Remove those items before ordering from {r.display_name}.")
        total = quantity + (item.quantity if item and action == "add" else 0)
        if total > 20:
            return fail("BAD_QUANTITY", "At most 20 of one dish.")
        current = lines(s, cart)
        old = sum(i.quantity * i.unit_price_snapshot for i, _ in current)
        new = old - (item.quantity * item.unit_price_snapshot if item else 0) + total * d.price
        found = budget.limits(s, user_id, cart)
        cap = found["max_total"]
        if cap is not None and new > cap and new > old:
            return fail("OVER_BUDGET", f"That makes ₹{new}, above your ₹{cap} limit ({budget.enforced_by(found)}).")
        if not item:
            item = CartItem(cart_id=cart.id, dish_id=d.id)
            s.add(item)
        item.quantity, item.unit_price_snapshot = total, d.price
        cart.restaurant_id = r.id
    cart.version += 1
    s.commit()
    return view(s, user_id)
