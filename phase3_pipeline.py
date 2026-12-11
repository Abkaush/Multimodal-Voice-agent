import asyncio
import time
from typing import AsyncIterator, Callable, List
from phase2_vision import FrameItem


async def fake_vlm_stream(prompt: str, frames: List[FrameItem], stop_event: asyncio.Event) -> AsyncIterator[str]:
    """Simulated fast VLM text stream (replace with real VLM SDK in production)."""
    text = f"I see {len(frames)} frames. Answer for '{prompt}': it looks clear and ready."
    for word in text.split(" "):
        if stop_event.is_set():
            return
        await asyncio.sleep(0.02)
        yield word + " "


async def fake_tts_stream(clause: str, stop_event: asyncio.Event) -> AsyncIterator[bytes]:
    """Simulated streaming TTS audio chunks (24kHz mono int16, ~20ms per chunk)."""
    chunk = b"\x01\x00" * 480
    for _ in range(max(1, len(clause) // 15)):
        if stop_event.is_set():
            return
        await asyncio.sleep(0.02)
        yield chunk


class VoicePipeline:
    def __init__(
        self,
        vlm_fn: Callable[[str, List[FrameItem], asyncio.Event], AsyncIterator[str]] = fake_vlm_stream,
        tts_fn: Callable[[str, asyncio.Event], AsyncIterator[bytes]] = fake_tts_stream,
    ) -> None:
        self.vlm_fn = vlm_fn
        self.tts_fn = tts_fn

    async def speak_answer(
        self,
        prompt: str,
        frames: List[FrameItem],
        speech_end_ms: float,
        stop_event: asyncio.Event,
        audio_queue: asyncio.Queue,
    ) -> float | None:
        first_audio_ms: float | None = None
        buffer = ""

        try:
            async for token in self.vlm_fn(prompt, frames, stop_event):
                if stop_event.is_set():
                    return first_audio_ms
                buffer += token

                # Send short phrases to TTS right away instead of waiting for the full answer
                if any(punct in buffer for punct in [".", "!", "?", ","]) and len(buffer.strip()) > 6:
                    async for audio_chunk in self.tts_fn(buffer.strip(), stop_event):
                        if stop_event.is_set():
                            return first_audio_ms
                        if first_audio_ms is None:
                            first_audio_ms = time.perf_counter() * 1000.0
                        await audio_queue.put(audio_chunk)
                    buffer = ""

            if buffer.strip() and not stop_event.is_set():
                async for audio_chunk in self.tts_fn(buffer.strip(), stop_event):
                    if stop_event.is_set():
                        return first_audio_ms
                    if first_audio_ms is None:
                        first_audio_ms = time.perf_counter() * 1000.0
                    await audio_queue.put(audio_chunk)
        finally:
            await audio_queue.put(None)

        return first_audio_ms - speech_end_ms if first_audio_ms is not None else None