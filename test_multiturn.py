import asyncio
import json
import struct
import websockets


def pcm16_chunk(duration_ms: int, amplitude: int, sample_rate: int = 16000) -> bytes:
    n = int(sample_rate * (duration_ms / 1000.0))
    return struct.pack(f"<{n}h", *([amplitude] * n))


async def recv_until_event(ws, target_event: str) -> dict:
    while True:
        msg = await ws.recv()
        if isinstance(msg, str):
            data = json.loads(msg)
            if data.get("event") == target_event:
                return data


async def run_turns(uri: str = "ws://127.0.0.1:8000/ws") -> None:
    voice = pcm16_chunk(300, 4000)
    silence = pcm16_chunk(300, 0)

    async with websockets.connect(uri) as ws:
        # Turn 1: Normal turn
        await ws.send(json.dumps({"type": "frame", "seed": 1}))
        await ws.send(voice)
        await ws.send(silence)
        ev1 = await recv_until_event(ws, "done")
        print("Turn 1 complete:", ev1)

        # Turn 2: Mid-sentence barge-in
        await ws.send(voice)
        await ws.send(silence)
        while True:
            msg = await ws.recv()
            if isinstance(msg, bytes):
                break
        await ws.send(pcm16_chunk(120, 5000))
        ev2 = await recv_until_event(ws, "stop_audio")
        print("Turn 2 barge-in OK:", ev2)

        # Let interruption speech finish into silence so VAD resets cleanly
        await ws.send(silence)
        await asyncio.sleep(0.05)

        # Turn 3: Full fresh normal turn after barge-in
        await ws.send(json.dumps({"type": "frame", "seed": 2}))
        await ws.send(voice)
        await ws.send(silence)
        ev3 = await recv_until_event(ws, "done")
        print("Turn 3 complete:", ev3)


if __name__ == "__main__":
    asyncio.run(run_turns())
