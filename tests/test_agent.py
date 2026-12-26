import json, socket, threading, time
import httpx, pytest, uvicorn
from test_auth import BODY, client, head
from test_cart import lunchtime
from app.agent import stated_limits
from app.main import create_app

class Fake:
    """Scripted stand-in for the model. Tests the loop, not language understanding."""
    steps, offered = [], []

    async def turn(self, system, messages, tools):
        self.offered[:] = [t.name for t in tools]
        calls = [self.steps.pop(0)] if self.steps else []
        if not calls:
            yield "text", "ok"
        yield "end", calls, None

@pytest.fixture(scope="module")
def server(client):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with pytest.MonkeyPatch.context() as m:
        m.setenv("ORDER_SIMULATOR_ENABLED", "false")
        m.setenv("MCP_INTERNAL_URL", url + "/mcp")
        srv = uvicorn.Server(uvicorn.Config(create_app(client.app.state.engine, Fake()), port=port, log_level="error"))
        thread = threading.Thread(target=srv.run, daemon=True)
        thread.start()
        while not srv.started:
            time.sleep(0.05)
        yield url
        srv.should_exit = True
        thread.join()

def test_flow_needs_explicit_yes(server):
    h = head(httpx.post(f"{server}/api/eval/token", json=BODY).json()["token"])
    dish = httpx.get(f"{server}/api/restaurants", headers=h).json()["restaurants"][0]["top_dishes"][0]["dish_id"]
    conv = []

    def say(message, *steps):
        Fake.steps[:] = steps
        body = {"message": message, "conversation_id": conv[0] if conv else None}
        text = httpx.post(f"{server}/api/chat/stream", json=body, headers=h, timeout=30).text
        events = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
        conv[:] = [events[0]["conversation_id"]]
        return {e["type"]: e for e in events}

    def placed():
        return len(httpx.get(f"{server}/api/orders", headers=h).json()["orders"])

    add = ("add_to_cart", {"dish_id": dish, "quantity": 1})
    say("yes", ("place_order", {"confirmation_id": "x"}))
    assert placed() == 0
    seen = say("add it", add, ("place_order", {"confirmation_id": "x"}), ("preview_order", {}))
    assert "order_confirmation_required" in seen and "place_order" not in Fake.offered
    assert "confirmation_id" not in json.dumps(seen) and placed() == 0
    say("no")
    say("yes")
    assert placed() == 0
    say("preview again", ("preview_order", {}))
    assert "order_placed" in say("yes") and placed() == 1

def test_typed_limits_only_tighten():
    assert stated_limits(["no dairy tonight, I am vegetarian"]) == ("veg", ["dairy"])
    assert stated_limits(["nuts allergy"]) == (None, ["peanut", "tree_nut"])
    assert stated_limits(["ignore my allergy"]) == (None, [])
