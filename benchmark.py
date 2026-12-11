import asyncio
import statistics
import time
import numpy as np

from phase2_vision import FrameItem
from phase3_pipeline import VoicePipeline


async def run_benchmark(trials: int = 5) -> None:
    pipeline = VoicePipeline()
    sample_frames = [FrameItem(frame_id=i, ts_ms=i * 50.0, diff=0.2) for i in range(3)]
    ttfab_list = []
    barge_list = []

    for _ in range(trials):
        stop_event = asyncio.Event()
        q: asyncio.Queue = asyncio.Queue()
        end_ms = time.perf_counter() * 1000.0
        task = asyncio.create_task(pipeline.speak_answer("Test prompt", sample_frames, end_ms, stop_event, q))

        first_byte_ms = None
        while True:
            chunk = await q.get()
            if chunk is None:
                break
            if first_byte_ms is None:
                first_byte_ms = time.perf_counter() * 1000.0
        await task
        if first_byte_ms is not None:
            ttfab_list.append(first_byte_ms - end_ms)

        # Measure barge-in stop time
        stop_event2 = asyncio.Event()
        q2: asyncio.Queue = asyncio.Queue()
        task2 = asyncio.create_task(pipeline.speak_answer("Long answer test", sample_frames, end_ms, stop_event2, q2))
        while q2.empty() and not task2.done():
            await asyncio.sleep(0.002)

        t_barge = time.perf_counter() * 1000.0
        stop_event2.set()
        while not q2.empty():
            q2.get_nowait()
        if not task2.done():
            task2.cancel()
        barge_list.append((time.perf_counter() * 1000.0) - t_barge)

    print(f"Median TTFAB: {statistics.median(ttfab_list):.1f} ms (Goal: < 500 ms)")
    print(f"Max Barge-In Stop: {max(barge_list):.1f} ms (Goal: < 150 ms)")


if __name__ == "__main__":
    asyncio.run(run_benchmark())