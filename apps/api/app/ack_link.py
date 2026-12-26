"""Signed link so an external MCP user can acknowledge a large total in a browser.
Cannot prove a human clicked: a client that can browse and POST could use it."""
import base64, hashlib, hmac, html, json, os, secrets, time
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from .services import orders
from .services.cart import get_cart

KEY = secrets.token_bytes(32)  # per process; old links die on restart

def sign(data):
    return hmac.new(KEY, data, hashlib.sha256).hexdigest()

def make(user_id, version, total):
    data = base64.urlsafe_b64encode(json.dumps([user_id, version, total, int(time.time()) + 300]).encode())
    base = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    return f"{base}/ack?t={data.decode()}.{sign(data)}"

def register(app, engine):
    def page(text, button=False):
        form = '<form method="post"><button>I acknowledge this amount</button></form>' if button else ""
        return HTMLResponse(f"<!doctype html><meta name=viewport content='width=device-width'><h1>Twiggy Genie</h1><p>{text}</p>{form}",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"})

    def handle(t, confirm):
        data, _, mac = t.partition(".")
        if not hmac.compare_digest(sign(data.encode()).encode(), mac.encode()):
            return page("This link is not valid.")
        user_id, version, total, expires = json.loads(base64.urlsafe_b64decode(data))
        with Session(engine) as s:
            cart = get_cart(s, user_id)
            now_total = orders.check(s, user_id, cart)
            if time.time() > expires or cart.version != version or now_total.get("total") != total:
                return page("This link expired or the cart changed. Preview the order again.")
            if not confirm:
                return page(f"Your {html.escape(now_total['restaurant'])} order totals ₹{total}, above ₹2,000.", True)
            orders.acknowledge(s, user_id)
        return page("Acknowledged. Return to your assistant and preview the order again. Nothing is ordered yet.")

    @app.get("/ack")
    def show(t: str):
        return handle(t, False)

    @app.post("/ack")
    def confirm(t: str):
        return handle(t, True)
