import asyncio, socket, threading, time as clock
import httpx, httpx2, pytest, uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from test_auth import BODY, client, head
from test_cart import lunchtime
from app.main import create_app

NAMES = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
         "place_order", "track_order", "cancel_order"}

@pytest.fixture(scope="module")
def server(client):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with pytest.MonkeyPatch.context() as m:
        m.setenv("ORDER_SIMULATOR_ENABLED", "false")
        srv = uvicorn.Server(uvicorn.Config(create_app(client.app.state.engine), port=port, log_level="error"))
        thread = threading.Thread(target=srv.run, daemon=True)
        thread.start()
        while not srv.started:
            clock.sleep(0.05)
        yield f"http://127.0.0.1:{port}"
        srv.should_exit = True
        thread.join()

def token(server):
    return httpx.post(f"{server}/api/eval/token", json=BODY).json()["token"]

def session(server, work):
    async def go():
        async with httpx2.AsyncClient(headers=head(token(server))) as hc:
            async with Client(streamable_http_client(f"{server}/mcp", http_client=hc)) as c:
                async def call(name, **args):
                    return (await c.call_tool(name, args)).structured_content
                return await work(c, call)
    return asyncio.run(go())

def test_full_order_over_mcp(server):
    async def work(c, call):
        assert {t.name for t in (await c.list_tools()).tools} == NAMES
        found = await call("search_restaurants", max_dish_price=300)
        dish = found["restaurants"][0]["top_dishes"][0]["dish_id"]
        assert (await call("get_menu", restaurant_id=found["restaurants"][0]["restaurant_id"]))["dishes"]
        assert (await call("add_to_cart", dish_id=dish, quantity=1))["ok"]
        assert (await call("view_cart"))["items"][0]["dish_id"] == dish
        assert not (await call("place_order", confirmation_id="guess"))["ok"]
        cid = (await call("preview_order"))["confirmation_id"]
        placed = await call("place_order", confirmation_id=cid)
        assert placed["status"] == "PLACED"
        assert not (await call("place_order", confirmation_id=cid))["ok"]
        assert (await call("track_order", order_id=placed["order_id"]))["history"]
        assert (await call("cancel_order", order_id=placed["order_id"]))["status"] == "CANCELLED"
        return placed["order_id"]
    order = session(server, work)

    async def other(c, call):
        assert (await call("view_cart"))["items"] == []
        assert (await call("track_order", order_id=order))["code"] == "NOT_FOUND"
    session(server, other)

def test_auth_and_origin(server):
    ping = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    assert httpx.post(f"{server}/mcp", json=ping).status_code == 401
    assert httpx.post(f"{server}/mcp", json=ping, headers=head("junk")).status_code == 401
    bad = {**head(token(server)), "Origin": "https://evil.example"}
    assert httpx.post(f"{server}/mcp", json=ping, headers=bad).status_code == 403
