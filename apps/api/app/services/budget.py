"""The one place that decides how much an order may cost.

order_limit       Profile, persistent, set only by the user. None = off.
chat_budget       The conversation the cart is currently attached to.
assistant_budget  max_total sent by an external MCP client (stored in carts.max_total).
The lowest of those present is enforced. Profile.default_budget is a preference and is not read here.
"""
from ..models import Conversation, Profile

MIN_ORDER_LIMIT, MAX_ORDER_LIMIT = 50, 100_000
LABELS = {"order_limit": "Profile order limit", "chat_budget": "this chat's budget",
          "assistant_budget": "budget set by your connected assistant"}

def limits(s, user_id, cart):
    conv = s.get(Conversation, cart.conversation_id) if cart.conversation_id else None
    found = {"order_limit": s.get(Profile, user_id).order_limit_amount,
             "chat_budget": conv.budget_limit if conv and conv.user_id == user_id else None,
             "assistant_budget": cart.max_total}
    found["max_total"] = min((v for v in found.values() if v is not None), default=None)
    return found

def request_budget(found):
    """A budget given for this request (not the standing Profile limit)."""
    return min((v for v in (found["chat_budget"], found["assistant_budget"]) if v is not None), default=None)

def enforced_by(found):
    return next((LABELS[k] for k in LABELS if found[k] is not None and found[k] == found["max_total"]), None)

def exceeded(total, found):
    """[(label, cap)] for every cap the total breaks."""
    return [(label, found[k]) for k, label in LABELS.items() if found[k] is not None and total > found[k]]
