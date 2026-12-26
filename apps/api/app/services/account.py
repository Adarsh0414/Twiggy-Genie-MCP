"""Permanent account deletion: every row that belongs to one user, and nobody else's."""
from sqlalchemy import delete, select
from ..models import (AuthToken, Cart, CartItem, ChatMessage, Conversation, HighValueAck, Order,
                      OrderConfirmation, OrderItem, Profile, StatusEvent, User)

def erase(s, user_id):
    carts = select(Cart.id).where(Cart.user_id == user_id)
    orders = select(Order.id).where(Order.user_id == user_id)
    chats = select(Conversation.id).where(Conversation.user_id == user_id)
    for model, rows in ((StatusEvent, StatusEvent.order_id.in_(orders)), (OrderItem, OrderItem.order_id.in_(orders)),
                        (Order, Order.user_id == user_id), (OrderConfirmation, OrderConfirmation.user_id == user_id),
                        (HighValueAck, HighValueAck.user_id == user_id), (CartItem, CartItem.cart_id.in_(carts)),
                        (Cart, Cart.user_id == user_id), (ChatMessage, ChatMessage.conversation_id.in_(chats)),
                        (Conversation, Conversation.user_id == user_id), (AuthToken, AuthToken.user_id == user_id),
                        (Profile, Profile.user_id == user_id), (User, User.id == user_id)):
        s.execute(delete(model).where(rows))
    s.commit()
