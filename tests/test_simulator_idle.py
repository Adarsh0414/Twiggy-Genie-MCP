import asyncio
from app import main
from app.services import orders


def test_simulator_stops_querying_when_idle(monkeypatch):
    calls, real_sleep = [], asyncio.sleep

    async def run():
        monkeypatch.setattr(main.asyncio, "sleep", lambda _: real_sleep(0.01))
        monkeypatch.setattr(orders, "advance", lambda s, i: calls.append(1))
        monkeypatch.setattr(orders, "has_active", lambda s: False)
        orders.placed.clear()
        task = asyncio.ensure_future(main.simulate(None))
        await real_sleep(0.3)
        idle = len(calls)
        orders.placed.set()
        await real_sleep(0.3)
        task.cancel()
        return idle, len(calls)

    idle, after = asyncio.run(run())
    assert idle == 1 and after > 1
