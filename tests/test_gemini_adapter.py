"""The real adapter and google-genai SDK against a local fake endpoint (not the real Gemini API)."""
import asyncio, json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace
import test_auth  # noqa: puts apps/api on sys.path
from app.llm import Gemini

SENT, PATHS, FAILS = [], [], [0]
REPLY = {"candidates": [{"content": {"role": "model", "parts": [
    {"functionCall": {"id": "call-1", "name": "view_cart", "args": {}}, "thoughtSignature": "c2ln"}]}}],
    "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}}

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        SENT.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        PATHS.append(self.path)
        if FAILS[0]:
            FAILS[0] -= 1
            self.send_response(503)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(f"data: {json.dumps(REPLY)}\n\n".encode())

    def log_message(self, *a):
        pass

def test_call_id_and_signature_round_trip(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    from google import genai
    model = Gemini()
    model.client = genai.Client(api_key="not-a-real-key", http_options=model.types.HttpOptions(
        base_url=f"http://127.0.0.1:{server.server_port}"))
    tool = SimpleNamespace(name="view_cart", description="cart", input_schema={"type": "object", "properties": {}})

    async def go():
        messages = [("user", "show cart")]
        first = [x async for x in model.turn("sys", messages, [tool])]
        _, calls, raw = first[-1]
        messages += [("raw", raw), ("tools", [(calls[0][0], {"ok": True}, calls[0][2])])]
        [x async for x in model.turn("sys", messages, [tool])]
        return first, calls

    first, calls = asyncio.run(go())
    server.shutdown()
    assert calls == [("view_cart", {}, "call-1")] and ("usage", 7, 3) in first
    contents = SENT[1]["contents"]
    assert contents[2]["parts"][0]["functionResponse"]["id"] == "call-1"
    assert "thoughtSignature" in contents[1]["parts"][0]

def test_busy_model_falls_back(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    from google import genai
    model = Gemini()
    model.client = genai.Client(api_key="not-a-real-key", http_options=model.types.HttpOptions(
        base_url=f"http://127.0.0.1:{server.server_port}"))
    PATHS.clear()
    FAILS[0] = 1

    async def go():
        return [x async for x in model.turn("sys", [("user", "hi")], [])]

    out = asyncio.run(go())
    assert len(PATHS) == 2 and model.models[1] in PATHS[-1] and out[-1][2][0] == model.models[1]
    asyncio.run(go())  # the busy model is skipped straight away
    server.shutdown()
    assert len(PATHS) == 3 and model.models[1] in PATHS[-1]
    assert SENT[-1]["generationConfig"]["thinkingConfig"]
