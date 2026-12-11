import asyncio
import base64
import json
import time
import cv2
import sounddevice as sd
import websockets
from websockets.exceptions import ConnectionClosed

MIC_SR = 16000
CHANNELS = 1
CHUNK_MS = 30
BLOCKSIZE = int(MIC_SR * (CHUNK_MS / 1000.0))  # 480 samples -> 960 bytes PCM16


async def mic_sender(ws, stop_flag: asyncio.Event) -> None:
    """Captures 16kHz mono int16 PCM microphone chunks and sends binary frames."""
    loop = asyncio.get_running_loop()
    audio_q: asyncio.Queue[bytes] = asyncio.Queue()

    def on_mic(indata, frames, time_info, status) -> None:
        if status or stop_flag.is_set():
            return
        loop.call_soon_threadsafe(audio_q.put_nowait, indata.tobytes())

    with sd.InputStream(
        samplerate=MIC_SR,
        channels=CHANNELS,
        dtype="int16",
        blocksize=BLOCKSIZE,
        callback=on_mic,
    ):
        while not stop_flag.is_set():
            try:
                pcm_bytes = await asyncio.wait_for(audio_q.get(), timeout=0.1)
                await ws.send(pcm_bytes)
            except asyncio.TimeoutError:
                continue


async def camera_sender(ws, stop_flag: asyncio.Event, interval_sec: float = 0.5) -> None:
    """Captures live webcam frames at 2 FPS, encodes JPEG base64, and sends JSON."""
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[WARN] Webcam index 0 unavailable; running microphone stream only.", flush=True)
        return

    sent_frames = 0
    try:
        while not stop_flag.is_set():
            ret, frame = cap.read()
            if ret and frame is not None:
                resized = cv2.resize(frame, (640, 480))
                ok, jpg = cv2.imencode(".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                if ok:
                    b64_jpg = base64.b64encode(jpg.tobytes()).decode("ascii")
                    await ws.send(json.dumps({"type": "frame", "data": b64_jpg}))
                    sent_frames += 1
                    if sent_frames % 4 == 0:
                        print(f"[CAM] Sent {sent_frames} camera frames", flush=True)
            await asyncio.sleep(interval_sec)
    finally:
        cap.release()


async def event_receiver(ws, stop_flag: asyncio.Event) -> None:
    """Receives streamed audio chunks and control events from phase4_server.py."""
    recv_audio_buf: list[bytes] = []
    turn_start_ms: float | None = None
    first_chunk_logged = False

    try:
        while not stop_flag.is_set():
            msg = await ws.recv()
            now_ms = time.perf_counter() * 1000.0

            if isinstance(msg, bytes):
                if turn_start_ms is None:
                    turn_start_ms = now_ms
                if not first_chunk_logged:
                    print(f"[AUDIO] First chunk ({len(msg)} bytes) received", flush=True)
                    first_chunk_logged = True
                else:
                    print(f"[AUDIO] Chunk #{len(recv_audio_buf) + 1} ({len(msg)} bytes) arriving...", flush=True)
                recv_audio_buf.append(msg)
            else:
                data = json.loads(msg)
                event = data.get("event")
                print(f"[EVENT] {data}", flush=True)

                if event == "stop_audio":
                    elapsed_ms = (now_ms - turn_start_ms) if turn_start_ms is not None else 0.0
                    recv_audio_buf.clear()
                    first_chunk_logged = False
                    turn_start_ms = None
                    print(f"[BARGE-IN] Stop signal received ({elapsed_ms:.1f} ms into stream); playback buffer cleared.", flush=True)
                elif event == "done":
                    total_bytes = sum(len(b) for b in recv_audio_buf)
                    print(f"[TURN DONE] Total audio chunks buffered: {len(recv_audio_buf)} ({total_bytes} bytes)", flush=True)
                    recv_audio_buf.clear()
                    first_chunk_logged = False
                    turn_start_ms = None
    except ConnectionClosed:
        stop_flag.set()


async def main(uri: str = "ws://127.0.0.1:8000/ws") -> None:
    stop_flag = asyncio.Event()
    print(f"Connecting to {uri} ... Speak, pause to end turn, speak again to barge in. Ctrl+C to exit.", flush=True)
    try:
        async with websockets.connect(uri, max_size=4 * 1024 * 1024) as ws:
            await asyncio.gather(
                asyncio.create_task(mic_sender(ws, stop_flag)),
                asyncio.create_task(camera_sender(ws, stop_flag, interval_sec=0.5)),
                asyncio.create_task(event_receiver(ws, stop_flag)),
            )
    except KeyboardInterrupt:
        pass
    finally:
        stop_flag.set()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nExited cleanly.", flush=True)