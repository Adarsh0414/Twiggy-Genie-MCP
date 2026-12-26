"""Model adapter. turn() yields ("text", str) pieces, then ("end", calls, raw_reply)."""
import asyncio, logging, os, time

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACKS = "gemini-3.1-flash-lite,gemini-3.8-flash"

def busy(exc):
    """Overload, rate limit or timeout: worth another attempt."""
    return getattr(exc, "code", None) in (429, 500, 503, 504) or "Timeout" in type(exc).__name__

class Gemini:
    def __init__(self):
        from google import genai
        from google.genai import types
        self.types = types
        self.model = os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
        others = os.getenv("GEMINI_FALLBACK_MODELS", DEFAULT_FALLBACKS).split(",")
        self.models = list(dict.fromkeys([self.model] + [m.strip() for m in others if m.strip()]))
        self.resting = {}  # model -> time until which we skip it
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                                   http_options=types.HttpOptions(timeout=20_000))

    def content(self, m):
        t = self.types
        if m[0] == "raw":
            return m[1][1]  # (model that wrote it, content)
        if m[0] == "tools":
            return t.Content(role="user", parts=[t.Part(function_response=t.FunctionResponse(id=i, name=n, response=r)) for n, r, i in m[1]])
        return t.Content(role=m[0], parts=[t.Part(text=m[1])])

    async def turn(self, system, messages, tools):
        t = self.types
        config = t.GenerateContentConfig(system_instruction=system,
            thinking_config=t.ThinkingConfig(thinking_level=os.getenv("GEMINI_THINKING_LEVEL", "low")), tools=[t.Tool(function_declarations=[
            t.FunctionDeclaration(name=x.name, description=x.description, parameters_json_schema=x.input_schema)
            for x in tools])])
        # Thought signatures belong to one model, so never switch in the middle of a tool loop.
        used = [m[1][0] for m in messages if m[0] == "raw"]
        ready = [m for m in self.models if self.resting.get(m, 0) <= time.monotonic()]
        attempts = [used[-1]] * 2 if used else (ready or self.models)
        for n, model in enumerate(attempts):
            parts, calls, usage = [], [], None
            try:
                stream = await self.client.aio.models.generate_content_stream(
                    model=model, contents=[self.content(m) for m in messages], config=config)
                async for chunk in stream:
                    usage = chunk.usage_metadata or usage
                    if not chunk.candidates or not chunk.candidates[0].content:
                        continue
                    for part in chunk.candidates[0].content.parts or []:
                        parts.append(part)  # keep whole parts: they carry thought signatures
                        if part.function_call:
                            calls.append((part.function_call.name, dict(part.function_call.args or {}),
                                          part.function_call.id))
                        elif part.text and not part.thought:
                            yield "text", part.text
                break
            except Exception as exc:
                if busy(exc):  # out of quota rests longer than a passing overload
                    self.resting[model] = time.monotonic() + (600 if getattr(exc, "code", None) == 429 else 60)
                if parts or n == len(attempts) - 1 or not busy(exc):
                    raise
                logging.warning("%s is busy (%s); retrying", model, type(exc).__name__)
                if used:
                    await asyncio.sleep(1)
        if usage:
            yield "usage", usage.prompt_token_count or 0, (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        yield "end", calls, (model, t.Content(role="model", parts=parts))

def default_provider():
    return Gemini() if os.getenv("GEMINI_API_KEY") else None
