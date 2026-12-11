import asyncio
import json
import struct
import time
import websockets
from websockets.exceptions import ConnectionClosed


def make_pcm16_tone(duration_ms: int, amplitude: int = 4000, sample_rate: int = 16000) -> bytes:
    """Generates mono PCM16 audio bytes (high amplitude = voice, 0 = silence)."""
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    return struct.pack(f"<{num_samples}h", *([amplitude] * num_samples))


async def run_demo(uri: str = "ws://127.0.0.1:8000/ws") -> None:
    try:
        async with websockets.connect(uri) as ws:
            print("[1] Connected to server. Streaming camera frames...")
            for seed in [1, 1, 2, 3]:
                await ws.send(json.dumps({"type": "frame", "seed": seed}))
                await asyncio.sleep(0.03)

            print("[2] Simulating user speech followed by silence (Normal Turn)...")
            voice_bytes = make_pcm16_tone(duration_ms=300, amplitude=4000)
            silence_bytes = make_pcm16_tone(duration_ms=300, amplitude=0)

            await ws.send(voice_bytes)
            speech_end_sent_ms = time.perf_counter() * 1000.0
            await ws.send(silence_bytes)

            first_audio_ms: float | None = None
            while True:
                msg = await ws.recv()
                if isinstance(msg, bytes):
                    if first_audio_ms is None:
                        first_audio_ms = time.perf_counter() * 1000.0
                        print(f"    -> First audio chunk in {first_audio_ms - speech_end_sent_ms:.1f} ms")
                else:
                    event = json.loads(msg)
                    print(f"    -> Server event: {event}")
                    if event.get("event") == "done":
                        break

            print("\n[3] Simulating mid-sentence user interruption (Barge-In)...")
            await ws.send(voice_bytes)
            await ws.send(silence_bytes)

            first_chunk = await ws.recv()
            if isinstance(first_chunk, bytes):
                barge_start_ms = time.perf_counter() * 1000.0
                await ws.send(make_pcm16_tone(duration_ms=100, amplitude=5000))

                while True:
                    msg = await ws.recv()
                    if isinstance(msg, str):
                        event = json.loads(msg)
                        if event.get("event") == "stop_audio":
                            elapsed = (time.perf_counter() * 1000.0) - barge_start_ms
                            print(f"    -> stop_audio received in {elapsed:.1f} ms!")
                            break
    except ConnectionClosed as exc:
        print(f"Connection closed ({exc.code}): {exc.reason}")


if __name__ == "__main__":
    asyncio.run(run_demo())