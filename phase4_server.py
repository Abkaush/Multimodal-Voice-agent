import asyncio
import base64
import json
from typing import Optional
import cv2
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import numpy as np

from phase1_vad import SimpleVAD
from phase2_vision import SmartFrameBuffer
from phase3_pipeline import VoicePipeline

app = FastAPI()


async def _safe_send_bytes(ws: WebSocket, data: bytes) -> bool:
    try:
        await ws.send_bytes(data)
        return True
    except (WebSocketDisconnect, asyncio.CancelledError, ConnectionResetError, RuntimeError, OSError):
        return False


async def _safe_send_text(ws: WebSocket, payload: str) -> bool:
    try:
        await ws.send_text(payload)
        return True
    except (WebSocketDisconnect, asyncio.CancelledError, ConnectionResetError, RuntimeError, OSError):
        return False


async def _drain_queue(queue: asyncio.Queue) -> None:
    while not queue.empty():
        try:
            queue.get_nowait()
            queue.task_done()
        except asyncio.QueueEmpty:
            break


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    vad = SimpleVAD()
    cam_buf = SmartFrameBuffer(max_frames=4, min_change=0.04)
    pipeline = VoicePipeline()

    stop_event = asyncio.Event()
    audio_queue: asyncio.Queue = asyncio.Queue()
    worker_task: Optional[asyncio.Task] = None
    is_playing = False
    connected = True

    async def sender_loop() -> None:
        nonlocal is_playing, connected
        try:
            while connected:
                item = await audio_queue.get()
                try:
                    if item is None:
                        is_playing = False
                        if connected:
                            sent = await _safe_send_text(ws, json.dumps({"event": "done"}))
                            if not sent:
                                connected = False
                                break
                        continue

                    if stop_event.is_set() or not connected:
                        is_playing = False
                        continue

                    is_playing = True
                    sent = await _safe_send_bytes(ws, item)
                    if not sent:
                        connected = False
                        is_playing = False
                        break
                finally:
                    audio_queue.task_done()
        except asyncio.CancelledError:
            pass
        finally:
            is_playing = False

    async def barge_in() -> None:
        nonlocal worker_task, is_playing
        stop_event.set()
        await _drain_queue(audio_queue)
        if worker_task and not worker_task.done():
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass
        is_playing = False
        if connected:
            await _safe_send_text(ws, json.dumps({"event": "stop_audio"}))

    sender = asyncio.create_task(sender_loop())

    try:
        while connected:
            try:
                msg = await ws.receive()
            except WebSocketDisconnect:
                connected = False
                break
            except (ConnectionResetError, RuntimeError, OSError):
                connected = False
                break

            msg_type = msg.get("type")
            if msg_type == "websocket.disconnect":
                connected = False
                break

            if "bytes" in msg and msg["bytes"]:
                ev = vad.process_chunk(msg["bytes"])
                if ev["event"] == "speech_start" and (
                    is_playing or (worker_task is not None and not worker_task.done())
                ):
                    await barge_in()
                elif ev["event"] == "speech_end":
                    stop_event = asyncio.Event()
                    frames_snapshot = list(cam_buf.frames)

                    async def run_turn(end_ts: float, snap: list) -> None:
                        try:
                            ttfab = await pipeline.speak_answer(
                                "What do you see?", snap, end_ts, stop_event, audio_queue
                            )
                            if ttfab is not None and connected:
                                print(f"TTFAB: {ttfab:.1f} ms")
                        except asyncio.CancelledError:
                            pass

                    if worker_task and not worker_task.done():
                        worker_task.cancel()
                        try:
                            await worker_task
                        except asyncio.CancelledError:
                            pass
                    worker_task = asyncio.create_task(run_turn(ev["ts_ms"], frames_snapshot))

            elif "text" in msg and msg["text"]:
                try:
                    data = json.loads(msg["text"])
                except json.JSONDecodeError:
                    continue

                if data.get("type") == "frame":
                    b64_data = data.get("data")
                    if isinstance(b64_data, str) and b64_data:
                        try:
                            raw_jpeg = base64.b64decode(b64_data)
                            arr = np.frombuffer(raw_jpeg, dtype=np.uint8)
                            bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                            if bgr is not None:
                                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                                cam_buf.add_frame(rgb)
                        except Exception:
                            continue
                    else:
                        seed = int(data.get("seed", 0))
                        img = np.random.default_rng(seed).integers(0, 255, (64, 64, 3), dtype=np.uint8)
                        cam_buf.add_frame(img)

    except asyncio.CancelledError:
        pass
    finally:
        connected = False
        stop_event.set()
        if worker_task and not worker_task.done():
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass
        await _drain_queue(audio_queue)
        sender.cancel()
        try:
            await sender
        except asyncio.CancelledError:
            pass